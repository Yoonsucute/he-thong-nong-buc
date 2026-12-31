"""Tên trạm cho người đọc: không ghi mã mạch "ESP32_01" mà ghi "Trạm 01".

Mã thiết bị (device_id) vẫn giữ nguyên trong cơ sở dữ liệu, MQTT và API; chỉ
chữ hiện ra/đọc lên cho người dùng là đổi.

Trạm ảo (ESP32_11..18 và VIRTUAL_xx, danh sách trong virtual_devices.py) sinh
số liệu mô phỏng, nên luôn mang chữ "mô phỏng" để không ai nhầm với trạm IoT
thật: "Trạm mô phỏng 11" ("Simulated station 11").
"""
import re

_BOARD = re.compile(r"^ESP32[\s_-]*0*(\d+)$", re.IGNORECASE)
_VIRTUAL = re.compile(r"^VIRTUAL[\s_-]*0*(\d+)$", re.IGNORECASE)
_SIMULATED_WORDS = re.compile(r"mô phỏng|simulated", re.IGNORECASE)


def is_simulated(device_id):
    """Trạm ảo sinh số liệu mô phỏng (không phải cảm biến thật)."""
    try:
        from .virtual_devices import is_virtual
    except ImportError:
        from virtual_devices import is_virtual
    return bool(is_virtual(str(device_id or "").strip()))


def station_number(device_id, english=False):
    """"ESP32_15" → "15", "VIRTUAL_02" → "02"; mã khác giữ nguyên.

    Chỉ là số để người dùng gọi ("trạm 15"); chữ "mô phỏng" do station_label thêm.
    """
    text = str(device_id or "").strip()
    match = _BOARD.match(text) or _VIRTUAL.match(text)
    return match.group(1).zfill(2) if match else text


def station_label(device_id, english=False):
    """"ESP32_01" → "Trạm 01"; trạm ảo "ESP32_15" → "Trạm mô phỏng 15"."""
    number = station_number(device_id, english)
    if is_simulated(device_id):
        return ("Simulated station " if english else "Trạm mô phỏng ") + number
    return ("Station " if english else "Trạm ") + number


def display_name(name, device_id, english=False):
    """Tên quản trị viên đặt riêng thì giữ; chưa đặt (trùng mã mạch) thì "Trạm 15".

    Trạm ảo có tên riêng vẫn được ghi kèm "(mô phỏng)".
    """
    text = str(name or "").strip()
    if text and text.upper() != str(device_id or "").strip().upper() and not _BOARD.match(text):
        if is_simulated(device_id) and not _SIMULATED_WORDS.search(text):
            return f"{text} ({'simulated' if english else 'mô phỏng'})"
        return text
    return station_label(device_id, english)
