"""Đánh giá lại mô hình trên đúng tập test Phú Hòa mà train_model.py dùng (chỉ đọc, không ghi đè mô hình).

Tính MAE, RMSE, R² và tỷ lệ dự báo có sai số tuyệt đối <= 1 / 1,5 / 2 °C cho:
  - Persistence baseline (dự báo mọi giờ tới = giá trị giờ cuối cùng đã biết),
  - LSTM nền chưa tinh chỉnh (heat_index_lstm_pretrained.keras),
  - LSTM sau tinh chỉnh (heat_index_lstm.keras, mô hình đang dùng).
Kết quả ghi vào bao_ve_do_an/cong_cu/ket_qua_danh_gia.json để vẽ biểu đồ và viết báo cáo.

Chạy: python bao_ve_do_an/cong_cu/danh_gia_lai.py
"""
import json
import math
import os
import sys

import joblib
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ML = os.path.join(ROOT, "backend", "ml")
sys.path.insert(0, ML)
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import train_model as tm  # noqa: E402

THRESHOLDS = (1.0, 1.5, 2.0)


def metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred = np.asarray(y_pred, dtype=np.float64)

    def block(t, p):
        err = np.abs(t - p)
        out = {
            "mae": float(mean_absolute_error(t, p)),
            "rmse": float(math.sqrt(mean_squared_error(t, p))),
            "r2": float(r2_score(t, p)),
            "n": int(t.size),
        }
        for eps in THRESHOLDS:
            hit = int((err <= eps).sum())
            out[f"hit_{eps:g}"] = hit
            out[f"pct_{eps:g}"] = 100.0 * hit / t.size
        return out

    return {
        "overall": block(y_true.reshape(-1), y_pred.reshape(-1)),
        "per_horizon": [block(y_true[:, h], y_pred[:, h]) for h in range(y_true.shape[1])],
    }


def main():
    import keras

    raw = tm.load_from_csv(os.path.join(ML, "phu_hoa_tdm_45d.csv"))
    hourly = tm.clean_and_resample_hourly(raw)
    X_raw, y_raw = tm.build_contiguous_windows(hourly, tm.LOOKBACK, tm.FORECAST_STEPS)
    split = max(1, int(len(X_raw) * 0.8))
    X_test_raw, y_test = X_raw[split:], y_raw[split:]

    scaler = joblib.load(os.path.join(ML, "scaler.pkl"))
    X_test = scaler.transform(X_test_raw.reshape(-1, 1)).reshape(X_test_raw.shape[0], tm.LOOKBACK, 1)

    def predict(path):
        model = keras.models.load_model(path, compile=False)
        scaled = model.predict(X_test, verbose=0)
        return scaler.inverse_transform(scaled.reshape(-1, 1)).reshape(y_test.shape)

    pred_pre = predict(os.path.join(ML, "heat_index_lstm_pretrained.keras"))
    pred_ft = predict(os.path.join(ML, "heat_index_lstm.keras"))
    pred_persist = np.repeat(X_test_raw[:, -1:], tm.FORECAST_STEPS, axis=1)

    test_times = hourly.index[tm.LOOKBACK:][split: split + len(y_test)]
    report = {
        "total_valid_hours": int(hourly.notna().sum()),
        "train_samples": int(split),
        "test_samples": int(len(y_test)),
        "test_points": int(y_test.size),
        "persistence": metrics(y_test, pred_persist),
        "pretrained": metrics(y_test, pred_pre),
        "finetuned": metrics(y_test, pred_ft),
        # Dùng để vẽ đường dự báo +1h so với thực tế.
        "series": {
            "time": [str(t) for t in test_times],
            "actual_h1": [float(v) for v in y_test[:, 0]],
            "finetuned_h1": [float(v) for v in pred_ft[:, 0]],
            "pretrained_h1": [float(v) for v in pred_pre[:, 0]],
            "persistence_h1": [float(v) for v in pred_persist[:, 0]],
        },
        # Sai số có dấu (dự báo - thực tế) của từng điểm, theo [mẫu][mốc giờ].
        "errors": {
            "finetuned": (pred_ft - y_test).round(3).tolist(),
            "pretrained": (pred_pre - y_test).round(3).tolist(),
            "persistence": (pred_persist - y_test).round(3).tolist(),
        },
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket_qua_danh_gia.json")
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)

    for name in ("persistence", "pretrained", "finetuned"):
        o = report[name]["overall"]
        print(f"{name:12s} MAE {o['mae']:.4f} RMSE {o['rmse']:.4f} R2 {o['r2']:.4f} | "
              + " | ".join(f"<= {e:g}: {o[f'pct_{e:g}']:.2f}% ({o[f'hit_{e:g}']}/{o['n']})" for e in THRESHOLDS))
    for i, h in enumerate(report["finetuned"]["per_horizon"], 1):
        print(f"  +{i}h MAE {h['mae']:.4f} RMSE {h['rmse']:.4f} R2 {h['r2']:.4f} | "
              + " | ".join(f"{h[f'pct_{e:g}']:.2f}% ({h[f'hit_{e:g}']}/{h['n']})" for e in THRESHOLDS))
    print("test:", report["test_samples"], "windows,", report["test_points"], "points ->", out)


if __name__ == "__main__":
    main()
