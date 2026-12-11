"""Thang chỉ số nóng bức (Heat Index) dùng chung cho máy chủ, web, app, trợ lý và Telegram/Zalo.

Nguồn: NOAA / National Weather Service, bảng Heat Index (đổi sang °C):
  dưới 27 °C An toàn · 27–32 Thận trọng · 32–41 Rất thận trọng · 41–54 Nguy hiểm · từ 54 Cực kỳ nguy hiểm.

Đây là nơi DUY NHẤT đặt ngưỡng. Web nhận thang qua window.HEATWATCH_SCALE (templates),
app Flutter khai báo lại trong lib/models/sensor.dart và firmware trong getWarning();
backend/test_heat_levels.py kiểm tra hai nơi đó luôn khớp với file này.
"""
import math
import os

SOURCE = "NOAA / National Weather Service (Heat Index)"

# (từ °C, mã, nhãn tiếng Việt, nhãn tiếng Anh)
LEVELS = (
    (None, "safe", "An toàn", "Safe"),
    (27.0, "caution", "Thận trọng", "Caution"),
    (32.0, "extreme_caution", "Rất thận trọng", "Extreme caution"),
    (41.0, "danger", "Nguy hiểm", "Danger"),
    (54.0, "extreme_danger", "Cực kỳ nguy hiểm", "Extreme danger"),
)
# Màu từng mức, cùng mã với levelColor() của app (lib/widgets/dashboard_widgets.dart); có test đối chiếu.
COLORS = {
    "safe": "#0D9488",
    "caution": "#CA8A04",
    "extreme_caution": "#EA580C",
    "danger": "#DC2626",
    "extreme_danger": "#9F1239",
}
THRESHOLDS = tuple(start for start, *_ in LEVELS if start is not None)

# Tab Cảnh báo, thông báo nền của app và chuông: từ mức "Rất thận trọng".
ALERT_LIST_MIN = 32.0
# Telegram/Zalo: từ mức "Nguy hiểm"; hạ được bằng ALERT_HEAT_INDEX trong backend/.env (ví dụ khi demo).
PUSH_DEFAULT = 41.0

UNKNOWN = {"index": -1, "code": "unknown", "label": "Chưa có dữ liệu", "label_en": "No data"}


def level_index(value):
    """0..4 theo LEVELS; -1 khi không có số."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return -1
    if not math.isfinite(value):
        return -1
    return sum(1 for start in THRESHOLDS if value >= start)


def level_for(value):
    index = level_index(value)
    if index < 0:
        return dict(UNKNOWN)
    _, code, label, label_en = LEVELS[index]
    return {"index": index, "code": code, "label": label, "label_en": label_en}


def push_threshold():
    """Ngưỡng gửi Telegram/Zalo: ALERT_HEAT_INDEX (20–80 °C) hoặc mặc định 41 °C."""
    try:
        value = float(os.getenv("ALERT_HEAT_INDEX", "").strip())
    except ValueError:
        return PUSH_DEFAULT
    return value if math.isfinite(value) and 20 <= value <= 80 else PUSH_DEFAULT


def scale_json():
    """Thang gửi cho web (và ai cần) để không viết cứng ngưỡng ở nơi khác."""
    return {
        "source": SOURCE,
        "alert_min": ALERT_LIST_MIN,
        "levels": [{"from": start, "code": code, "label": label, "label_en": label_en, "color": COLORS[code]}
                   for start, code, label, label_en in LEVELS],
    }
