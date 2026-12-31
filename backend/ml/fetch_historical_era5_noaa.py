"""Thu thập dữ liệu khí tượng lịch sử 5 năm (ngoại tuyến cho nghiên cứu/huấn luyện LSTM).

Tách bạch hoàn toàn 3 nguồn dữ liệu:
1. Open-Meteo Historical Archive (ERA5-Land reanalysis) tại Phú Hòa, Thủ Dầu Một (10.9756, 106.6817).
   - Dùng tham số tường minh `models=era5_land` để đảm bảo nguồn tái phân tích ERA5-Land thuần nhất.
   - Ghi nhận đúng ngày cuối cùng nguồn thực sự có dữ liệu hợp lệ (không tự nội suy/bịa thêm).
2. NOAA NCEI Global Hourly ISD + NOAA AviationWeather METAR tại trạm Tân Sơn Nhất (WMO 48900 / ICAO VVTS).
   - Nguồn quan trắc trực tiếp độc lập tại trạm khí tượng chính thức (~21 km), KHÔNG trộn vào chuỗi Phú Hòa.
3. Cảm biến thật ESP32_01 trong MySQL (`iot_db.sensor_logs`), loại trừ hoàn toàn trạm ảo.

Tuyệt đối không ghi đè dữ liệu gốc (`phu_hoa_tdm_45d.csv`) và không đưa Open-Meteo vào runtime Web/App.
"""
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATASETS_DIR = BASE_DIR / "datasets"
DATASETS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BASE_DIR))
from ml_service import calculate_heat_index

LOCAL_TZ = timezone(timedelta(hours=7))
PHU_HOA_LAT = 10.9756
PHU_HOA_LON = 106.6817
START_DATE = "2022-01-01"
TARGET_END_DATE = "2026-12-10"
USER_AGENT = "HeatWatch-Academic-Research/2.0"


