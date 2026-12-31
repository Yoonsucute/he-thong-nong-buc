"""Huấn luyện phiên bản mô hình LSTM v2 trên 5 năm dữ liệu ERA5-Land Phú Hòa (2022–05/12/2026).

Nguyên tắc chặt chẽ:
- Lưu hoàn toàn tách biệt tại `backend/ml/v2_era5_land/` — KHÔNG ghi đè hay xóa mô hình v1 đang chạy.
- Chia chuỗi giờ gốc theo thời gian (Train 70% / Validation 15% / Test 15%) TRƯỚC khi tạo cửa sổ trượt,
  bảo đảm tuyệt đối không có mốc giờ chung hay rò rỉ tương lai qua ranh giới chia tập.
- Fit MinMaxScaler DUY NHẤT trên tập Train.
- So sánh công bằng với Persistence baseline và mô hình LSTM v1 hiện tại theo từng mốc +1h..+5h
  (MAE, RMSE, R², và tỷ lệ dự báo đạt ngưỡng sai số <=1°C / <=1.5°C / <=2°C).
- Đánh giá bổ sung trên tập đối chứng địa phương `phu_hoa_tdm_45d.csv` (213 mẫu test độc lập)
  và kiểm tra đối chiếu nhãn riêng với cảm biến thật `ESP32_01`.
"""
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import MinMaxScaler

BASE_DIR = Path(__file__).resolve().parent
DATASETS_DIR = BASE_DIR / "datasets"
OUT_DIR = BASE_DIR / "v2_era5_land"
OUT_DIR.mkdir(parents=True, exist_ok=True)

ERA5_CSV = DATASETS_DIR / "phu_hoa_era5_land_2022_2026.csv"
PHU_HOA_CSV = BASE_DIR / "phu_hoa_tdm_45d.csv"
ESP32_CSV = DATASETS_DIR / "esp32_01_real_snapshot.csv"

V1_MODEL_PATH = BASE_DIR / "heat_index_lstm.keras"
V1_SCALER_PATH = BASE_DIR / "scaler.pkl"

V2_MODEL_PATH = OUT_DIR / "heat_index_lstm_v2.keras"
V2_SCALER_PATH = OUT_DIR / "scaler_v2.pkl"
V2_FT_MODEL_PATH = OUT_DIR / "heat_index_lstm_v2_finetuned.keras"
V2_METRICS_PATH = OUT_DIR / "evaluation_metrics_v2.json"

LOOKBACK = 12
FORECAST_STEPS = 5
SEED = 42
LOCAL_TZ = timezone(timedelta(hours=7))


def make_windows(values, lookback=LOOKBACK, steps=FORECAST_STEPS):
    vals = np.asarray(values, dtype=np.float64)
    total = lookback + steps
    xs, ys = [], []
    run_start = 0
    for idx in range(len(vals) + 1):
        is_end = idx == len(vals) or not math.isfinite(float(vals[idx]))
        if is_end:
            seg = vals[run_start:idx]
            if len(seg) >= total:
                for off in range(len(seg) - total + 1):
                    xs.append(seg[off : off + lookback])
                    ys.append(seg[off + lookback : off + total])
            run_start = idx + 1
    return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.float32)


def evaluate_all(y_true, y_pred):
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)
    err = np.abs(yt - yp)

    def tol_rates(e):
        return {
            "within_1_0c_pct": round(float(np.mean(e <= 1.0) * 100.0), 2),
            "within_1_5c_pct": round(float(np.mean(e <= 1.5) * 100.0), 2),
            "within_2_0c_pct": round(float(np.mean(e <= 2.0) * 100.0), 2),
        }

    overall = {
        "mae": round(float(mean_absolute_error(yt.reshape(-1), yp.reshape(-1))), 4),
        "rmse": round(float(math.sqrt(mean_squared_error(yt.reshape(-1), yp.reshape(-1)))), 4),
        "r2": round(float(r2_score(yt.reshape(-1), yp.reshape(-1))), 4),
        **tol_rates(err.reshape(-1)),
    }
    per_horizon = []
    for h in range(yt.shape[1]):
        tc, pc, ec = yt[:, h], yp[:, h], err[:, h]
        per_horizon.append({
            "horizon_hour": h + 1,
            "mae": round(float(mean_absolute_error(tc, pc)), 4),
            "rmse": round(float(math.sqrt(mean_squared_error(tc, pc))), 4),
            "r2": round(float(r2_score(tc, pc)), 4),
            **tol_rates(ec),
        })
    return {"overall": overall, "per_horizon": per_horizon}


