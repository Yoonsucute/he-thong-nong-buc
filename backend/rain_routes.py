"""Public, read-only route planning with Valhalla and hourly Open-Meteo rain.

Weather is sampled along timed geometry, never inferred from HeatWatch sensors
or the heat-index LSTM. Missing forecasts remain unknown, not dry.
"""
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
import contextlib
import contextvars
import copy
import json
import math
import os
import queue
import socket
import threading
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Blueprint, current_app, jsonify, request
from pymysql import MySQLError

try:
    from .navigation_text import steps_from_maneuvers
    from .route_heat import heat_exposure, heat_risk, modeled_heat, observed_heat, station_candidates
except ImportError:
    from navigation_text import steps_from_maneuvers
    from route_heat import heat_exposure, heat_risk, modeled_heat, observed_heat, station_candidates

bp = Blueprint("rain_routes", __name__)
VIETNAM_TZ = timezone(timedelta(hours=7))
MAX_DEPARTURE_HOURS = 5
# Mỗi lần gọi dịch vụ ngoài (Open-Meteo, Valhalla, geocoder) chờ tối đa HTTP_TIMEOUT giây; GET lỗi mạng thì thử lại.
HTTP_TIMEOUT = 12
# Mạng ra nước ngoài chập chờn (08/12: ~1/3 kết nối mới kẹt ở bắt tay TLS 15–20 giây):
# gửi tối đa HTTP_ATTEMPTS lần, cách nhau HEDGE_AFTER giây, lấy lần về trước.
HTTP_ATTEMPTS = 4
# Một lần tìm đường gọi Open-Meteo và Valhalla vài lần; cộng lại không được quá
# ROUTE_BUDGET_SECONDS để app (chờ 80 giây) luôn nhận được câu trả lời.
ROUTE_BUDGET_SECONDS = 55
# Đã có một tuyến mà thời gian còn ít hơn mức này thì thôi tìm tuyến thay thế,
# để dành cho dự báo mưa (mạng chập chờn có thể cần vài lần gửi lại).
WEATHER_RESERVE_SECONDS = 25
# Nominatim/Valhalla công cộng yêu cầu tối đa 1 lần/giây: chỉ các dịch vụ này
# phải xếp hàng. Dịch vụ khác gọi song song, không chờ nhau.
PACED_PROVIDERS = ("geocoder", "valhalla")
HEDGE_AFTER = 4
_deadline = contextvars.ContextVar("route_deadline", default=None)
_cache = OrderedDict()
_cache_lock = threading.Lock()
_provider_locks = {
    name: threading.Lock()
    for name in ("valhalla", "geocoder", "weather", "conditions", "air_quality", "imputation")
}
_last_request = {}
_capacity = threading.BoundedSemaphore(2)


def _provider_lock(provider):
    lock = _provider_locks.get(provider)
    if lock is not None:
        return lock
    with _cache_lock:
        return _provider_locks.setdefault(provider, threading.Lock())


class RouteError(Exception):
    def __init__(self, message, status=400, code="invalid_route_request"):
        self.message, self.status, self.code = message, status, code


@bp.errorhandler(RouteError)
def route_error(error):
    return jsonify(error=error.message, code=error.code), error.status


def utc_now():
    return datetime.now(timezone.utc)


def number(value, minimum, maximum):
    if isinstance(value, bool) or value is None:
        raise ValueError("invalid number")
    result = float(value)
    if not math.isfinite(result) or not minimum <= result <= maximum:
        raise ValueError("number outside bounds")
    return result


def coordinate(value):
    try:
        parts = value.split(",") if isinstance(value, str) else value
        if len(parts) != 2:
            raise ValueError("coordinate pair required")
        return [number(parts[0], -90, 90), number(parts[1], -180, 180)]
    except (ValueError, TypeError, OverflowError):
        raise RouteError("Tọa độ cần có dạng vĩ độ, kinh độ và nằm trong phạm vi hợp lệ.") from None


