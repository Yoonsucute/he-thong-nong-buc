"""Tên trạm hiện cho người dùng: "Trạm 01", không ghi mã mạch "ESP32_01".

Chạy: python -m unittest backend.test_station_names
"""
import re
import unittest
from pathlib import Path

from .station_names import display_name, station_label, station_number


class StationNameTests(unittest.TestCase):
    def test_board_codes_become_station_numbers(self):
        for code, number in [("ESP32_01", "01"), ("esp32_15", "15"), ("ESP32-7", "07"), ("ESP32 12", "12"),
                             ("ESP32_100", "100")]:
            self.assertEqual(station_number(code), number, code)
            self.assertEqual(station_label(code), f"Trạm {number}", code)
            self.assertEqual(station_label(code, english=True), f"Station {number}", code)

    def test_simulated_stations_are_always_labelled(self):
        # Trạm ảo ESP32_11..18 trùng kiểu mã với trạm thật nhưng phải ghi rõ "mô phỏng".
        self.assertEqual(station_label("ESP32_15"), "Trạm mô phỏng 15")
        self.assertEqual(station_label("ESP32_15", english=True), "Simulated station 15")
        self.assertEqual(station_number("ESP32_15"), "15", "người dùng vẫn gọi được 'trạm 15'")
        self.assertEqual(display_name("ESP32_11", "ESP32_11"), "Trạm mô phỏng 11")
        self.assertEqual(display_name("Chợ Bến Thành", "ESP32_12"), "Chợ Bến Thành (mô phỏng)")
        self.assertEqual(display_name("Trạm mô phỏng A", "ESP32_12"), "Trạm mô phỏng A")
        # Trạm thật cùng dải số khác (ESP32_02..10) không bị gắn nhãn.
        self.assertEqual(station_label("ESP32_10"), "Trạm 10")
        self.assertEqual(station_label("ESP32_19"), "Trạm 19")

    def test_virtual_and_other_codes(self):
        self.assertEqual(station_label("VIRTUAL_02"), "Trạm mô phỏng 02")
        self.assertEqual(station_label("VIRTUAL_02", english=True), "Simulated station 02")
        self.assertEqual(station_number("TRAM-A"), "TRAM-A")
        self.assertEqual(station_number(None), "")

    def test_names_set_by_the_admin_are_kept(self):
        self.assertEqual(display_name("Trạm Bình Dương", "ESP32_01"), "Trạm Bình Dương")
        self.assertEqual(display_name("Ảo 01 · Chợ Bến Thành", "VIRTUAL_01"), "Ảo 01 · Chợ Bến Thành (mô phỏng)")
        # Chưa đặt tên (trùng mã, rỗng, hoặc là mã mạch): ghi số trạm.
        for name in ("ESP32_01", "esp32_01", "", None, "  "):
            self.assertEqual(display_name(name, "ESP32_01"), "Trạm 01", repr(name))


class SimulatedStationWebTests(unittest.TestCase):
    """Web (dashboard.js): trạm mô phỏng không được trông như trạm có phần cứng thật."""

    @classmethod
    def setUpClass(cls):
        cls.js = (Path(__file__).resolve().parent / "static" / "dashboard.js").read_text(encoding="utf-8")

    def function_body(self, name):
        start = self.js.index(f"function {name}(")
        return self.js[start:self.js.index("\n  }\n", start)]

    def test_simulated_location_is_not_described_as_gps(self):
        body = self.function_body("locationText")
        self.assertRegex(body, r"is_virtual[^\n]*Vị trí mô phỏng")
        guard = body.index("is_virtual")
        self.assertLess(guard, body.index("ATGM336H"), "phải chặn trạm mô phỏng trước khi ghi GPS ATGM336H")

    def test_simulated_station_has_no_hardware_health(self):
        body = self.function_body("evaluateHardware")
        self.assertIn("is_virtual", body[:400], "trạm mô phỏng phải thoát sớm, không chấm 6/6 phần cứng")
        self.assertIn("không có phần cứng thật", body)
        table = self.function_body("renderDeviceTable") if "function renderDeviceTable(" in self.js else self.js
        self.assertRegex(table, r"is_virtual[^\n]*\n?[^\n]*Không có phần cứng")

    def test_detail_dialog_ignores_simulated_hardware_report(self):
        body = self.function_body("renderDeviceDetailDialog")
        self.assertIn("const hw = device.is_virtual ? {} : (device.hardware || {});", body)
        self.assertIn("Không có (trạm mô phỏng)", body)

    def test_bell_and_warning_count_only_count_real_stations(self):
        # Khớp danh sách cảnh báo (chỉ trạm thật) và chuông của app (A3).
        body = self.function_body("renderDevices")
        self.assertRegex(body, r"const warnings = active\.filter\(\(device\) => !device\.is_virtual && ")


if __name__ == "__main__":
    unittest.main()
