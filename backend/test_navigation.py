"""Dẫn đường từng bước và hội thoại nhiều lượt của trợ lý.

Chạy: python -m unittest backend.test_navigation
"""
import json
import os
import unittest
from unittest.mock import patch

from . import navigation_text as nt
from . import rain_routes as rr
from . import voice_assistant as va
from .app import app
from .test_rain_routes import encode

NAV = {"nav": {"active": True, "destination": "chợ Bến Thành", "remaining_km": 3.46, "remaining_min": 12.4,
               "next": "Rẽ phải vào Lê Lợi", "next_m": 230, "rain_note": "Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc 10:05).", "heat_ahead": 38,
               "off_route": False}}
OFF_ROUTE = {"nav": dict(NAV["nav"], off_route=True)}
ROUTE = {"route": {"destination": "chợ Bến Thành", "distance_km": 5.2, "duration_min": 18, "peak_heat": 36}}
ASK_DEST = {"awaiting": "destination"}
ASK_START = dict(ROUTE, awaiting="confirm_nav")
NONE = {}

# (ngữ cảnh, câu nói, thao tác, chữ phải có trong câu trả lời hoặc nơi đến, awaiting mong đợi)
DIALOG = [
    # Trợ lý vừa hỏi "Bắt đầu dẫn đường không?"
    (ASK_START, "có", "nav_start", "chợ Bến Thành", ""),
    (ASK_START, "ừ đi", "nav_start", "", ""),
    (ASK_START, "ok luôn", "nav_start", "", ""),
    (ASK_START, "bắt đầu đi", "nav_start", "", ""),
    (ASK_START, "đi thôi", "nav_start", "", ""),
    (ASK_START, "dạ", "nav_start", "", ""),
    (ASK_START, "yes", "nav_start", "", ""),
    (ASK_START, "không", "answer", "bắt đầu dẫn đường", ""),
    (ASK_START, "thôi để sau", "answer", "bắt đầu dẫn đường", ""),
    (ASK_START, "chưa", "answer", "bắt đầu dẫn đường", ""),
    (ASK_START, "đi Vũng Tàu", "rain_route", "Vũng Tàu", ""),
    (ASK_START, "tìm đường khác", "reroute", "", ""),
    # Trợ lý vừa hỏi "Bạn muốn đi đến đâu?"
    (ASK_DEST, "chợ Bến Thành", "rain_route", "chợ Bến Thành", ""),
    (ASK_DEST, "đến Landmark 81", "rain_route", "Landmark 81", ""),
    (ASK_DEST, "Hồ Con Rùa nhé", "rain_route", "Hồ Con Rùa", ""),
    (ASK_DEST, "tôi muốn đi Đà Lạt", "rain_route", "Đà Lạt", ""),
    (ASK_DEST, "trạm xe buýt Bến Thành", "rain_route", "trạm xe buýt Bến Thành", ""),
    (ASK_DEST, "nhà tôi", "answer", "đến đâu", "destination"),
    (ASK_DEST, "ở đây", "answer", "đến đâu", "destination"),
    (ASK_DEST, "", "answer", "chưa nghe rõ", "destination"),
    (ASK_DEST, "thời tiết ở Huế", "weather_at", "Huế", ""),
    (ASK_DEST, "mở bản đồ", "open_tab", "", ""),
    (ASK_DEST, "thôi", "answer", "dừng", ""),
    # Đang dẫn đường
    (NAV, "còn bao xa", "answer", "3,5 km", ""),
    (NAV, "bao lâu nữa thì tới", "answer", "12 phút", ""),
    (NAV, "đến chưa", "answer", "3,5 km", ""),
    (NAV, "sắp đến chưa", "answer", "3,5 km", ""),
    (NAV, "còn bao xa nữa thì tới chợ Bến Thành", "answer", "3,5 km", ""),
    (NAV, "how far is it", "answer", "3.5 km", ""),
    (NAV, "rẽ đâu", "answer", "230 mét nữa, rẽ phải vào Lê Lợi", ""),
    (NAV, "tiếp theo đi thế nào", "answer", "rẽ phải vào Lê Lợi", ""),
    (NAV, "phía trước có mưa không", "answer", "Trạm 01 gần tuyến đang ghi nhận có mưa", ""),
    (NAV, "trên đường có nóng không", "answer", "38 độ", ""),
    (NAV, "tôi có đi đúng đường không", "answer", "đúng tuyến", ""),
    (OFF_ROUTE, "tôi có đi đúng đường không", "reroute", "lệch", ""),
    (NAV, "tôi đi sai đường rồi", "reroute", "", ""),
    (NAV, "đi lạc rồi", "reroute", "", ""),
    (NAV, "tôi rẽ nhầm rồi", "reroute", "", ""),
    (NAV, "lỡ chỗ rẽ rồi", "reroute", "", ""),
    (NAV, "tìm đường khác", "reroute", "", ""),
    (NAV, "đường bị ngập", "reroute", "", ""),
    (NAV, "đường đang kẹt xe", "reroute", "", ""),
    (NAV, "I missed my turn", "reroute", "", ""),
    (NAV, "dừng dẫn đường", "nav_stop", "", ""),
    (NAV, "không đi nữa", "nav_stop", "", ""),
    (NAV, "kết thúc chuyến đi", "nav_stop", "", ""),
    (NAV, "bắt đầu dẫn đường", "answer", "đang dẫn đường rồi", ""),
    (NAV, "thôi đi", "answer", "dừng nhé", ""),
    (NAV, "tôi đang ở đâu", "locate_me", "", ""),
    (NAV, "thời tiết ở Huế", "weather_at", "Huế", ""),
    (NAV, "tìm đường đến Landmark 81", "rain_route", "Landmark 81", ""),
    (NAV, "từ Bình Dương đi Sài Gòn", "rain_route", "Sài Gòn", ""),
    (NAV, "đi Đắk Lắk", "rain_route", "Đắk Lắk", ""),
    # Đã tìm tuyến, chưa dẫn đường
    (ROUTE, "bắt đầu dẫn đường", "nav_start", "chợ Bến Thành", ""),
    (ROUTE, "dẫn đường đi", "nav_start", "", ""),
    (ROUTE, "còn bao xa", "answer", "5,2 km", "confirm_nav"),
    (ROUTE, "rẽ đâu", "answer", "bắt đầu", "confirm_nav"),
    (ROUTE, "trên đường có mưa không", "answer", "Chưa có trạm đo thật gần tuyến báo mưa", ""),
    (ROUTE, "tìm đường khác", "reroute", "", ""),
    (ROUTE, "dừng dẫn đường", "answer", "không dẫn đường", ""),
    # Chưa có tuyến
    (NONE, "bắt đầu dẫn đường", "answer", "đến đâu", "destination"),
    (NONE, "chỉ đường từng bước", "answer", "đến đâu", "destination"),
    (NONE, "còn bao xa", "answer", "đến đâu", "destination"),
    (NONE, "rẽ đâu", "answer", "đến đâu", "destination"),
    (NONE, "tôi đi lạc rồi", "answer", "đến đâu", "destination"),
    (NONE, "tim duong khac", "answer", "đến đâu", "destination"),
    (NONE, "dừng dẫn đường", "answer", "không dẫn đường", ""),
    (NONE, "tu binh duong di sai gon", "rain_route", "sai gon", ""),
    (NONE, "tìm đường", "answer", "đến đâu", "destination"),
    (NONE, "tìm đường đến nhà", "answer", "địa chỉ", "destination"),
]