def departure_time(value, now=None):
    now = now or utc_now()
    if value in (None, "", "now"):
        return now.replace(microsecond=0)
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            result = result.replace(tzinfo=VIETNAM_TZ)
        result = result.astimezone(timezone.utc)
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise RouteError("Giờ khởi hành không hợp lệ.") from None
    # Mô hình LSTM chỉ dự báo 5 giờ tới: ngoài khoảng đó không đánh giá được mưa, nóng trên tuyến.
    if result < now - timedelta(minutes=1) or result > now + timedelta(hours=MAX_DEPARTURE_HOURS, minutes=1):
        raise RouteError(f"Chọn giờ khởi hành trong vòng {MAX_DEPARTURE_HOURS} giờ tới (dự báo LSTM chỉ có {MAX_DEPARTURE_HOURS} giờ).")
    return result


def distance(a, b):
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dlat, dlon = lat2 - lat1, math.radians(b[1] - a[1])
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * math.asin(min(1, math.sqrt(value)))


def _cached(key, ttl):
    with _cache_lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < ttl:
            _cache.move_to_end(key)
            return copy.deepcopy(cached[1])
    return None


def _download(url, body, headers, provider, left, attempts):
    """Tải về; GET được gửi thêm (tối đa `attempts` lần) khi lần trước lỗi hoặc chậm."""
    answers = queue.Queue()

    def launch():
        remaining = left()
        if remaining is not None and remaining < 1:
            return False
        timeout = HTTP_TIMEOUT if remaining is None else min(HTTP_TIMEOUT, remaining)
        _last_request[provider] = time.monotonic()

        def fetch():
            try:
                with urlopen(Request(url, data=body, headers=headers), timeout=timeout) as response:
                    answers.put((True, response.read(8_000_001)))
            except Exception as error:  # chuyển về luồng chính để xử lý như cũ
                answers.put((False, error))

        if attempts == 1:
            fetch()
        else:
            threading.Thread(target=fetch, daemon=True).start()
        return True

    if not launch():
        raise socket.timeout("route deadline reached")
    launched, running = 1, 1
    while True:
        try:
            ok, value = answers.get(timeout=HEDGE_AFTER if launched < attempts else None)
        except queue.Empty:  # lần trước còn treo: gửi thêm một lần song song
            if launch():
                launched, running = launched + 1, running + 1
            else:
                launched = attempts
            continue
        running -= 1
        if ok:
            return value
        if isinstance(value, HTTPError):
            raise value
        if launched < attempts and launch():
            launched, running = launched + 1, running + 1
        elif running == 0:
            raise value


