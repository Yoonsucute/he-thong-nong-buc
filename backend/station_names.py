"""Tên trạm cho người đọc: không ghi mã mạch "ESP32_01" mà ghi "Trạm 01".

Mã thiết bị (device_id) vẫn giữ nguyên trong cơ sở dữ liệu, MQTT và API; chỉ
chữ hiện ra/đọc lên cho người dùng là đổi.
"""
import re

_BOARD = re.compile(r"^ESP32[\s_-]*0*(\d+)$", re.IGNORECASE)
_VIRTUAL = re.compile(r"^VIRTUAL[\s_-]*0*(\d+)$", re.IGNORECASE)


def station_number(device_id, english=False):
    """"ESP32_15" → "15", "VIRTUAL_02" → "ảo 02" ("virtual 02"); mã khác giữ nguyên."""
    text = str(device_id or "").strip()
    board = _BOARD.match(text)
    if board:
        return board.group(1).zfill(2)
    virtual = _VIRTUAL.match(text)
    if virtual:
        return ("virtual " if english else "ảo ") + virtual.group(1).zfill(2)
    return text


def station_label(device_id, english=False):
    """"ESP32_15" → "Trạm 15" ("Station 15")."""
    return ("Station " if english else "Trạm ") + station_number(device_id, english)


def display_name(name, device_id, english=False):
    """Tên quản trị viên đặt riêng thì giữ; chưa đặt (trùng mã mạch) thì "Trạm 15"."""
    text = str(name or "").strip()
    if text and text.upper() != str(device_id or "").strip().upper() and not _BOARD.match(text):
        return text
    return station_label(device_id, english)
