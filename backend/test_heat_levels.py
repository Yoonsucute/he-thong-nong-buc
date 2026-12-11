"""Thang chỉ số nóng bức NOAA dùng chung: một nguồn ở máy chủ, các nơi khác phải khớp."""
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from . import heat_levels as hl

ROOT = Path(__file__).resolve().parent.parent


class HeatScaleTests(unittest.TestCase):
    def test_noaa_bands_and_labels(self):
        cases = [(20, "safe", "An toàn"), (26.9, "safe", "An toàn"),
                 (27, "caution", "Thận trọng"), (31.9, "caution", "Thận trọng"),
                 (32, "extreme_caution", "Rất thận trọng"), (40.9, "extreme_caution", "Rất thận trọng"),
                 (41, "danger", "Nguy hiểm"), (53.9, "danger", "Nguy hiểm"),
                 (54, "extreme_danger", "Cực kỳ nguy hiểm"), (60, "extreme_danger", "Cực kỳ nguy hiểm")]
        for value, code, label in cases:
            with self.subTest(value=value):
                level = hl.level_for(value)
                self.assertEqual((level["code"], level["label"]), (code, label))
        self.assertEqual(hl.level_for(None)["code"], "unknown")
        self.assertEqual(hl.THRESHOLDS, (27.0, 32.0, 41.0, 54.0))
        self.assertIn("NOAA", hl.SOURCE)
        self.assertIn("National Weather Service", hl.SOURCE)

    def test_alert_list_starts_at_32_and_push_at_41_unless_env_lowers_it(self):
        self.assertEqual(hl.ALERT_LIST_MIN, 32.0)
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(hl.push_threshold(), 41.0)
        with patch.dict("os.environ", {"ALERT_HEAT_INDEX": "33.5"}):
            self.assertEqual(hl.push_threshold(), 33.5)
        for bad in ("", "abc", "nan", "-5", "200"):
            with self.subTest(bad=bad), patch.dict("os.environ", {"ALERT_HEAT_INDEX": bad}):
                self.assertEqual(hl.push_threshold(), 41.0)

    def test_scale_json_lists_every_band_for_web_and_app(self):
        scale = hl.scale_json()
        self.assertEqual([band["code"] for band in scale["levels"]],
                         ["safe", "caution", "extreme_caution", "danger", "extreme_danger"])
        self.assertEqual([band["from"] for band in scale["levels"]], [None, 27.0, 32.0, 41.0, 54.0])
        self.assertEqual(scale["alert_min"], 32.0)
        self.assertIn("NOAA", scale["source"])


class ScaleIsNotHardCodedElsewhereTests(unittest.TestCase):
    """App, firmware và web không được tự đặt ngưỡng khác máy chủ."""

    def test_flutter_constants_match_server(self):
        source = (ROOT / "lib" / "models" / "sensor.dart").read_text(encoding="utf-8")
        match = re.search(r"kHeatLevelThresholds\s*=\s*<double>\[([^\]]*)\]", source)
        self.assertIsNotNone(match, "lib/models/sensor.dart phải khai báo kHeatLevelThresholds")
        self.assertEqual(tuple(float(x) for x in match.group(1).split(",") if x.strip()), hl.THRESHOLDS)
        alert = re.search(r"kAlertLevel\s*=\s*(\d+)", source)
        self.assertEqual(hl.THRESHOLDS[int(alert.group(1)) - 1], hl.ALERT_LIST_MIN)

    def test_firmware_get_warning_uses_the_same_scale(self):
        source = (ROOT / "firmware" / "heatwatch_a7680" / "heatwatch_a7680.ino").read_text(encoding="utf-8")
        body = re.search(r"String getWarning\(float hi\)\s*\{(.*?)\n\}", source, re.S).group(1)
        found = sorted(float(x) for x in re.findall(r"hi >= ([\d.]+)f", body))
        self.assertEqual(tuple(found), hl.THRESHOLDS)
        for label in ("AN TOAN", "THAN TRONG", "RAT THAN TRONG", "NGUY HIEM", "CUC KY NGUY HIEM"):
            self.assertIn(f'"{label}"', body)

    def test_web_reads_the_scale_from_the_server(self):
        from .app import app
        page = app.test_client().get("/").get_data(as_text=True)
        self.assertIn("window.HEATWATCH_SCALE", page)
        self.assertIn('"extreme_caution"', page)
        script = (ROOT / "backend" / "static" / "dashboard.js").read_text(encoding="utf-8")
        self.assertNotRegex(script, r"(heat|value|v|heatIndex)\s*>=\s*(32|38)\b")
        # Thanh phổ màu cũng chia theo thang chung, không viết cứng 32/38.
        self.assertNotRegex(script, r"heat\s*[<>]=?\s*(32|38)\b")
        self.assertNotRegex(script, r"heat\s*-\s*(32|38)\b")

    def test_no_old_32_38_scale_in_templates_or_app_text(self):
        for path in ("backend/templates/index.html", "backend/templates/public.html",
                     "lib/l10n/app_strings.dart"):
            text = (ROOT / path).read_text(encoding="utf-8")
            for old in ("32–38", "≥38", "38 °C", "38°"):
                self.assertNotIn(old, text, f"{path}: {old}")

    def test_web_never_shows_a_rain_chance(self):
        # Trạm chỉ đo có mưa hay không; HeatWatch không dự báo mưa.
        for path in ("backend/static/weather.js", "backend/static/dashboard.js",
                     "backend/templates/index.html", "backend/templates/public.html"):
            text = (ROOT / path).read_text(encoding="utf-8")
            for old in ("Khả năng mưa", "rain_probability", "tránh mưa", "dự báo mưa"):
                self.assertNotIn(old, text, f"{path}: {old}")


if __name__ == "__main__":
    unittest.main()
