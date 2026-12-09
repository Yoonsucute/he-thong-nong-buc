from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from .app import app
from .rain_routes import RouteError
from . import rain_routes
from .weather import normalize_met, normalize_weather


def upstream_weather():
    # 23:45 at UTC+7, so the hourly strip crosses the local date boundary.
    hour = int(datetime(2026, 11, 21, 16, tzinfo=timezone.utc).timestamp())
    return {
        "utc_offset_seconds": 25200,
        "current": {
            "time": hour + 2700, "temperature_2m": 28.3,
            "relative_humidity_2m": 77, "weather_code": 0, "is_day": 0,
        },
        "hourly": {
            "time": [hour, hour + 3600, hour + 7200],
            "temperature_2m": [29.2, 28.1, None],
            "relative_humidity_2m": [74, 79],
            "precipitation_probability": [90, 0, None],
            "weather_code": [3, 0, 95],
            "is_day": [0, 0, 0],
        },
    }


def met_weather(start, hours=14, symbol="rainshowers_day"):
    """Bản tin MET Norway: một mốc mỗi giờ từ giờ UTC [start]."""
    def entry(i):
        return {
            "time": datetime.fromtimestamp(start + i * 3600, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data": {
                "instant": {"details": {"air_temperature": 30.0 + i / 10, "relative_humidity": 70.0,
                                        "ultraviolet_index_clear_sky": 6.5}},
                "next_1_hours": {"summary": {"symbol_code": symbol if i == 0 else "clearsky_night"},
                                 "details": {"precipitation_amount": 1.2 if i == 0 else 0.0}},
            },
        }
    return {"geometry": {"coordinates": [106.65, 11.02, 20]},
            "properties": {"timeseries": [entry(i) for i in range(hours)]}}


class MetNorwayFallbackTests(unittest.TestCase):
    """Open-Meteo không phản hồi thì lấy thời tiết MET Norway (người dùng gặp 08/12/2026)."""

    def fetch(self, open_meteo_fails=True, met_fails=False):
        calls = []
        hour = int(datetime.now(timezone.utc).timestamp()) // 3600 * 3600

        def fake(url, *, params=None, provider=None, ttl=600, **kwargs):
            calls.append((provider, rain_routes._seconds_left()))
            if provider == "conditions":
                if open_meteo_fails:
                    raise RouteError("timeout", 503)
                return upstream_weather()
            if provider == "met_norway":
                if met_fails:
                    raise RouteError("timeout", 503)
                self.assertEqual(params, {"lat": "11.02", "lon": "106.65"})
                return met_weather(hour)
            raise RouteError("air quality down", 503)
        return fake, calls

    def test_weather_falls_back_to_met_norway(self):
        fake, calls = self.fetch()
        with patch("backend.weather.http_json", side_effect=fake):
            response = app.test_client().get("/api/weather?point=11.0213,106.6512")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["source"], "MET Norway")
        self.assertEqual(data["current"]["temperature"], 30.0)
        self.assertEqual(data["current"]["humidity"], 70.0)
        self.assertEqual(data["current"]["icon"], "rain")
        self.assertEqual(data["current"]["description"], "Mưa rào")
        self.assertTrue(data["current"]["time"].endswith("+07:00"))
        self.assertIsNone(data["current"]["rain_probability"])
        self.assertEqual(len(data["hourly"]), 12)
        self.assertEqual(data["hourly"][0]["icon"], "night")
        # Mỗi nguồn có hạn chót riêng, cộng lại vẫn dưới 30 giây app chờ.
        self.assertEqual([p for p, _ in calls], ["conditions", "met_norway"])
        self.assertLessEqual(calls[0][1], 13)
        self.assertLessEqual(calls[1][1], 12)

    def test_asking_now_skips_the_ten_minute_cache(self):
        ttls = {}

        def fake(url, *, params=None, provider=None, ttl=600, **kwargs):
            ttls.setdefault(provider, []).append(ttl)
            return upstream_weather() if provider == "conditions" else {"current": {}}
        with patch("backend.weather.http_json", side_effect=fake),                 patch("backend.weather.nearby_sensor", return_value=None):
            client = app.test_client()
            client.get("/api/weather?point=11.02,106.65")
            client.get("/api/weather?point=11.02,106.65&fresh=1")
            client.get("/api/environment?point=11.02,106.65&fresh=1")
        self.assertEqual(ttls["conditions"], [600, 60, 60])
        self.assertEqual(ttls["air_quality"], [60])

    def test_open_meteo_working_does_not_call_met_norway(self):
        fake, calls = self.fetch(open_meteo_fails=False)
        with patch("backend.weather.http_json", side_effect=fake):
            data = app.test_client().get("/api/weather?point=11.02,106.65").get_json()
        self.assertEqual(data["source"], "Open-Meteo")
        self.assertEqual([p for p, _ in calls], ["conditions"])

    def test_both_sources_down_is_a_clear_503(self):
        fake, _ = self.fetch(met_fails=True)
        with patch("backend.weather.http_json", side_effect=fake):
            response = app.test_client().get("/api/weather?point=11.02,106.65")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "weather_unavailable")

    def test_environment_uses_met_norway_too(self):
        fake, _ = self.fetch()
        with patch("backend.weather.http_json", side_effect=fake),                 patch("backend.weather.nearby_sensor", return_value=None):
            response = app.test_client().get("/api/environment?point=11.02,106.65")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["source"], "MET Norway")
        self.assertEqual(data["temperature"], 30.0)
        self.assertNotIn("uv_index", data)  # HeatWatch không còn dùng UV

    def test_stale_or_future_met_forecast_is_rejected(self):
        hour = 1_800_000_000 // 3600 * 3600
        with self.assertRaises(ValueError):
            normalize_met(met_weather(hour - 10 * 3600, hours=4), 106.65, now=hour)
        # Bản tin bắt đầu ngay giờ tới: dùng mốc đầu làm hiện tại.
        data = normalize_met(met_weather(hour + 1800, hours=4), 106.65, now=hour)
        self.assertEqual(data["current"]["temperature"], 30.0)