def http_json(url, *, params=None, payload=None, provider, ttl=300):
    """Bounded cache; Nominatim/Valhalla paced to 1 request/second.

    Inside find_routes every call also respects the route's deadline, so a slow
    upstream turns into a warning or an error, never an app-side timeout.
    """
    if params:
        url += "?" + urlencode(params)
    body = json.dumps(payload, sort_keys=True).encode() if payload is not None else None
    key = (url, body)
    asked = time.monotonic()
    data = _cached(key, ttl)
    if data is not None:
        return data
    deadline = _deadline.get()

    def left():
        return None if deadline is None else deadline - time.monotonic()

    paced = provider in PACED_PROVIDERS
    lock = _provider_lock(provider)
    if paced and not lock.acquire(timeout=-1 if deadline is None else max(0.0, left())):
        raise RouteError("Dịch vụ tìm đường đang bận. Vui lòng thử lại.", 503, f"{provider}_busy")
    try:
        if paced:
            data = _cached(key, ttl)  # một yêu cầu khác vừa lấy xong
            if data is not None:
                return data
            time.sleep(max(0, 1.05 - (time.monotonic() - _last_request.get(provider, -100))))
        headers = {"User-Agent": current_app.config["ROUTING_USER_AGENT"], "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        try:
            # Tra tuyến Valhalla gửi lại cũng không sao (chỉ đọc), như GET.
            again = body is None or provider == "valhalla"
            raw = _download(url, body, headers, provider, left, HTTP_ATTEMPTS if again else 1)
            if len(raw) > 8_000_000:
                raise ValueError("upstream response too large")
            data = json.loads(raw)
        except HTTPError as error:
            if provider == "valhalla" and error.code in (400, 404):
                raise RouteError("Không tìm được tuyến phù hợp với phương tiện và hai điểm đã chọn.", 422, "route_not_found") from None
            raise RouteError("Dịch vụ tìm đường hoặc thời tiết tạm thời không phản hồi. Vui lòng thử lại.", 503, f"{provider}_unavailable") from None
        except (URLError, OSError, socket.timeout, ValueError):
            raise RouteError("Không kết nối được dịch vụ tìm đường hoặc thời tiết. Vui lòng thử lại.", 503, f"{provider}_unavailable") from None
        finally:
            took = time.monotonic() - asked
            if took > 5:
                current_app.logger.warning("Gọi %s mất %.1f giây", provider, took)
    finally:
        if paced:
            lock.release()
    with _cache_lock:
        _cache[key] = (time.monotonic(), data)
        _cache.move_to_end(key)
        while len(_cache) > 128:
            _cache.popitem(last=False)
    return copy.deepcopy(data)


def decode_shape(encoded):
    """Valhalla native shape is a polyline with six decimal places."""
    if not isinstance(encoded, str) or len(encoded) > 1_000_000:
        raise ValueError("invalid shape")
    result, offset, lat, lon = [], 0, 0, 0
    while offset < len(encoded):
        values = []
        for _ in range(2):
            value, shift = 0, 0
            while True:
                if offset >= len(encoded) or shift > 30:
                    raise ValueError("truncated shape")
                byte = ord(encoded[offset]) - 63
                offset += 1
                if not 0 <= byte <= 63:
                    raise ValueError("invalid shape byte")
                value |= (byte & 31) << shift
                shift += 5
                if byte < 32:
                    break
            values.append(~(value >> 1) if value & 1 else value >> 1)
        lat, lon = lat + values[0], lon + values[1]
        result.append(coordinate([lat / 1e6, lon / 1e6]))
        if len(result) > 50_000:
            raise ValueError("shape too long")
    if len(result) < 2:
        raise ValueError("shape too short")
    return result


def unpack_trip(trip):
    # A two-point request should have one leg. Keep this invariant explicit.
    leg, = trip["legs"]
    shape = decode_shape(leg["shape"])
    length = number(trip["summary"]["length"], 0.001, 1000)
    duration = number(trip["summary"]["time"], 1, 18 * 3600)
    cumulative = [0.0]
    for left, right in zip(shape, shape[1:]):
        cumulative.append(cumulative[-1] + distance(left, right))
    if cumulative[-1] <= 0:
        raise ValueError("empty route")
    # Allocate each maneuver's duration by distance inside that maneuver. This
    # preserves differing road speeds and intersection delays across the route.
    edge_times = [None] * (len(shape) - 1)
    for maneuver in leg.get("maneuvers", []):
        begin, end = int(maneuver["begin_shape_index"]), int(maneuver["end_shape_index"])
        seconds = number(maneuver.get("time", 0), 0, duration + 1)
        if not 0 <= begin <= end < len(shape):
            raise ValueError("invalid maneuver indices")
        span = cumulative[end] - cumulative[begin]
        if end > begin:
            for index in range(begin, end):
                weight = (cumulative[index + 1] - cumulative[index]) / span if span else 1 / (end - begin)
                if edge_times[index] is None:
                    edge_times[index] = 0
                edge_times[index] += seconds * weight
    for index, seconds in enumerate(edge_times):
        if seconds is None:
            edge_times[index] = duration * (cumulative[index + 1] - cumulative[index]) / cumulative[-1]
    total = sum(edge_times)
    if total <= 0:
        raise ValueError("invalid route duration")
    elapsed = [0.0]
    for seconds in edge_times:
        elapsed.append(elapsed[-1] + seconds * duration / total)
    return {"distance_km": length, "duration_seconds": duration, "geometry": shape,
            "elapsed": elapsed, "has_time_restrictions": bool(trip["summary"].get("has_time_restrictions")),
            # Bước rẽ cho chế độ dẫn đường trên app.
            "steps": steps_from_maneuvers(leg.get("maneuvers"), len(shape))}


def samples_for_route(route, departure):
    shape, elapsed = route["geometry"], route["elapsed"]
    # Aim for <=2km / <=5min, capped to bound external API use on long routes.
    count = min(24, max(1, math.ceil(route["distance_km"] / 2), math.ceil(route["duration_seconds"] / 300)))
    times = [route["duration_seconds"] * i / count for i in range(count + 1)]

    def point_at(offset):
        right = min(len(shape) - 1, bisect_right(elapsed, offset))
        left = right - 1
        lat1, lon1 = shape[left]
        lat2, lon2 = shape[right]
        fraction = (offset - elapsed[left]) / (elapsed[right] - elapsed[left]) if elapsed[right] > elapsed[left] else 0
        longitude = (lon1 + ((lon2 - lon1 + 180) % 360 - 180) * fraction + 180) % 360 - 180
        return [lat1 + (lat2 - lat1) * fraction, longitude]

    # Insert exact cut points even where Valhalla returned a single long edge.
    geometry, cuts, cursor = [shape[0]], [0], 1
    for offset in times[1:-1]:
        while cursor < len(shape) and elapsed[cursor] <= offset:
            geometry.append(shape[cursor])
            cursor += 1
        if elapsed[cursor - 1] != offset:
            geometry.append(point_at(offset))
        cuts.append(len(geometry) - 1)
    geometry.extend(shape[cursor:])
    cuts.append(len(geometry) - 1)
    route["geometry"] = geometry
    samples = []
    for index, (begin, end) in enumerate(zip(cuts, cuts[1:])):
        seconds = times[index + 1] - times[index]
        midpoint = times[index] + seconds / 2
        passed_at = departure + timedelta(seconds=midpoint)
        samples.append({"start_index": begin, "end_index": end, "point": point_at(midpoint),
                        "passed_at": passed_at.isoformat(), "duration_seconds": seconds})
    return samples


def weather_times(hourly):
    times = hourly.get("time", [])
    if (not isinstance(times, list) or not times
            or any(isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) for t in times)
            or any(a >= b for a, b in zip(times, times[1:]))):
        return []
    return times