def fetch_url(url, timeout=45, retries=3):
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace"), dict(resp.headers)
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def fetch_era5_land_5y():
    """Tải từng năm ERA5-Land (2022..2026) để tránh quá tải một request lớn."""
    year_ranges = [
        ("2022-01-01", "2022-12-31"),
        ("2023-01-01", "2023-12-31"),
        ("2024-01-01", "2024-12-31"),
        ("2025-01-01", "2025-12-31"),
        ("2026-01-01", TARGET_END_DATE),
    ]
    frames = []
    meta_years = []
    fetched_at = datetime.now(LOCAL_TZ).isoformat(timespec="seconds")

    for s_date, e_date in year_ranges:
        params = urllib.parse.urlencode({
            "latitude": PHU_HOA_LAT,
            "longitude": PHU_HOA_LON,
            "start_date": s_date,
            "end_date": e_date,
            "hourly": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
            "models": "era5_land",
            "timezone": "Asia/Ho_Chi_Minh",
        })
        url = f"https://archive-api.open-meteo.com/v1/archive?{params}"
        raw_text, _ = fetch_url(url)
        payload = json.loads(raw_text)
        hourly = payload.get("hourly") or {}
        df = pd.DataFrame({
            "created_at": hourly.get("time") or [],
            "temperature": hourly.get("temperature_2m") or [],
            "humidity": hourly.get("relative_humidity_2m") or [],
            "precipitation_mm": hourly.get("precipitation") or [],
            "wind_speed_kmh": hourly.get("wind_speed_10m") or [],
        })
        frames.append(df)
        valid_cnt = int((df["temperature"].notna() & df["humidity"].notna()).sum())
        meta_years.append({
            "range": f"{s_date}..{e_date}",
            "rows_returned": len(df),
            "valid_temp_hum": valid_cnt,
            "grid_lat": payload.get("latitude"),
            "grid_lon": payload.get("longitude"),
            "elevation_m": payload.get("elevation"),
        })
        print(f"[ERA5-Land] {s_date}..{e_date}: rows={len(df)}, valid={valid_cnt}")

    full = pd.concat(frames, ignore_index=True)
    full["source_type"] = "reanalysis_era5_land"
    full["source_provider"] = "Open-Meteo Historical Weather API (ERA5-Land)"
    full["created_at_dt"] = pd.to_datetime(full["created_at"], errors="coerce")

    # Tìm chính xác mốc cuối cùng mà ERA5-Land thực sự trả giá trị không rỗng (không tự điền thêm)
    valid_mask = full["temperature"].notna() & full["humidity"].notna()
    raw_total = len(full)
    trailing_nulls = 0
    if valid_mask.any():
        last_valid_idx = valid_mask[valid_mask].index[-1]
        trailing_nulls = int(raw_total - 1 - last_valid_idx)
        trimmed = full.loc[:last_valid_idx].copy()
    else:
        trimmed = full.copy()

    # Tính Heat Index đồng nhất với backend/ml/ml_service.py
    hi_vals = []
    for t, h in zip(trimmed["temperature"], trimmed["humidity"]):
        if pd.notna(t) and pd.notna(h) and -20 <= float(t) <= 80 and 0 <= float(h) <= 100:
            hi_vals.append(calculate_heat_index(float(t), float(h)))
        else:
            hi_vals.append(np.nan)
    trimmed["heat_index"] = hi_vals

    out_cols = [
        "created_at",
        "temperature",
        "humidity",
        "heat_index",
        "precipitation_mm",
        "wind_speed_kmh",
        "source_type",
        "source_provider",
    ]
    out_csv = DATASETS_DIR / "phu_hoa_era5_land_2022_2026.csv"
    trimmed[out_cols].to_csv(out_csv, index=False, encoding="utf-8")

    # Kiểm tra chất lượng chi tiết
    dup_ts = int(trimmed["created_at"].duplicated().sum())
    missing_temp = int(trimmed["temperature"].isna().sum())
    missing_hum = int(trimmed["humidity"].isna().sum())
    missing_hi = int(trimmed["heat_index"].isna().sum())
    out_of_range_temp = int((trimmed["temperature"].notna() & ~trimmed["temperature"].between(-20, 60)).sum())
    out_of_range_hum = int((trimmed["humidity"].notna() & ~trimmed["humidity"].between(0, 100)).sum())

    # Liệt kê các khoảng trống bên trong chuỗi (sau khi đã cắt phần null cuối)
    gaps = []
    in_gap = False
    gap_start = None
    gap_len = 0
    for ts, is_na in zip(trimmed["created_at"], trimmed["heat_index"].isna()):
        if is_na and not in_gap:
            in_gap = True
            gap_start = ts
            gap_len = 1
        elif is_na and in_gap:
            gap_len += 1
        elif not is_na and in_gap:
            gaps.append({"start": gap_start, "length_hours": gap_len})
            in_gap = False
    if in_gap:
        gaps.append({"start": gap_start, "length_hours": gap_len})

    # Kiểm tra tính liên tục mốc giờ (khoảng cách giữa 2 bản ghi liên tiếp == 1h)
    diffs = trimmed["created_at_dt"].diff().dropna()
    non_1h_steps = int((diffs != pd.Timedelta(hours=1)).sum())

    # Tính số cửa sổ trượt liên tục 17h (12h vào + 5h ra) KHÔNG nội suy
    valid_hi = trimmed["heat_index"].to_numpy(dtype=np.float64)
    contiguous_windows = 0
    run = 0
    for v in valid_hi:
        if math.isfinite(v):
            run += 1
            if run >= 17:
                contiguous_windows += 1
        else:
            run = 0

    summary = {
        "fetched_at": fetched_at,
        "dataset_file": str(out_csv.name),
        "source_name": "Open-Meteo Historical Weather API (ECMWF ERA5-Land Reanalysis)",
        "source_classification": "reanalysis_gridded (KHÔNG phải quan trắc trực tiếp tại trạm)",
        "spatial_resolution": "~0.1 deg (~9-11 km)",
        "requested_coordinate": {"latitude": PHU_HOA_LAT, "longitude": PHU_HOA_LON, "location": "Phú Hòa, Thủ Dầu Một, Bình Dương"},
        "grid_coordinate": {"latitude": meta_years[0]["grid_lat"], "longitude": meta_years[0]["grid_lon"], "elevation_m": meta_years[0]["elevation_m"]},
        "sampling_frequency": "1 hour (Asia/Ho_Chi_Minh, UTC+7)",
        "requested_range": f"{START_DATE} .. {TARGET_END_DATE}",
        "actual_start": str(trimmed["created_at"].iloc[0]) if len(trimmed) else None,
        "actual_end": str(trimmed["created_at"].iloc[-1]) if len(trimmed) else None,
        "raw_rows_returned": raw_total,
        "trailing_unavailable_hours_trimmed": trailing_nulls,
        "retained_rows": len(trimmed),
        "valid_heat_index_rows": int(trimmed["heat_index"].notna().sum()),
        "duplicate_timestamps": dup_ts,
        "missing_temperature": missing_temp,
        "missing_humidity": missing_hum,
        "missing_heat_index": missing_hi,
        "out_of_range_temperature": out_of_range_temp,
        "out_of_range_humidity": out_of_range_hum,
        "non_1h_timestamp_steps": non_1h_steps,
        "internal_gaps": gaps,
        "contiguous_17h_windows_no_interp": contiguous_windows,
        "stats": {
            "temperature_min": round(float(trimmed["temperature"].min()), 2),
            "temperature_max": round(float(trimmed["temperature"].max()), 2),
            "temperature_mean": round(float(trimmed["temperature"].mean()), 2),
            "humidity_min": round(float(trimmed["humidity"].min()), 2),
            "humidity_max": round(float(trimmed["humidity"].max()), 2),
            "humidity_mean": round(float(trimmed["humidity"].mean()), 2),
            "heat_index_min": round(float(trimmed["heat_index"].min()), 2),
            "heat_index_max": round(float(trimmed["heat_index"].max()), 2),
            "heat_index_mean": round(float(trimmed["heat_index"].mean()), 2),
        },
        "yearly_fetch": meta_years,
    }
    return trimmed, summary


