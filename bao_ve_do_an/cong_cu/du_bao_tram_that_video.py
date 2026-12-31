"""Chạy mô hình LSTM của máy chủ trên số đo THẬT đã ghi của trạm ESP32_01 để minh họa trong video demo.

Chỉ đọc MySQL (bỏ qua các dòng nạp thử Open-Meteo có id > mốc trong tool/.demo_seed_marker.json).
Lấy trung bình theo giờ giống API /api/sensor/forecast, tìm các cửa sổ 12 giờ liên tiếp có đủ 5 giờ
thật phía sau, chạy run_lstm_forecast và so với số đo thật. Chọn cửa sổ kết thúc lúc 11:00 có giờ
đích nóng nhất để vẽ.

Chạy: python bao_ve_do_an/cong_cu/du_bao_tram_that_video.py
Đầu ra: bao_ve_do_an/video_demo/du_bao_tram_that.png, du_bao_tram_that.json
"""
from __future__ import annotations

from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
from env_file import load_env_file  # noqa: E402

load_env_file()
import pymysql  # noqa: E402
from ml.ml_service import run_lstm_forecast  # noqa: E402

OUT = ROOT / "bao_ve_do_an" / "video_demo"
MARKER = ROOT / "tool" / ".demo_seed_marker.json"
DEVICE = "ESP32_01"


def main() -> None:
    max_real_id = json.loads(MARKER.read_text("utf-8"))["max_id_before"] if MARKER.exists() else 10**12
    conn = pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "3307")),
        user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "iot_db"), cursorclass=pymysql.cursors.DictCursor,
    )
    with conn, conn.cursor() as cur:
        cur.execute(
            """SELECT DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:00:00') AS hour, COUNT(*) AS n,
                      AVG(temperature) AS temperature, AVG(humidity) AS humidity, AVG(heat_index) AS heat_index
               FROM sensor_logs WHERE device_id=%s AND id <= %s
               GROUP BY hour ORDER BY hour""",
            (DEVICE, max_real_id),
        )
        hourly = {datetime.strptime(r["hour"], "%Y-%m-%d %H:%M:%S"): r for r in cur.fetchall() if r["n"] >= 60}

    windows = []
    for end, _ in hourly.items():
        hours_in = [end - timedelta(hours=k) for k in range(12)]            # mới nhất trước
        hours_out = [end + timedelta(hours=k) for k in range(1, 6)]
        if all(h in hourly for h in hours_in + hours_out):
            windows.append((end, hours_in, hours_out))
    if not windows:
        raise SystemExit("Không có cửa sổ 12+5 giờ liên tục trong số đo thật.")

    results = []
    for end, hin, hout in windows:
        pred = run_lstm_forecast([hourly[h] for h in hin])
        actual = [round(float(hourly[h]["heat_index"]), 1) for h in hout]
        mae = sum(abs(p - a) for p, a in zip(pred, actual)) / 5
        results.append((end, hin, hout, pred, actual, mae))

    overall_mae = sum(r[5] for r in results) / len(results)
    noon = [r for r in results if r[0].hour == 11] or results
    end, hin, hout, pred, actual, mae = max(noon, key=lambda r: max(r[4]))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    xs_in = list(reversed(hin))
    ys_in = [float(hourly[h]["heat_index"]) for h in xs_in]
    fig, ax = plt.subplots(figsize=(16, 9), dpi=120)
    ax.plot(xs_in, ys_in, "o-", color="#38bdf8", lw=2.5, label="12 giờ số đo thật (đầu vào)")
    ax.plot([xs_in[-1]] + hout, [ys_in[-1]] + actual, "o-", color="#f97316", lw=2.5, label="Số đo thật 5 giờ sau")
    ax.plot([xs_in[-1]] + hout, [ys_in[-1]] + pred, "s--", color="#a855f7", lw=2.5, label="LSTM dự báo")
    for h, p, a in zip(hout, pred, actual):
        ax.annotate(f"{p:.1f}", (h, p), textcoords="offset points", xytext=(0, 10), ha="center", color="#a855f7", fontsize=13)
        ax.annotate(f"{a:.1f}", (h, a), textcoords="offset points", xytext=(0, -20), ha="center", color="#f97316", fontsize=13)
    ax.axvline(xs_in[-1], color="#94a3b8", ls=":")
    ax.set_title(f"Trạm ESP32_01 (số đo thật) · dự báo lúc {end:%H:%M %d/%m/%Y} · MAE 5 giờ = {mae:.1f} °C",
                 fontsize=18)
    ax.set_ylabel("Chỉ số nóng bức (°C)", fontsize=15)
    ax.grid(alpha=.3)
    ax.legend(fontsize=14, loc="upper left")
    import matplotlib.dates as mdates
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M\n%d/%m"))
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "du_bao_tram_that.png")

    data = {
        "device_id": DEVICE,
        "nguon": "sensor_logs, chỉ số đo thật (id <= %s), trung bình theo giờ, giờ có >= 60 bản tin" % max_real_id,
        "so_cua_so_12_5_gio": len(results),
        "mae_trung_binh_moi_cua_so": round(overall_mae, 2),
        "cua_so_minh_hoa": {
            "du_bao_luc": end.strftime("%Y-%m-%d %H:%M"),
            "dau_vao_12_gio": [{"gio": h.strftime("%Y-%m-%d %H:%M"), "heat_index": round(float(hourly[h]["heat_index"]), 1)} for h in xs_in],
            "gio_dich": [h.strftime("%Y-%m-%d %H:%M") for h in hout],
            "lstm": pred, "thuc_te": actual, "mae": round(mae, 2),
        },
    }
    (OUT / "du_bao_tram_that.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    print(json.dumps({k: v for k, v in data.items() if k != "cua_so_minh_hoa"}, ensure_ascii=False))
    print("minh họa:", data["cua_so_minh_hoa"]["du_bao_luc"], "LSTM", pred, "thật", actual, "MAE", round(mae, 2))


if __name__ == "__main__":
    main()