def weather_at(hourly, passed_at, times=None):
    """Hourly rain describes the preceding hour: use the END of that interval."""
    times = weather_times(hourly) if times is None else times
    if not times:
        return None
    arrival = datetime.fromisoformat(passed_at).timestamp()
    index = bisect_left(times, arrival)
    if arrival < times[0] - 3600 or index >= len(times):
        return None
    try:
        probability = number(hourly["precipitation_probability"][index], 0, 100)
        precipitation = number(hourly["precipitation"][index], 0, 1000)
        if times[index] - arrival >= 3600:
            return None
    except (KeyError, IndexError, ValueError, TypeError):
        return None
    risk = "high" if probability >= 60 or precipitation >= 2 else "moderate" if probability >= 30 or precipitation >= .2 else "low"
    return {"probability_percent": probability, "precipitation_mm": precipitation,
            "forecast_hour": datetime.fromtimestamp(times[index], timezone.utc).isoformat(), "risk": risk}


def assess_routes(routes, departure):
    for route in routes:
        route["segments"] = samples_for_route(route, departure)
    points = list(dict.fromkeys(tuple(segment["point"]) for route in routes for segment in route["segments"]))
    start = departure.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    end = (departure + timedelta(seconds=max(r["duration_seconds"] for r in routes), hours=1)).astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    warnings = []
    try:
        data = http_json(current_app.config["OPEN_METEO_URL"], params={
            "latitude": ",".join(str(p[0]) for p in points), "longitude": ",".join(str(p[1]) for p in points),
            "hourly": "precipitation_probability,precipitation,temperature_2m,relative_humidity_2m",
            "timezone": "GMT", "timeformat": "unixtime",
            "start_hour": start.strftime("%Y-%m-%dT%H:%M"), "end_hour": end.strftime("%Y-%m-%dT%H:%M"),
        }, provider="weather", ttl=600)
        records = data if isinstance(data, list) else [data]
        if len(records) != len(points) or any(not isinstance(row, dict) for row in records):
            raise ValueError("unexpected weather locations")
        forecasts = dict(zip(points, records))
    except (RouteError, ValueError, TypeError):
        forecasts = {}
        warnings.append("Không tải được dự báo từ Open-Meteo.")
    load_stations, load_forecast = current_app.extensions["route_heat"]
    station_forecasts = {}
    now = utc_now().timestamp()
    try:
        stations = list(station_candidates(load_stations(), now, distance))
    except MySQLError:
        stations = []
        warnings.append("Chưa truy cập được số đo của trạm.")

    def forecast(station):
        key = station["device_id"]
        if key not in station_forecasts:
            try:
                station_forecasts[key] = load_forecast(station)
            except MySQLError:
                station_forecasts[key] = []
        return station_forecasts[key]

    risk_order = {"low": 0, "moderate": 1, "high": 2}
    for route in routes:
        rain_score = expected = rain_seconds = risk_time = heat_score = 0
        sources = dict.fromkeys(("esp32", "lstm", "open_meteo", "unknown"), 0.0)
        nearby = {}
        peaks, probabilities = [], []
        for segment in route["segments"]:
            hourly = forecasts.get(tuple(segment["point"]), {}).get("hourly", {})
            hourly = hourly if isinstance(hourly, dict) else {}
            times = weather_times(hourly)
            weather = weather_at(hourly, segment["passed_at"], times)
            arrival = datetime.fromisoformat(segment["passed_at"]).timestamp()
            heat = observed_heat(segment, route["geometry"], stations, forecast, distance)
            heat = heat or modeled_heat(hourly, times, arrival)
            seconds = segment["duration_seconds"]
            minutes = seconds / 60
            segment.update(probability_percent=None, precipitation_mm=None, forecast_hour=None)
            if weather:
                segment.update(weather)
            rain_risk = weather["risk"] if weather else "unknown"
            segment.update(heat_index=None, temperature=None, humidity=None, heat_source="unknown")
            if heat:
                segment.update(heat)
                segment["heat_index"] = round(heat["heat_index"], 1)
                peaks.append(segment["heat_index"])
                heat_score += heat_exposure(segment["heat_index"]) * minutes
                if heat.get("station_id"):
                    nearby[heat["station_id"]] = heat["station_name"]
            sources[segment["heat_source"]] += seconds
            heat_level = heat_risk(segment["heat_index"])
            segment.update(heat_risk=heat_level, rain_risk=rain_risk,
                           risk=max((rain_risk, heat_level), key=risk_order.get) if heat and weather else "unknown")
            if weather:
                rain_seconds += seconds
                probabilities.append(weather["probability_percent"])
                expected += weather["probability_percent"] / 100 * minutes
                rain_score += min(1, weather["probability_percent"] / 100 + .35 * min(weather["precipitation_mm"] / 5, 1)) * minutes
                if rain_risk in ("moderate", "high"):
                    risk_time += minutes
        rain_complete = all(s["rain_risk"] != "unknown" for s in route["segments"])
        heat_complete = sources["unknown"] == 0
        total = route["duration_seconds"]
        peak = round(max(peaks), 1) if peaks else None
        route.update(weather_complete=rain_complete, heat_complete=heat_complete,
                     weather_coverage_percent=round(100 * rain_seconds / total, 1),
                     heat_coverage_percent=round(100 * (1 - sources["unknown"] / total), 1),
                     heat_source_percent={key: round(100 * seconds / total, 1) for key, seconds in sources.items()},
                     nearby_stations=[{"id": key, "name": name} for key, name in nearby.items()],
                     max_heat_index=peak, heat_risk=heat_risk(peak),
                     max_rain_probability=max(probabilities, default=None),
                     rain_score=round(rain_score, 4) if rain_complete else None,
                     combined_exposure_minutes=round(.6 * heat_score + .4 * rain_score, 4) if heat_complete and rain_complete else None,
                     expected_rain_minutes=round(expected, 1) if rain_complete else None,
                     risky_minutes=round(risk_time, 1) if rain_complete else None,
                     arrival_at=(departure + timedelta(seconds=route["duration_seconds"])).isoformat())
        del route["elapsed"]
    if any(r["combined_exposure_minutes"] is None for r in routes):
        warnings.append("Chưa đủ dữ liệu nóng bức và mưa trên tất cả các tuyến để xếp hạng rủi ro.")
    if any(not hours for hours in station_forecasts.values()):
        warnings.append("Một số trạm gần tuyến chưa có dự báo LSTM phù hợp tại vị trí đo.")
    return " ".join(warnings)


