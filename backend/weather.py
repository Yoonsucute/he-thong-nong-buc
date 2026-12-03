"""Current model conditions and hourly forecasts for a HeatWatch location."""
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request

try:
    from .rain_routes import RouteError, coordinate, distance, http_json, number, route_error
    from .alerts_notifier import classify_pm25, classify_uv, health_advisory
    from .ml.ml_service import calculate_heat_index
except ImportError:
    from rain_routes import RouteError, coordinate, distance, http_json, number, route_error
    from alerts_notifier import classify_pm25, classify_uv, health_advisory
    from ml.ml_service import calculate_heat_index

weather_api = Blueprint("weather", __name__)
weather_api.register_error_handler(RouteError, route_error)
FIELDS = "temperature_2m,relative_humidity_2m,weather_code,is_day,uv_index,rain"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
# Trạm ESP32 được dùng thay Open-Meteo khi ở gần và vừa gửi số đo.
SENSOR_RADIUS_KM = 2.0
SENSOR_MAX_AGE_SECONDS = 600
CONDITIONS = {
    0: ("clear", "Trời quang"), 1: ("partly-cloudy", "Ít mây"),
    2: ("partly-cloudy", "Mây rải rác"), 3: ("cloudy", "Nhiều mây"),
    45: ("fog", "Sương mù"), 48: ("fog", "Sương mù đóng băng"),
    51: ("rain", "Mưa phùn nhẹ"), 53: ("rain", "Mưa phùn"),
    55: ("rain", "Mưa phùn dày"), 56: ("rain", "Mưa phùn đóng băng"),
    57: ("rain", "Mưa phùn đóng băng nặng"), 61: ("rain", "Mưa nhẹ"),
    63: ("rain", "Có mưa"), 65: ("rain", "Mưa lớn"),
    66: ("rain", "Mưa đóng băng nhẹ"), 67: ("rain", "Mưa đóng băng nặng"),
    71: ("snow", "Tuyết nhẹ"), 73: ("snow", "Có tuyết"),
    75: ("snow", "Tuyết dày"), 77: ("snow", "Hạt tuyết"),
    80: ("rain", "Mưa rào nhẹ"), 81: ("rain", "Mưa rào"),
    82: ("rain", "Mưa rào mạnh"), 85: ("snow", "Mưa tuyết nhẹ"),
    86: ("snow", "Mưa tuyết mạnh"), 95: ("storm", "Dông"),
    96: ("storm", "Dông kèm mưa đá nhẹ"), 97: ("storm", "Dông mạnh"),
    99: ("storm", "Dông kèm mưa đá lớn"),
}


def optional_number(value, minimum, maximum):
    try:
        return number(value, minimum, maximum)
    except (ValueError, TypeError, OverflowError):
        return None


def weather_row(time, fields, zone):
    icon, description = CONDITIONS.get(
        optional_number(fields.get("weather_code"), 0, 99),
        ("unknown", "Chưa rõ trạng thái trời"),
    )
    if optional_number(fields.get("is_day"), 0, 1) == 0:
        icon = {"clear": "night", "partly-cloudy": "partly-cloudy-night"}.get(icon, icon)
    return {
        "time": datetime.fromtimestamp(time, zone).isoformat(timespec="minutes"),
        "temperature": optional_number(fields.get("temperature_2m"), -100, 80),
        "humidity": optional_number(fields.get("relative_humidity_2m"), 0, 100),
        "rain_probability": optional_number(fields.get("precipitation_probability"), 0, 100),
        "rain_mm": optional_number(fields.get("rain"), 0, 500),
        "uv_index": optional_number(fields.get("uv_index"), 0, 20),
        "icon": icon,
        "description": description,
    }


def normalize_weather(data):
    current, hours = data["current"], data["hourly"]
    if not isinstance(hours["time"], list):
        raise ValueError("hourly timestamps must be an array")
    zone = timezone(timedelta(seconds=number(data["utc_offset_seconds"], -14 * 3600, 14 * 3600)))
    now = number(current["time"], 0, 4_102_444_800)
    rows = []
    for index, stamp in enumerate(hours["time"]):
        time = optional_number(stamp, 0, 4_102_444_800)
        if time is None or not now < time <= now + 12 * 3600:
            continue
        fields = {
            field: values[index] for field, values in hours.items()
            if field != "time" and isinstance(values, list) and index < len(values)
        }
        rows.append((time, weather_row(time, fields, zone)))
    rows.sort(key=lambda item: item[0])
    conditions = weather_row(now, current, zone)
    # Open-Meteo hourly probability is for the hour ending at its timestamp.
    if rows and rows[0][0] <= now + 3600:
        conditions["rain_probability"] = rows[0][1]["rain_probability"]
        conditions["rain_until"] = rows[0][1]["time"]
    return {"source": "Open-Meteo", "current": conditions, "hourly": [row for _, row in rows]}


@weather_api.get("/api/weather")
def weather():
    latitude, longitude = coordinate(request.args.get("point", ""))
    current_only = request.args.get("current_only") == "1"
    try:
        data = http_json(current_app.config["OPEN_METEO_URL"], params={
            "latitude": f"{latitude:.2f}", "longitude": f"{longitude:.2f}",
            "current": FIELDS,
            "hourly": "precipitation_probability" if current_only else f"{FIELDS},precipitation_probability",
            "timeformat": "unixtime", "timezone": "auto", "forecast_hours": 2 if current_only else 13,
        }, provider="conditions", ttl=600)
        result = normalize_weather(data)
        if current_only:
            del result["hourly"]
        return jsonify(result)
    except RouteError:
        raise RouteError("Open-Meteo tạm thời không phản hồi. Vui lòng thử lại.", 503, "weather_unavailable") from None
    except (AttributeError, KeyError, TypeError, ValueError, OSError, OverflowError):
        raise RouteError("Open-Meteo trả về dữ liệu thời tiết không hợp lệ.", 502, "weather_invalid") from None


