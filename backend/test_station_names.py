"""Tên trạm hiện cho người dùng: "Trạm 01", không ghi mã mạch "ESP32_01".

Chạy: python -m unittest backend.test_station_names
"""
import unittest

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


if __name__ == "__main__":
    unittest.main()