def rank_routes(routes):
    shortest = min(routes, key=lambda r: (r["distance_km"], r["duration_seconds"]))
    if any(route.get("combined_exposure_minutes") is None for route in routes):
        return None, shortest, None
    lowest_risk = min(routes, key=lambda r: (r["combined_exposure_minutes"], r["duration_seconds"], r["distance_km"]))
    metrics = {"combined_exposure_minutes": .60, "duration_seconds": .25, "distance_km": .15}
    maxima = {key: max(route[key] for route in routes) or 1 for key in metrics}
    for route in routes:
        route["comparison_score"] = sum(weight * route[key] / maxima[key] for key, weight in metrics.items())
    recommended = min(routes, key=lambda r: (r["comparison_score"], r["combined_exposure_minutes"], r["duration_seconds"]))
    return recommended, shortest, lowest_risk


@contextlib.contextmanager
def _budget(seconds):
    """Rút ngắn hạn chót (không bao giờ kéo dài) trong khối with."""
    current = _deadline.get()
    end = time.monotonic() + seconds
    token = _deadline.set(end if current is None else min(current, end))
    try:
        yield
    finally:
        _deadline.reset(token)


def _seconds_left():
    deadline = _deadline.get()
    return float("inf") if deadline is None else deadline - time.monotonic()