def parse_isd_temp(raw):
    """Giải mã cột TMP/DEW của NOAA ISD dạng '+0300,1' -> 30.0 °C (9999 = missing)."""
    if not isinstance(raw, str) or "," not in raw:
        return np.nan
    val_str, qc = raw.split(",", 1)
    if qc.strip() in {"2", "3", "6", "7"}:  # suspect/erroneous QC flags
        return np.nan
    try:
        val = int(val_str)
    except ValueError:
        return np.nan
    if abs(val) >= 9999:
        return np.nan
    return val / 10.0


def rh_from_temp_dew(temp_c, dew_c):
    """Tính độ ẩm tương đối (%) từ nhiệt độ và điểm sương theo công thức Magnus-Tetens."""
    if not (math.isfinite(temp_c) and math.isfinite(dew_c)):
        return np.nan
    if dew_c > temp_c + 0.5:
        return np.nan
    a, b = 17.625, 243.04
    rh = 100.0 * math.exp((a * dew_c) / (b + dew_c) - (a * temp_c) / (b + temp_c))
    return round(max(0.0, min(100.0, rh)), 1)


def fetch_noaa_vvts_5y():
    """Tải dữ liệu quan trắc trực tiếp NOAA NCEI ISD (2022..2026) + METAR gần nhất của trạm Tân Sơn Nhất VVTS."""
    fetched_at = datetime.now(LOCAL_TZ).isoformat(timespec="seconds")
    frames = []
    for year in range(2022, 2027):
        e_date = TARGET_END_DATE if year == 2026 else f"{year}-12-31"
        url = (
            "https://www.ncei.noaa.gov/access/services/data/v1"
            f"?dataset=global-hourly&stations=48900099999"
            f"&startDate={year}-01-01&endDate={e_date}&format=csv&dataTypes=TMP,DEW"
        )
        raw_text, _ = fetch_url(url, timeout=45)
        lines = raw_text.splitlines()
        if len(lines) <= 1:
            print(f"[NOAA ISD VVTS] {year}: 0 rows")
            continue
        from io import StringIO
        df = pd.read_csv(StringIO(raw_text), dtype=str)
        frames.append(df)
        print(f"[NOAA ISD VVTS] {year}: rows={len(df)}")

    isd_df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    isd_rows = []
    if not isd_df.empty:
        # DATE trong NOAA ISD là UTC -> đổi sang Asia/Ho_Chi_Minh (UTC+7)
        dt_utc = pd.to_datetime(isd_df["DATE"], errors="coerce", utc=True)
        dt_vn = dt_utc.dt.tz_convert(LOCAL_TZ)
        temps = isd_df["TMP"].map(parse_isd_temp)
        dews = isd_df["DEW"].map(parse_isd_temp)
        rhs = [rh_from_temp_dew(t, d) for t, d in zip(temps, dews)]
        his = [
            calculate_heat_index(t, h) if (math.isfinite(t) and math.isfinite(h)) else np.nan
            for t, h in zip(temps, rhs)
        ]
        clean_isd = pd.DataFrame({
            "created_at": dt_vn.dt.strftime("%Y-%m-%dT%H:%M"),
            "created_at_dt": dt_vn,
            "temperature": temps,
            "dewpoint": dews,
            "humidity": rhs,
            "heat_index": his,
            "source_type": "direct_station_observation",
            "source_provider": "NOAA NCEI Global Hourly ISD (48900099999 / VVTS Tan Son Nhat)",
        }).dropna(subset=["created_at_dt"])
        # Gộp trung bình theo đầu giờ (giữ nguyên mốc quan trắc thật, không nội suy)
        clean_isd["hour_ts"] = clean_isd["created_at_dt"].dt.floor("h")
        hourly_isd = (
            clean_isd.dropna(subset=["temperature", "humidity", "heat_index"])
            .groupby("hour_ts", as_index=False)
            .agg(
                temperature=("temperature", "mean"),
                dewpoint=("dewpoint", "mean"),
                humidity=("humidity", "mean"),
                heat_index=("heat_index", "mean"),
                obs_count=("temperature", "count"),
            )
        )
        hourly_isd["temperature"] = hourly_isd["temperature"].round(2)
        hourly_isd["dewpoint"] = hourly_isd["dewpoint"].round(2)
        hourly_isd["humidity"] = hourly_isd["humidity"].round(1)
        hourly_isd["heat_index"] = hourly_isd["heat_index"].round(1)
        hourly_isd["created_at"] = hourly_isd["hour_ts"].dt.strftime("%Y-%m-%dT%H:%M")
        hourly_isd["source_type"] = "direct_station_observation"
        hourly_isd["source_provider"] = "NOAA NCEI Global Hourly ISD (VVTS / WMO 48900)"
    else:
        hourly_isd = pd.DataFrame()

    out_isd_csv = DATASETS_DIR / "noaa_isd_vvts_2022_2025.csv"
    if not hourly_isd.empty:
        hourly_isd[[
            "created_at", "temperature", "dewpoint", "humidity", "heat_index", "obs_count", "source_type", "source_provider"
        ]].to_csv(out_isd_csv, index=False, encoding="utf-8")

    # Tải thêm METAR gần nhất của VVTS (12/2026) từ NOAA AviationWeather
    metar_url = "https://aviationweather.gov/api/data/metar?ids=VVTS&hours=360&format=json"
    metar_rows = []
    try:
        metar_raw, _ = fetch_url(metar_url, timeout=30)
        metar_json = json.loads(metar_raw)
        for item in metar_json if isinstance(metar_json, list) else []:
            rt = item.get("reportTime")
            t = item.get("temp")
            d = item.get("dewp")
            if rt is None or t is None or d is None:
                continue
            dt_vn = pd.to_datetime(rt, utc=True).tz_convert(LOCAL_TZ)
            t_f, d_f = float(t), float(d)
            rh = rh_from_temp_dew(t_f, d_f)
            hi = calculate_heat_index(t_f, rh) if math.isfinite(rh) else np.nan
            metar_rows.append({
                "created_at": dt_vn.strftime("%Y-%m-%dT%H:%M"),
                "temperature": t_f,
                "dewpoint": d_f,
                "humidity": rh,
                "heat_index": hi,
                "source_type": "direct_station_observation",
                "source_provider": "NOAA AviationWeather METAR (VVTS)",
            })
    except Exception as exc:
        print(f"[NOAA METAR VVTS] warning: {exc}")

    metar_df = pd.DataFrame(metar_rows)
    out_metar_csv = DATASETS_DIR / "noaa_metar_vvts_recent.csv"
    if not metar_df.empty:
        metar_df = metar_df.drop_duplicates(subset=["created_at"]).sort_values("created_at")
        metar_df.to_csv(out_metar_csv, index=False, encoding="utf-8")

    summary = {
        "fetched_at": fetched_at,
        "isd": {
            "dataset_file": out_isd_csv.name,
            "station": "Tan Son Nhat International Airport (WMO 48900 / ICAO VVTS, ~21 km from Phu Hoa)",
            "source_classification": "direct_station_observation (quan trắc trực tiếp tại trạm khí tượng chính thức)",
            "raw_observations": len(isd_df),
            "valid_hourly_rows": len(hourly_isd),
            "actual_start": str(hourly_isd["created_at"].iloc[0]) if not hourly_isd.empty else None,
            "actual_end": str(hourly_isd["created_at"].iloc[-1]) if not hourly_isd.empty else None,
        },
        "metar_recent": {
            "dataset_file": out_metar_csv.name,
            "rows": len(metar_df),
            "actual_start": str(metar_df["created_at"].iloc[0]) if not metar_df.empty else None,
            "actual_end": str(metar_df["created_at"].iloc[-1]) if not metar_df.empty else None,
        },
    }
    return hourly_isd, metar_df, summary


