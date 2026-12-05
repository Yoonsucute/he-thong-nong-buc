"""Kiểm thử nghiệm thu trạm ảo: các tình huống có thể xảy ra khi chạy thật.

Mỗi test mang mã TCxx khớp với biên bản KIEM_THU_THIET_BI_AO.md. Các tình huống cơ
bản (vị trí, bản tin, theo trạm thật, Open-Meteo, mặc định, không gửi Telegram) nằm
trong backend/test_virtual_devices.py.
"""
from datetime import datetime, timedelta
import json
import logging
import random
import threading
import time
from types import SimpleNamespace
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


class FakeCursor:
    """Cursor giả: trả lời theo câu SQL, ghi lại câu đã chạy."""

    def __init__(self, answer):
        self.answer = answer
        self.executed = []
        self._rows = []
        self.rowcount = 0

    def execute(self, sql, params=()):
        self.executed.append((" ".join(sql.split()), params))
        self._rows = self.answer(" ".join(sql.split()), params)

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_db_api(answer):
    cursor = FakeCursor(answer)
    connection = MagicMock()
    connection.cursor.return_value = cursor
    fake_api = MagicMock()
    fake_api.database.return_value.__enter__.return_value = connection
    return fake_api, cursor


class SensorEdgeCases(TestCase):
    def test_tc07_real_sensor_partly_broken(self):
        """Trạm thật hỏng UV / không báo mưa: lấy Open-Meteo; Open-Meteo cũng lỗi thì UV theo giờ, không mưa."""
        fleet = vd.VirtualFleet(rng=random.Random(7))
        real = {"temperature": 30.0, "humidity": 70.0, "raining": None, "uv": None}
        weather = [{"temperature": 27.0, "humidity": 90.0, "raining": True, "uv": 4.0}] * 8
        with patch.object(vd, "latest_conditions", return_value=real), \
                patch.object(vd, "open_meteo_conditions", return_value=weather):
            result = fleet.conditions(MagicMock(), "ESP32_01", [(10.97, 106.67)] * 8)
        self.assertTrue(all(item["raining"] is True and item["uv"] == 4.0 for item in result))
        self.assertTrue(all(abs(item["temperature"] - 30.0) <= 0.6 + 1e-9 for item in result))  # nhiệt vẫn theo trạm thật
        with patch.object(vd, "latest_conditions", return_value=real), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            result = fleet.conditions(MagicMock(), "ESP32_01", [(10.97, 106.67)] * 8)
        self.assertEqual(fleet.source, "real_device")
        self.assertTrue(all(item["raining"] is False and item["uv"] is None for item in result))
        noon = vd.daylight_uv(datetime(2026, 12, 3, 12, 0))
        message = fleet.payload("ESP32_11", 10.97, 106.67, result[0], 30)
        self.assertLessEqual(message["uv_index"], noon + 0.25)

    def test_tc08_humid_real_device_never_exceeds_100_percent(self):
        """Trạm thật 99,5 % cộng độ lệch +2,5 % vẫn ≤ 100 % và máy chủ nhận bản tin."""
        sent, fake_api = collector()
        real = {"temperature": 27.0, "humidity": 99.5, "raining": True, "uv": 0.0}
        fleet = vd.VirtualFleet(rng=random.Random(8))
        with patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "latest_conditions", return_value=real), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            fleet.send_round(fake_api)
        self.assertEqual(len(sent), 8)
        for message in sent:
            self.assertLessEqual(message["humidity"], 100)
            self.assertEqual(api.finite_number(message["humidity"], "Độ ẩm", 0, 100), message["humidity"])

    def test_tc09_extreme_heat_is_reported_as_danger(self):
        """Trạm thật 41 °C: trạm ảo cũng nóng, chỉ số nóng ≥ 38 (mức nguy hiểm) và trong khoảng hợp lệ."""
        sent, fake_api = collector()
        real = {"temperature": 41.0, "humidity": 60.0, "raining": False, "uv": 11.0}
        with patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "latest_conditions", return_value=real), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            vd.VirtualFleet(rng=random.Random(9)).send_round(fake_api)
        for message in sent:
            self.assertGreaterEqual(message["heat_index"], 38)
            self.assertLess(message["temperature"], 100)
            self.assertGreater(message["uv_index"], 10)

    def test_tc10_real_reading_with_missing_values_counts_as_offline(self):
        fake_api, _ = fake_db_api(lambda sql, params: [{
            "temperature": None, "humidity": 70.0, "rain_detected": None, "uv_index": None,
            "created_at": datetime.now()}])
        self.assertIsNone(vd.latest_conditions(fake_api, "ESP32_01"))
        future = datetime.now() + timedelta(minutes=5)  # đồng hồ lệch: không tin
        fake_api, _ = fake_db_api(lambda sql, params: [{
            "temperature": 30.0, "humidity": 70.0, "rain_detected": 0, "uv_index": 1.0, "created_at": future}])
        self.assertIsNone(vd.latest_conditions(fake_api, "ESP32_01"))

    def test_tc11_bad_open_meteo_answers_are_rejected(self):
        cases = [
            [{"current": {"temperature_2m": 27, "relative_humidity_2m": 120}}],  # độ ẩm vô lý
            [{"current": {"temperature_2m": 99, "relative_humidity_2m": 80}}],  # nhiệt vô lý
            [{"hourly": {}}],  # thiếu "current"
            [{"current": {"temperature_2m": "abc", "relative_humidity_2m": 80}}],
            "not json list",
        ]
        for reply in cases:
            with self.subTest(reply=reply), patch.object(vd, "http_json", return_value=reply):
                self.assertIsNone(vd.open_meteo_conditions(api, [(10.97, 106.67)]))
        with patch.object(vd, "http_json", side_effect=vd.RouteError("timeout", 504, "conditions_timeout")):
            self.assertIsNone(vd.open_meteo_conditions(api, [(10.97, 106.67)]))
        self.assertEqual(vd.open_meteo_conditions(api, []), [])


