"""Cảnh báo cá nhân hóa theo độ tuổi (18-60), phân loại UV/PM2.5 và gửi cảnh báo Telegram/Zalo."""
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import threading
import urllib.request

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


STANDARD_GROUP = "chung"
SENSITIVE_GROUPS = ("duoi-18", "51-60", "tren-60")
GROUP_LABELS = {
    STANDARD_GROUP: "chung",
    "duoi-18": "dưới 18",
    "18-35": "18–35",
    "36-50": "36–50",
    "51-60": "51–60",
    "tren-60": "trên 60",
}
HEAT_THRESHOLDS = {
    STANDARD_GROUP: (32.0, 38.0),
    "18-35": (32.0, 38.0),
    "36-50": (31.5, 37.0),
    # Nhóm nhạy cảm: cảnh báo sớm hơn 1,5–2 °C.
    "51-60": (30.5, 36.0),
    "duoi-18": (30.5, 36.0),
    "tren-60": (30.5, 36.0),
}
_UV_ORDER = ("low", "moderate", "high", "very_high", "extreme")
_UV_SAMPLE = {"low": 1, "moderate": 4, "high": 7, "very_high": 9, "extreme": 12}


def age_group_for(age):
    """Xếp nhóm tuổi. Không có tuổi (tắt chế độ theo tuổi) -> nhóm 'chung' (ngưỡng chuẩn).

    App hướng tới người 18–60 tuổi; tuổi ngoài khoảng này được xếp nhóm nhạy cảm
    thay vì âm thầm làm tròn về 18 hoặc 60.
    """
    if age in (None, ""):
        return STANDARD_GROUP, None
    try:
        age_val = int(float(age))
    except (TypeError, ValueError):
        return STANDARD_GROUP, None
    if age_val < 1 or age_val > 120:
        return STANDARD_GROUP, None
    if age_val < 18:
        return "duoi-18", age_val
    if age_val <= 35:
        return "18-35", age_val
    if age_val <= 50:
        return "36-50", age_val
    if age_val <= 60:
        return "51-60", age_val
    return "tren-60", age_val


