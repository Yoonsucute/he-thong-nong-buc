from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from .app import app
from .rain_routes import RouteError
from .weather import normalize_weather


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

    def test_missing_nearest_hour_does_not_borrow_later_rain_probability(self):
        upstream = upstream_weather()
        upstream["hourly"]["time"][1] = None
        data = normalize_weather(upstream)
        self.assertIsNone(data["current"]["rain_probability"])
        self.assertNotIn("rain_until", data["current"])

    def test_environment_endpoint_returns_uv_pm25_and_general_advisory(self):
        def fake_fetch(url, *, params=None, provider=None, ttl=600, **kwargs):
            if provider == "air_quality":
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
        self.assertEqual(data["uv_index"], 8.4)
        self.assertEqual(data["pm2_5"], 42.5)
        self.assertNotIn("age_group", data["advisory"])
        self.assertEqual(data["advisory"]["overall_level"], "danger")
        self.assertTrue(data["advisory"]["recommendations"][0].startswith("UV Rất cao"))
        self.assertEqual(data["uv_source"], "open_meteo")

    def test_environment_prefers_fresh_nearby_esp32_uv_and_rain(self):
        def fake_fetch(url, *, params=None, provider=None, ttl=600, **kwargs):
            if provider == "air_quality":
                return {"current": {"pm2_5": 10.0, "uv_index": 9.5}}
            payload = upstream_weather()
            payload["current"]["uv_index"] = 9.5
            payload["current"]["rain"] = 0.0
            return payload

        now = datetime.now(timezone.utc).isoformat()
        station = {"device_id": "ESP32_01", "name": "Trạm 1", "enabled": True, "is_online": True,
                   "latitude": 10.976, "longitude": 106.682,
                   "latest": {"created_at": now, "uv_index": 2.0, "rain_detected": True, "dust_ug_m3": 40.0}}
        far = dict(station, device_id="FAR", latitude=11.5, latest=dict(station["latest"], uv_index=11.0))
        saved = app.extensions["route_heat"]
        app.extensions["route_heat"] = (lambda: [far, station], saved[1])
        try:
            with patch("backend.weather.http_json", side_effect=fake_fetch):
                data = app.test_client().get("/api/environment?point=10.9756,106.6817").get_json()
        finally:
            app.extensions["route_heat"] = saved
        self.assertEqual(data["uv_source"], "esp32")
        self.assertEqual(data["uv_index"], 2.0)
        self.assertEqual(data["rain_source"], "esp32")
        self.assertTrue(data["is_raining"])
        self.assertEqual(data["sensor"]["station_id"], "ESP32_01")

    def test_http_json_supports_air_quality_and_imputation_providers(self):
        import io
        import json
        from . import rain_routes
        rain_routes._cache.clear()
        payload_bytes = json.dumps({"current": {"pm2_5": 25.4, "pm10": 40.0, "us_aqi": 78, "uv_index": 5.0}}).encode()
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
        data = self.advise(heat_index=31.0, uv_index=4.0)
        self.assertEqual(data["heat_thresholds"], {"caution": 32.0, "danger": 38.0})
        self.assertEqual(data["overall_level"], "normal")

    def test_uv_alert_is_the_same_for_everyone(self):
        self.assertEqual(self.advise(uv_index=6.5)["overall_level"], "normal")
        self.assertEqual(self.advise(uv_index=9.0)["overall_level"], "caution")
        self.assertIn("10h–15h", " ".join(self.advise(uv_index=9.0)["recommendations"]))

    def test_age_argument_no_longer_accepted(self):
        with self.assertRaises(TypeError):
            self.advise(uv_index=9.0, age=55)
