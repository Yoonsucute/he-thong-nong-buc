"""8 trạm ảo rải quanh trạm thật, gửi bản tin giống hệt ESP32 thật.

Trạm ảo (mã ESP32_11..ESP32_18) rải không đều, cách ~450 m tới 1,2 km quanh
trạm thật được cập nhật gần nhất (ví dụ ESP32_01) và đi theo khi trạm thật đổi chỗ. Số đo
bám theo trạm thật khi trạm thật đang bật (tắt thì theo Open-Meteo); có đủ khối phần cứng (SHT31, OLED, SIM 4G, GPS, UV, mưa,
bụi). Bản tin đi qua đúng hàm nhận MQTT của backend rồi ghi vào MySQL; không
gửi Telegram/Zalo.

Cách tiện nhất: thêm VIRTUAL_DEVICES=1 vào backend/.env rồi khởi động lại
Flask, trạm ảo chạy cùng máy chủ (cảnh báo trực tiếp hiện trên app như trạm thật).

Hoặc chạy riêng script này từ thư mục dự án:
    python tool/virtual_devices.py                    # gửi mỗi 30 giây quanh trạm thật
    python tool/virtual_devices.py --around ESP32_01  # chọn trạm thật làm tâm
    python tool/virtual_devices.py --center 10.97,106.68 --radius 2000
    python tool/virtual_devices.py --once             # gửi 1 lượt rồi thoát
    python tool/virtual_devices.py --off              # ẩn trạm ảo khỏi bản đồ (giữ lịch sử)
    python tool/virtual_devices.py --purge            # xóa hẳn trạm ảo + toàn bộ số đo của chúng
"""
import argparse
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def parse_center(text):
    try:
        lat, lon = (float(part) for part in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("--center dạng vĩ_độ,kinh_độ, ví dụ 10.97,106.68") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise argparse.ArgumentTypeError("tọa độ ngoài phạm vi")
    return lat, lon


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--interval", type=int, default=30, help="giây giữa 2 lượt gửi (mặc định 30, 5–100)")
    parser.add_argument("--radius", type=float, default=1200, help="khoảng cách xa nhất tới trạm thật, mét (mặc định 1200)")
    parser.add_argument("--around", metavar="DEVICE_ID", help="mã trạm thật làm tâm (mặc định: trạm thật mới nhất)")
    parser.add_argument("--center", type=parse_center, metavar="LAT,LON", help="đặt tâm cố định thay vì theo trạm thật")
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
    if not 100 <= args.radius <= 5000:
        parser.error("--radius phải trong khoảng 100–5000 m.")

    from backend import app as api
    from backend import virtual_devices as vd

    if args.purge:
        print("Đã xóa:", vd.purge(api))
        return
    if args.off:
        vd.set_enabled(api, False)
        print("Đã ẩn trạm ảo khỏi bản đồ. Chạy lại script để hiện lại.")
        return

    hidden = vd.hide_legacy(api)
    if hidden:
        print(f"Đã ẩn {hidden} trạm VIRTUAL_ đời cũ (giữ lịch sử; --purge để xóa hẳn).")
    # Bật lại nếu trước đó đã --off (backend bỏ qua bản tin của trạm bị tắt).
    vd.set_enabled(api, True)
    fleet = vd.VirtualFleet(radius_m=args.radius, anchor_id=args.around, center=args.center)
    print(f"Đang gửi số đo cho {len(vd.VIRTUAL_IDS)} trạm ảo (Ctrl+C để dừng)...")
    try:
        while True:
            anchor = fleet.send_round(api, args.interval)
            stamp = time.strftime("%H:%M:%S")
            if fleet.source == "duplicate":
                print(stamp, "Flask (VIRTUAL_DEVICES=1) hoặc tool khác đang gửi trạm ảo; bỏ lượt này để không ghi trùng."
                      " Tắt bớt một nơi.", flush=True)
            elif anchor is None:
                print(stamp, "chưa có trạm thật nào có vị trí GPS; dùng --center LAT,LON", flush=True)
            else:
                where = f"quanh {anchor[0]}" if anchor[0] else "quanh tâm cố định"
                source = {"real_device": "trạm thật", "open_meteo": "Open-Meteo (trạm thật đang tắt)"}.get(
                    fleet.source, "giá trị mặc định (trạm thật tắt, Open-Meteo lỗi)")
                print(stamp, f"đã gửi 1 lượt {where} ({anchor[1]:.6f}, {anchor[2]:.6f}), xa nhất {args.radius:g} m;"
                      f" nhiệt độ/độ ẩm theo {source}", flush=True)
            if args.once:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nĐã dừng. Trạm ảo sẽ hiện offline sau khoảng 2 phút.")
    finally:
        fleet.lock.release()


if __name__ == "__main__":
    main()
