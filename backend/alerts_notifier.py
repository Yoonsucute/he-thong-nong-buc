"""Cảnh báo sức khỏe chung (UV, nóng bức, PM2.5, mưa) và gửi cảnh báo Telegram/Zalo."""
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import threading
import urllib.request

try:
    from .notify_links import hub as notify_hub
    from .station_names import station_label
except ImportError:
    from notify_links import hub as notify_hub
    from station_names import station_label

LOCAL_TZ = timezone(timedelta(hours=7))
LOGGER = logging.getLogger("heatwatch.alerts")

_cooldown_lock = threading.Lock()
_last_sent = {}


def classify_uv(uv_index):
    if uv_index is None:
        return {"level": "unknown", "label": "Chưa có dữ liệu UV", "advice": None}
    val = float(uv_index)
    if val < 3:
        return {"level": "low", "label": "UV Thấp", "advice": "Tia UV ở mức an toàn."}
    if val < 6:
        return {"level": "moderate", "label": "UV Trung bình", "advice": "Nên đeo kính râm, đội mũ khi đi xe máy."}
    if val < 8:
        return {"level": "high", "label": "UV Cao", "advice": "Mặc áo chống nắng, thoa kem chống nắng SPF 30+."}
    if val < 11:
        return {"level": "very_high", "label": "UV Rất cao", "advice": "Hạn chế phơi nắng 10h–15h, che chắn kỹ toàn thân."}
    return {"level": "extreme", "label": "UV Cực kỳ nguy hiểm", "advice": "Tránh ra ngoài trời nắng gắt; nguy cơ bỏng nắng rất nhanh."}


def classify_pm25(pm2_5):
    if pm2_5 is None:
        return {"level": "unknown", "label": "Chưa có dữ liệu bụi mịn", "advice": None}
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


# Ngưỡng chỉ số nóng bức (HI) áp dụng chung cho mọi người.
HEAT_CAUTION = 32.0
HEAT_DANGER = 38.0
# Mức UV bắt đầu bật cảnh báo (thang WHO, giống nhau cho mọi người).
UV_CAUTION_LEVELS = ("very_high", "extreme")


def health_advisory(heat_index=None, uv_index=None, pm2_5=None, rain_mm=None, rain_probability=None,
                    rain_detected=None):
    """Cảnh báo & khuyến nghị sức khỏe chung cho tất cả mọi người (không phân theo tuổi)."""
    recommendations = []
    overall_level = "normal"

    # UV (trọng tâm): luôn có 1 dòng UV đứng đầu, kể cả khi UV thấp.
    uv_info = classify_uv(uv_index)
    uv_level = uv_info["level"]
    if uv_level == "low":
        recommendations.append(
            f"{uv_info['label']} ({float(uv_index):.1f}): an toàn, chưa cần che chắn đặc biệt."
        )
    elif uv_info["advice"] and uv_level != "unknown":
        recommendations.append(f"{uv_info['label']} ({float(uv_index):.1f}): {uv_info['advice']}")
        if uv_level in UV_CAUTION_LEVELS:
            overall_level = "caution"

    if heat_index is not None:
        hi = float(heat_index)
        if hi >= HEAT_DANGER:
            overall_level = "danger"
            recommendations.append(
                f"Nóng bức cực kỳ nguy hiểm (HI {hi:.1f} °C): tránh phơi nắng lâu, uống nước đều đặn và chọn tuyến đường mát."
            )
        elif hi >= HEAT_CAUTION:
            overall_level = "caution"
            recommendations.append(
                f"Trời nóng bức (HI {hi:.1f} °C): uống đủ nước, mặc đồ chống nắng khi đi xe máy."
            )
        else:
            recommendations.append(f"Mức nhiệt an toàn (HI {hi:.1f} °C).")

    pm_info = classify_pm25(pm2_5)
    if pm_info["advice"] and pm_info["level"] in ("moderate", "sensitive", "unhealthy", "hazardous"):
        recommendations.append(f"{pm_info['label']} ({float(pm2_5):.1f} µg/m³): {pm_info['advice']}")
        if pm_info["level"] in ("unhealthy", "hazardous") and overall_level == "normal":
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
        "heat_thresholds": {"caution": HEAT_CAUTION, "danger": HEAT_DANGER},
        "overall_level": overall_level,
        "uv": uv_info,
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


def build_alert_message(device_id, reading):
    hi = reading.get("heat_index")
    temp = reading.get("temperature")
    hum = reading.get("humidity")
    uv = reading.get("uv_index")
    pm25 = reading.get("pm2_5") if reading.get("pm2_5") is not None else reading.get("dust_ug_m3")
    rain = reading.get("rain_detected")
    parts = [
        f"⚠️ CẢNH BÁO HEATWATCH [{station_label(device_id)}]",
        f"• Chỉ số nóng bức (HI): {hi} °C (Nhiệt độ: {temp} °C | Độ ẩm: {hum}%)",
    ]
    if uv is not None:
        parts.append(f"• Chỉ số UV: {uv} ({classify_uv(uv)['label']})")
    if pm25 is not None:
        parts.append(f"• Bụi mịn PM2.5: {pm25} µg/m³ ({classify_pm25(pm25)['label']})")
    if rain:
        parts.append("• Trạng thái mưa: Phát hiện có mưa tại trạm")
    parts.append(f"• Thời gian: {datetime.now(LOCAL_TZ).strftime('%H:%M %d/%m/%Y')}")
    return "\n".join(parts)


def should_trigger_alert(reading):
    hi = reading.get("heat_index")
    uv = reading.get("uv_index")
    pm25 = reading.get("pm2_5") if reading.get("pm2_5") is not None else reading.get("dust_ug_m3")
    if hi is not None and float(hi) >= 38.0:
        return True
    if uv is not None and float(uv) >= 8.0:
        return True
    if pm25 is not None and float(pm25) >= 55.5:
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
