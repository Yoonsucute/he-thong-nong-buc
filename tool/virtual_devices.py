"""8 thiết bị ảo trên bản đồ để thử tính năng chỉ đường (né nóng/mưa).

Mỗi thiết bị ảo gửi số đo + vị trí GPS giống hệt ESP32 thật, đi qua đúng
hàm nhận bản tin MQTT của backend (backend.app.on_message) rồi ghi vào MySQL.
Không cần broker MQTT, không gửi Telegram/Zalo.

Chỉ đường chỉ dùng trạm đang online và có số đo mới hơn 2 phút, nên phải để
script chạy trong lúc thử. Dừng bằng Ctrl+C: các trạm sẽ chuyển sang offline.

Chạy từ thư mục dự án (cùng file backend/.env với máy chủ Flask):
    python tool/virtual_devices.py            # gửi số đo mỗi 30 giây
    python tool/virtual_devices.py --once     # gửi 1 lượt rồi thoát
    python tool/virtual_devices.py --off      # ẩn 8 trạm ảo khỏi bản đồ (giữ lịch sử)
    python tool/virtual_devices.py --purge    # xóa hẳn trạm ảo + toàn bộ số đo của chúng
"""
import argparse
import json
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PREFIX = "VIRTUAL_"

# (mã, tên, vĩ độ, kinh độ, nhiệt độ °C, độ ẩm %) – quanh trung tâm TP.HCM.
# Trộn trạm nóng / vừa / mát để tuyến đường có nhiều mức nhiệt khác nhau.
DEVICES = [
    ("VIRTUAL_01", "Ảo 01 · Chợ Bến Thành", 10.7725, 106.6980, 36.5, 62),  # rất nóng
    ("VIRTUAL_02", "Ảo 02 · Nhà thờ Đức Bà", 10.7798, 106.6990, 32.0, 60),  # nóng
    ("VIRTUAL_03", "Ảo 03 · Hàng Xanh", 10.8012, 106.7110, 35.5, 65),  # rất nóng
    ("VIRTUAL_04", "Ảo 04 · Thảo Điền", 10.8030, 106.7330, 29.0, 58),  # mát
    ("VIRTUAL_05", "Ảo 05 · Ngã sáu Dân Chủ", 10.7780, 106.6820, 32.0, 58),  # nóng
    ("VIRTUAL_06", "Ảo 06 · Lăng Cha Cả", 10.7998, 106.6600, 30.0, 55),  # dễ chịu
    ("VIRTUAL_07", "Ảo 07 · Chợ Lớn", 10.7540, 106.6630, 37.0, 60),  # rất nóng
    ("VIRTUAL_08", "Ảo 08 · Phú Mỹ Hưng", 10.7290, 106.7180, 28.5, 62),  # mát
]


def load_backend():
    from backend import app as api
    # Không bắn cảnh báo Telegram/Zalo cho dữ liệu giả.
    api.dispatch_alert_async = lambda *args, **kwargs: False
    return api


def set_enabled(api, enabled):
    with api.database() as connection, connection.cursor() as cursor:
        for device_id, name, *_ in DEVICES:
            cursor.execute("UPDATE devices SET enabled=%s, name=%s WHERE device_id=%s",
                           (enabled, name, device_id))
        connection.commit()


def purge(api):
    with api.database() as connection, connection.cursor() as cursor:
        counts = {}
        for table in ("sensor_logs", "device_diagnostics", "devices"):
            cursor.execute(f"DELETE FROM {table} WHERE device_id LIKE %s", (PREFIX + "%",))
            counts[table] = cursor.rowcount
        connection.commit()
    return counts


def send_round(api, rng):
    for device_id, name, lat, lon, temp, hum in DEVICES:
        message = {
            "device_id": device_id,
            "temperature": round(temp + rng.uniform(-0.4, 0.4), 1),
            "humidity": round(min(100, max(0, hum + rng.uniform(-2, 2))), 1),
            # Cảm biến UV / mưa / bụi giả lập: trạm nóng thì UV cao hơn.
            "uv_index": round(max(0, (temp - 26) * 0.9 + rng.uniform(-0.5, 0.5)), 1),
            "rain_detected": device_id == "VIRTUAL_08",
            "dust_ug_m3_estimate": round(rng.uniform(15, 70), 1),
            # GPS hợp lệ, vị trí vừa đo: trạm được tính là "current" cho chỉ đường.
            "latitude": lat,
            "longitude": lon,
            "location_source": "gps",
            "gps_valid": True,
            "satellites": 9,
            "location_age_s": 0,
            "location_pending": False,
        }
        api.on_message(None, None, SimpleNamespace(payload=json.dumps(message).encode("utf-8")))
    # Tên hiển thị dễ nhận ra trên bản đồ (thiết bị mới được tạo với tên = mã).
    set_enabled(api, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--interval", type=int, default=30, help="giây giữa 2 lượt gửi (mặc định 30, tối đa 100)")
    parser.add_argument("--once", action="store_true", help="gửi 1 lượt rồi thoát")
    parser.add_argument("--off", action="store_true", help="ẩn các trạm ảo khỏi bản đồ")
    parser.add_argument("--purge", action="store_true", help="xóa hẳn trạm ảo và số đo của chúng")
    args = parser.parse_args()
    # Console Windows (cp1252) không in được tiếng Việt.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if not 5 <= args.interval <= 100:
        parser.error("--interval phải trong khoảng 5–100 giây (trạm offline sau 120 giây).")

    api = load_backend()
    if args.purge:
        print("Đã xóa:", purge(api))
        return
    if args.off:
        set_enabled(api, False)
        print("Đã ẩn 8 trạm ảo khỏi bản đồ. Chạy lại script để hiện lại.")
        return

    rng = random.Random()
    # Bật lại nếu trước đó đã --off (backend bỏ qua bản tin của trạm bị tắt).
    set_enabled(api, True)
    print(f"Đang gửi số đo cho {len(DEVICES)} trạm ảo (Ctrl+C để dừng)...")
    try:
        while True:
            send_round(api, rng)
            print(time.strftime("%H:%M:%S"), "đã gửi 1 lượt", flush=True)
            if args.once:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nĐã dừng. Trạm ảo sẽ hiện offline sau khoảng 2 phút.")


if __name__ == "__main__":
    main()