class AnchorCases(TestCase):
    def test_tc13_two_real_devices_do_not_make_stations_jump(self):
        """Có 2 trạm thật cùng gửi: giữ trạm đã chọn trước, không nhảy qua lại mỗi lượt."""
        def answer(sql, params):
            if "updated_at >= NOW()" in sql:  # truy vấn giữ trạm cũ
                return [{"device_id": "ESP32_01", "latitude": 10.97, "longitude": 106.67}] if params[0] == "ESP32_01" else []
            return [{"device_id": "ESP32_02", "latitude": 10.80, "longitude": 106.70}]  # trạm mới cập nhật hơn
        fake_api, cursor = fake_db_api(answer)
        self.assertEqual(vd.find_anchor(fake_api, prefer="ESP32_01")[0], "ESP32_01")
        self.assertEqual(vd.find_anchor(fake_api)[0], "ESP32_02")
        # Trạm cũ tắt hẳn (không còn trong truy vấn giữ) thì chuyển sang trạm thật khác.
        self.assertEqual(vd.find_anchor(fake_api, prefer="ESP32_09")[0], "ESP32_02")

    def test_tc13b_fleet_remembers_previous_anchor(self):
        sent, fake_api = collector()
        fleet = vd.VirtualFleet(rng=random.Random(13))
        with patch.object(vd, "find_anchor", return_value=ANCHOR) as finder, \
                patch.object(vd, "latest_conditions", return_value=None), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            fleet.send_round(fake_api)
            fleet.send_round(fake_api)
        self.assertIsNone(finder.call_args_list[0].kwargs["prefer"])
        self.assertEqual(finder.call_args_list[1].kwargs["prefer"], "ESP32_01")

    def test_tc14_stations_follow_when_real_device_moves(self):
        sent, fake_api = collector()
        fleet = vd.VirtualFleet(rng=random.Random(14))
        moved = ("ESP32_01", 10.80, 106.70)  # trạm thật được mang sang chỗ khác ~20 km
        with patch.object(vd, "latest_conditions", return_value=None), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            with patch.object(vd, "find_anchor", return_value=ANCHOR):
                fleet.send_round(fake_api)
            with patch.object(vd, "find_anchor", return_value=moved):
                fleet.send_round(fake_api)
        for message in sent[8:]:
            meters = distance(moved[1:], (message["latitude"], message["longitude"])) * 1000
            self.assertLessEqual(meters, 1203)

    def test_tc15_virtual_station_is_never_used_as_anchor(self):
        """VIRTUAL_AROUND=ESP32_12 (trạm ảo): bỏ qua, nếu không trạm ảo tự trôi theo chính nó."""
        fake_api, cursor = fake_db_api(lambda sql, params: [{"device_id": "ESP32_01", "latitude": 10.97, "longitude": 106.67}])
        self.assertEqual(vd.find_anchor(fake_api, "ESP32_12")[0], "ESP32_01")
        self.assertNotIn("ESP32_12", [p[0] for _, p in cursor.executed if p and len(p) == 1])
        self.assertEqual(vd.find_anchor(fake_api, prefer="ESP32_15")[0], "ESP32_01")

    def test_tc15b_anchor_without_location_waits(self):
        fake_api, _ = fake_db_api(lambda sql, params: [{"device_id": "ESP32_01", "latitude": None, "longitude": None}])
        self.assertIsNone(vd.find_anchor(fake_api, "ESP32_01"))