def find_routes(start, end, vehicle, departure):
    with _budget(ROUTE_BUDGET_SECONDS):
        return _find_routes(start, end, vehicle, departure)


def _find_routes(start, end, vehicle, departure):
    # Resolve the ORIGIN timezone, not the browser/server timezone. This also
    # correctly handles trips outside Vietnam and departure-date DST changes.
    warnings = []
    try:
        with _budget(8):  # chỉ để Valhalla tính giờ đi; chậm thì bỏ qua
            metadata = http_json(current_app.config["OPEN_METEO_URL"], params={
                "latitude": start[0], "longitude": start[1], "timezone": "auto", "forecast_days": 1,
            }, provider="weather", ttl=3600)
        origin_zone = ZoneInfo(metadata["timezone"])
    except (RouteError, KeyError, TypeError, ValueError, ZoneInfoNotFoundError):
        origin_zone = None
        warnings.append("Chưa xác định được múi giờ điểm đi. Valhalla ước tính hành trình bằng cấu hình mặc định.")
    costing = "motor_scooter"
    base_options = {"top_speed": 60, "use_highways": 0}
    profiles = [{}, {"shortest": True}, {"use_highways": 0, "use_tolls": 0, "use_ferry": 0}]
    routes, seen = [], set()
    valhalla, timed = current_app.config["VALHALLA_URL"].rstrip("/") + "/route", True
    for profile in profiles:
        if routes and _seconds_left() < WEATHER_RESERVE_SECONDS:
            # Giữ thời gian cho dự báo mưa thay vì tìm thêm tuyến thay thế.
            warnings.append("Dịch vụ tìm đường phản hồi chậm nên chỉ so sánh ít tuyến hơn.")
            break
        payload = {"locations": [{"lat": start[0], "lon": start[1]}, {"lat": end[0], "lon": end[1]}],
                   "costing": costing, "costing_options": {costing: base_options | profile},
                   "units": "kilometers", "directions_type": "maneuvers"}
        if origin_zone is not None and timed:
            payload["date_time"] = {"type": 1, "value": departure.astimezone(origin_zone).strftime("%Y-%m-%dT%H:%M")}
        try:
            try:
                data = http_json(valhalla, payload=payload, provider="valhalla")
            except RouteError as error:
                # Valhalla công cộng không tìm theo giờ được tuyến dài (~100 km,
                # ví dụ Thủ Dầu Một → Vũng Tàu: "No path could be found"): tìm lại
                # không kèm giờ đi; thời gian từng đoạn vẫn tính theo tốc độ đường.
                if error.code != "route_not_found" or "date_time" not in payload:
                    raise
                timed = False
                del payload["date_time"]
                data = http_json(valhalla, payload=payload, provider="valhalla")
            if not isinstance(data, dict) or data.get("trip", {}).get("status", 0) != 0:
                raise ValueError("invalid trip status")
            route = unpack_trip(data["trip"])
            signature = tuple(tuple(p) for p in route["geometry"])
            if signature not in seen:
                seen.add(signature)
                route["id"] = f"route-{len(routes) + 1}"
                routes.append(route)
        except (RouteError, KeyError, ValueError, TypeError, OverflowError):
            warnings.append("Một tùy chọn tìm đường không trả được tuyến phù hợp.")
    if not routes:
        raise RouteError("Không tìm được tuyến phù hợp hoặc Valhalla đang không phản hồi. Thử điểm gần đường hơn.", 503 if warnings else 422, "routing_unavailable")
    warning = assess_routes(routes, departure)
    if warning:
        warnings.append(warning)
    recommended, shortest, lowest_risk = rank_routes(routes)
    return {"routes": routes, "recommended_route_id": recommended["id"] if recommended else None,
            "shortest_route_id": shortest["id"], "lowest_risk_route_id": lowest_risk["id"] if lowest_risk else None,
            "reasons": {"recommended": "Cân bằng điểm rủi ro (60%), thời gian (25%) và quãng đường (15%).",
                        "shortest": "Quãng đường ngắn nhất trong các tuyến Valhalla tìm được.",
                        "lowest_risk": "Mức phơi nhiễm thấp nhất theo thời gian đi qua từng đoạn, ưu tiên giảm nóng bức (60%) và mưa (40%)."},
            "departure_at": departure.isoformat(), "origin_timezone": str(origin_zone) if origin_zone else None,
            "vehicle": vehicle, "start": start, "end": end,
            "generated_at": utc_now().isoformat(), "warnings": list(dict.fromkeys(warnings)),
            "method": "time_weighted_heat_rain_and_travel", "sample_limit_per_route": 24,
            "attribution": {"routing": "Valhalla / OpenStreetMap", "weather": "Open-Meteo"}}