def nearby_sensor(latitude, longitude):
    """Số đo UV/mưa/bụi mới nhất của trạm ESP32 gần nhất (nếu có), không bao giờ ném lỗi."""
    loaders = current_app.extensions.get("route_heat")
    if not loaders:
        return None
    try:
        stations = loaders[0]()
    except Exception:  # MySQL tắt: vẫn trả dữ liệu Open-Meteo.
        return None
    now = datetime.now(timezone.utc)
    best = None
    for station in stations:
        reading = station.get("latest") or {}
        lat, lon = station.get("latitude"), station.get("longitude")
        if not station.get("enabled") or not station.get("is_online") or lat is None or lon is None:
            continue
        if all(reading.get(key) is None for key in ("uv_index", "rain_detected", "dust_ug_m3")):
            continue
        try:
            measured = datetime.fromisoformat(reading["created_at"])
        except (KeyError, TypeError, ValueError):
            continue
        if measured.tzinfo is None or not 0 <= (now - measured).total_seconds() <= SENSOR_MAX_AGE_SECONDS:
            continue
        km = distance((latitude, longitude), (lat, lon))
        if km <= SENSOR_RADIUS_KM and (best is None or km < best["distance_km"]):
            best = {"station_id": station["device_id"], "station_name": station.get("name"),
                    "distance_km": round(km, 2), "measured_at": reading["created_at"],
                    "uv_index": reading.get("uv_index"), "rain_detected": reading.get("rain_detected"),
                    "dust_ug_m3": reading.get("dust_ug_m3")}
    return best


@weather_api.get("/api/environment")
def environment():
    """Trả về UV, mưa, bụi mịn PM2.5/PM10 và cảnh báo sức khỏe chung cho mọi người."""
    latitude, longitude = coordinate(request.args.get("point", ""))
    heat_index_override = optional_number(request.args.get("heat_index"), -20, 80)

    try:
        weather_data = http_json(current_app.config["OPEN_METEO_URL"], params={
            "latitude": f"{latitude:.2f}", "longitude": f"{longitude:.2f}",
            "current": FIELDS,
            "hourly": "precipitation_probability",
            "timeformat": "unixtime", "timezone": "auto", "forecast_hours": 2,
        }, provider="conditions", ttl=600)
        normalized = normalize_weather(weather_data)
        current = normalized["current"]
    except RouteError:
        raise RouteError("Open-Meteo tạm thời không phản hồi. Vui lòng thử lại.", 503, "weather_unavailable") from None
    except (AttributeError, KeyError, TypeError, ValueError, OSError, OverflowError):
        raise RouteError("Open-Meteo trả về dữ liệu môi trường không hợp lệ.", 502, "weather_invalid") from None

    pm2_5 = pm10 = us_aqi = None
    uv_from_aq = None
    try:
        aq_url = current_app.config.get("OPEN_METEO_AQ_URL", AIR_QUALITY_URL)
        aq_data = http_json(aq_url, params={
            "latitude": f"{latitude:.2f}", "longitude": f"{longitude:.2f}",
            "current": "pm2_5,pm10,us_aqi,uv_index",
            "timezone": "auto",
        }, provider="air_quality", ttl=900)
        aq_cur = aq_data.get("current") if isinstance(aq_data, dict) else {}
        if isinstance(aq_cur, dict):
            pm2_5 = optional_number(aq_cur.get("pm2_5"), 0, 1000)
            pm10 = optional_number(aq_cur.get("pm10"), 0, 2000)
            us_aqi = optional_number(aq_cur.get("us_aqi"), 0, 500)
            uv_from_aq = optional_number(aq_cur.get("uv_index"), 0, 20)
    except (RouteError, AttributeError, KeyError, TypeError, ValueError, OSError):
        pass

    uv_index = current.get("uv_index") if current.get("uv_index") is not None else uv_from_aq
    sensor = nearby_sensor(latitude, longitude)
    uv_source = rain_source = "open_meteo"
    if sensor and sensor["uv_index"] is not None:
        uv_index, uv_source = sensor["uv_index"], "esp32"
    sensor_rain = sensor["rain_detected"] if sensor else None
    if sensor_rain is not None:
        rain_source = "esp32"
    temp = current.get("temperature")
    hum = current.get("humidity")
    hi = heat_index_override
    if hi is None and temp is not None and hum is not None:
        hi = calculate_heat_index(float(temp), float(hum))

    advisory = health_advisory(
        heat_index=hi,
        uv_index=uv_index,
        pm2_5=pm2_5,
        rain_mm=current.get("rain_mm"),
        rain_probability=current.get("rain_probability"),
        rain_detected=sensor_rain,
    )
    return jsonify({
        "source": "Open-Meteo",
        "time": current.get("time"),
        "temperature": temp,
        "humidity": hum,
        "heat_index": hi,
        "rain_mm": current.get("rain_mm"),
        "rain_probability": current.get("rain_probability"),
        "is_raining": advisory["is_raining"],
        "uv_index": uv_index,
        "uv": classify_uv(uv_index),
        "pm2_5": pm2_5,
        "pm10": pm10,
        "us_aqi": us_aqi,
        "air_quality": classify_pm25(pm2_5),
        "advisory": advisory,
        "uv_source": uv_source,
        "rain_source": rain_source,
        "sensor": sensor,
    })
