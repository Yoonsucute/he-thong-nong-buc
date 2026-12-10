"""Thống kê dữ liệu trạm thật và script đánh giá LSTM: không cần MySQL hay TensorFlow."""
from datetime import datetime, timedelta
from unittest import TestCase, main
from unittest.mock import MagicMock, patch

from backend import app as api
from backend.ml import evaluate_real_station as evaluator
from backend.ml.real_data import (
    EVAL_TARGET_WINDOWS, contiguous_runs, real_device_filter, summarize,
)
from backend.virtual_devices import LEGACY_PREFIX, VIRTUAL_IDS

NOW = datetime(2026, 12, 10, 21, 40)


def hours(start, count):
    return [start + timedelta(hours=i) for i in range(count)]


def hourly_rows(start, values, device="ESP32_01"):
    return [
        {"device_id": device, "hour": (start + timedelta(hours=i)).strftime("%Y-%m-%d %H:00:00"),
         "temperature": 30.0, "humidity": 60.0, "heat_index": value, "samples": 60}
        for i, value in enumerate(values)
    ]


class RunTests(TestCase):
    def test_gap_of_one_hour_breaks_the_run(self):
        start = datetime(2026, 12, 1, 0)
        runs = contiguous_runs(hours(start, 6) + hours(start + timedelta(hours=7), 3))
        self.assertEqual([run[2] for run in runs], [6, 3])

    def test_duplicate_and_unsorted_hours_are_merged(self):
        start = datetime(2026, 12, 1, 0)
        runs = contiguous_runs([start + timedelta(hours=2), start, start + timedelta(hours=1), start])
        self.assertEqual(runs, [(start, start + timedelta(hours=2), 3)])

    def test_accepts_mysql_hour_strings(self):
        runs = contiguous_runs(["2026-12-01 05:00:00", "2026-12-01 06:00:00"])
        self.assertEqual(runs[0][2], 2)


class SummaryTests(TestCase):
    def test_short_scattered_data_is_not_ready(self):
        # Giống hiện trạng ESP32_01: nhiều đoạn ngắn, dài nhất 6 giờ, đã ngắt.
        start = datetime(2026, 12, 1, 0)
        data = hours(start, 6) + hours(start + timedelta(days=1), 5) + hours(start + timedelta(days=2), 4)
        status = summarize(data, NOW)
        self.assertEqual(status["total_hours"], 15)
        self.assertEqual(status["longest_run_hours"], 6)
        self.assertFalse(status["online"])
        self.assertEqual(status["current_run_hours"], 0)
        self.assertFalse(status["forecast_ready"])
        self.assertEqual(status["eval_windows"], 0)
        self.assertFalse(status["eval_ready"])

    def test_current_run_counts_only_when_station_is_sending(self):
        status = summarize(hours(datetime(2026, 12, 10, 12), 9), NOW)  # 12h..20h, giờ hiện tại 21h
        self.assertTrue(status["online"])
        self.assertEqual(status["current_run_hours"], 9)
        self.assertEqual(status["hours_to_forecast"], 3)
        self.assertFalse(status["forecast_ready"])

    def test_twelve_hours_up_to_now_is_forecast_ready(self):
        status = summarize(hours(datetime(2026, 12, 10, 10), 12), NOW)
        self.assertTrue(status["forecast_ready"])
        self.assertEqual(status["hours_to_forecast"], 0)

    def test_windows_need_seventeen_contiguous_hours(self):
        start = datetime(2026, 12, 1, 0)
        self.assertEqual(summarize(hours(start, 16), NOW)["eval_windows"], 0)
        self.assertEqual(summarize(hours(start, 17), NOW)["eval_windows"], 1)
        self.assertEqual(summarize(hours(start, 20), NOW)["eval_windows"], 4)

    def test_seven_days_contiguous_reaches_evaluation_target(self):
        status = summarize(hours(datetime(2026, 12, 3, 22), 7 * 24), NOW)
        self.assertEqual(status["eval_windows"], EVAL_TARGET_WINDOWS)
        self.assertTrue(status["eval_ready"])

    def test_sql_filter_excludes_every_simulated_station(self):
        where, params = real_device_filter(VIRTUAL_IDS, LEGACY_PREFIX)
        self.assertIn("NOT IN", where)
        self.assertTrue(set(VIRTUAL_IDS).issubset(params))
        self.assertEqual(params[-1], r"VIRTUAL\_%")


