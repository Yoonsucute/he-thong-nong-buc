"""Cảnh báo sức khỏe chung (nóng bức, PM2.5, mưa) và gửi cảnh báo Telegram/Zalo."""
from datetime import datetime, timedelta, timezone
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


def dispatch_alert_async(device_id, reading):
    """Gửi cảnh báo qua Telegram và/hoặc Zalo chạy nền (có cooldown chống spam).

    Người nhận: chat cố định trong .env (TELEGRAM_CHAT_ID, ZALO_WEBHOOK_URL) và mọi
    người dùng đã bấm nhận cảnh báo qua Telegram/Zalo trong app (notify_links).
    """
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    zalo_webhook = os.getenv("ZALO_WEBHOOK_URL", "").strip()
    hub = notify_hub()
    if not ((tg_token and tg_chat) or zalo_webhook or hub.has_subscribers()):
        return False
    if not should_trigger_alert(reading):
        return False

    cooldown_min = int(os.getenv("ALERT_COOLDOWN_MINUTES", "30"))
    now = datetime.now(LOCAL_TZ)
    with _cooldown_lock:
        prev = _last_sent.get(device_id)
        if prev and (now - prev) < timedelta(minutes=cooldown_min):
            return False
        _last_sent[device_id] = now

    text = build_alert_message(device_id, reading)

    def _worker():
        if tg_token and tg_chat:
            try:
                _http_post_json(
                    f"https://api.telegram.org/bot{tg_token}/sendMessage",
                    {"chat_id": tg_chat, "text": text},
                )
            except Exception as err:
                LOGGER.warning("Gửi cảnh báo Telegram thất bại: %s", err)
        if zalo_webhook:
            try:
                _http_post_json(
                    zalo_webhook,
                    {"device_id": device_id, "message": text, "reading": reading},
                )
            except Exception as err:
                LOGGER.warning("Gửi cảnh báo Zalo Webhook thất bại: %s", err)
        try:
            hub.broadcast(text)
        except Exception as err:
            LOGGER.warning("Gửi cảnh báo cho người dùng đã liên kết thất bại: %s", err)

    threading.Thread(target=_worker, daemon=True).start()
    return True
