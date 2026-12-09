"""Trạm ảo: vị trí quanh trạm thật, số đo từ Open-Meteo, bản tin giống firmware, không gửi Telegram/Zalo."""
import json
import random
from unittest import TestCase, main
from unittest.mock import MagicMock, patch

from backend import app as api
from backend import virtual_devices as vd
from backend.rain_routes import distance

ANCHOR = ("ESP32_01", 10.974163, 106.678534)


def collector():
    sent = []
    fake_api = MagicMock(on_message=lambda client, userdata, msg: sent.append(json.loads(msg.payload)))
    return sent, fake_api


class VirtualDeviceTests(TestCase):
    def test_stations_are_spread_irregularly_within_1_2_km(self):
        points = [vd.station_position(ANCHOR[1], ANCHOR[2], i) for i in range(8)]
        meters = [distance(ANCHOR[1:], point) * 1000 for point in points]
        self.assertTrue(all(400 <= m <= 1201 for m in meters), meters)
        self.assertGreater(max(meters) - min(meters), 500)  # không phải vòng tròn đều
        gaps = [distance(a, b) * 1000 for i, a in enumerate(points) for b in points[i + 1:]]
        self.assertGreater(min(gaps), 400)
        # Vẫn trong bán kính 2 km mà chỉ đường dùng số đo ESP32.
        self.assertLess(max(meters), 2000)

    def test_ids_look_real_and_are_recognised_as_virtual(self):
        self.assertEqual(vd.VIRTUAL_IDS[0], "ESP32_11")
        self.assertEqual(len(vd.VIRTUAL_IDS), 8)
        self.assertTrue(all(api.valid_device_id(device_id) for device_id in vd.VIRTUAL_IDS))
        self.assertTrue(vd.is_virtual("ESP32_15"))
        self.assertTrue(vd.is_virtual("VIRTUAL_03"))
        self.assertFalse(vd.is_virtual("ESP32_01"))
        self.assertFalse(vd.is_virtual("ESP32_02"))

    def test_payload_has_full_firmware_hardware_block(self):
        fleet = vd.VirtualFleet(rng=random.Random(1))
        condition = {"temperature": 29.2, "humidity": 76.6, "raining": False, "uv": 3.0}
        message = fleet.payload("ESP32_11", 10.975, 106.6785, condition, 30)
        diagnostics = api.extract_hardware_diagnostics(message)
        self.assertEqual(set(diagnostics["components"]),
                         {"sht31", "oled", "sim4g", "gps", "uv", "rain", "dust"})
        self.assertTrue(all(part["ok"] for part in diagnostics["components"].values()))
        self.assertEqual(diagnostics["lte"], "ONLINE")
        uv, rain, dust = api.environment_readings(message)
        self.assertAlmostEqual(uv, 3.0, delta=0.25)
        self.assertIs(rain, False)
        self.assertGreater(dust, 0)
        self.assertAlmostEqual(message["temperature"], 29.2, delta=0.25)
        self.assertAlmostEqual(message["humidity"], 76.6, delta=1.01)
        # GPS dao động vài mét quanh vị trí đặt trạm.
        self.assertLess(distance((10.975, 106.6785), (message["latitude"], message["longitude"])) * 1000, 3)

    def test_uses_open_meteo_when_real_device_is_off(self):
        sent, fake_api = collector()
        fleet = vd.VirtualFleet(rng=random.Random(2))
        weather = [{"temperature": 26.0 + i * 0.1, "humidity": 90.0, "raining": True, "uv": 0.0} for i in range(8)]
        with patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "open_meteo_conditions", return_value=weather) as open_meteo, \
                patch.object(vd, "latest_conditions", return_value=None):
            self.assertEqual(fleet.send_round(fake_api), ANCHOR)
        self.assertEqual(fleet.source, "open_meteo")
        points = open_meteo.call_args.args[1]
        self.assertEqual(len(points), 8)
        self.assertEqual([m["device_id"] for m in sent], list(vd.VIRTUAL_IDS))
        for index, message in enumerate(sent):
            self.assertAlmostEqual(message["temperature"], 26.0 + index * 0.1, delta=0.25)
            self.assertAlmostEqual(message["humidity"], 90.0, delta=1.01)
            self.assertTrue(message["rain_detected"])  # mưa theo Open-Meteo
            meters = distance(ANCHOR[1:], (message["latitude"], message["longitude"])) * 1000
            self.assertAlmostEqual(meters, 1200 * vd.PLACEMENTS[index][1], delta=3)
            self.assertTrue(message["gps_valid"])

    def test_follows_real_device_while_it_is_online(self):
        sent, fake_api = collector()
        fleet = vd.VirtualFleet(rng=random.Random(3))
        real = {"temperature": 30.0, "humidity": 73.6, "raining": False, "uv": None}  # UV thật hỏng
        weather = [{"temperature": 26.9, "humidity": 90.0, "raining": True, "uv": 2.5}] * 8
        with patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "latest_conditions", return_value=real) as latest, \
                patch.object(vd, "open_meteo_conditions", return_value=weather):
            fleet.send_round(fake_api)
        self.assertEqual(latest.call_args.args[1], "ESP32_01")
        self.assertEqual(fleet.source, "real_device")
        self.assertEqual(len(sent), 8)
        for index, message in enumerate(sent):
            dt, dh = vd.OFFSETS[index]
            self.assertAlmostEqual(message["temperature"], 30.0 + dt, delta=0.25)
            self.assertAlmostEqual(message["humidity"], 73.6 + dh, delta=1.01)
            self.assertLessEqual(abs(message["temperature"] - 30.0), 0.85)  # gần giống trạm thật
            self.assertFalse(message["rain_detected"])  # mưa theo cảm biến thật
            self.assertAlmostEqual(message["uv_index"], 2.5, delta=0.25)  # UV thật hỏng -> Open-Meteo

    def test_defaults_when_no_real_device_and_open_meteo_fails(self):
        sent, fake_api = collector()
        fleet = vd.VirtualFleet(rng=random.Random(4))
        with patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "latest_conditions", return_value=None), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            fleet.send_round(fake_api)
        self.assertEqual(fleet.source, "default")
        self.assertEqual(len(sent), 8)

    def test_latest_conditions_ignores_stale_or_missing_readings(self):
        from datetime import datetime, timedelta
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        fake_api = MagicMock()
        fake_api.database.return_value.__enter__.return_value = connection
        fresh = {"temperature": 29.8, "humidity": 74.7, "rain_detected": 0, "uv_index": None,
                 "created_at": datetime.now() - timedelta(seconds=20)}
        cursor.fetchone.return_value = fresh
        self.assertEqual(vd.latest_conditions(fake_api, "ESP32_01"),
                         {"temperature": 29.8, "humidity": 74.7, "raining": False, "uv": None})
        cursor.fetchone.return_value = fresh | {"created_at": datetime.now() - timedelta(minutes=5)}
        self.assertIsNone(vd.latest_conditions(fake_api, "ESP32_01"))
        cursor.fetchone.return_value = None
        self.assertIsNone(vd.latest_conditions(fake_api, "ESP32_01"))
        self.assertIsNone(vd.latest_conditions(fake_api, None))

    def test_open_meteo_parses_one_request_for_all_points(self):
        reply = [{"current": {"temperature_2m": 26.9, "relative_humidity_2m": 90, "uv_index": 0.0,
                              "precipitation": 0.4}},
                 {"current": {"temperature_2m": 27.1, "relative_humidity_2m": 88, "uv_index": 1.2,
                              "precipitation": 0.0}}]
        with patch.object(vd, "http_json", return_value=reply) as http:
            result = vd.open_meteo_conditions(api, [(10.97, 106.67), (10.98, 106.68)])
        self.assertEqual(http.call_count, 1)
        self.assertEqual(http.call_args.kwargs["params"]["latitude"], "10.970,10.980")
        self.assertEqual(result[0], {"temperature": 26.9, "humidity": 90.0, "uv": 0.0, "raining": True})
        self.assertFalse(result[1]["raining"])
        with patch.object(vd, "http_json", side_effect=vd.RouteError("x", 503, "conditions_unavailable")):
            self.assertIsNone(vd.open_meteo_conditions(api, [(10.97, 106.67)]))
        with patch.object(vd, "http_json", return_value=reply[:1]):  # thiếu điểm
            self.assertIsNone(vd.open_meteo_conditions(api, [(10.97, 106.67), (10.98, 106.68)]))

    def test_send_round_waits_when_no_real_device_has_location(self):
        fake_api = MagicMock()
        with patch.object(vd, "find_anchor", return_value=None):
            self.assertIsNone(vd.VirtualFleet().send_round(fake_api))
        fake_api.on_message.assert_not_called()

    def test_fixed_center_does_not_need_a_real_device(self):
        sent, fake_api = collector()
        weather = [{"temperature": 27.0, "humidity": 85.0, "raining": False, "uv": None}] * 8
        with patch.object(vd, "find_anchor") as anchor, \
                patch.object(vd, "open_meteo_conditions", return_value=weather):
            vd.VirtualFleet(center=(10.77, 106.70)).send_round(fake_api)
        anchor.assert_not_called()
        self.assertEqual(len(sent), 8)

    def test_virtual_alert_reaches_app_but_not_telegram_or_zalo(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.lastrowid = 7
        published = []
        payload = json.dumps({"device_id": "ESP32_12", "temperature": 35.0, "humidity": 70.0}).encode()
        with patch.object(api, "get_db_connection", return_value=connection), \
                patch.object(api, "_schema_ready", True), \
                patch.object(api, "publish_realtime_alert", side_effect=published.append), \
                patch.object(api, "dispatch_alert_async") as dispatch:
            cursor.fetchone.return_value = None
            api.on_message(None, None, MagicMock(payload=payload))
            self.assertEqual(len(published), 1)
            dispatch.assert_not_called()
            cursor.fetchone.return_value = None
            api.on_message(None, None, MagicMock(payload=payload.replace(b"ESP32_12", b"ESP32_01")))
            dispatch.assert_called_once()

    def test_flask_thread_only_starts_when_enabled(self):
        with patch.dict("os.environ", {"VIRTUAL_DEVICES": "0"}):
            self.assertIsNone(api.start_virtual_devices())
        with patch.dict("os.environ", {"VIRTUAL_DEVICES": "1", "VIRTUAL_INTERVAL": "60"}), \
                patch("threading.Thread") as thread:
            stop = api.start_virtual_devices()
        self.assertIsNotNone(stop)
        kwargs = thread.call_args.kwargs["kwargs"]
        self.assertEqual(kwargs["interval"], 60)
        self.assertEqual(kwargs["radius_m"], 1200.0)
        thread.return_value.start.assert_called_once()


if __name__ == "__main__":
    main()