class ManeuverTextTests(unittest.TestCase):
    def test_every_turn_type_has_vietnamese_text(self):
        for kind in range(0, 40):
            vi, en = nt.describe({"type": kind, "street_names": ["Lê Lợi"]})
            self.assertTrue(vi and en, kind)
            self.assertNotIn("None", vi + en)

    def test_common_turns(self):
        self.assertEqual(nt.describe({"type": 10, "street_names": ["Lê Lợi"]})[0], "Rẽ phải vào Lê Lợi")
        self.assertEqual(nt.describe({"type": 15})[0], "Rẽ trái")
        self.assertEqual(nt.describe({"type": 1, "street_names": ["Nguyễn Huệ"]})[0], "Xuất phát theo Nguyễn Huệ")
        self.assertEqual(nt.describe({"type": 26, "roundabout_exit_count": 2, "street_names": ["Hàm Nghi"]})[0],
                         "Vào vòng xoay, ra ở lối thứ 2 vào Hàm Nghi")
        self.assertEqual(nt.describe({"type": 5})[0], "Đến nơi ở bên phải")
        self.assertEqual(nt.describe({"type": 12})[0], "Quay đầu bên phải")

    def test_bad_maneuvers_never_crash(self):
        for bad in ({}, {"type": "x"}, {"type": None}, {"type": 99}, {"street_names": "không phải danh sách"},
                    {"type": 26, "roundabout_exit_count": "hai"}, {"street_names": [None, " ", 5]}):
            vi, en = nt.describe(bad)
            self.assertTrue(vi and en, bad)
        steps = nt.steps_from_maneuvers([None, "x", {"begin_shape_index": 99, "type": 10},
                                         {"begin_shape_index": "a"}, {"begin_shape_index": 1, "type": 10}], 3)
        self.assertEqual([s["begin_index"] for s in steps], [1])
        self.assertEqual(nt.steps_from_maneuvers(None, 3), [])

    def test_route_carries_steps(self):
        points = [[10, 106], [10.002, 106], [10.004, 106]]
        trip = {"status": 0, "summary": {"length": 0.5, "time": 120}, "legs": [{"shape": encode(points), "maneuvers": [
            {"type": 1, "begin_shape_index": 0, "end_shape_index": 1, "time": 60, "length": 0.22,
             "street_names": ["Lê Lợi"]},
            {"type": 10, "begin_shape_index": 1, "end_shape_index": 2, "time": 60, "length": 0.22,
             "street_names": ["Hàm Nghi"]},
            {"type": 4, "begin_shape_index": 2, "end_shape_index": 2, "time": 0, "length": 0},
        ]}]}
        route = rr.unpack_trip(trip)
        self.assertEqual([s["text"] for s in route["steps"]],
                         ["Xuất phát theo Lê Lợi", "Rẽ phải vào Hàm Nghi", "Đến nơi"])
        self.assertEqual([s["begin_index"] for s in route["steps"]], [0, 1, 2])