def personalize_advisory(heat_index=None, uv_index=None, pm2_5=None, rain_mm=None, rain_probability=None, age=None):
    """Cảnh báo & khuyến nghị sức khỏe, cá nhân hóa theo độ tuổi (18–60) khi có tuổi."""
    group, normalized_age = age_group_for(age)
    caution_th, danger_th = HEAT_THRESHOLDS[group]
    sensitive = group in SENSITIVE_GROUPS
    group_label = GROUP_LABELS[group]
    who = f"nhóm {group_label} tuổi" if group != STANDARD_GROUP else ""

    recommendations = []
    overall_level = "normal"

    if group in ("duoi-18", "tren-60"):
        recommendations.append(
            f"Nhóm {group_label} tuổi nằm ngoài độ tuổi 18–60 app hướng tới: "
            "đây là nhóm nhạy cảm nên áp dụng khuyến cáo nghiêm ngặt hơn."
        )

    # UV (trọng tâm): luôn có 1 dòng UV đứng đầu, kể cả khi UV thấp.
    # Giữ thang WHO cho mọi người; nhóm nhạy cảm nhận khuyến cáo sớm hơn 1 bậc.
    uv_info = classify_uv(uv_index)
    uv_level = uv_info["level"]
    if uv_level == "low":
        target = f" cho {who}" if who else ""
        recommendations.append(
            f"{uv_info['label']} ({float(uv_index):.1f}): an toàn{target}, chưa cần che chắn đặc biệt."
        )
    elif uv_info["advice"] and uv_level in _UV_ORDER[1:]:
        advice = uv_info["advice"]
        if sensitive:
            next_level = _UV_ORDER[min(_UV_ORDER.index(uv_level) + 1, len(_UV_ORDER) - 1)]
            advice = classify_uv(_UV_SAMPLE[next_level])["advice"]
            if group in ("51-60", "tren-60"):
                advice += " Đeo kính chống tia UV (UV400) để bảo vệ mắt."
            elif group == "duoi-18":
                advice += " Da người trẻ dễ bỏng nắng, nên thoa lại kem chống nắng sau 2 giờ."
            advice += f" (Khuyến cáo sớm hơn 1 bậc cho {who}.)"
        recommendations.append(f"{uv_info['label']} ({float(uv_index):.1f}): {advice}")
        uv_caution = ("high", "very_high", "extreme") if sensitive else ("very_high", "extreme")
        if uv_level in uv_caution:
            overall_level = "caution"

    if heat_index is not None:
        hi = float(heat_index)
        if hi >= danger_th:
            overall_level = "danger"
            if sensitive:
                recommendations.append(
                    f"Nguy cơ sốc nhiệt cao cho {who} (HI {hi:.1f} °C ≥ {danger_th:.0f} °C): "
                    "tránh di chuyển ngoài trời, nghỉ nơi thoáng mát và bù điện giải ngay."
                )
            elif group == "36-50":
                recommendations.append(
                    f"Nóng bức nguy hiểm cho {who} (HI {hi:.1f} °C): "
                    "hạn chế chạy xe máy đường dài, nghỉ mỗi 20–30 phút và uống đủ nước."
                )
            else:
                recommendations.append(
                    f"Nóng bức cực kỳ nguy hiểm (HI {hi:.1f} °C): tránh phơi nắng lâu, uống nước đều đặn và chọn tuyến đường mát."
                )
        elif hi >= caution_th:
            overall_level = "caution"
            if sensitive:
                recommendations.append(
                    f"Cảnh báo nóng sớm cho {who} (HI {hi:.1f} °C): "
                    "mang theo nước uống, mặc áo thoáng khí và tránh dừng lâu dưới nắng."
                )
            else:
                recommendations.append(
                    f"Trời nóng bức (HI {hi:.1f} °C): uống đủ nước, mặc đồ chống nắng khi đi xe máy."
                )
        else:
            recommendations.append(
                f"Mức nhiệt an toàn cho {who} (HI {hi:.1f} °C)." if who
                else f"Mức nhiệt an toàn (HI {hi:.1f} °C)."
            )

    pm_info = classify_pm25(pm2_5)
    if pm_info["advice"] and pm_info["level"] in ("moderate", "sensitive", "unhealthy", "hazardous"):
        recommendations.append(f"{pm_info['label']} ({float(pm2_5):.1f} µg/m³): {pm_info['advice']}")
        if pm_info["level"] in ("unhealthy", "hazardous") and overall_level == "normal":
            overall_level = "caution"

    is_raining = (rain_mm is not None and float(rain_mm) > 0.1) or (
        rain_probability is not None and float(rain_probability) >= 60
    )
    if is_raining:
        recommendations.append("Có mưa hoặc nguy cơ mưa cao: chuẩn bị áo mưa và giảm tốc độ khi đi xe máy.")

    return {
        "age": normalized_age,
        "age_group": group,
        "age_group_label": group_label,
        "age_mode": group != STANDARD_GROUP,
        "age_range": "18-60",
        "heat_thresholds": {"caution": caution_th, "danger": danger_th},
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
    pm25 = reading.get("pm2_5")
    rain = reading.get("rain_detected")
    parts = [
        f"⚠️ CẢNH BÁO HEATWATCH [{device_id}]",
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
    pm25 = reading.get("pm2_5")
    if hi is not None and float(hi) >= 38.0:
        return True
    if uv is not None and float(uv) >= 8.0:
        return True
    if pm25 is not None and float(pm25) >= 55.5:
        return True
    return False


def dispatch_alert_async(device_id, reading):
    """Gửi cảnh báo qua Telegram và/hoặc Zalo Webhook chạy nền (có cooldown chống spam)."""
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    zalo_webhook = os.getenv("ZALO_WEBHOOK_URL", "").strip()
    if not ((tg_token and tg_chat) or zalo_webhook):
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

    threading.Thread(target=_worker, daemon=True).start()
    return True
