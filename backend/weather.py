"""Station-only current weather & environment endpoints (no Open-Meteo dependency)."""
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request

try:
    from .rain_routes import RouteError, coordinate, distance, number, route_error
    from .alerts_notifier import classify_pm25, dust_calibrated, health_advisory
    from .station_names import display_name as station_display_name
    from .ml.ml_service import calculate_heat_index
except ImportError:
    from rain_routes import RouteError, coordinate, distance, number, route_error
    from alerts_notifier import classify_pm25, dust_calibrated, health_advisory
    from station_names import display_name as station_display_name
    from ml.ml_service import calculate_heat_index

weather_api = Blueprint("weather", __name__)
weather_api.register_error_handler(RouteError, route_error)
SENSOR_RADIUS_KM = 5.0
SENSOR_MAX_AGE_SECONDS = 3600


def optional_number(value, minimum, maximum):
    try:
        return number(value, minimum, maximum)
    except (ValueError, TypeError, OverflowError):
        return None


def nearby_station_reading(latitude, longitude, max_radius_km=SENSOR_RADIUS_KM):
    """Tìm trạm đo ESP32 đang hoạt động gần nhất và trả về số đo thực tế từ cảm biến."""
    loaders = current_app.extensions.get("route_heat")
    if not loaders:
        return None
    try:
        stations = loaders[0]()
    except Exception:
        return None
    now = datetime.now(timezone.utc)
    best = None
    for station in stations:
        reading = station.get("latest") or {}
        lat, lon = station.get("latitude"), station.get("longitude")
        if not station.get("enabled") or not station.get("is_online") or lat is None or lon is None:
            continue
        if reading.get("temperature") is None and reading.get("humidity") is None:
            continue
        try:
            measured = datetime.fromisoformat(reading["created_at"])
        except (KeyError, TypeError, ValueError):
            continue
        if measured.tzinfo is None or not 0 <= (now - measured).total_seconds() <= SENSOR_MAX_AGE_SECONDS:
            continue
        km = distance((latitude, longitude), (lat, lon))
        if km <= max_radius_km and (best is None or km < best["distance_km"]):
            best = {
                "station_id": station["device_id"],
                "station_name": station_display_name(station.get("name"), station["device_id"]),
                "distance_km": round(km, 2),
                "measured_at": reading["created_at"],
                "temperature": optional_number(reading.get("temperature"), -50, 80),
                "humidity": optional_number(reading.get("humidity"), 0, 100),
                "heat_index": optional_number(reading.get("heat_index"), -50, 90),
                "rain_detected": reading.get("rain_detected"),
                "dust_ug_m3": optional_number(reading.get("dust_ug_m3"), 0, 2000),
            }
    return best


def nearby_sensor(latitude, longitude):
    """Số đo mưa/bụi mới nhất của trạm ESP32 gần nhất (nếu có), không bao giờ ném lỗi."""
    station = nearby_station_reading(latitude, longitude, max_radius_km=2.0)
    if not station or (station.get("rain_detected") is None and station.get("dust_ug_m3") is None):
        return None
    return {
        "station_id": station["station_id"],
        "station_name": station["station_name"],
        "distance_km": station["distance_km"],
        "measured_at": station["measured_at"],
        "rain_detected": station.get("rain_detected"),
        "dust_ug_m3": station.get("dust_ug_m3"),
    }


@weather_api.get("/api/weather")
def weather():
    """Trả về điều kiện hiện tại trực tiếp từ trạm đo IoT gần nhất (không dùng Open-Meteo)."""
    latitude, longitude = coordinate(request.args.get("point", ""))
    station = nearby_station_reading(latitude, longitude)
    if not station:
        raise RouteError("Chưa có trạm đo IoT đang hoạt động gần vị trí này.", 503, "weather_unavailable")
    rain = station.get("rain_detected")
    current = {
        "time": station["measured_at"],
        "temperature": station["temperature"],
        "humidity": station["humidity"],
        "rain_probability": None,
        "rain_mm": None,
        "icon": "rain" if rain else "clear",
        "description": "Trạm ghi nhận có mưa" if rain else f"Đo tại {station['station_name']}",
    }
    payload = {"source": "ESP32", "current": current}
    if request.args.get("current_only") != "1":
        payload["hourly"] = []
    return jsonify(payload)


@weather_api.get("/api/environment")
def environment():
    """Trả về dữ liệu môi trường và khuyến nghị sức khỏe thuần từ cảm biến trạm đo IoT."""
    latitude, longitude = coordinate(request.args.get("point", ""))
    heat_index_override = optional_number(request.args.get("heat_index"), -20, 80)
    station = nearby_station_reading(latitude, longitude)
    sensor = nearby_sensor(latitude, longitude)
    temp = station["temperature"] if station else None
    hum = station["humidity"] if station else None
    hi = heat_index_override
    if hi is None and station:
        hi = station.get("heat_index")
    if hi is None and temp is not None and hum is not None:
        hi = calculate_heat_index(float(temp), float(hum))
    sensor_rain = sensor["rain_detected"] if sensor else None
    pm2_5 = sensor["dust_ug_m3"] if sensor else None

    advisory = health_advisory(
        heat_index=hi,
        pm2_5=pm2_5,
        rain_mm=None,
        rain_probability=None,
        rain_detected=sensor_rain,
    )
    return jsonify({
        "source": "ESP32",
        "time": station["measured_at"] if station else None,
        "temperature": temp,
        "humidity": hum,
        "heat_index": hi,
        "rain_mm": None,
        "rain_probability": None,
        "is_raining": advisory["is_raining"],
        "pm2_5": pm2_5,
        # Cảm biến bụi chưa hiệu chuẩn: pm2_5 chỉ để tham khảo, air_quality không xếp loại.
        "dust_calibrated": dust_calibrated(),
        "pm10": None,
        "us_aqi": None,
        "air_quality": classify_pm25(pm2_5),
        "advisory": advisory,
        "rain_source": "esp32" if sensor_rain is not None else "none",
        "sensor": sensor,
    })