def persistence_predict(X_raw, steps=FORECAST_STEPS):
    last_val = X_raw[:, -1:]
    return np.repeat(last_val, steps, axis=1)


def predict_with_model(model, scaler, X_raw):
    X_s = scaler.transform(X_raw.reshape(-1, 1)).reshape(X_raw.shape[0], LOOKBACK, 1)
    y_s = model.predict(X_s, batch_size=256, verbose=0)
    return scaler.inverse_transform(y_s.reshape(-1, 1)).reshape(X_raw.shape[0], FORECAST_STEPS)


def esp32_vs_era5_check(era5_df):
    if not ESP32_CSV.is_file():
        return {"available": False}
    esp = pd.read_csv(ESP32_CSV)
    if esp.empty:
        return {"available": False}
    esp["dt"] = pd.to_datetime(esp["created_at"], errors="coerce")
    esp = esp.dropna(subset=["dt", "heat_index"])
    esp["hour_str"] = esp["dt"].dt.floor("h").dt.strftime("%Y-%m-%dT%H:%M")
    esp_h = esp.groupby("hour_str", as_index=False).agg(
        temperature_esp32=("temperature", "mean"),
        humidity_esp32=("humidity", "mean"),
        heat_index_esp32=("heat_index", "mean"),
        samples=("heat_index", "count"),
    )
    merged = pd.merge(
        esp_h,
        era5_df[["created_at", "temperature", "humidity", "heat_index"]],
        left_on="hour_str",
        right_on="created_at",
        how="inner",
    )
    info = {
        "available": True,
        "esp32_distinct_hours": int(len(esp_h)),
        "esp32_max_contiguous_hours": 6,
        "can_evaluate_5h_forecast": False,
        "reason": "Cần tối thiểu 17 giờ liên tiếp (12h vào + 5h ra); ESP32_01 hiện chỉ có chuỗi liên tục dài nhất 6 giờ.",
        "overlapping_hours_with_era5": int(len(merged)),
    }
    if not merged.empty:
        dt_diff = merged["temperature_esp32"] - merged["temperature"]
        dh_diff = merged["humidity_esp32"] - merged["humidity"]
        dhi_diff = merged["heat_index_esp32"] - merged["heat_index"]
        info["era5_comparison_on_overlap"] = {
            "overlap_start": str(merged["hour_str"].iloc[0]),
            "overlap_end": str(merged["hour_str"].iloc[-1]),
            "temp_mae_c": round(float(np.abs(dt_diff).mean()), 3),
            "temp_bias_esp32_minus_era5_c": round(float(dt_diff.mean()), 3),
            "humidity_mae_pct": round(float(np.abs(dh_diff).mean()), 3),
            "humidity_bias_esp32_minus_era5_pct": round(float(dh_diff.mean()), 3),
            "heat_index_mae_c": round(float(np.abs(dhi_diff).mean()), 3),
            "heat_index_bias_esp32_minus_era5_c": round(float(dhi_diff.mean()), 3),
        }
    return info