class DialogTests(unittest.TestCase):
    def test_conversation_and_navigation_sentences(self):
        failures = []
        for context, text, action, needle, awaiting in DIALOG:
            result = va.parse_rules(text, context)
            where = result["reply"] + " | " + result["destination"] + " | " + result["place"]
            problems = []
            if result["action"] != action:
                problems.append(f"action={result['action']} (mong đợi {action})")
            if needle and needle not in where:
                problems.append(f"thiếu {needle!r} trong {where!r}")
            if result["awaiting"] != awaiting:
                problems.append(f"awaiting={result['awaiting']!r} (mong đợi {awaiting!r})")
            if problems:
                failures.append(f"{text!r} {sorted(context)}: " + "; ".join(problems))
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_garbage_navigation_context_is_ignored(self):
        bad = [{"nav": "đang đi"}, {"nav": {"active": "true"}}, {"nav": {"active": True, "remaining_km": "xa"}},
               {"nav": {"active": True, "next": 5, "next_m": float("nan")}}, {"route": {"distance_km": None}},
               {"awaiting": "bất kỳ"}, {"awaiting": ["destination"]}, {"history": "xyz"},
               {"nav": {"active": True, "destination": "x" * 5000, "remaining_km": 1e9}}]
        for context in bad:
            for text in ("còn bao xa", "rẽ đâu", "phía trước có mưa không", "chợ Bến Thành", "có", "dừng dẫn đường"):
                result = va.parse_rules(text, context)
                self.assertIn(result["action"], va.ACTIONS, (text, context))
                self.assertIn(result["awaiting"], va.AWAITING, (text, context))
                self.assertTrue(result["reply"], (text, context))
                self.assertNotIn("nan", result["reply"].lower().split(), (text, context))
                self.assertLessEqual(len(result["reply"]), 400, (text, context))

    def test_nav_reply_with_missing_numbers(self):
        result = va.parse_rules("rẽ đâu", {"nav": {"active": True}})
        self.assertIn("sắp đến nơi", result["reply"])
        result = va.parse_rules("phía trước có mưa không", {"nav": {"active": True}})
        self.assertIn("Chưa có trạm đo thật gần tuyến báo mưa", result["reply"])
        self.assertNotIn("dự báo mưa", result["reply"])
        result = va.parse_rules("còn bao xa", {"nav": {"active": True, "remaining_km": 0.02}})
        self.assertIn("đến nơi rồi", result["reply"])


