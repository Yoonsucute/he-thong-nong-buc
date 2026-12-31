"""Cảnh báo sức khỏe chung (nóng bức, PM2.5, mưa) và gửi cảnh báo Telegram/Zalo."""
from datetime import datetime, timedelta, timezone
import html
import json
import logging
import os
import threading
import urllib.request

try:
    from . import heat_levels
    from .notify_links import hub as notify_hub
    from .station_names import display_name as station_display_name
except ImportError:
    import heat_levels
    from notify_links import hub as notify_hub
    from station_names import display_name as station_display_name

LOCAL_TZ = timezone(timedelta(hours=7))
LOGGER = logging.getLogger("heatwatch.alerts")

_cooldown_lock = threading.Lock()
_last_sent = {}
_user_level_sent = {}  # (str(chat_id), level_code) -> datetime
_hot_devices = set()   # device_id đang ở trạng thái vượt ngưỡng cảnh báo


def dust_calibrated():
    """Cảm biến bụi GP2Y1010 đã hiệu chuẩn với máy đo chuẩn chưa (DUST_CALIBRATED=1 trong .env).

    Chưa hiệu chuẩn (mặc định): số đo bụi chỉ để tham khảo kỹ thuật. Không xếp loại chất
    lượng không khí, không đưa vào khuyến nghị sức khỏe và không gửi cảnh báo theo bụi.
    """
    return os.getenv("DUST_CALIBRATED", "0").strip().lower() in ("1", "true", "yes")


UNCALIBRATED_DUST = {
    "level": "uncalibrated",
    "label": "Bụi (ước tính) – chưa hiệu chuẩn",
    "advice": None,
    "note": "Cảm biến bụi chưa hiệu chuẩn: số liệu chỉ để tham khảo kỹ thuật, "
            "không dùng để đánh giá chất lượng không khí.",
}


def classify_pm25(pm2_5):
    if pm2_5 is None:
        return {"level": "unknown", "label": "Chưa có dữ liệu bụi mịn", "advice": None}
    if not dust_calibrated():
        return dict(UNCALIBRATED_DUST)
    val = float(pm2_5)
    if val <= 12:
        return {"level": "good", "label": "Không khí tốt", "advice": "Chất lượng không khí trong lành."}
    if val <= 35.4:
        return {"level": "moderate", "label": "Bụi mịn trung bình", "advice": "Nên đeo khẩu trang thường khi đi xe máy."}
    if val <= 55.4:
        return {"level": "sensitive", "label": "Kém (nhạy cảm)", "advice": "Đeo khẩu trang lọc bụi mịn PM2.5 (N95/KF94)."}
    if val <= 150.4:
        return {"level": "unhealthy", "label": "Ô nhiễm bụi mịn", "advice": "Bắt buộc đeo khẩu trang lọc bụi mịn, hạn chế chạy xe đường dài."}
    return {"level": "hazardous", "label": "Rất nguy hại", "advice": "Hạn chế tối đa hoạt động ngoài trời do bụi mịn rất cao."}


# Lời khuyên theo từng mức của thang NOAA (ngưỡng nằm trong heat_levels.py).
HEAT_ADVICE = {
    "safe": "mức nhiệt an toàn.",
    "caution": "trời nóng, nhớ uống đủ nước.",
    "extreme_caution": "uống đủ nước, mặc đồ chống nắng khi đi xe máy, nghỉ ở chỗ mát.",
    "danger": "tránh phơi nắng lâu, uống nước đều đặn và chọn tuyến đường mát.",
    "extreme_danger": "hạn chế tối đa ra ngoài trời, ở nơi mát và theo dõi dấu hiệu say nắng.",
}


def health_advisory(heat_index=None, pm2_5=None, rain_mm=None, rain_probability=None, rain_detected=None):
    """Cảnh báo & khuyến nghị sức khỏe chung cho tất cả mọi người (không phân theo tuổi)."""
    recommendations = []
    overall_level = "normal"

    if heat_index is not None:
        hi = float(heat_index)
        level = heat_levels.level_for(hi)
        if level["index"] >= 0:
            overall_level = level["code"]
            recommendations.append(f"{level['label']} (HI {hi:.1f} °C): {HEAT_ADVICE[level['code']]}")

    pm_info = classify_pm25(pm2_5)
    if pm_info["advice"] and pm_info["level"] in ("moderate", "sensitive", "unhealthy", "hazardous"):
        recommendations.append(f"{pm_info['label']} ({float(pm2_5):.1f} µg/m³): {pm_info['advice']}")
        if pm_info["level"] in ("unhealthy", "hazardous") and overall_level in ("normal", "safe"):
            overall_level = "caution"

    if rain_detected is not None:
        # Cảm biến mưa tại trạm gần đó phản ánh đúng hiện trường hơn mô hình.
        is_raining = bool(rain_detected)
    else:
        is_raining = (rain_mm is not None and float(rain_mm) > 0.1) or (
            rain_probability is not None and float(rain_probability) >= 60
        )
    if is_raining:
        recommendations.append("Có mưa hoặc nguy cơ mưa cao: chuẩn bị áo mưa và giảm tốc độ khi đi xe máy.")

    return {
        "heat_scale": heat_levels.scale_json(),
        "overall_level": overall_level,
        "pm25": pm_info,
        "is_raining": is_raining,
        "recommendations": recommendations,
    }