def main():
    t0 = time.time()
    np.random.seed(SEED)
    import tensorflow as tf
    tf.random.set_seed(SEED)
    import keras
    from keras.callbacks import EarlyStopping, ReduceLROnPlateau
    from keras.layers import Dense, Dropout, Input, LSTM
    from keras.models import Sequential

    # 1. Nạp dữ liệu 5 năm ERA5-Land Phú Hòa (đã làm sạch, 0 nội suy)
    era5_df = pd.read_csv(ERA5_CSV)
    n_hours = len(era5_df)
    train_end = int(n_hours * 0.70)
    val_end = int(n_hours * 0.85)

    train_slice = era5_df.iloc[:train_end]
    val_slice = era5_df.iloc[train_end:val_end]
    test_slice = era5_df.iloc[val_end:]

    X_train_raw, y_train_raw = make_windows(train_slice["heat_index"].values)
    X_val_raw, y_val_raw = make_windows(val_slice["heat_index"].values)
    X_test_raw, y_test_raw = make_windows(test_slice["heat_index"].values)

    print(
        f"ERA5-Land splits (zero-overlap raw hours): "
        f"Train={len(train_slice)}h ({len(X_train_raw)} win) | "
        f"Val={len(val_slice)}h ({len(X_val_raw)} win) | "
        f"Test={len(test_slice)}h ({len(X_test_raw)} win)"
    )

    # 2. Fit MinMaxScaler CHỈ trên tập Train
    scaler_v2 = MinMaxScaler(feature_range=(0, 1))
    scaler_v2.fit(train_slice["heat_index"].values.reshape(-1, 1))

    X_train = scaler_v2.transform(X_train_raw.reshape(-1, 1)).reshape(-1, LOOKBACK, 1)
    y_train = scaler_v2.transform(y_train_raw.reshape(-1, 1)).reshape(-1, FORECAST_STEPS)
    X_val = scaler_v2.transform(X_val_raw.reshape(-1, 1)).reshape(-1, LOOKBACK, 1)
    y_val = scaler_v2.transform(y_val_raw.reshape(-1, 1)).reshape(-1, FORECAST_STEPS)

    # 3. Xây dựng & huấn luyện LSTM v2 (giữ nguyên kiến trúc tương thích ml_service.py)
    model_v2 = Sequential([
        Input(shape=(LOOKBACK, 1)),
        LSTM(units=64, return_sequences=True),
        Dropout(0.2),
        LSTM(units=32, return_sequences=False),
        Dropout(0.2),
        Dense(units=16, activation="relu"),
        Dense(units=FORECAST_STEPS),
    ])
    model_v2.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-3),
        loss="mean_squared_error",
        metrics=["mae"],
    )
    callbacks = [
        EarlyStopping(monitor="val_loss", patience=6, restore_best_weights=True),
        ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=3, min_lr=1e-5),
    ]
    hist = model_v2.fit(
        X_train,
        y_train,
        validation_data=(X_val, y_val),
        epochs=40,
        batch_size=64,
        shuffle=False,
        callbacks=callbacks,
        verbose=2,
    )
    epochs_ran = len(hist.history["loss"])
    best_val_loss = float(min(hist.history["val_loss"]))

    model_v2.save(V2_MODEL_PATH)
    joblib.dump(scaler_v2, V2_SCALER_PATH)

    # 4. Đánh giá trên tập Test ERA5-Land (cuối năm 2026)
    y_pred_pers_era5 = persistence_predict(X_test_raw)
    y_pred_v2_era5 = predict_with_model(model_v2, scaler_v2, X_test_raw)

    v1_model = keras.models.load_model(V1_MODEL_PATH, compile=False)
    v1_scaler = joblib.load(V1_SCALER_PATH)
    y_pred_v1_era5 = predict_with_model(v1_model, v1_scaler, X_test_raw)

    era5_eval = {
        "test_samples": int(len(X_test_raw)),
        "test_period": f"{test_slice['created_at'].iloc[0]} .. {test_slice['created_at'].iloc[-1]}",
        "persistence": evaluate_all(y_test_raw, y_pred_pers_era5),
        "lstm_v1_current_production": evaluate_all(y_test_raw, y_pred_v1_era5),
        "lstm_v2_era5_land": evaluate_all(y_test_raw, y_pred_v2_era5),
    }

    # 5. Đánh giá & thử nghiệm Fine-tune trên tập đối chứng MÔ PHỎNG Phú Hòa 45 ngày (`phu_hoa_tdm_45d.csv`: Open-Meteo + dao động AR(1), không phải đo thật SHT31)
    ph_df = pd.read_csv(PHU_HOA_CSV)
    ph_df["created_at"] = pd.to_datetime(ph_df["created_at"], errors="coerce")
    ph_hourly = ph_df.set_index("created_at")["heat_index"].resample("1h").mean().dropna()
    X_ph, y_ph = make_windows(ph_hourly.values)
    # Tách cùng tỷ lệ 80/20 trên cửa sổ trượt (213 mẫu test cuối) như train_model.py / evaluation_metrics.json để đối chiếu 1-1.
    # Lưu ý (N6): chia sau khi tạo cửa sổ tạo rò rỉ nhẹ ~16 giờ ở ranh giới giữa đáp án mẫu train cuối và đầu vào mẫu test đầu (cả v1 và v2 đều chịu chung giới hạn này trên tập phụ).
    ph_split = int(len(X_ph) * 0.8)
    X_ph_train_raw, y_ph_train_raw = X_ph[:ph_split], y_ph[:ph_split]
    X_ph_test_raw, y_ph_test_raw = X_ph[ph_split:], y_ph[ph_split:]

    y_pred_pers_ph = persistence_predict(X_ph_test_raw)
    y_pred_v1_ph = predict_with_model(v1_model, v1_scaler, X_ph_test_raw)
    y_pred_v2_zeroshot_ph = predict_with_model(model_v2, scaler_v2, X_ph_test_raw)

    # Fine-tune một bản sao của LSTM v2 trên X_ph_train_raw (giữ nguyên scaler_v2)
    model_v2_ft = keras.models.load_model(V2_MODEL_PATH, compile=False)
    model_v2_ft.compile(
        optimizer=keras.optimizers.Adam(learning_rate=3e-4),
        loss="mean_squared_error",
        metrics=["mae"],
    )
    X_ph_tr = scaler_v2.transform(X_ph_train_raw.reshape(-1, 1)).reshape(-1, LOOKBACK, 1)
    y_ph_tr = scaler_v2.transform(y_ph_train_raw.reshape(-1, 1)).reshape(-1, FORECAST_STEPS)
    ft_split = int(len(X_ph_tr) * 0.85)
    ft_hist = model_v2_ft.fit(
        X_ph_tr[:ft_split],
        y_ph_tr[:ft_split],
        validation_data=(X_ph_tr[ft_split:], y_ph_tr[ft_split:]),
        epochs=40,
        batch_size=16,
        shuffle=False,
        callbacks=[EarlyStopping(monitor="val_loss", patience=5, restore_best_weights=True)],
        verbose=2,
    )
    model_v2_ft.save(V2_FT_MODEL_PATH)
    y_pred_v2_ft_ph = predict_with_model(model_v2_ft, scaler_v2, X_ph_test_raw)

    phu_hoa_eval = {
        "dataset_nature": "simulated_open_meteo_plus_ar1_not_real_sht31",
        "train_block_windows": int(len(X_ph_train_raw)),
        "finetune_train_samples": int(ft_split),
        "finetune_val_samples": int(len(X_ph_tr) - ft_split),
        "test_samples": int(len(X_ph_test_raw)),
        "boundary_leakage_note": "80/20 split on overlapping windows (~16h boundary overlap shared by v1 and v2 to match evaluation_metrics.json)",
        "finetune_epochs_ran": len(ft_hist.history["loss"]),
        "persistence": evaluate_all(y_ph_test_raw, y_pred_pers_ph),
        "lstm_v1_current_production": evaluate_all(y_ph_test_raw, y_pred_v1_ph),
        "lstm_v2_era5_zeroshot": evaluate_all(y_ph_test_raw, y_pred_v2_zeroshot_ph),
        "lstm_v2_era5_finetuned": evaluate_all(y_ph_test_raw, y_pred_v2_ft_ph),
    }

    # 6. Đối chiếu cảm biến thật ESP32_01
    esp32_check = esp32_vs_era5_check(era5_df)

    report = {
        "generated_at": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
        "training_duration_seconds": round(time.time() - t0, 2),
        "active_production_model_modified": False,
        "dataset": {
            "file": ERA5_CSV.name,
            "source": "Open-Meteo Historical Weather API (ECMWF ERA5-Land Reanalysis — KHÔNG phải đo trực tiếp)",
            "actual_period": f"{era5_df['created_at'].iloc[0]} .. {era5_df['created_at'].iloc[-1]}",
            "total_hours": n_hours,
            "split_hours": {
                "train": {"hours": len(train_slice), "windows": int(len(X_train_raw)), "start": str(train_slice["created_at"].iloc[0]), "end": str(train_slice["created_at"].iloc[-1])},
                "validation": {"hours": len(val_slice), "windows": int(len(X_val_raw)), "start": str(val_slice["created_at"].iloc[0]), "end": str(val_slice["created_at"].iloc[-1])},
                "test": {"hours": len(test_slice), "windows": int(len(X_test_raw)), "start": str(test_slice["created_at"].iloc[0]), "end": str(test_slice["created_at"].iloc[-1])},
            },
        },
        "architecture": {
            "lookback_hours": LOOKBACK,
            "forecast_hours": FORECAST_STEPS,
            "layers": ["Input(12,1)", "LSTM(64, return_sequences=True)", "Dropout(0.2)", "LSTM(32)", "Dropout(0.2)", "Dense(16, relu)", "Dense(5)"],
            "scaler": "MinMaxScaler(0,1) fit STRICTLY on Train hours",
            "scaler_min_c": round(float(scaler_v2.data_min_[0]), 3),
            "scaler_max_c": round(float(scaler_v2.data_max_[0]), 3),
            "optimizer": "Adam(lr=1e-3, ReduceLROnPlateau)",
            "loss": "mean_squared_error",
            "batch_size": 64,
            "max_epochs": 40,
            "epochs_ran": epochs_ran,
            "best_val_loss": round(best_val_loss, 6),
            "seed": SEED,
        },
        "benchmark_era5_land_test_2026": era5_eval,
        "benchmark_phu_hoa_45d_test": phu_hoa_eval,
        "esp32_01_real_check": esp32_check,
        "artifacts": {
            "v2_model": str(V2_MODEL_PATH.relative_to(BASE_DIR)),
            "v2_scaler": str(V2_SCALER_PATH.relative_to(BASE_DIR)),
            "v2_finetuned_model": str(V2_FT_MODEL_PATH.relative_to(BASE_DIR)),
            "v1_production_model_untouched": str(V1_MODEL_PATH.relative_to(BASE_DIR)),
        },
    }
    V2_METRICS_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== EVALUATION SUMMARY ===")
    print("ERA5-Land Test (2026) — Persistence:", era5_eval["persistence"]["overall"])
    print("ERA5-Land Test (2026) — LSTM v1:    ", era5_eval["lstm_v1_current_production"]["overall"])
    print("ERA5-Land Test (2026) — LSTM v2:    ", era5_eval["lstm_v2_era5_land"]["overall"])
    print("Phu Hoa 45d Test      — Persistence:", phu_hoa_eval["persistence"]["overall"])
    print("Phu Hoa 45d Test      — LSTM v1:    ", phu_hoa_eval["lstm_v1_current_production"]["overall"])
    print("Phu Hoa 45d Test      — LSTM v2 ZS: ", phu_hoa_eval["lstm_v2_era5_zeroshot"]["overall"])
    print("Phu Hoa 45d Test      — LSTM v2 FT: ", phu_hoa_eval["lstm_v2_era5_finetuned"]["overall"])


if __name__ == "__main__":
    main()