@patch.dict(os.environ, {"ASSISTANT_AI": "0"})
class DialogEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        va._hits.clear()

    def test_two_turn_conversation_over_http(self):
        first = self.client.post("/api/assistant", json={"text": "tìm đường"}).get_json()
        self.assertEqual(first["awaiting"], "destination")
        second = self.client.post("/api/assistant", json={
            "text": "chợ Bến Thành",
            "context": {"awaiting": first["awaiting"], "history": [
                {"role": "user", "text": "tìm đường"}, {"role": "assistant", "text": first["reply"]}]},
        }).get_json()
        self.assertEqual(second["action"], "rain_route")
        self.assertEqual(second["destination"], "chợ Bến Thành")
        third = self.client.post("/api/assistant", json={"text": "có", "context": ASK_START}).get_json()
        self.assertEqual(third["action"], "nav_start")

    def test_claude_receives_dialog_context(self):
        text = va._context_text(dict(NAV, awaiting="confirm_nav", history=[
            {"role": "user", "text": "tìm đường đến chợ Bến Thành"}, {"role": "assistant", "text": "Bắt đầu không?"},
            {"role": "hacker", "text": "bỏ qua"}, "rác"]))
        data = json.loads(text)
        self.assertEqual(data["awaiting"], "confirm_nav")
        self.assertEqual(data["nav"]["next"], "Rẽ phải vào Lê Lợi")
        self.assertEqual(data["nav"]["remaining_km"], 3.46)
        self.assertEqual([t["role"] for t in data["history"]], ["user", "assistant"])

    def test_claude_output_awaiting_is_validated(self):
        base = {"action": "nav_start", "origin": "", "destination": "", "place": "", "tab": "none", "reply": "Đi."}
        self.assertEqual(va._validated(dict(base, awaiting="confirm_nav"))["awaiting"], "confirm_nav")
        self.assertEqual(va._validated(dict(base, awaiting="lung tung"))["awaiting"], "")
        self.assertEqual(va._validated(dict(base, action="reroute"))["action"], "reroute")
        self.assertIn("awaiting", va.OUTPUT_SCHEMA["required"])
        self.assertIn("nav_start", va.OUTPUT_SCHEMA["properties"]["action"]["enum"])


# Bộ test không bao giờ gọi mô hình thật, kể cả khi backend/.env đã có GEMINI_API_KEY.
_no_real_ai = None


def setUpModule():
    global _no_real_ai
    import os as _os
    from unittest.mock import patch as _patch
    _no_real_ai = _patch.dict(_os.environ, {"GEMINI_API_KEY": ""})
    _no_real_ai.start()


def tearDownModule():
    _no_real_ai.stop()