def _http_post_json(url, payload, timeout=8):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "HeatWatch-Alert/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status


def _measured_at(reading):
    """Giờ đo của bản tin (giờ Việt Nam); thiếu thì dùng giờ hiện tại."""
    try:
        stamp = datetime.fromisoformat(str(reading.get("created_at")))
        stamp = stamp.replace(tzinfo=LOCAL_TZ) if stamp.tzinfo is None else stamp.astimezone(LOCAL_TZ)
    except (TypeError, ValueError):
        stamp = datetime.now(LOCAL_TZ)
    return stamp.strftime("%H:%M %d/%m/%Y")


def build_alert_message(device_id, reading):
    """Tin Telegram/Zalo gửi mọi người đăng ký: ghi rõ trạm, khu vực (tọa độ) và giờ đo."""
    hi = reading.get("heat_index")
    temp = reading.get("temperature")
    hum = reading.get("humidity")
    pm25 = reading.get("pm2_5") if reading.get("pm2_5") is not None else reading.get("dust_ug_m3")
    rain = reading.get("rain_detected")
    level = heat_levels.level_for(hi)
    parts = [f"⚠️ CẢNH BÁO HEATWATCH [{station_display_name(reading.get('device_name'), device_id)}]"]
    lat, lon = reading.get("latitude"), reading.get("longitude")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        parts.append(f"• Khu vực: {lat:.5f}, {lon:.5f} (https://maps.google.com/?q={lat:.5f},{lon:.5f})")
    parts.append(f"• Giờ đo: {_measured_at(reading)}")
    parts.append(f"• Chỉ số nóng bức (HI): {hi} °C, mức {level['label']} (Nhiệt độ: {temp} °C | Độ ẩm: {hum}%)")
    if pm25 is not None and dust_calibrated():
        # Bụi chưa hiệu chuẩn không được đưa vào tin cảnh báo chính thức.
        parts.append(f"• Bụi mịn PM2.5: {pm25} µg/m³ ({classify_pm25(pm25)['label']})")
    if rain:
        parts.append("• Trạng thái mưa: Phát hiện có mưa tại trạm")
    parts.append(f"• Thang mức nóng bức: {heat_levels.SOURCE}")
    return "\n".join(parts)


def should_trigger_alert(reading):
    hi = reading.get("heat_index")
    pm25 = reading.get("pm2_5") if reading.get("pm2_5") is not None else reading.get("dust_ug_m3")
    if hi is not None and float(hi) >= heat_levels.push_threshold():
        return True
    if pm25 is not None and dust_calibrated() and float(pm25) >= 55.5:
        return True
    return False


_LEVEL_PRESENTATION = {
    "safe": ("🟢", "An toàn", [
        "Thời tiết dễ chịu, có thể sinh hoạt bình thường.",
        "Vẫn nên mang theo nước khi di chuyển đường dài.",
    ]),
    "caution": ("🟡", "Chú ý", [
        "Uống nước đều đặn, tránh để cơ thể mất nước.",
        "Hạn chế hoạt động mạnh liên tục dưới nắng gắt.",
    ]),
    "extreme_caution": ("🟠", "Cảnh báo", [
        "Uống đủ nước và nghỉ ngơi ở nơi thoáng mát.",
        "Mặc áo chống nắng, đội mũ khi đi xe máy.",
        "Tránh ra ngoài trời vào khung giờ nắng đỉnh điểm.",
    ]),
    "danger": ("🔴", "Nguy hiểm", [
        "Hạn chế tối đa ra ngoài trời, ở trong không gian mát.",
        "Bổ sung nước và điện giải thường xuyên.",
        "Theo dõi dấu hiệu say nắng, chóng mặt để xử lý kịp thời.",
    ]),
    "extreme_danger": ("🔴", "Nguy hiểm", [
        "Không làm việc hoặc di chuyển lâu ngoài trời nắng.",
        "Ở nơi có điều hòa hoặc quạt mát, uống nước liên tục.",
        "Gọi hỗ trợ y tế ngay nếu thấy choáng váng, buồn nôn.",
    ]),
}


def _alert_keyboard():
    app_url = os.getenv("APP_PUBLIC_URL", "").strip()
    if app_url.startswith("https://"):
        detail_btn = {"text": "Xem chi tiết trong app", "url": app_url}
    else:
        detail_btn = {"text": "Xem chi tiết trong app", "callback_data": "open_app"}
    return {"inline_keyboard": [[
        detail_btn,
        {"text": "Tắt cảnh báo 2 giờ", "callback_data": "mute_2h"},
    ]]}


