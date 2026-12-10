"""Tests for station-only /api/weather and /api/environment endpoints (no Open-Meteo)."""
from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from .app import app


class WeatherApiTests(unittest.TestCase):
    def sample_station(self, lat=11.02, lon=106.65, online=True, rain=False, dust=18.5):
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return {
            "device_id": "ESP32_01",
            "name": "Trạm Phú Hòa",
            "enabled": True,
            "is_online": online,
            "latitude": lat,
            "longitude": lon,
            "latest": {
                "created_at": stamp,
                "temperature": 31.4,
                "humidity": 66.0,
                "heat_index": 36.2,
                "rain_detected": rain,
                "dust_ug_m3": dust,
            },
        }

    def test_weather_returns_nearby_esp32_reading_without_open_meteo(self):
        station = self.sample_station()
        with patch.dict(app.extensions, route_heat=(lambda: [station], lambda s: [])):
            response = app.test_client().get("/api/weather?point=11.021,106.651")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["source"], "ESP32")
        self.assertEqual(data["current"]["temperature"], 31.4)
        self.assertEqual(data["current"]["humidity"], 66.0)
        self.assertEqual(data["hourly"], [])

    def test_weather_returns_503_when_no_station_is_nearby(self):
        with patch.dict(app.extensions, route_heat=(lambda: [], lambda s: [])):
            response = app.test_client().get("/api/weather?point=10.78,106.70")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "weather_unavailable")

    def test_weather_rejects_invalid_coordinates(self):
        response = app.test_client().get("/api/weather?point=nan,106.7")
        self.assertEqual(response.status_code, 400)

    def test_environment_uses_esp32_sensor_only(self):
        station = self.sample_station(rain=True, dust=24.0)
        with patch.dict(app.extensions, route_heat=(lambda: [station], lambda s: [])):
            response = app.test_client().get("/api/environment?point=11.02,106.65")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["source"], "ESP32")
        self.assertEqual(data["rain_source"], "esp32")
        self.assertTrue(data["is_raining"])
        self.assertEqual(data["pm2_5"], 24.0)
        self.assertEqual(data["heat_index"], 36.2)

    def test_environment_marks_uncalibrated_dust(self):
        station = self.sample_station(dust=80.0)
        for flag, calibrated, level in (("0", False, "uncalibrated"), ("1", True, "unhealthy")):
            with patch.dict("os.environ", {"DUST_CALIBRATED": flag}), \
                 patch.dict(app.extensions, route_heat=(lambda: [station], lambda s: [])):
                data = app.test_client().get("/api/environment?point=11.02,106.65").get_json()
            self.assertIs(data["dust_calibrated"], calibrated)
            self.assertEqual(data["pm2_5"], 80.0, "số đo vẫn được trả để tham khảo kỹ thuật")
            self.assertEqual(data["air_quality"]["level"], level)
            dust_advice = any("bụi" in item.lower() for item in data["advisory"]["recommendations"])
            self.assertEqual(dust_advice, calibrated)


if __name__ == "__main__":
    unittest.main()
