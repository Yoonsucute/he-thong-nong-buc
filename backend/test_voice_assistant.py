import json
import os
import unittest
from unittest.mock import patch

import anthropic
import httpx2 as httpx

from . import voice_assistant as va
from .app import app


def fake_claude(handler):
    """Client Claude thật nhưng mọi yêu cầu HTTP đi vào handler, không ra mạng."""
    return anthropic.Anthropic(
        api_key="test-key", max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def message_response(payload, stop_reason="end_turn"):
    return httpx.Response(200, json={
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 30},
    })


class RuleParserTests(unittest.TestCase):
    def check(self, text, action, **fields):
        result = va.parse_rules(text)
        self.assertEqual(result["action"], action, text)
        for key, value in fields.items():
            self.assertEqual(result[key], value, text)
        self.assertTrue(result["reply"])

    def test_route_to_destination_from_current_location(self):
        self.check("Tìm đường tránh mưa đến chợ Bến Thành", "rain_route", origin="", destination="chợ Bến Thành")

    def test_toi_meaning_me_is_not_read_as_destination(self):
        self.check("tìm đường cho tôi tới Đại học Thủ Dầu Một nhé", "rain_route",
                   origin="", destination="Đại học Thủ Dầu Một")

    def test_route_with_named_origin(self):
        self.check("chỉ đường từ Bến xe Miền Đông đến sân bay Tân Sơn Nhất", "rain_route",
                   origin="Bến xe Miền Đông", destination="sân bay Tân Sơn Nhất")

    def test_here_origin_means_current_location(self):
        self.check("tìm đường tránh mưa từ đây đến Hồ Con Rùa", "rain_route", origin="", destination="Hồ Con Rùa")

    def test_typed_without_accents(self):
        self.check("tim duong den cho ben thanh", "rain_route", destination="cho ben thanh")

    def test_route_without_destination_asks_back(self):
        self.check("tìm đường", "answer")

    def test_weather_when_the_mic_drops_or_mishears_tiet(self):
        # Người dùng báo 08/12: micro nghe "thời tiết Thủ Dầu Một" thành "thời Thủ Dầu Một".
        self.check("thời Thủ Dầu Một thế nào", "weather_at", place="Thủ Dầu Một")
        self.check("thời tiếc ở Huế", "weather_at", place="Huế")
        self.check("thời Đà Nẵng có mưa không", "weather_at", place="Đà Nẵng")
        # "thôi", "thời gian" không phải hỏi thời tiết.
        self.assertNotEqual(va.parse_rules("thời gian đi Huế bao lâu")["action"], "weather_at")
        self.assertNotEqual(va.parse_rules("thôi dẫn đường")["action"], "weather_at")

    def test_calling_the_assistant_is_not_a_place(self):
        # Người dùng báo 17/12: nói "Alo" thì trợ lý hỏi "tìm đường đến Alo hay xem thời tiết ở Alo?".
        for text in ("Alo.", "alo alo", "Ê trợ lý", "trợ lý ơi", "Bạn có đó không?", "nghe rõ không"):
            result = va.parse_rules(text)
            self.assertEqual(result["action"], "answer", text)
            self.assertEqual(result["awaiting"], "", text)
            self.assertNotIn("Alo", result["reply"], text)
        # Gọi rồi nói luôn việc cần làm thì vẫn làm việc đó.
        self.check("Alo, tìm đường đến chợ Bến Thành", "rain_route", destination="chợ Bến Thành")

    def test_small_talk_answers_without_the_model(self):
        # Gemini lỗi mạng (17/12, 21:45) thì "Bạn ăn cơm chưa?" vẫn được đáp thân thiện, không nói "chưa hiểu".
        for text in ("Bạn ăn cơm chưa?", "bạn có khỏe không", "bạn tên gì"):
            reply = va.parse_rules(text)["reply"]
            self.assertNotIn("chưa hiểu", reply, text)

    def test_short_question_with_a_place_asks_what_to_do(self):
        # "Đà Lạt thế nào" chưa rõ hỏi thời tiết hay muốn đi: hỏi lại, không tự đoán.
        self.check("Thủ Dầu Một thế nào", "answer", destination="Thủ Dầu Một", awaiting="intent")
        self.check("Đà Lạt ra sao", "answer", destination="Đà Lạt", awaiting="intent")
        self.check("hôm nay Cần Thơ thế nào", "answer", destination="Cần Thơ", awaiting="intent")
        self.assertEqual(va.parse_rules("bạn thế nào")["action"], "answer")
        self.assertEqual(va.parse_rules("dạo này thế nào")["action"], "answer")

    def test_place_names_with_thoi_are_kept_whole(self):
        self.check("Bình Thới có mưa không", "weather_at", place="Bình Thới")

    def test_weather_at_place_and_here(self):
        self.check("thời tiết ở Đà Lạt thế nào", "weather_at", place="Đà Lạt")
        self.check("hôm nay có nóng không", "weather_at", place="")

    def test_tabs_and_location(self):
        self.check("mở bản đồ", "open_tab", tab="map")
        self.check("có cảnh báo gì không", "open_tab", tab="alerts")
        self.check("mở cài đặt", "open_tab", tab="settings")
        self.check("tôi đang ở đâu", "locate_me")

    def test_unknown_command(self):
        self.check("hát một bài đi", "answer")


