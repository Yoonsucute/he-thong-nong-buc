"""Đánh giá LSTM trên số đo THẬT của một trạm IoT, so với dự báo "giữ nguyên" (persistence).

Chỉ đọc MySQL, không huấn luyện, không ghi vào cơ sở dữ liệu, không bù hay nội suy giờ thiếu:
mỗi mẫu chấm điểm cần 17 giờ liên tục có số đo (12 giờ vào + 5 giờ đáp án).

Ví dụ:
    python backend/ml/evaluate_real_station.py --device ESP32_01
    python backend/ml/evaluate_real_station.py --device ESP32_01 \
        --model backend/ml/v2_era5_land/heat_index_lstm_v2.keras --scaler backend/ml/v2_era5_land/scaler_v2.pkl
    python backend/ml/evaluate_real_station.py --device ESP32_01 --output ket_qua.json

Mã thoát: 0 = có kết quả, 2 = chưa đủ dữ liệu liên tục, 1 = lỗi.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import sys

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR.parent))

from real_data import (  # noqa: E402
    EVAL_TARGET_WINDOWS, FORECAST_STEPS, LOOKBACK, WINDOW, contiguous_runs, fetch_hourly, summarize,
)

LOCAL_TZ = timezone(timedelta(hours=7))
THRESHOLDS = (1.0, 1.5, 2.0)


def hourly_value(row):
    """Giống ml_service: ưu tiên trung bình heat_index, thiếu thì tính từ nhiệt độ/độ ẩm trung bình."""
    if row.get("heat_index") is not None:
        return float(row["heat_index"])
    if row.get("temperature") is None or row.get("humidity") is None:
        return None
    from ml_service import calculate_heat_index
    return calculate_heat_index(float(row["temperature"]), float(row["humidity"]))


def build_windows(rows):
    """Cửa sổ (12 vào, 5 ra) chỉ trong các đoạn giờ liên tục; trả (X, y, giờ bắt đầu dự báo)."""
    by_hour = {}
    for row in rows:
        value = hourly_value(row)
        if value is not None and math.isfinite(value):
            by_hour[datetime.strptime(str(row["hour"])[:19], "%Y-%m-%d %H:%M:%S")] = value
    X, y, starts = [], [], []
    for start, _end, length in contiguous_runs(by_hour.keys()):
        values = [by_hour[start + timedelta(hours=i)] for i in range(length)]
        for offset in range(length - WINDOW + 1):
            X.append(values[offset:offset + LOOKBACK])
            y.append(values[offset + LOOKBACK:offset + WINDOW])
            starts.append(start + timedelta(hours=offset + LOOKBACK))
    return X, y, starts, sorted(by_hour)


def metrics(y_true, y_pred):
    import numpy as np
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    y_true, y_pred = np.asarray(y_true, float), np.asarray(y_pred, float)

    def block(t, p):
        err = np.abs(t - p)
        out = {
            "mae": round(float(mean_absolute_error(t, p)), 4),
            "rmse": round(float(math.sqrt(mean_squared_error(t, p))), 4),
            # R² không có nghĩa khi quá ít mẫu hoặc đáp án gần như không đổi.
            "r2": round(float(r2_score(t, p)), 4) if len(t) >= 10 and float(np.var(t)) > 1e-9 else None,
        }
        for limit in THRESHOLDS:
            out[f"within_{limit:g}c"] = round(float((err <= limit).mean()), 4)
        return out

    return {
        "overall": block(y_true.reshape(-1), y_pred.reshape(-1)),
        "per_horizon": [
            {"horizon_hour": step + 1, **block(y_true[:, step], y_pred[:, step])}
            for step in range(y_true.shape[1])
        ],
    }


def predict_lstm(X, model_path, scaler_path):
    import joblib
    import numpy as np
    import tensorflow as tf

    model = tf.keras.models.load_model(model_path, compile=False)
    scaler = joblib.load(scaler_path)
    X = np.asarray(X, float)
    scaled = scaler.transform(X.reshape(-1, 1)).reshape(len(X), LOOKBACK, 1)
    pred = np.asarray(model.predict(scaled, verbose=0)).reshape(len(X), -1)
    if pred.shape[1] != FORECAST_STEPS:
        raise ValueError(f"Mô hình xuất {pred.shape[1]} giá trị, cần {FORECAST_STEPS}.")
    return scaler.inverse_transform(pred.reshape(-1, 1)).reshape(len(X), FORECAST_STEPS)


def load_rows(device_id):
    import pymysql
    from env_file import load_env_file
    from train_model import get_db_config

    # Chạy trực tiếp bằng python thì Flask không nạp .env giúp: đọc DB_* từ backend/.env.
    load_env_file()
    from virtual_devices import LEGACY_PREFIX, VIRTUAL_IDS, is_virtual

    if is_virtual(device_id):
        raise ValueError(f"{device_id} là trạm mô phỏng; script này chỉ đánh giá trạm IoT thật.")
    connection = pymysql.connect(**get_db_config(), cursorclass=pymysql.cursors.DictCursor)
    try:
        with connection.cursor() as cursor:
            return fetch_hourly(cursor, VIRTUAL_IDS, LEGACY_PREFIX, device_id).get(device_id, [])
    finally:
        connection.close()


def evaluate(rows, device_id, model_path, scaler_path, now):
    X, y, starts, hours = build_windows(rows)
    status = summarize(hours, now)
    report = {
        "device_id": device_id,
        "data": "Số đo thật từ MySQL sensor_logs, trung bình theo giờ, không nội suy",
        "evaluated_at": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
        "model": str(model_path),
        "status": status,
        "windows": len(X),
    }
    if not X:
        report["result"] = "insufficient_data"
        report["message"] = (
            f"Chưa đủ dữ liệu: cần ít nhất một đoạn {WINDOW} giờ liên tục (12 giờ vào + 5 giờ đáp án). "
            f"Đoạn liên tục dài nhất hiện là {status['longest_run_hours']} giờ."
        )
        return report
    lstm = predict_lstm(X, model_path, scaler_path)
    persistence = [[window[-1]] * FORECAST_STEPS for window in X]
    report.update(
        result="ok" if len(X) >= EVAL_TARGET_WINDOWS else "preliminary",
        first_forecast_hour=starts[0].strftime("%Y-%m-%d %H:00"),
        last_forecast_hour=starts[-1].strftime("%Y-%m-%d %H:00"),
        lstm=metrics(y, lstm),
        persistence=metrics(y, persistence),
        note=(
            "Các cửa sổ trượt chồng lên nhau nên số mẫu độc lập ít hơn số cửa sổ. "
            + ("Đủ mục tiêu khoảng 7 ngày liên tục." if len(X) >= EVAL_TARGET_WINDOWS else
               f"KẾT QUẢ SƠ BỘ: mới {len(X)}/{EVAL_TARGET_WINDOWS} cửa sổ (mục tiêu khoảng 7 ngày liên tục), "
               "chưa dùng để kết luận độ chính xác.")
        ),
    )
    return report


def print_report(report):
    print(f"Trạm {report['device_id']} — {report['data']}")
    s = report["status"]
    print(f"Tổng {s['total_hours']} giờ có số đo, {s['run_count']} đoạn, dài nhất {s['longest_run_hours']} giờ liên tục.")
    print(f"Cửa sổ chấm điểm ({WINDOW} giờ liên tục): {report['windows']} / mục tiêu {EVAL_TARGET_WINDOWS}.")
    if report["result"] == "insufficient_data":
        print(report["message"])
        return
    print(f"Khoảng dự báo được chấm: {report['first_forecast_hour']} → {report['last_forecast_hour']}")
    print(f"{'Mốc':<6}{'LSTM MAE':>10}{'Persist. MAE':>14}{'LSTM ≤1°C':>11}{'Persist. ≤1°C':>15}")
    for lstm_row, base_row in zip(report["lstm"]["per_horizon"], report["persistence"]["per_horizon"]):
        print(f"+{lstm_row['horizon_hour']}h{'':<3}{lstm_row['mae']:>10.3f}{base_row['mae']:>14.3f}"
              f"{lstm_row['within_1c']:>11.1%}{base_row['within_1c']:>15.1%}")
    lo, bo = report["lstm"]["overall"], report["persistence"]["overall"]
    print(f"Tổng  {lo['mae']:>10.3f}{bo['mae']:>14.3f}{lo['within_1c']:>11.1%}{bo['within_1c']:>15.1%}")
    print(report["note"])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Đánh giá LSTM trên dữ liệu trạm IoT thật (chỉ đọc).")
    parser.add_argument("--device", default="ESP32_01")
    parser.add_argument("--model", default=str(BASE_DIR / "heat_index_lstm.keras"))
    parser.add_argument("--scaler", default=str(BASE_DIR / "scaler.pkl"))
    parser.add_argument("--output", help="Ghi kết quả ra tệp JSON")
    args = parser.parse_args(argv)
    try:
        rows = load_rows(args.device)
        now = datetime.now(LOCAL_TZ).replace(tzinfo=None)
        report = evaluate(rows, args.device, args.model, args.scaler, now)
    except Exception as error:  # báo lỗi gọn cho người chạy script
        print(f"Lỗi: {error}", file=sys.stderr)
        return 1
    print_report(report)
    if args.output:
        Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Đã ghi {args.output}")
    return 2 if report["result"] == "insufficient_data" else 0


if __name__ == "__main__":
    sys.exit(main())
