"""Thống kê dữ liệu trạm IoT thật cho LSTM (chỉ đọc MySQL, không sinh số liệu).

Chuỗi giờ được gom giống hệt `/api/sensor/forecast`: trung bình theo giờ địa phương,
không nội suy. Một giờ không có bản đo nào thì chuỗi liên tục bị ngắt.
"""
from datetime import datetime, timedelta

LOOKBACK = 12
FORECAST_STEPS = 5
WINDOW = LOOKBACK + FORECAST_STEPS  # 17 giờ liên tục mới có 1 cặp (vào, đáp án) để chấm điểm
EVAL_TARGET_HOURS = 7 * 24  # khoảng 7 ngày liên tục: đủ phủ nhiều chu kỳ ngày đêm
EVAL_TARGET_WINDOWS = EVAL_TARGET_HOURS - WINDOW + 1

HOURLY_SQL = """SELECT device_id, DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:00:00') AS hour,
    AVG(temperature) AS temperature, AVG(humidity) AS humidity,
    AVG(heat_index) AS heat_index, COUNT(*) AS samples
    FROM sensor_logs WHERE {where} GROUP BY device_id, hour ORDER BY device_id, hour"""


def _hour(value):
    if isinstance(value, datetime):
        return value.replace(minute=0, second=0, microsecond=0, tzinfo=None)
    return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")


def contiguous_runs(hours):
    """Các đoạn giờ liền nhau: danh sách (giờ đầu, giờ cuối, số giờ), theo thời gian."""
    ordered = sorted({_hour(item) for item in hours})
    runs = []
    for hour in ordered:
        if runs and hour - runs[-1][1] == timedelta(hours=1):
            runs[-1] = (runs[-1][0], hour, runs[-1][2] + 1)
        else:
            runs.append((hour, hour, 1))
    return runs


def windows_in(length):
    return max(0, length - WINDOW + 1)


def summarize(hours, now):
    """Tóm tắt mức sẵn sàng của một trạm.

    `now` là giờ địa phương (naive). Chuỗi hiện tại chỉ tính khi giờ cuối cùng có dữ liệu
    là giờ này hoặc giờ trước đó (trạm đang gửi); nếu không, trạm coi như đã ngắt.
    """
    runs = contiguous_runs(hours)
    now_hour = _hour(now)
    latest = runs[-1] if runs else None
    online = bool(latest) and now_hour - latest[1] <= timedelta(hours=1)
    current = latest[2] if online else 0
    windows = sum(windows_in(run[2]) for run in runs)
    return {
        "total_hours": sum(run[2] for run in runs),
        "run_count": len(runs),
        "longest_run_hours": max((run[2] for run in runs), default=0),
        "current_run_hours": current,
        "online": online,
        "last_hour": latest[1].strftime("%Y-%m-%d %H:00") if latest else None,
        "forecast_ready": current >= LOOKBACK,
        "hours_to_forecast": max(0, LOOKBACK - current),
        "eval_windows": windows,
        "eval_target_windows": EVAL_TARGET_WINDOWS,
        "eval_ready": windows >= EVAL_TARGET_WINDOWS,
        "lookback_hours": LOOKBACK,
        "eval_target_hours": EVAL_TARGET_HOURS,
    }


def real_device_filter(virtual_ids, legacy_prefix):
    """Điều kiện SQL loại trạm mô phỏng, cùng tham số."""
    placeholders = ",".join(["%s"] * len(virtual_ids))
    where = f"device_id NOT IN ({placeholders}) AND device_id NOT LIKE %s"
    return where, (*virtual_ids, legacy_prefix.replace("_", r"\_") + "%")


def fetch_hourly(cursor, virtual_ids, legacy_prefix, device_id=None):
    """{device_id: [dòng theo giờ]} của các trạm thật."""
    where, params = real_device_filter(virtual_ids, legacy_prefix)
    if device_id:
        where += " AND device_id=%s"
        params = (*params, device_id)
    cursor.execute(HOURLY_SQL.format(where=where), params)
    grouped = {}
    for row in cursor.fetchall():
        grouped.setdefault(row["device_id"], []).append(row)
    return grouped


def status_report(cursor, virtual_ids, legacy_prefix, now):
    grouped = fetch_hourly(cursor, virtual_ids, legacy_prefix)
    stations = [
        {"device_id": device, **summarize([row["hour"] for row in rows], now)}
        for device, rows in grouped.items()
    ]
    stations.sort(key=lambda item: (not item["online"], -item["current_run_hours"], item["device_id"]))
    return {
        "stations": stations,
        "lookback_hours": LOOKBACK,
        "window_hours": WINDOW,
        "eval_target_hours": EVAL_TARGET_HOURS,
        "eval_target_windows": EVAL_TARGET_WINDOWS,
    }