class FakeLockServer:
    """MySQL giả chỉ có GET_LOCK: khóa thuộc về kết nối đã lấy cho tới khi kết nối đóng."""

    def __init__(self):
        self.owner = None
        self.down = False
        self.generation = 0

    def connect(self, api=None):
        if self.down:
            raise ConnectionError("(2003, Can't connect to MySQL server)")
        server = self

        class Connection:
            closed = False
            generation = server.generation

            def cursor(self):
                connection = self

                class Cursor:
                    def execute(self, sql, params):
                        self.ok = 1 if server.owner in (None, connection) else 0
                        if self.ok:
                            server.owner = connection

                    def fetchone(self):
                        return {"ok": self.ok}

                    def __enter__(self):
                        return self

                    def __exit__(self, *exc):
                        return False
                return Cursor()

            def ping(self, reconnect=False):
                if server.down or self.closed or self.generation != server.generation:
                    raise ConnectionError("MySQL server has gone away")

            def close(self):
                self.closed = True
                if server.owner is self:
                    server.owner = None
        return Connection()

    def restart(self):
        """MySQL khởi động lại: mọi kết nối cũ mất, khóa được nhả."""
        self.owner = None
        self.down = False
        self.generation += 1


class DuplicateSenderCases(TestCase):
    def setUp(self):
        self.server = FakeLockServer()
        patcher = patch.object(vd, "connect_mysql", side_effect=self.server.connect)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name, value in (("find_anchor", ANCHOR), ("latest_conditions", None), ("open_meteo_conditions", None)):
            p = patch.object(vd, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)

    def test_tc17_second_sender_backs_off(self):
        """Flask và tool/virtual_devices.py cùng chạy: nơi thứ hai bỏ lượt, không ghi trùng."""
        sent_a, api_a = collector()
        sent_b, api_b = collector()
        flask, tool = vd.VirtualFleet(rng=random.Random(1)), vd.VirtualFleet(rng=random.Random(2))
        for _ in range(5):  # cùng một lúc, bất kể lệch pha thế nào
            flask.send_round(api_a, 30)
            tool.send_round(api_b, 30)
        self.assertEqual(len(sent_a), 8 * 5)
        self.assertEqual(sent_b, [])
        self.assertEqual(tool.source, "duplicate")

    def test_tc17b_sender_stops_and_other_takes_over(self):
        sent_b, api_b = collector()
        flask, tool = vd.VirtualFleet(), vd.VirtualFleet()
        flask.send_round(MagicMock(), 30)
        self.assertIsNone(tool.send_round(api_b, 30))
        flask.lock.release()  # Flask tắt (hoặc tiến trình chết: MySQL tự nhả khóa)
        self.assertEqual(tool.send_round(api_b, 30), ANCHOR)
        self.assertEqual(len(sent_b), 8)

    def test_tc17c_mysql_restart_keeps_single_sender(self):
        sent_a, api_a = collector()
        sent_b, api_b = collector()
        flask, tool = vd.VirtualFleet(), vd.VirtualFleet()
        flask.send_round(api_a, 30)
        self.server.restart()  # kết nối giữ khóa của Flask mất
        tool.send_round(api_b, 30)  # tool lấy được khóa trước
        flask.send_round(api_a, 30)  # Flask thấy mất khóa, xin lại nhưng bị từ chối
        self.assertEqual((len(sent_a), len(sent_b)), (8, 8))
        self.assertEqual(flask.source, "duplicate")

    def test_tc17d_mysql_down_does_not_block_sending_attempt(self):
        self.server.down = True
        self.assertTrue(vd.SenderLock().held(MagicMock()))  # lỗi thật sẽ được báo ở bước gửi