@bp.get("/api/rain-route/geocode")
def geocode():
    query = request.args.get("q", "").strip()
    if not 3 <= len(query) <= 200:
        raise RouteError("Nhập địa chỉ từ 3 đến 200 ký tự rồi bấm tìm.")
    try:
        point = coordinate(query)
        return jsonify(results=[{"label": f"{point[0]:.6f}, {point[1]:.6f}", "point": point}])
    except RouteError:
        pass
    try:
        near = coordinate(request.args.get("near", "")) if request.args.get("near") else None
    except RouteError:
        near = None
    params = {"q": query, "format": "jsonv2", "limit": 5, "accept-language": "vi"}
    # App dùng ở Việt Nam: tìm trong nước trước ("Landmark 81" không ra một
    # số nhà ở Mỹ), không thấy mới tìm khắp thế giới.
    countries = current_app.config.get("GEOCODER_COUNTRIES", "")
    results = _geocode_rows(dict(params, countrycodes=countries)) if countries else []
    if not results or max(_coverage(query, row["label"]) for row in results) < 1:
        # Nominatim không khớp đủ chữ (ví dụ "Landmark 81" ra "PetroVietnam
        # Landmark"): hỏi thêm Photon, máy tìm hiểu tên địa danh tốt hơn.
        results += _photon_rows(query, near, countries)
    if not results:
        results = _geocode_rows(params)
    # Khớp đủ chữ người dùng nói lên trước; cùng mức thì nơi nổi tiếng hơn
    # (độ quan trọng Nominatim, làm tròn 0,1: "Đồng Xoài" ra phường chứ không ra
    # một làng cùng tên), rồi mới tới chỗ gần điểm đi hơn.
    seen, ranked = set(), []
    for row in sorted(results, key=lambda row: (-_coverage(query, row["label"]),
                                                  -round(row.get("importance", 0), 1),
                                                  distance(near, row["point"]) if near else 0)):
        key = (round(row["point"][0], 4), round(row["point"][1], 4))
        if key not in seen:
            seen.add(key)
            ranked.append({"label": row["label"], "point": row["point"]})
    return jsonify(results=ranked[:5])