class WeatherTests(unittest.TestCase):
    @patch("backend.weather.http_json", return_value=upstream_weather())
    def test_public_endpoint_rounds_location_and_returns_local_hourly_data(self, fetch):
        response = app.test_client().get("/api/weather?point=10.76432,106.68321")
        self.assertEqual(response.status_code, 200)
        params = fetch.call_args.kwargs["params"]
        self.assertEqual((params["latitude"], params["longitude"]), ("10.76", "106.68"))
        self.assertIn("precipitation_probability", params["hourly"])
        data = response.get_json()
        self.assertEqual(data["source"], "Open-Meteo")
        self.assertEqual(data["current"]["icon"], "night")
        self.assertEqual(data["current"]["time"], "2026-11-21T23:45+07:00")
        self.assertEqual(data["current"]["rain_until"], "2026-11-22T00:00+07:00")
        self.assertEqual(data["current"]["rain_probability"], 0)
        self.assertEqual(len(data["hourly"]), 2)
        self.assertEqual(data["hourly"][1]["icon"], "storm")
        for field in ("temperature", "humidity", "rain_probability"):
            self.assertIsNone(data["hourly"][1][field])

    @patch("backend.weather.http_json")
    def test_invalid_coordinates_are_rejected_before_fetch(self, fetch):
        result = app.test_client().get("/api/weather?point=nan,106.7")
        self.assertEqual(result.status_code, 400)
        fetch.assert_not_called()

    @patch("backend.weather.http_json", return_value=upstream_weather())
    def test_current_view_only_requests_the_rain_window(self, fetch):
        response = app.test_client().get("/api/weather?point=10.78,106.70&current_only=1")
        self.assertEqual(response.status_code, 200)
        params = fetch.call_args.kwargs["params"]
        self.assertEqual(params["hourly"], "precipitation_probability")
        self.assertEqual(params["forecast_hours"], 2)
        data = response.get_json()
        self.assertNotIn("hourly", data)
        self.assertEqual(data["current"]["rain_probability"], 0)

    @patch("backend.weather.http_json", side_effect=RouteError("timeout", 503))
    def test_upstream_failure_remains_separate_from_station_data(self, _fetch):
        result = app.test_client().get("/api/weather?point=10.78,106.7")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.get_json()["code"], "weather_unavailable")

    def test_trace_drizzle_is_called_cloudy_not_mua_phun(self):
        # Người dùng báo 08/12 13:00 ở Bình Dương: Open-Meteo mã 51, mưa 0,05 mm,
        # app hiện "Mưa phùn nhẹ" trong khi trời không mưa.
        upstream = upstream_weather()
        upstream["current"].update({"weather_code": 51, "is_day": 1, "rain": 0.03, "precipitation": 0.05})
        current = normalize_weather(upstream)["current"]
        self.assertEqual(current["icon"], "cloudy")
        self.assertEqual(current["description"], "Nhiều mây, có thể mưa rất nhỏ")
        self.assertEqual(current["rain_mm"], 0.05)
        # Có mưa thật (≥ 0,1 mm) thì gọi là mưa rất nhỏ, không còn chữ "phùn".
        upstream["current"]["precipitation"] = 0.4
        current = normalize_weather(upstream)["current"]
        self.assertEqual((current["icon"], current["description"]), ("rain", "Mưa rất nhỏ"))
        from .weather import CONDITIONS
        self.assertFalse([d for _, d in CONDITIONS.values() if "phùn" in d])

    def test_missing_nearest_hour_does_not_borrow_later_rain_probability(self):
        upstream = upstream_weather()
        upstream["hourly"]["time"][1] = None
        data = normalize_weather(upstream)
        self.assertIsNone(data["current"]["rain_probability"])
        self.assertNotIn("rain_until", data["current"])

    def test_environment_endpoint_returns_pm25_and_general_advisory_without_uv(self):
        asked = []

        def fake_fetch(url, *, params=None, provider=None, ttl=600, **kwargs):
            asked.append(params or {})
            if provider == "air_quality":
                # Nguồn ngoài vẫn có thể trả UV: HeatWatch bỏ qua.
                return {"current": {"pm2_5": 42.5, "pm10": 68.0, "us_aqi": 118, "uv_index": 8.4}}
            payload = upstream_weather()
            payload["current"]["temperature_2m"] = 33.0
            payload["current"]["relative_humidity_2m"] = 65
            payload["current"]["uv_index"] = 8.4
            payload["current"]["rain"] = 0.0
            return payload

        with patch("backend.weather.http_json", side_effect=fake_fetch),                 patch("backend.weather.nearby_sensor", return_value=None):
            res = app.test_client().get("/api/environment?point=10.9756,106.6817&age=55")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["pm2_5"], 42.5)
        self.assertNotIn("age_group", data["advisory"])
        self.assertEqual(data["advisory"]["overall_level"], "danger")
        # Không còn UV ở đâu: số đo, mức, nguồn, lời khuyên, tham số gửi Open-Meteo.
        for key in ("uv_index", "uv", "uv_source"):
            self.assertNotIn(key, data)
        self.assertNotIn("uv", data["advisory"])
        self.assertNotIn("UV", " ".join(data["advisory"]["recommendations"]))
        self.assertTrue(data["advisory"]["recommendations"][0].startswith("Nóng bức cực kỳ nguy hiểm"))
        self.assertFalse(any("uv" in str(params.get("current", "")) for params in asked))

    def test_environment_prefers_fresh_nearby_esp32_rain(self):
        def fake_fetch(url, *, params=None, provider=None, ttl=600, **kwargs):
            if provider == "air_quality":
                return {"current": {"pm2_5": 10.0}}
            payload = upstream_weather()
            payload["current"]["rain"] = 0.0
            return payload

        now = datetime.now(timezone.utc).isoformat()
        station = {"device_id": "ESP32_01", "name": "Trạm 1", "enabled": True, "is_online": True,
                   "latitude": 10.976, "longitude": 106.682,
                   "latest": {"created_at": now, "rain_detected": True, "dust_ug_m3": 40.0}}
        far = dict(station, device_id="FAR", latitude=11.5, latest=dict(station["latest"], rain_detected=False))
        saved = app.extensions["route_heat"]
        app.extensions["route_heat"] = (lambda: [far, station], saved[1])
        try:
            with patch("backend.weather.http_json", side_effect=fake_fetch):
                data = app.test_client().get("/api/environment?point=10.9756,106.6817").get_json()
        finally:
            app.extensions["route_heat"] = saved
        self.assertNotIn("uv_source", data)
        self.assertNotIn("uv_index", data["sensor"])
        self.assertEqual(data["rain_source"], "esp32")
        self.assertTrue(data["is_raining"])
        self.assertEqual(data["sensor"]["station_id"], "ESP32_01")

    def test_http_json_supports_air_quality_and_imputation_providers(self):
        import io
        import json
        from . import rain_routes
        rain_routes._cache.clear()
        payload_bytes = json.dumps({"current": {"pm2_5": 25.4, "pm10": 40.0, "us_aqi": 78}}).encode()
        with app.app_context(), patch("backend.rain_routes.urlopen") as mock_open:
            mock_open.return_value.__enter__.return_value = io.BytesIO(payload_bytes)
            aq = rain_routes.http_json("https://air-quality.test/v1", params={"lat": "10.9"}, provider="air_quality", ttl=60)
            self.assertEqual(aq["current"]["pm2_5"], 25.4)
            mock_open.return_value.__enter__.return_value = io.BytesIO(b'{"hourly":{"time":[],"temperature_2m":[],"relative_humidity_2m":[]}}')
            imp = rain_routes.http_json("https://meteo.test/v1", params={"lat": "10.9"}, provider="imputation", ttl=60)
            self.assertIn("hourly", imp)


class GeneralAdvisoryTests(unittest.TestCase):
    def setUp(self):
        from .alerts_notifier import health_advisory
        self.advise = health_advisory

    def test_standard_thresholds_for_everyone(self):
        data = self.advise(heat_index=31.0)
        self.assertEqual(data["heat_thresholds"], {"caution": 32.0, "danger": 38.0})
        self.assertEqual(data["overall_level"], "normal")

    def test_uv_is_no_longer_part_of_the_advice(self):
        # Cảm biến UV đã bỏ: lời khuyên không nhận UV, không có mục UV.
        with self.assertRaises(TypeError):
            self.advise(heat_index=31.0, uv_index=9.0)
        data = self.advise(heat_index=39.0, pm2_5=60.0)
        self.assertNotIn("uv", data)
        self.assertNotIn("UV", " ".join(data["recommendations"]))

    def test_age_argument_no_longer_accepted(self):
        with self.assertRaises(TypeError):
            self.advise(heat_index=31.0, age=55)
