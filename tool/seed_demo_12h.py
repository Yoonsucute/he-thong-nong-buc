"""Nạp dữ liệu thời tiết thật 12 giờ gần nhất (Open-Meteo) vào MySQL để quay video demo.

Mục đích:
- Bù đủ chuỗi 12 giờ liên tiếp gần nhất (tính tới hiện tại) cho ESP32_01 và 8 trạm phụ
  ESP32_11..18 theo đúng tọa độ GPS thực tế của trạm, giúp LSTM dự báo 5 giờ tới,
  biểu đồ lịch sử, cảnh báo và tìm đường tránh nóng hoạt động ngay lập tức khi demo.
- Ghi lại mốc ID trước khi chèn vào file tool/.demo_seed_marker.json để có thể xóa sạch
  bằng `python tool/seed_demo_12h.py --rollback` sau khi quay demo xong.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys
import urllib.request

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
MARKER_FILE = Path(__file__).resolve().parent / ".demo_seed_marker.json"
CSV_EXPORT = Path(__file__).resolve().parent / "demo_12h_real_data.csv"

sys.path.insert(0, str(BACKEND_DIR))
from env_file import load_env_file  # noqa: E402
from ml.ml_service import calculate_heat_index  # noqa: E402
from virtual_devices import OFFSETS, VIRTUAL_IDS  # noqa: E402
import pymysql  # noqa: E402

load_env_file()


def connect_db():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3307")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "iot_db"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def fetch_open_meteo_hourly(lat: float, lon: float, past_hours: int = 16) -> dict[datetime, dict]:
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&hourly=temperature_2m,relative_humidity_2m,rain"
        f"&past_hours={past_hours}&forecast_hours=2"
        f"&timezone=Asia%2FHo_Chi_Minh"
    )
    with urllib.request.urlopen(url, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    hourly = data["hourly"]
    result: dict[datetime, dict] = {}
    for ts, temp, hum, rain in zip(
        hourly["time"],
        hourly["temperature_2m"],
        hourly["relative_humidity_2m"],
        hourly["rain"],
    ):
        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M")
        result[dt] = {
            "temperature": float(temp),
            "humidity": float(hum),
            "rain": float(rain or 0.0),
        }
    return result


def interp_weather(hourly: dict[datetime, dict], ts: datetime) -> tuple[float, float, int]:
    h0 = ts.replace(minute=0, second=0, microsecond=0)
    h1 = h0 + timedelta(hours=1)
    p0 = hourly.get(h0)
    p1 = hourly.get(h1) or p0
    if p0 is None:
        # fallback to nearest available hour
        nearest = min(hourly.keys(), key=lambda k: abs((k - ts).total_seconds()))
        p0 = p1 = hourly[nearest]
    frac = ts.minute / 60.0 + ts.second / 3600.0
    temp = round(p0["temperature"] + (p1["temperature"] - p0["temperature"]) * frac, 1)
    hum = round(p0["humidity"] + (p1["humidity"] - p0["humidity"]) * frac, 1)
    hum = max(0.0, min(100.0, hum))
    rain_detected = 1 if (p0["rain"] > 0.0 or (frac > 0.5 and p1["rain"] > 0.0)) else 0
    return temp, hum, rain_detected


def rollback():
    if not MARKER_FILE.is_file():
        print("Không tìm thấy file marker để rollback.")
        return
    marker = json.loads(MARKER_FILE.read_text(encoding="utf-8"))
    cutoff_id = int(marker["max_id_before"])
    conn = connect_db()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sensor_logs WHERE id > %s", (cutoff_id,))
            deleted = cur.rowcount
        conn.commit()
        print(f"Đã xóa {deleted} bản ghi demo (id > {cutoff_id}).")
    finally:
        conn.close()
    MARKER_FILE.unlink(missing_ok=True)


def seed(hours: int = 12, step_minutes: int = 10, include_virtual: bool = True):
    conn = connect_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT NOW() AS now_ts")
            now_ts: datetime = cur.fetchone()["now_ts"]

            cur.execute(
                "SELECT device_id, latitude, longitude FROM devices "
                "WHERE device_id = 'ESP32_01' LIMIT 1"
            )
            anchor = cur.fetchone()
            if not anchor or anchor["latitude"] is None or anchor["longitude"] is None:
                raise RuntimeError("Không tìm thấy tọa độ của ESP32_01 trong bảng devices.")
            lat, lon = float(anchor["latitude"]), float(anchor["longitude"])

            stations = [("ESP32_01", lat, lon, 0.0, 0.0)]
            if include_virtual:
                placeholders = ",".join(["%s"] * len(VIRTUAL_IDS))
                cur.execute(
                    f"SELECT device_id, latitude, longitude FROM devices "
                    f"WHERE device_id IN ({placeholders}) AND enabled=1 ORDER BY device_id",
                    VIRTUAL_IDS,
                )
                for idx, row in enumerate(cur.fetchall()):
                    dt_off, dh_off = OFFSETS[idx % len(OFFSETS)]
                    stations.append(
                        (
                            row["device_id"],
                            float(row["latitude"]),
                            float(row["longitude"]),
                            dt_off,
                            dh_off,
                        )
                    )

            hourly = fetch_open_meteo_hourly(lat, lon, past_hours=hours + 4)

            # Xác định mốc ID trước khi chèn (chỉ tạo marker nếu chưa có để rollback an toàn)
            cur.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM sensor_logs")
            max_id_before = int(cur.fetchone()["max_id"])
            if not MARKER_FILE.is_file():
                MARKER_FILE.write_text(
                    json.dumps(
                        {
                            "max_id_before": max_id_before,
                            "seeded_at": now_ts.isoformat(sep=" "),
                            "source": "open-meteo-hourly",
                        },
                        indent=2,
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )

            # Bao phủ đủ 12 mốc giờ liên tiếp (từ end_hour - 11h đến now_ts)
            start_ts = (now_ts - timedelta(hours=hours - 1)).replace(minute=0, second=0, microsecond=0)
            timestamps: list[datetime] = []
            t = start_ts
            while t < now_ts:
                timestamps.append(t)
                t += timedelta(minutes=step_minutes)
            timestamps.append(now_ts)

            # Tránh chèn trùng vào khoảng thời gian đã có dữ liệu mới
            device_ids = [s[0] for s in stations]
            placeholders = ",".join(["%s"] * len(device_ids))
            cur.execute(
                f"DELETE FROM sensor_logs WHERE device_id IN ({placeholders}) AND created_at >= %s",
                (*device_ids, start_ts),
            )

            insert_sql = """
                INSERT INTO sensor_logs
                    (device_id, temperature, humidity, heat_index,
                     latitude, longitude, created_at, location_source,
                     location_updated_at, gps_valid, satellites,
                     rain_detected, dust_ug_m3)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'gps', %s, 1, 14, %s, %s)
            """
            rows_to_insert = []
            csv_rows = []
            for ts in timestamps:
                base_t, base_h, rain = interp_weather(hourly, ts)
                for dev_id, s_lat, s_lon, dt_off, dh_off in stations:
                    temp = round(base_t + dt_off, 1)
                    hum = round(max(0.0, min(100.0, base_h + dh_off)), 1)
                    hi = calculate_heat_index(temp, hum)
                    rows_to_insert.append(
                        (dev_id, temp, hum, hi, s_lat, s_lon, ts, ts, rain, 0.0)
                    )
                    if dev_id == "ESP32_01":
                        csv_rows.append(
                            {
                                "created_at": ts.strftime("%Y-%m-%d %H:%M:%S"),
                                "device_id": dev_id,
                                "temperature": temp,
                                "humidity": hum,
                                "heat_index": hi,
                                "rain_detected": rain,
                                "latitude": s_lat,
                                "longitude": s_lon,
                            }
                        )

            cur.executemany(insert_sql, rows_to_insert)

            # Cập nhật thời gian hoạt động gần nhất để các trạm hiển thị đang online
            cur.execute(
                f"UPDATE devices SET updated_at=%s, location_updated_at=%s, gps_reported_at=%s "
                f"WHERE device_id IN ({placeholders})",
                (now_ts, now_ts, now_ts, *device_ids),
            )
            conn.commit()

            with CSV_EXPORT.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=[
                        "created_at",
                        "device_id",
                        "temperature",
                        "humidity",
                        "heat_index",
                        "rain_detected",
                        "latitude",
                        "longitude",
                    ],
                )
                writer.writeheader()
                writer.writerows(csv_rows)

            print(
                f"Đã nạp {len(rows_to_insert)} bản ghi cho {len(stations)} trạm "
                f"({start_ts.strftime('%Y-%m-%d %H:%M')} -> {now_ts.strftime('%Y-%m-%d %H:%M')})."
            )
            print(f"Đã xuất CSV trạm chính ESP32_01: {CSV_EXPORT}")
            print(f"Mốc ID trước khi chèn: {max_id_before} (dùng --rollback để hoàn tác).")
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Nạp dữ liệu thời tiết thật 12h gần nhất cho demo HeatWatch.")
    parser.add_argument("--hours", type=int, default=12, help="Số giờ liên tiếp cần nạp (mặc định 12).")
    parser.add_argument("--step", type=int, default=10, help="Bước thời gian tính bằng phút (mặc định 10).")
    parser.add_argument("--only-real", action="store_true", help="Chỉ nạp cho ESP32_01, bỏ qua ESP32_11..18.")
    parser.add_argument("--rollback", action="store_true", help="Xóa toàn bộ bản ghi demo vừa nạp.")
    args = parser.parse_args()
    if args.rollback:
        rollback()
    else:
        seed(hours=args.hours, step_minutes=args.step, include_virtual=not args.only_real)
