"""Tự động Fine-tune định kỳ theo mùa cho mô hình LSTM HeatWatch.

Kiểm tra ngày huấn luyện gần nhất trong `evaluation_metrics.json`. Nếu đã quá chu kỳ
(mặc định 30 ngày) hoặc chạy với `--force`, tự động tinh chỉnh lại mô hình từ bản sao nền
(`heat_index_lstm_pretrained.keras`) bằng dữ liệu mới nhất từ MySQL hoặc CSV.
Có thể chạy bằng Windows Task Scheduler / cron định kỳ hàng tuần hoặc đầu mỗi mùa.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
METRICS_PATH = os.path.join(BASE_DIR, "evaluation_metrics.json")
LOCAL_TZ = timezone(timedelta(hours=7))

try:
    from .train_model import train_and_evaluate
except ImportError:
    sys.path.insert(0, BASE_DIR)
    from train_model import train_and_evaluate


def should_finetune(interval_days=30):
    if not os.path.isfile(METRICS_PATH):
        return True, "Chưa có file đánh giá evaluation_metrics.json."
    try:
        with open(METRICS_PATH, "r", encoding="utf-8") as handle:
            report = json.load(handle)
        trained_at = report.get("trained_at")
        if not trained_at:
            return True, "Không tìm thấy mốc thời gian trained_at."
        last_dt = datetime.fromisoformat(trained_at)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=LOCAL_TZ)
        elapsed = datetime.now(LOCAL_TZ) - last_dt
        if elapsed >= timedelta(days=interval_days):
            return True, f"Đã qua {elapsed.days} ngày (ngưỡng chu kỳ {interval_days} ngày)."
        return False, f"Mô hình mới tinh chỉnh {elapsed.days} ngày trước (chưa tới chu kỳ {interval_days} ngày)."
    except Exception as err:
        return True, f"Lỗi đọc báo cáo cũ ({err}); chạy lại để cập nhật."


def main():
    parser = argparse.ArgumentParser(description="Tự động kiểm tra và Fine-tune định kỳ theo mùa.")
    parser.add_argument("--source", choices=["mysql", "csv"], default="mysql", help="Nguồn dữ liệu mới (mặc định: mysql).")
    parser.add_argument("--csv-path", default=None, help="Đường dẫn file CSV nếu dùng --source csv.")
    parser.add_argument("--device-id", default=None, help="Lọc theo mã thiết bị nếu dùng MySQL.")
    parser.add_argument("--interval-days", type=int, default=30, help="Chu kỳ tự động fine-tune theo ngày (mặc định: 30).")
    parser.add_argument("--epochs", type=int, default=40, help="Số epoch tối đa (mặc định: 40).")
    parser.add_argument("--lr", type=float, default=3e-4, help="Learning rate khi fine-tune (mặc định: 3e-4).")
    parser.add_argument("--force", action="store_true", help="Ép chạy fine-tune ngay bất kể chu kỳ.")
    parser.add_argument("--always-replace", action="store_true",
                        help="Luôn thay mô hình, kể cả khi mô hình mới kém hơn (mặc định chỉ thay khi tốt hơn).")
    args = parser.parse_args()

    due, reason = should_finetune(interval_days=args.interval_days)
    print(f"[Auto Fine-tune] {datetime.now(LOCAL_TZ):%d/%m/%Y %H:%M} Kiểm tra chu kỳ: {reason}")
    if not due and not args.force:
        print("[Auto Fine-tune] Bỏ qua lần này. Dùng --force nếu muốn chạy ngay.")
        return

    try:
        report = train_and_evaluate(
            source=args.source,
            device_id=args.device_id,
            csv_path=args.csv_path,
            epochs=args.epochs,
            batch_size=16,
            fine_tune=True,
            learning_rate=args.lr,
            keep_only_if_better=not args.always_replace,
        )
    except ValueError as err:
        # Thiếu dữ liệu (vd. ESP32 chưa chạy liên tục đủ 17 giờ): bỏ qua, lần sau thử lại.
        print(f"[Auto Fine-tune] Chưa huấn luyện được: {err}")
        return
    if report.get("kept_previous"):
        print("[Auto Fine-tune] Giữ mô hình đang dùng vì mô hình mới không tốt hơn.")
        return
    overall = (report.get("metrics") or {}).get("overall") or {}
    print(
        f"[Auto Fine-tune] Hoàn tất! MAE={overall.get('mae')} °C | "
        f"RMSE={overall.get('rmse')} °C | R²={overall.get('r2')}"
    )


if __name__ == "__main__":
    main()