def build_telegram_html_alert(duLieu):
    """Tạo tin cảnh báo HTML đẹp, dễ hiểu theo mức nóng bức."""
    device_id = duLieu.get("device_id") or ""
    station = html.escape(station_display_name(duLieu.get("device_name") or duLieu.get("station_name"), device_id))
    hi = duLieu.get("heat_index")
    temp = duLieu.get("temperature")
    hum = duLieu.get("humidity")
    level = heat_levels.level_for(hi)
    code = level["code"] if level["code"] in _LEVEL_PRESENTATION else "safe"
    emoji, title, tips = _LEVEL_PRESENTATION[code]

    area = duLieu.get("area")
    if not area:
        lat, lon = duLieu.get("latitude"), duLieu.get("longitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            area = f"{lat:.5f}, {lon:.5f}"
        else:
            area = station
    area_html = html.escape(str(area))
    time_html = html.escape(_measured_at(duLieu))
    temp_str = f"{float(temp):.1f}°C" if isinstance(temp, (int, float)) else "--"
    hum_str = f"{float(hum):.0f}%" if isinstance(hum, (int, float)) else "--"
    hi_str = f"{float(hi):.1f}°C" if isinstance(hi, (int, float)) else "--"

    lines = [
        f"<b>{emoji} {title} — {station}</b>",
        f"📍 Khu vực: {area_html}",
        f"🕒 Thời gian: {time_html}",
        f"🌡 Nhiệt độ: <b>{temp_str}</b> | 💧 Độ ẩm: <b>{hum_str}</b>",
        f"🔥 Cảm giác như: <b>{hi_str}</b> ({title})",
    ]
    pm25 = duLieu.get("pm2_5") if duLieu.get("pm2_5") is not None else duLieu.get("dust_ug_m3")
    if pm25 is not None and dust_calibrated():
        lines.append(f"🌫 Bụi mịn PM2.5: <b>{float(pm25):.1f} µg/m³</b> ({html.escape(classify_pm25(pm25)['label'])})")
    if duLieu.get("rain_detected"):
        lines.append("🌧 Trạng thái mưa: Phát hiện có mưa tại trạm")
    lines.extend(["", "<b>Bạn nên làm gì:</b>"])
    for tip in tips[:3]:
        lines.append(f"• {html.escape(tip)}")
    return "\n".join(lines), code


def guiCanhBaoTelegram(user, duLieu, *, now=None):
    """Hàm dùng chung gửi cảnh báo Telegram HTML tới 1 user (có chống spam 30 phút/mức, mute 2h, tự xóa nếu 403)."""
    if isinstance(user, dict):
        chat_id = user.get("chat_id") or user.get("telegram_chat_id")
    else:
        chat_id = user
    if chat_id in (None, ""):
        return False
    chat_id = str(chat_id)

    hub = notify_hub()
    if hub.is_muted(chat_id):
        return False

    html_text, level_code = build_telegram_html_alert(duLieu)
    cooldown_min = int(os.getenv("ALERT_COOLDOWN_MINUTES", "30"))
    current = now or datetime.now(LOCAL_TZ)
    key = (chat_id, level_code)
    with _cooldown_lock:
        prev = _user_level_sent.get(key)
        if prev and (current - prev) < timedelta(minutes=cooldown_min):
            return False

    ok = hub.send("telegram", chat_id, html_text, parse_mode="HTML", reply_markup=_alert_keyboard())
    if ok:
        with _cooldown_lock:
            _user_level_sent[key] = current
    return ok


def dispatch_alert_async(device_id, reading):
    """Gửi cảnh báo qua Telegram chạy nền (chống spam 30 phút/mức/user, báo khi trở lại an toàn)."""
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    hub = notify_hub()
    if not ((tg_token and tg_chat) or hub.has_subscribers()):
        return False

    du_lieu = {"device_id": device_id, **reading}
    hot = should_trigger_alert(reading)

    if not hot:
        with _cooldown_lock:
            was_hot = device_id in _hot_devices
            if was_hot:
                _hot_devices.discard(device_id)
        if not was_hot:
            return False

        def _recover_worker():
            safe_msg = "🟢 Nhiệt độ đã trở lại an toàn"
            if tg_token and tg_chat:
                hub.send("telegram", tg_chat, safe_msg)
            for row in hub.store.all():
                if row.get("channel") == "telegram" and not hub.is_muted(row.get("chat_id")):
                    hub.send("telegram", row.get("chat_id"), safe_msg)

        threading.Thread(target=_recover_worker, daemon=True).start()
        return True

    with _cooldown_lock:
        _hot_devices.add(device_id)

    def _worker():
        if tg_token and tg_chat:
            guiCanhBaoTelegram({"chat_id": tg_chat}, du_lieu)
        for row in hub.store.all():
            if row.get("channel") == "telegram":
                guiCanhBaoTelegram(row, du_lieu)

    threading.Thread(target=_worker, daemon=True).start()
    return True