@patch.dict(os.environ, {"ASSISTANT_AI": "0"})
class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        va._hits.clear()

    def test_rules_answer_without_ai(self):
        response = self.client.post("/api/assistant", json={"text": "tìm đường đến chợ Bến Thành"})
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["action"], "rain_route")
        self.assertEqual(body["destination"], "chợ Bến Thành")
        self.assertEqual(body["source"], "rules")

    def test_rejects_empty_and_long_text(self):
        self.assertEqual(self.client.post("/api/assistant", json={"text": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/api/assistant", json={}).status_code, 400)
        self.assertEqual(self.client.post("/api/assistant", json={"text": "a" * 301}).status_code, 400)

    def test_rate_limit_per_client(self):
        for _ in range(20):
            self.assertEqual(self.client.post("/api/assistant", json={"text": "mở bản đồ"}).status_code, 200)
        self.assertEqual(self.client.post("/api/assistant", json={"text": "mở bản đồ"}).status_code, 429)

    def test_status(self):
        self.assertEqual(self.client.get("/api/assistant/status").get_json(), {"ai": False, "provider": "rules"})

    def post_raw(self, data, content_type="application/json"):
        return self.client.post("/api/assistant", data=data, content_type=content_type)

    def test_bad_bodies_are_rejected_not_crashed(self):
        for data, content_type in [
            ("không phải json", "application/json"),
            ("[1, 2, 3]", "application/json"),
            ('"tìm đường"', "application/json"),
            ("null", "application/json"),
            ("text=mở bản đồ", "application/x-www-form-urlencoded"),
            ("", "application/json"),
        ]:
            response = self.post_raw(data, content_type)
            self.assertEqual(response.status_code, 400, data)
            self.assertIn("error", response.get_json())

    def test_text_must_be_a_string(self):
        for text in (123, 1.5, True, ["mở bản đồ"], {"a": 1}):
            response = self.client.post("/api/assistant", json={"text": text})
            self.assertEqual(response.status_code, 400, text)
        self.assertEqual(self.client.post("/api/assistant", json={"text": None}).status_code, 400)

    def test_length_boundary_and_whitespace(self):
        self.assertEqual(self.client.post("/api/assistant", json={"text": "a" * 300}).status_code, 200)
        self.assertEqual(self.client.post("/api/assistant", json={"text": "a" * 301}).status_code, 400)
        # Khoảng trắng thừa bị gộp trước khi đếm độ dài.
        spaced = "mở   bản\n\tđồ" + " " * 400
        body = self.client.post("/api/assistant", json={"text": spaced}).get_json()
        self.assertEqual(body["tab"], "map")

    def test_unicode_emoji_and_markup(self):
        for text in ("🙂🙂🙂", "tìm đường đến 🏠", "<script>alert(1)</script>", "'; DROP TABLE x; --",
                     "ｔìｍ đường đến chợ", "​​"):
            response = self.client.post("/api/assistant", json={"text": text})
            self.assertIn(response.status_code, (200, 400), text)
            if response.status_code == 200:
                body = response.get_json()
                self.assertIn(body["action"], va.ACTIONS, text)
                self.assertTrue(body["reply"], text)

    def test_decomposed_vietnamese_is_understood(self):
        import unicodedata
        text = unicodedata.normalize("NFD", "tìm đường đến chợ Bến Thành")
        body = self.client.post("/api/assistant", json={"text": text}).get_json()
        self.assertEqual(body["action"], "rain_route")
        self.assertEqual(unicodedata.normalize("NFC", body["destination"]), "chợ Bến Thành")

    def test_garbage_context_is_ignored(self):
        contexts = [
            None, "map", 42, [], {"stations": "nhiều"}, {"stations": [1, "a", None, {}]},
            {"stations": [{"id": "ESP32_01", "heat_index": "nóng"}, {"id": "ESP32_02", "heat_index": float("nan")}]},
            {"stations": [{"id": "X" * 5000, "heat_index": 40, "online": True}]},
            {"stations": [{"id": "ESP32_09", "heat_index": True}]},
        ]
        for context in contexts:
            for text in ("trạm nào nóng nhất", "có bao nhiêu trạm", "trạm ESP32_01", "mở bản đồ"):
                response = self.client.post(
                    "/api/assistant", data=json.dumps({"text": text, "context": context}, allow_nan=True),
                    content_type="application/json")
                self.assertEqual(response.status_code, 200, (text, context))
                body = response.get_json()
                self.assertIn(body["action"], va.ACTIONS)
                self.assertLessEqual(len(body["reply"]), 220, (text, context))
                self.assertNotIn("nan", body["reply"].lower().split())
            va._hits.clear()


@patch.dict(os.environ, {"ASSISTANT_AI": "1", "ASSISTANT_MODEL": "claude-opus-5-5", "ASSISTANT_PROVIDER": "claude"})
class ClaudeTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        va._hits.clear()
        self.requests = []

    def use(self, handler):
        def capture(request):
            self.requests.append(request)
            return handler(request)
        return patch.object(va, "_client", fake_claude(capture))

    def test_claude_action_is_returned(self):
        payload = {"action": "rain_route", "origin": "", "destination": "Chợ Thủ Dầu Một",
                   "place": "", "tab": "none", "reply": "Đang tìm đường tránh mưa tới chợ Thủ Dầu Một."}
        with self.use(lambda _: message_response(payload)):
            response = self.client.post("/api/assistant", json={
                "text": "dẫn tôi ra chợ Thủ Dầu Một mà né mưa",
                "context": {"tab": "map", "stations": [{"id": "ESP32_01", "temperature": 33.1, "x": "bỏ"}]},
            })
        body = response.get_json()
        self.assertEqual(body["source"], "claude")
        self.assertEqual(body["destination"], "Chợ Thủ Dầu Một")
        sent = json.loads(self.requests[0].content)
        self.assertEqual(sent["model"], "claude-opus-5-5")
        self.assertEqual(sent["fallbacks"], "default")
        self.assertEqual(sent["output_config"]["effort"], "low")
        self.assertEqual(sent["output_config"]["format"]["schema"], va.OUTPUT_SCHEMA)
        self.assertIn("server-side-fallback-2026-07-01", self.requests[0].headers["anthropic-beta"])
        # Ngữ cảnh chỉ giữ các trường cho phép.
        self.assertIn("ESP32_01", sent["messages"][0]["content"])
        self.assertNotIn("bỏ", sent["messages"][0]["content"])

    def test_model_without_fallbacks_uses_plain_endpoint(self):
        payload = {"action": "open_tab", "origin": "", "destination": "", "place": "",
                   "tab": "alerts", "reply": "Mở cảnh báo."}
        with patch.dict(os.environ, {"ASSISTANT_MODEL": "claude-haiku-5-5"}), \
                self.use(lambda _: message_response(payload)):
            body = self.client.post("/api/assistant", json={"text": "xem cảnh báo"}).get_json()
        self.assertEqual(body["tab"], "alerts")
        sent = json.loads(self.requests[0].content)
        self.assertNotIn("fallbacks", sent)

    def test_invalid_claude_output_falls_back_to_rules(self):
        bad = {"action": "rain_route", "origin": "", "destination": "", "place": "",
               "tab": "none", "reply": "?"}
        with self.use(lambda _: message_response(bad)):
            body = self.client.post("/api/assistant", json={"text": "tìm đường đến Hồ Gươm"}).get_json()
        self.assertEqual(body["source"], "rules")
        self.assertEqual(body["destination"], "Hồ Gươm")

    def test_refusal_and_api_errors_fall_back_to_rules(self):
        with self.use(lambda _: message_response({}, stop_reason="refusal")):
            self.assertEqual(self.client.post("/api/assistant", json={"text": "mở bản đồ"}).get_json()["source"], "rules")
        for status in (401, 429, 500):
            with self.use(lambda _, s=status: httpx.Response(s, json={"type": "error", "error": {"type": "x", "message": "x"}})):
                body = self.client.post("/api/assistant", json={"text": "mở bản đồ"}).get_json()
            self.assertEqual(body["source"], "rules", status)
            self.assertEqual(body["tab"], "map")

    def test_connection_error_falls_back_to_rules(self):
        def boom(request):
            raise httpx.ConnectError("offline", request=request)
        with self.use(boom):
            body = self.client.post("/api/assistant", json={"text": "mở cài đặt"}).get_json()
        self.assertEqual(body["source"], "rules")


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


if __name__ == "__main__":
    unittest.main()