def export_esp32_real_snapshot():
    """Trích xuất riêng dữ liệu cảm biến thật ESP32_01 từ MySQL (loại toàn bộ trạm ảo)."""
    import pymysql

    conn = pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3307")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "iot_db"),
        cursorclass=pymysql.cursors.DictCursor,
    )
    with conn, conn.cursor() as cur:
        cur.execute(
            """SELECT created_at, device_id, temperature, humidity, heat_index, latitude, longitude, location_source
               FROM sensor_logs WHERE device_id = 'ESP32_01'
               ORDER BY created_at ASC, id ASC"""
        )
        rows = cur.fetchall()

    df = pd.DataFrame(rows)
    out_csv = DATASETS_DIR / "esp32_01_real_snapshot.csv"
    if not df.empty:
        df["source_type"] = "esp32_real_sensor"
        df.to_csv(out_csv, index=False, encoding="utf-8")
        dt = pd.to_datetime(df["created_at"])
        distinct_hours = int(dt.dt.floor("h").nunique())
        # Đếm chuỗi liên tục dài nhất theo giờ
        hrs = sorted(dt.dt.floor("h").unique())
        max_run = cur_run = 1 if hrs else 0
        for i in range(1, len(hrs)):
            if hrs[i] - hrs[i - 1] == pd.Timedelta(hours=1):
                cur_run += 1
                max_run = max(max_run, cur_run)
            else:
                cur_run = 1
    else:
        distinct_hours = max_run = 0

    return {
        "dataset_file": out_csv.name,
        "source_classification": "esp32_real_sensor (cảm biến SHT31 thực tế tại ESP32_01)",
        "raw_rows": len(df),
        "distinct_hours": distinct_hours,
        "max_contiguous_hours": max_run,
        "actual_start": str(df["created_at"].iloc[0]) if not df.empty else None,
        "actual_end": str(df["created_at"].iloc[-1]) if not df.empty else None,
    }