class EndpointTests(TestCase):
    def setUp(self):
        self.client = api.app.test_client()
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        db_patch = patch.object(api, "get_db_connection", return_value=self.connection)
        db_patch.start()
        self.addCleanup(db_patch.stop)

    def test_status_reports_real_stations_only_from_measurements(self):
        now = datetime.now(api.LOCAL_TZ).replace(tzinfo=None, minute=0, second=0, microsecond=0)
        self.cursor.fetchall.return_value = hourly_rows(now - timedelta(hours=4), [30, 31, 32, 33, 34])
        response = self.client.get("/api/model/real-data-status")
        self.assertEqual(response.status_code, 200)
        station = response.json["stations"][0]
        self.assertEqual(station["device_id"], "ESP32_01")
        self.assertEqual(station["current_run_hours"], 5)
        self.assertEqual(station["hours_to_forecast"], 7)
        self.assertEqual(response.json["eval_target_windows"], EVAL_TARGET_WINDOWS)
        sql, params = self.cursor.execute.call_args.args
        self.assertIn("NOT IN", sql)
        self.assertIn("ESP32_12", params)

    def test_status_with_no_real_station_is_empty_not_invented(self):
        self.cursor.fetchall.return_value = []
        response = self.client.get("/api/model/real-data-status")
        self.assertEqual(response.json["stations"], [])


class EvaluatorTests(TestCase):
    def test_insufficient_data_returns_message_without_metrics(self):
        rows = hourly_rows(datetime(2026, 12, 1, 0), [30.0] * 16)
        with patch.object(evaluator, "predict_lstm") as predict:
            report = evaluator.evaluate(rows, "ESP32_01", "m.keras", "s.pkl", NOW)
        predict.assert_not_called()
        self.assertEqual(report["result"], "insufficient_data")
        self.assertNotIn("lstm", report)
        self.assertIn("16 giờ", report["message"])

    def test_windows_never_cross_a_gap(self):
        start = datetime(2026, 12, 1, 0)
        rows = hourly_rows(start, [float(i) for i in range(17)])
        rows += hourly_rows(start + timedelta(hours=18), [50.0] * 17)  # bỏ trống giờ thứ 17
        X, y, starts, _ = evaluator.build_windows(rows)
        self.assertEqual(len(X), 2)
        self.assertEqual(X[0], [float(i) for i in range(12)])
        self.assertEqual(y[0], [12.0, 13.0, 14.0, 15.0, 16.0])
        self.assertEqual(X[1], [50.0] * 12)
        self.assertEqual(starts[0], start + timedelta(hours=12))

    def test_missing_heat_index_is_computed_like_the_live_forecast(self):
        rows = hourly_rows(datetime(2026, 12, 1, 0), [None] * 17)
        X, _, _, _ = evaluator.build_windows(rows)
        self.assertEqual(X[0][0], api.calculate_heat_index(30.0, 60.0))

    def test_short_evaluation_is_marked_preliminary_and_compared_to_persistence(self):
        values = [30 + 0.1 * i for i in range(40)]
        rows = hourly_rows(datetime(2026, 12, 1, 0), values)

        def perfect(X, *_):
            import numpy as np
            index = {tuple(values[i:i + 12]): i for i in range(len(values) - 16)}
            return np.asarray([values[index[tuple(w)] + 12:index[tuple(w)] + 17] for w in X])

        with patch.object(evaluator, "predict_lstm", side_effect=perfect):
            report = evaluator.evaluate(rows, "ESP32_01", "m.keras", "s.pkl", NOW)
        self.assertEqual(report["result"], "preliminary")
        self.assertEqual(report["windows"], 24)
        self.assertIn("SƠ BỘ", report["note"])
        self.assertEqual(report["lstm"]["overall"]["mae"], 0.0)
        self.assertGreater(report["persistence"]["overall"]["mae"], 0.0)
        self.assertEqual(report["lstm"]["overall"]["within_1c"], 1.0)

    def test_database_settings_are_read_from_backend_env(self):
        # Chạy script bằng python (không qua Flask) vẫn phải lấy DB_PASSWORD trong backend/.env.
        import pymysql
        import env_file

        with patch.object(env_file, "load_env_file") as load_env, \
                patch.object(pymysql, "connect", side_effect=RuntimeError("stop")):
            with self.assertRaises(RuntimeError):
                evaluator.load_rows("ESP32_01")
        load_env.assert_called_once()

    def test_simulated_station_is_refused(self):
        with self.assertRaises(ValueError):
            evaluator.load_rows("ESP32_12")


if __name__ == "__main__":
    main()
