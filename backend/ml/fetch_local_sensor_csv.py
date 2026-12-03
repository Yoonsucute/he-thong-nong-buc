"""Tạo file CSV dữ liệu nhiệt độ, độ ẩm, Heat Index theo giờ từ Open-Meteo
kèm dao động cục bộ giống cảm biến thực tế cho khu vực chỉ định.

Mặc định: 424/77 Lê Hồng Phong, Phú Hòa, Thủ Dầu Một, Bình Dương (45 ngày gần nhất).
File CSV xuất ra tương thích trực tiếp với `train_model.py` và bảng `sensor_logs` (MySQL).
"""
import argparse
from datetime import datetime, timedelta
import json
import os
import sys
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LAT = 10.9756
DEFAULT_LON = 106.6817
DEFAULT_DAYS = 45
DEFAULT_DEVICE_ID = "ESP32_01"
DEFAULT_OUTPUT = os.path.join(BASE_DIR, "phu_hoa_tdm_45d.csv")
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

try:
    from .ml_service import calculate_heat_index
except ImportError:
    sys.path.insert(0, BASE_DIR)
    from ml_service import calculate_heat_index


def fetch_open_meteo_hourly(latitude, longitude, days):
    """Lấy dữ liệu nhiệt độ & độ ẩm theo giờ trong `days` ngày gần nhất từ Open-Meteo."""
    params = urllib.parse.urlencode({
        "latitude": f"{latitude:.4f}",
        "longitude": f"{longitude:.4f}",
        "hourly": "temperature_2m,relative_humidity_2m",
        "past_days": int(days),
        "forecast_days": 1,
        "timezone": "Asia/Ho_Chi_Minh",
    })
    url = f"{OPEN_METEO_FORECAST_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "HeatWatch-DataGen/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    hums = hourly.get("relative_humidity_2m") or []
    if not times or len(times) != len(temps) or len(times) != len(hums):
        raise RuntimeError("Dữ liệu trả về từ Open-Meteo không hợp lệ hoặc bị trống.")

    # Cắt bỏ các giờ tương lai (chỉ lấy đến giờ hiện tại của máy)
    now_local = datetime.now().replace(minute=0, second=0, microsecond=0)
    rows = []
    for t_str, temp, hum in zip(times, temps, hums):
        if temp is None or hum is None:
            continue
        dt = datetime.fromisoformat(t_str)
        if dt > now_local:
            continue
        rows.append((dt, float(temp), float(hum)))

    # Giữ đúng tối đa `days * 24` giờ gần nhất kết thúc ở giờ hiện tại
    target_hours = int(days) * 24
    if len(rows) > target_hours:
        rows = rows[-target_hours:]
    return rows


def add_local_sensor_variation(
    rows,
    latitude,
    longitude,
    device_id=DEFAULT_DEVICE_ID,
    temp_offset=0.4,
    hum_offset=-1.5,
    temp_noise_std=0.35,
    hum_noise_std=1.8,
    seed=2026,
):
    """Thêm sai lệch nền + dao động cục bộ AR(1) và lệch nhẹ thời gian gửi giống cảm biến thật."""
    rng = np.random.default_rng(seed)
    now_exact = datetime.now()
    phi = 0.65  # Quán tính theo giờ để dao động mượt tự nhiên
    t_state = 0.0
    h_state = 0.0

    records = []
    for dt, base_temp, base_hum in rows:
        t_state = phi * t_state + rng.normal(0.0, temp_noise_std * np.sqrt(1 - phi**2))
        h_state = phi * h_state + rng.normal(0.0, hum_noise_std * np.sqrt(1 - phi**2))

        # Nhiệt độ cục bộ tăng nhẹ thì độ ẩm tương đối giảm nhẹ theo vật lý
        t_delta = float(np.clip(temp_offset + t_state, -1.2, 1.8))
        h_delta = float(np.clip(hum_offset + h_state - 0.8 * t_state, -6.0, 6.0))

        temp = round(base_temp + t_delta, 1)
        hum = round(float(np.clip(base_hum + h_delta, 20.0, 99.0)), 1)
        hi = calculate_heat_index(temp, hum)

        # Lệch nhẹ phút/giây trong cùng khung giờ (vẫn giữ đúng 1 bản ghi/giờ và không vượt quá hiện tại)
        jitter_sec = int(rng.integers(5, 240))
        ts = dt + timedelta(seconds=jitter_sec)
        if ts > now_exact:
            ts = now_exact - timedelta(seconds=int(rng.integers(5, 30)))

        # Dao động GPS cực nhỏ (~vài mét) giống module GPS thật
        lat = round(latitude + float(rng.normal(0.0, 0.00003)), 6)
        lon = round(longitude + float(rng.normal(0.0, 0.00003)), 6)

        records.append({
            "device_id": device_id,
            "temperature": temp,
            "humidity": hum,
            "heat_index": hi,
            "latitude": lat,
            "longitude": lon,
            "location_source": "gps",
            "created_at": ts.strftime("%Y-%m-%d %H:%M:%S"),
        })

    return pd.DataFrame(records)


def main():
    parser = argparse.ArgumentParser(description="Tạo CSV dữ liệu cảm biến theo khu vực từ Open-Meteo.")
    parser.add_argument("--lat", type=float, default=DEFAULT_LAT, help="Vĩ độ (mặc định: Phú Hòa, Thủ Dầu Một).")
    parser.add_argument("--lon", type=float, default=DEFAULT_LON, help="Kinh độ (mặc định: Phú Hòa, Thủ Dầu Một).")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS, help="Số ngày gần nhất (1..92, mặc định: 45).")
    parser.add_argument("--device-id", default=DEFAULT_DEVICE_ID, help="Mã thiết bị (mặc định: ESP32_01).")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Đường dẫn file CSV đầu ra.")
    parser.add_argument("--seed", type=int, default=2026, help="Seed ngẫu nhiên.")
    args = parser.parse_args()

    if not (1 <= args.days <= 92):
        raise ValueError("Số ngày phải nằm trong khoảng 1 đến 92.")

    print(f"Đang lấy dữ liệu {args.days} ngày tại tọa độ ({args.lat}, {args.lon})...")
    raw_rows = fetch_open_meteo_hourly(args.lat, args.lon, args.days)
    df = add_local_sensor_variation(
        raw_rows,
        latitude=args.lat,
        longitude=args.lon,
        device_id=args.device_id,
        seed=args.seed,
    )
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    df.to_csv(args.output, index=False, encoding="utf-8")

    print(f"-> Đã tạo thành công: {args.output}")
    print(f"-> Tổng số bản ghi : {len(df)} giờ")
    print(f"-> Khoảng thời gian: {df['created_at'].iloc[0]}  ->  {df['created_at'].iloc[-1]}")
    print(
        f"-> Nhiệt độ: {df['temperature'].min():.1f}..{df['temperature'].max():.1f} °C | "
        f"Độ ẩm: {df['humidity'].min():.1f}..{df['humidity'].max():.1f} % | "
        f"Heat Index: {df['heat_index'].min():.1f}..{df['heat_index'].max():.1f} °C"
    )


if __name__ == "__main__":
    main()