def cross_check_era5_vs_noaa(era5_df, isd_df):
    """Đối chiếu sai lệch giữa ERA5-Land (Phú Hòa) và quan trắc trực tiếp NOAA ISD (VVTS) trên các giờ trùng nhau."""
    if era5_df.empty or isd_df.empty:
        return None
    m = pd.merge(
        era5_df[["created_at", "temperature", "humidity", "heat_index"]],
        isd_df[["created_at", "temperature", "humidity", "heat_index"]],
        on="created_at",
        suffixes=("_era5", "_noaa"),
    ).dropna()
    if m.empty:
        return None
    diff_t = m["temperature_era5"] - m["temperature_noaa"]
    diff_h = m["humidity_era5"] - m["humidity_noaa"]
    diff_hi = m["heat_index_era5"] - m["heat_index_noaa"]
    return {
        "overlapping_hours": int(len(m)),
        "overlap_start": str(m["created_at"].iloc[0]),
        "overlap_end": str(m["created_at"].iloc[-1]),
        "temperature_mae_c": round(float(np.abs(diff_t).mean()), 3),
        "temperature_bias_c": round(float(diff_t.mean()), 3),
        "humidity_mae_pct": round(float(np.abs(diff_h).mean()), 3),
        "humidity_bias_pct": round(float(diff_h.mean()), 3),
        "heat_index_mae_c": round(float(np.abs(diff_hi).mean()), 3),
        "heat_index_bias_c": round(float(diff_hi.mean()), 3),
        "heat_index_corr": round(float(m["heat_index_era5"].corr(m["heat_index_noaa"])), 4),
    }


def main():
    era5_df, era5_summary = fetch_era5_land_5y()
    isd_df, metar_df, noaa_summary = fetch_noaa_vvts_5y()
    esp32_summary = export_esp32_real_snapshot()
    cross = cross_check_era5_vs_noaa(era5_df, isd_df)

    report = {
        "generated_at": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
        "era5_land_phu_hoa": era5_summary,
        "noaa_vvts_independent": noaa_summary,
        "esp32_01_real": esp32_summary,
        "cross_check_era5_vs_noaa_vvts": cross,
    }
    manifest_path = DATASETS_DIR / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== SUMMARY MANIFEST ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