class BackgroundLoopCases(TestCase):
    def run_loop(self, api_obj, rounds, interval=5, **patches):
        """Chạy run_forever đúng `rounds` lượt (stop_event.wait giả, không ngủ thật)."""
        stop = MagicMock()
        counter = {"n": 0}

        def wait(_):
            counter["n"] += 1
        stop.wait.side_effect = wait
        stop.is_set.side_effect = lambda: counter["n"] >= rounds
        logger = MagicMock(spec=logging.Logger)
        vd.run_forever(api_obj, stop, interval=interval, logger=logger)
        return logger

    def test_tc12_no_real_device_logs_once(self):
        with patch.object(vd, "hide_legacy"), patch.object(vd.SenderLock, "held", return_value=True), \
                patch.object(vd, "find_anchor", return_value=None):
            logger = self.run_loop(MagicMock(), rounds=10)
        self.assertEqual(logger.warning.call_count, 1)

    def test_tc18_mysql_down_then_back(self):
        """MySQL tắt giữa chừng: luồng không chết, chỉ ghi lỗi 1 lần, tự gửi lại khi MySQL lên."""
        sent, fake_api = collector()
        state = {"round": 0}

        def flaky_anchor(*args, **kwargs):
            state["round"] += 1
            if 3 <= state["round"] <= 8:
                raise ConnectionError("(2003, Can't connect to MySQL server)")
            return ANCHOR
        with patch.object(vd, "hide_legacy"), patch.object(vd.SenderLock, "held", return_value=True), \
                patch.object(vd, "find_anchor", side_effect=flaky_anchor), \
                patch.object(vd, "latest_conditions", return_value=None), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            logger = self.run_loop(fake_api, rounds=12)
        self.assertEqual(len(sent), 8 * 6)  # 12 lượt − 6 lượt lỗi
        self.assertEqual(logger.exception.call_count, 1)
        self.assertTrue(any("hoạt động lại" in str(call.args[0]) for call in logger.info.call_args_list))

    def test_tc18b_legacy_hide_retried_until_mysql_ready(self):
        calls = {"n": 0}

        def hide(_):
            calls["n"] += 1
            if calls["n"] < 3:
                raise ConnectionError("MySQL chưa chạy")
        with patch.object(vd, "hide_legacy", side_effect=hide), \
                patch.object(vd.SenderLock, "held", return_value=True), \
                patch.object(vd, "find_anchor", return_value=None):
            self.run_loop(MagicMock(), rounds=6)
        self.assertEqual(calls["n"], 3)  # thử lại tới khi được, sau đó không gọi nữa

    def test_tc19_stop_is_immediate(self):
        stop = threading.Event()
        with patch.object(vd, "hide_legacy"), patch.object(vd.SenderLock, "held", return_value=True), \
                patch.object(vd, "find_anchor", return_value=None):
            thread = threading.Thread(target=vd.run_forever, args=(MagicMock(), stop), kwargs={"interval": 30})
            thread.start()
            time.sleep(0.2)
            started = time.monotonic()
            stop.set()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertLess(time.monotonic() - started, 1.0)

    def test_tc20_one_bad_message_does_not_stop_the_fleet(self):
        calls = {"n": 0}

        def on_message(client, userdata, msg):
            calls["n"] += 1
            if calls["n"] == 3:
                raise RuntimeError("lỗi bất ngờ khi lưu 1 bản tin")
        fake_api = MagicMock(on_message=on_message)
        with patch.object(vd, "hide_legacy"), patch.object(vd.SenderLock, "held", return_value=True), \
                patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "latest_conditions", return_value=None), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            self.run_loop(fake_api, rounds=3)
        self.assertEqual(calls["n"], 3 + 8 + 8)  # lượt 1 dừng ở trạm thứ 3, lượt 2–3 đủ 8 trạm

    def test_tc12b_duplicate_warning_once_and_resume_message(self):
        """Bị nơi khác giữ khóa 3 lượt rồi được nhả: cảnh báo 1 lần, báo tiếp tục 1 lần."""
        answers = iter([False, False, False, True, True])
        with patch.object(vd, "hide_legacy"), \
                patch.object(vd.SenderLock, "held", side_effect=lambda api: next(answers)), \
                patch.object(vd, "find_anchor", return_value=ANCHOR), \
                patch.object(vd, "latest_conditions", return_value=None), \
                patch.object(vd, "open_meteo_conditions", return_value=None):
            logger = self.run_loop(MagicMock(), rounds=5, interval=30)
        self.assertEqual(logger.warning.call_count, 1)
        self.assertIn("nơi khác", logger.warning.call_args.args[0])
        self.assertTrue(any("tiếp tục gửi" in call.args[0] for call in logger.info.call_args_list))