def _words(text):
    plain = unicodedata.normalize("NFD", str(text).lower().replace("đ", "d"))
    plain = "".join(ch for ch in plain if unicodedata.category(ch) != "Mn")
    return set("".join(ch if ch.isalnum() else " " for ch in plain).split())


def _coverage(query, label):
    """Tỉ lệ chữ trong câu tìm có trong tên kết quả (bỏ dấu, không phân biệt hoa thường)."""
    wanted = _words(query)
    return len(wanted & _words(label)) / len(wanted) if wanted else 0


def _photon_rows(query, near, countries):
    url = current_app.config.get("PHOTON_URL")
    if not url:
        return []
    params = {"q": query, "limit": 8}
    if near:
        params.update(lat=near[0], lon=near[1])
    try:
        data = http_json(url, params=params, provider="photon", ttl=86400)
    except RouteError:
        return []  # dịch vụ phụ: hỏng thì dùng kết quả Nominatim
    allowed = {code.strip().upper() for code in countries.split(",") if code.strip()}
    rows = []
    for feature in (data or {}).get("features", [])[:8] if isinstance(data, dict) else []:
        try:
            props = feature.get("properties") or {}
            if allowed and str(props.get("countrycode", "")).upper() not in allowed:
                continue
            lon, lat = feature["geometry"]["coordinates"][:2]
            parts = [props.get(k) for k in ("name", "housenumber", "street", "district", "city", "state", "country")]
            label = ", ".join(dict.fromkeys(str(x) for x in parts if x))
            rows.append({"label": label[:400], "point": coordinate([lat, lon])})
        except (KeyError, TypeError, ValueError, RouteError):
            continue
    return rows


def _geocode_rows(params):
    data = http_json(current_app.config["GEOCODER_URL"], params=params, provider="geocoder", ttl=86400)
    if not isinstance(data, list):
        raise RouteError("Không đọc được kết quả tìm địa chỉ.", 503, "geocoder_unavailable")
    results = []
    for row in data[:5]:
        try:
            importance = row.get("importance")
            importance = float(importance) if isinstance(importance, (int, float)) and math.isfinite(importance) else 0.0
            results.append({"label": str(row["display_name"])[:400], "point": coordinate([row["lat"], row["lon"]]),
                            "importance": importance})
        except (KeyError, TypeError, RouteError):
            continue
    return results


@bp.get("/api/rain-route")
def rain_route():
    start, end = coordinate(request.args.get("start", "")), coordinate(request.args.get("end", ""))
    vehicle = request.args.get("vehicle", "motorcycle")
    if vehicle != "motorcycle":
        raise RouteError("Tính năng định tuyến tránh nóng bức và mưa chỉ hỗ trợ Xe máy.")
    separation = distance(start, end)
    if separation < .05 or separation > 500:
        raise RouteError("Hai điểm cần cách nhau ít nhất 50m và tối đa 500km theo đường thẳng.")
    departure = departure_time(request.args.get("departure"))
    if not _capacity.acquire(blocking=False):
        raise RouteError("Đang có nhiều yêu cầu tìm đường. Vui lòng thử lại sau.", 429, "routing_busy")
    began = time.monotonic()
    try:
        return jsonify(find_routes(start, end, vehicle, departure))
    finally:
        _capacity.release()
        took = time.monotonic() - began
        if took > 20:
            current_app.logger.warning("Tìm đường mất %.1f giây", took)


def init_rain_routes(app, load_stations, load_forecast):
    for name, default in {"VALHALLA_URL": "https://valhalla1.openstreetmap.de", "OPEN_METEO_URL": "https://api.open-meteo.com/v1/forecast",
                          "GEOCODER_URL": "https://nominatim.openstreetmap.org/search", "GEOCODER_COUNTRIES": "vn", "PHOTON_URL": "https://photon.komoot.io/api/", "ROUTING_USER_AGENT": "HeatWatch/1.0 (IoT weather route planner)"}.items():
        app.config.setdefault(name, os.getenv(name, default))
    app.extensions["route_heat"] = (load_stations, load_forecast)
    app.register_blueprint(bp)
