"""Tests for station-only /api/weather and /api/environment endpoints (no Open-Meteo)."""
from datetime import datetime, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

from .app import app


class WeatherApiTests(unittest.TestCase):
    def sample_station(self, lat=11.02, lon=106.65, online=True, rain=False, dust=18.5, device_id="ESP32_01",
                       temperature=31.4):
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return {
            "device_id": device_id,
            "name": "Trạm Phú Hòa",
            "enabled": True,
            "is_online": online,
            "latitude": lat,
            "longitude": lon,
            "latest": {
                "created_at": stamp,
                "temperature": temperature,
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

    def test_weather_reports_station_rain_not_a_rain_chance(self):
        # Trạm chỉ đo có mưa hay không: không có "khả năng mưa" nào để trả.
        station = self.sample_station(rain=True)
        with patch.dict(app.extensions, route_heat=(lambda: [station], lambda s: [])):
            current = app.test_client().get("/api/weather?point=11.021,106.651").get_json()["current"]
        self.assertIs(current["rain_detected"], True)
        self.assertNotIn("rain_probability", current)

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

    def get(self, path, stations):
        with patch.dict(app.extensions, route_heat=(lambda: stations, lambda s: [])):
            return app.test_client().get(path)

    def test_real_station_wins_over_a_nearer_simulated_one(self):
        real = self.sample_station(lat=11.035, temperature=31.4)          # ~1,7 km
        simulated = self.sample_station(device_id="ESP32_12", temperature=35.0)  # ngay tại điểm hỏi
        for path in ("/api/weather?point=11.02,106.65", "/api/environment?point=11.02,106.65"):
            with self.subTest(path=path):
                data = self.get(path, [simulated, real]).get_json()
                self.assertIs(data["simulated"], False)
                self.assertEqual(data["source"], "ESP32")
                self.assertEqual(data["station_id"], "ESP32_01")

    def test_simulated_only_answer_is_flagged(self):
        simulated = self.sample_station(device_id="ESP32_12", rain=True)
        weather = self.get("/api/weather?point=11.02,106.65", [simulated]).get_json()
        self.assertIs(weather["simulated"], True)
        self.assertEqual(weather["source"], "simulated")
        self.assertIn("theo trạm mô phỏng", weather["current"]["description"])
        env = self.get("/api/environment?point=11.02,106.65", [simulated]).get_json()
        self.assertIs(env["simulated"], True)
        self.assertEqual(env["source"], "simulated")
        self.assertEqual(env["rain_source"], "simulated")

    def test_station_radius_is_3_km_like_the_app(self):
        from . import weather as weather_module
        self.assertEqual(weather_module.SENSOR_RADIUS_KM, 3.0)
        far = self.sample_station(lat=11.02 + 4 / 111)  # ~4 km
        response = self.get("/api/weather?point=11.02,106.65", [far])
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["radius_km"], 3.0)
        app_source = (Path(__file__).resolve().parent.parent / "lib" / "widgets" / "weather_panel.dart").read_text(
            encoding="utf-8")
        self.assertIn("kWeatherStationRadiusMeters = 3000", app_source)


class ScriptModeImportTests(unittest.TestCase):
    """`python backend/app.py` dùng nhánh `except ImportError`: hai nhánh phải nhập cùng tên.

    Lỗi thật 11/12/2026: weather.py thiếu `is_virtual` ở nhánh dự phòng nên /api/weather và
    /api/environment trả 500 khi chạy Flask bằng script, trong khi test (chạy dạng gói) vẫn đạt.
    """

    def test_fallback_imports_match_package_imports(self):
        import ast

        root = Path(__file__).resolve().parent
        problems = []
        for path in sorted([*root.glob("*.py"), *(root / "ml").glob("*.py")]):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Try):
                    continue
                handlers = [h for h in node.handlers if isinstance(h.type, ast.Name) and h.type.id == "ImportError"]
                if not handlers:
                    continue

                def names(body):
                    return {
                        alias.asname or alias.name.split(".")[0]
                        for stmt in body if isinstance(stmt, (ast.Import, ast.ImportFrom))
                        for alias in stmt.names
                    }

                primary = names(node.body)
                fallback = set().union(*(names(h.body) for h in handlers))
                if primary and fallback and primary != fallback:
                    problems.append(f"{path.name}: {sorted(primary ^ fallback)}")
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