class ConfigCases(TestCase):
    def start_with(self, env):
        base = {"VIRTUAL_DEVICES": "1", "VIRTUAL_INTERVAL": "", "VIRTUAL_RADIUS_M": "",
                "VIRTUAL_CENTER": "", "VIRTUAL_AROUND": ""}
        with patch.dict("os.environ", base | env), patch("threading.Thread") as thread:
            self.assertIsNotNone(api.start_virtual_devices())
        return thread.call_args.kwargs["kwargs"]

    def test_tc22_bad_env_values_never_crash_flask(self):
        cases = [  # (biến môi trường, tham số, giá trị dùng, có ghi cảnh báo)
            ({"VIRTUAL_INTERVAL": "abc"}, "interval", 30, True),
            ({"VIRTUAL_INTERVAL": "0"}, "interval", 5, True),  # 0 sẽ ghi MySQL liên tục
            ({"VIRTUAL_INTERVAL": "-10"}, "interval", 5, True),
            ({"VIRTUAL_INTERVAL": "1000"}, "interval", 100, True),  # >120 giây thì trạm hiện offline
            ({"VIRTUAL_INTERVAL": "15.0"}, "interval", 15, False),
            ({"VIRTUAL_RADIUS_M": "nan"}, "radius_m", 1200.0, True),
            ({"VIRTUAL_RADIUS_M": "-5"}, "radius_m", 100.0, True),
            ({"VIRTUAL_RADIUS_M": "99999"}, "radius_m", 5000.0, True),
            ({"VIRTUAL_CENTER": "10.97;106.68"}, "center", None, True),
            ({"VIRTUAL_CENTER": "200,106"}, "center", None, True),
            ({"VIRTUAL_CENTER": " 10.97,106.68 "}, "center", (10.97, 106.68), False),
            ({"VIRTUAL_AROUND": "ESP32_12"}, "anchor_id", None, True),
            ({"VIRTUAL_AROUND": "ESP32_01"}, "anchor_id", "ESP32_01", False),
        ]
        for env, key, expected, warns in cases:
            with self.subTest(env=env):
                if warns:
                    with self.assertLogs(api.app.logger, "WARNING"):
                        self.assertEqual(self.start_with(env)[key], expected)
                else:
                    self.assertEqual(self.start_with(env)[key], expected)

    def test_tc22b_disabled_values(self):
        for value in ("0", "false", "no", ""):
            with self.subTest(value=value), patch.dict("os.environ", {"VIRTUAL_DEVICES": value}):
                self.assertIsNone(api.start_virtual_devices())


