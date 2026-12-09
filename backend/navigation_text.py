"""Câu chỉ dẫn từng bước (tiếng Việt và tiếng Anh) từ maneuver của Valhalla.

Valhalla không có bản dịch tiếng Việt, nên app tự đặt câu theo mã loại rẽ
(https://valhalla.github.io/valhalla/api/turn-by-turn/api-reference/#maneuver-types).
"""

# Mã loại rẽ -> (động từ tiếng Việt, động từ tiếng Anh). Câu đầy đủ ghép thêm tên đường.
_TURNS = {
    0: ("Đi tiếp", "Continue"),
    1: ("Xuất phát", "Start"),
    2: ("Xuất phát, rẽ phải", "Start and turn right"),
    3: ("Xuất phát, rẽ trái", "Start and turn left"),
    7: ("Đi tiếp", "Continue"),
    8: ("Đi tiếp", "Continue"),
    9: ("Chếch sang phải", "Bear right"),
    10: ("Rẽ phải", "Turn right"),
    11: ("Rẽ gấp sang phải", "Make a sharp right"),
    12: ("Quay đầu bên phải", "Make a right U-turn"),
    13: ("Quay đầu bên trái", "Make a left U-turn"),
    14: ("Rẽ gấp sang trái", "Make a sharp left"),
    15: ("Rẽ trái", "Turn left"),
    16: ("Chếch sang trái", "Bear left"),
    17: ("Đi thẳng lên đường nhánh", "Take the ramp straight ahead"),
    18: ("Rẽ phải lên đường nhánh", "Take the ramp on the right"),
    19: ("Rẽ trái lên đường nhánh", "Take the ramp on the left"),
    20: ("Ra lối bên phải", "Take the exit on the right"),
    21: ("Ra lối bên trái", "Take the exit on the left"),
    22: ("Đi thẳng", "Keep straight"),
    23: ("Giữ làn phải", "Keep right"),
    24: ("Giữ làn trái", "Keep left"),
    25: ("Nhập làn", "Merge"),
    28: ("Lên phà", "Board the ferry"),
    29: ("Xuống phà", "Leave the ferry"),
    37: ("Nhập làn bên phải", "Merge right"),
    38: ("Nhập làn bên trái", "Merge left"),
}
ARRIVE_TYPES = {4, 5, 6}
START_TYPES = {1, 2, 3}


def _street(maneuver):
    names = maneuver.get("street_names") or maneuver.get("begin_street_names") or []
    if isinstance(names, list):
        names = [str(n).strip() for n in names if str(n).strip()]
        return names[0][:80] if names else ""
    return ""


def describe(maneuver):
    """Trả về (câu tiếng Việt, câu tiếng Anh) cho một maneuver; không bao giờ lỗi."""
    try:
        kind = int(maneuver.get("type", 0))
    except (TypeError, ValueError):
        kind = 0
    street = _street(maneuver)
    if kind in ARRIVE_TYPES:
        side_vi = {5: " ở bên phải", 6: " ở bên trái"}.get(kind, "")
        side_en = {5: " on the right", 6: " on the left"}.get(kind, "")
        return f"Đến nơi{side_vi}", f"You have arrived{side_en}"
    if kind in (26, 27):
        try:
            exit_no = int(maneuver.get("roundabout_exit_count") or 0)
        except (TypeError, ValueError):
            exit_no = 0
        if kind == 27:
            vi, en = "Ra khỏi vòng xoay", "Exit the roundabout"
        elif exit_no > 0:
            vi = f"Vào vòng xoay, ra ở lối thứ {exit_no}"
            en = f"Enter the roundabout and take exit {exit_no}"
        else:
            vi, en = "Vào vòng xoay", "Enter the roundabout"
        if street:
            vi, en = f"{vi} vào {street}", f"{en} onto {street}"
        return vi, en
    vi, en = _TURNS.get(kind, _TURNS[0])
    if street:
        if kind in START_TYPES or kind in (0, 7, 8, 22):
            return f"{vi} theo {street}", f"{en} on {street}"
        return f"{vi} vào {street}", f"{en} onto {street}"
    return vi, en


def steps_from_maneuvers(maneuvers, shape_length):
    """Danh sách bước gọn cho app: loại rẽ, điểm bắt đầu trên hình tuyến, độ dài, câu chỉ dẫn."""
    steps = []
    for maneuver in maneuvers or []:
        if not isinstance(maneuver, dict):
            continue
        try:
            begin = int(maneuver.get("begin_shape_index", 0))
            kind = int(maneuver.get("type", 0))
            length = float(maneuver.get("length", 0) or 0)
        except (TypeError, ValueError):
            continue
        if not 0 <= begin < shape_length:
            continue
        vi, en = describe(maneuver)
        steps.append({
            "type": kind, "begin_index": begin, "distance_km": round(max(length, 0.0), 3),
            "street": _street(maneuver), "text": vi, "text_en": en,
        })
    return steps