class ServerSideCases(TestCase):
    def test_tc23_admin_disabled_virtual_station_is_ignored(self):
        """Quản trị tắt ESP32_13: bản tin của trạm đó bị bỏ qua, không lưu, không cảnh báo."""
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = {"device_id": "ESP32_13", "enabled": 0}
        published = []
        payload = json.dumps({"device_id": "ESP32_13", "temperature": 36.0, "humidity": 70.0}).encode()
        with patch.object(api, "get_db_connection", return_value=connection), \
                patch.object(api, "_schema_ready", True), \
                patch.object(api, "publish_realtime_alert", side_effect=published.append):
            api.on_message(None, None, SimpleNamespace(payload=payload))
        inserts = [c for c in cursor.execute.call_args_list if "INSERT INTO sensor_logs" in c.args[0]]
        self.assertEqual(inserts, [])
        self.assertEqual(published, [])

    def test_tc24_lstm_training_skips_virtual_stations(self):
        from backend.ml import train_model
        captured = {}

        class Cursor(FakeCursor):
            pass
        cursor = Cursor(lambda sql, params: captured.update(sql=sql, params=params) or [
            {"created_at": datetime.now(), "temperature": 30, "humidity": 70, "heat_index": 35}])
        connection = MagicMock()
        connection.cursor.return_value = cursor
        with patch("pymysql.connect", return_value=connection):
            train_model.load_from_mysql()
        self.assertIn("NOT IN", captured["sql"])
        self.assertTrue(set(vd.VIRTUAL_IDS) <= set(captured["params"]))
        self.assertEqual(captured["params"][-1], r"VIRTUAL\_%")

    def test_tc25_legacy_hide_and_purge_only_touch_virtual_rows(self):
        fake_api, cursor = fake_db_api(lambda sql, params: [])
        vd.hide_legacy(fake_api)
        vd.purge(fake_api)
        for sql, params in cursor.executed:
            self.assertTrue(r"VIRTUAL\_%" in params, sql)
            if "DELETE" in sql:
                self.assertIn("device_id IN", sql)
                self.assertNotIn("ESP32_01", params)

    def test_tc26_devices_api_flags_virtual(self):
        self.assertTrue(vd.is_virtual("ESP32_18"))
        self.assertFalse(vd.is_virtual("ESP32_19"))
        self.assertFalse(vd.is_virtual("ESP32_10"))


class LongRunCases(TestCase):
    def test_tc27_one_day_of_rounds_stays_consistent(self):
        """2 880 lượt (1 ngày, 30 giây/lượt): bộ đếm tăng đều, bụi trong khoảng, trạng thái không phình."""
        fleet = vd.VirtualFleet(rng=random.Random(27))
        condition = {"temperature": 30.0, "humidity": 70.0, "raining": False, "uv": 5.0}
        before = {key: dict(value) for key, value in fleet.state.items()}
        last_uptime = before["ESP32_11"]["uptime"]
        for _ in range(2880):
            message = fleet.payload("ESP32_11", 10.97, 106.67, condition, 30)
            self.assertEqual(message["uptime_s"], last_uptime + 30)
            last_uptime = message["uptime_s"]
            self.assertTrue(8 <= message["dust_ug_m3_estimate"] <= 90)
            self.assertTrue(300_000 <= message["free_heap"] <= 320_000)
            self.assertTrue(29.8 <= message["temperature"] <= 30.2)
        self.assertEqual(set(fleet.state), set(vd.VIRTUAL_IDS))
        self.assertEqual(len(fleet.state["ESP32_11"]), 3)

    def test_tc28_uv_follows_daylight(self):
        self.assertEqual(vd.daylight_uv(datetime(2026, 12, 3, 2, 0)), 0.0)
        self.assertEqual(vd.daylight_uv(datetime(2026, 12, 3, 19, 0)), 0.0)
        self.assertAlmostEqual(vd.daylight_uv(datetime(2026, 12, 3, 12, 0)), 10.5)
        self.assertGreater(vd.daylight_uv(datetime(2026, 12, 3, 9, 0)), 5)


if __name__ == "__main__":
    main()
