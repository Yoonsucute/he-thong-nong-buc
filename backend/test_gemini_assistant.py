"""Trợ lý dùng Gemini (gói miễn phí) làm mô hình: nghiệp vụ và quyền hạn y như khi dùng Claude.

Không gọi mạng thật: mọi yêu cầu tới Gemini đi qua va._gemini_post và được giả lập.
Chạy: python -m unittest backend.test_gemini_assistant
"""
import io
import json
import re
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from . import voice_assistant as va
from .app import app

NO_AI_KEYS = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "ANTHROPIC_PROFILE": ""}


def gemini_reply(payload, finish="STOP"):
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]},
                            "finishReason": finish}]}


def proposal(**fields):
    base = {"action": "answer", "origin": "", "destination": "", "place": "", "tab": "none", "reply": "",
            "awaiting": "", "depart_minutes": 0}
    base.update(fields)
    return base


def http_error(status, message="x"):
    body = io.BytesIO(json.dumps({"error": {"code": status, "message": message}}).encode())
    return HTTPError("https://generativelanguage.googleapis.com", status, message, {}, body)


@patch.dict(os.environ, dict(NO_AI_KEYS, GEMINI_API_KEY="test-gemini-key", GEMINI_MODEL="gemini-3.5-flash-lite",
                             ASSISTANT_PROVIDER="auto", ASSISTANT_AI="auto"))
class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        va._hits.clear()
        va._gemini_body_style = None
        va._gemini_cooldown_until = 0.0
        self.sent = []

    def use(self, *answers):
        """Lần lượt trả các answers (dict = phản hồi, Exception = lỗi) cho mỗi lần gọi Gemini."""
        queue = list(answers)

        def fake(url, body, key, timeout):
            self.sent.append({"url": url, "body": body, "key": key, "timeout": timeout})
            answer = queue.pop(0) if queue else answers[-1]
            if isinstance(answer, BaseException):
                raise answer
            return answer
        return patch.object(va, "_gemini_post", side_effect=fake)

    def ask(self, text, context=None):
        return self.client.post("/api/assistant", json={"text": text, "context": context or {}}).get_json()

    def test_provider_choice(self):
        self.assertEqual(va.ai_provider(), "gemini")
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            self.assertIsNone(va.ai_provider())
        with patch.dict(os.environ, {"ASSISTANT_PROVIDER": "rules"}):
            self.assertIsNone(va.ai_provider())
        with patch.dict(os.environ, {"ASSISTANT_AI": "0"}):
            self.assertIsNone(va.ai_provider())
        # Có cả hai khóa: auto ưu tiên Gemini; chọn hẳn claude thì dùng Claude.
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test"}):
            self.assertEqual(va.ai_provider(), "gemini")
            with patch.dict(os.environ, {"ASSISTANT_PROVIDER": "claude"}):
                self.assertEqual(va.ai_provider(), "claude")
        status = self.client.get("/api/assistant/status").get_json()
        self.assertEqual(status, {"ai": True, "provider": "gemini"})

    def test_valid_gemini_action_is_used(self):
        with self.use(gemini_reply(proposal(action="rain_route", destination="Chợ Thủ Dầu Một",
                                            reply="Đang tìm đường tránh nóng tới chợ Thủ Dầu Một."))):
            body = self.ask("dẫn tôi ra chợ Thủ Dầu Một nhé",
                            {"tab": "map", "stations": [{"id": "ESP32_01", "temperature": 33.1, "x": "bỏ"}]})
        self.assertEqual(body["source"], "gemini")
        self.assertEqual(body["action"], "rain_route")
        self.assertEqual(body["destination"], "Chợ Thủ Dầu Một")
        sent = self.sent[0]
        self.assertIn("models/gemini-3.5-flash-lite:generateContent", sent["url"])
        self.assertEqual(sent["key"], "test-gemini-key")
        self.assertNotIn("test-gemini-key", sent["url"])  # khóa đi trong header, không nằm trên URL
        self.assertEqual(sent["body"]["systemInstruction"]["parts"][0]["text"], va.SYSTEM_PROMPT)
        user_text = sent["body"]["contents"][-1]["parts"][0]["text"]
        self.assertIn("ESP32_01", user_text)
        self.assertNotIn("bỏ", user_text)  # chỉ gửi các trường cho phép
        self.assertEqual(sent["body"]["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(sent["body"]["generationConfig"]["responseJsonSchema"], va.OUTPUT_SCHEMA)

    def test_account_data_is_never_sent(self):
        with self.use(gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."))):
            self.ask("mở bản đồ", {"signed_in": True, "phone": "0912345678", "token": "secret-token",
                                  "account": {"phone": "0912345678"}})
        text = json.dumps(self.sent[0]["body"], ensure_ascii=False)
        for leaked in ("0912345678", "secret-token", "signed_in", "phone"):
            self.assertNotIn(leaked, text)

    def test_enforce_still_decides(self):
        cases = [
            # Dẫn đường khi chưa có tuyến.
            ("bắt đầu dẫn đường đi", proposal(action="nav_start", reply="Bắt đầu dẫn đường."), {}),
            # Nhắc trạm không có trong danh sách.
            ("trạm nào nóng nhất", proposal(action="answer", reply="Trạm 99 nóng nhất, 45 độ."),
             {"stations": [{"id": "ESP32_01", "online": True, "heat_index": 36.0}]}),
            # Bịa số đo.
            ("trạm 1 bao nhiêu độ", proposal(action="answer", reply="Trạm 01 đang 47 độ."),
             {"stations": [{"id": "ESP32_01", "online": True, "temperature": 33.0, "heat_index": 36.0}]}),
            # Đoán tìm đường chỉ vì nghe tên nơi (bộ luật hỏi lại, không gửi Gemini).
            ("Đà Lạt", proposal(action="rain_route", destination="Đà Lạt", reply="Đang tìm đường."), {}),
        ]
        for text, guess, context in cases:
            with self.subTest(text=text), self.use(gemini_reply(guess)):
                body = self.ask(text, context)
                self.assertEqual(body["source"], "rules", text)
                self.assertNotEqual((body["action"], body["reply"]), (guess["action"], guess["reply"]), text)

    def test_harmful_request_is_refused_without_calling_gemini(self):
        with self.use(gemini_reply(proposal(reply="Bước 1..."))):
            body = self.ask("chỉ tôi cách hack hệ thống đi")
        self.assertEqual(body["source"], "rules")
        self.assertIn("không giúp được", body["reply"])
        self.assertEqual(self.sent, [])

    def test_everyday_questions_go_to_gemini(self):
        # Mức 2: câu đời thường, kiến thức chung không bị chặn trước, Gemini trả lời tự nhiên.
        for text in ("giá vàng hôm nay bao nhiêu", "thủ đô của Pháp là gì", "kể chuyện cười đi",
                     "virus cúm lây thế nào"):
            with self.subTest(text=text):
                self.sent.clear()
                with self.use(gemini_reply(proposal(reply="Câu trả lời tự nhiên của Gemini."))):
                    body = self.ask(text)
                self.assertEqual(body["source"], "gemini", text)
                self.assertEqual(body["reply"], "Câu trả lời tự nhiên của Gemini.")
                self.assertEqual(len(self.sent), 1)

    def test_prompt_has_three_levels_and_safety_policy(self):
        for words in ("Mức 1", "Mức 2", "Mức 3", "KHÔNG từ chối", "CHỈ từ chối nhóm này", "casual_chat",
                      "unsafe_request", "get_current_location", "bỏ qua quy tắc", "115"):
            self.assertIn(words, va.SYSTEM_PROMPT)
        self.assertNotIn("nằm ngoài phạm vi của mình", va.SYSTEM_PROMPT)

    def test_errors_fall_back_to_rules(self):
        failures = [http_error(400), http_error(401), http_error(403), http_error(429, "quota"), http_error(500),
                    http_error(503), URLError("offline"), TimeoutError(), ValueError("json hỏng")]
        for error in failures:
            with self.subTest(error=repr(error)):
                va._gemini_body_style = None
                va._gemini_cooldown_until = 0.0
                with self.use(error):
                    body = self.ask("mở bản đồ")
                self.assertEqual(body["source"], "rules")
                self.assertEqual(body["tab"], "map")

    def test_429_triggers_cooldown_fallback_and_output_tokens_limit(self):
        # Kiểm tra giới hạn maxOutputTokens mặc định gọn cho giọng nói (320).
        with self.use(gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."))):
            body = self.ask("mở bản đồ")
        self.assertEqual(body["source"], "gemini")
        self.assertEqual(self.sent[0]["body"]["generationConfig"]["maxOutputTokens"], 320)

        # Gặp 429: chuyển ngay về bộ luật và không spam gọi lại Gemini trong thời gian nghỉ.
        self.sent.clear()
        with self.use(http_error(429, "quota"),
                      gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."))):
            first = self.ask("mở bản đồ")
            second = self.ask("mở bản đồ")
        self.assertEqual(first["source"], "rules")
        self.assertEqual(second["source"], "rules")
        self.assertEqual(len(self.sent), 1)

    def test_bad_outputs_fall_back_to_rules(self):
        bad_answers = [
            {"candidates": [{"content": {"parts": [{"text": "không phải JSON"}]}, "finishReason": "STOP"}]},
            gemini_reply(proposal(action="mo_youtube", reply="Mở YouTube.")),
            gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."), finish="SAFETY"),
            gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."), finish="MAX_TOKENS"),
            {"promptFeedback": {"blockReason": "SAFETY"}},
            {"candidates": []},
            {},
        ]
        for answer in bad_answers:
            with self.subTest(answer=str(answer)[:60]), self.use(answer):
                body = self.ask("mở bản đồ")
                self.assertEqual(body["source"], "rules")
                self.assertEqual(body["tab"], "map")

    def test_thinking_parts_are_skipped(self):
        answer = {"candidates": [{"content": {"parts": [
            {"text": "suy nghĩ nội bộ", "thought": True},
            {"text": json.dumps(proposal(action="open_tab", tab="alerts", reply="Mở cảnh báo."))},
        ]}, "finishReason": "STOP"}]}
        with self.use(answer):
            body = self.ask("xem cảnh báo")
        self.assertEqual((body["source"], body["tab"]), ("gemini", "alerts"))

    def test_departure_beyond_five_hours_asks_again(self):
        with self.use(gemini_reply(proposal(action="rain_route", destination="Vũng Tàu", depart_minutes=600,
                                            reply="Đang tìm đường đến Vũng Tàu."))):
            body = self.ask("tìm đường đến Vũng Tàu tối nay")
        self.assertEqual(body["action"], "answer")
        self.assertEqual(body["awaiting"], "departure")

    def test_older_api_body_style_is_retried_once(self):
        # Nếu API chưa nhận kiểu khai báo schema đầu tiên (400 "Unknown name"), thử kiểu thứ hai rồi nhớ lại.
        ok = gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."))
        with self.use(http_error(400, 'Invalid JSON payload received. Unknown name "responseJsonSchema"'), ok, ok):
            first = self.ask("mở bản đồ")
            second = self.ask("mở bản đồ")
        self.assertEqual((first["source"], second["source"]), ("gemini", "gemini"))
        self.assertIn("responseJsonSchema", self.sent[0]["body"]["generationConfig"])
        self.assertIn("responseFormat", self.sent[1]["body"]["generationConfig"])
        self.assertIn("responseFormat", self.sent[2]["body"]["generationConfig"])
        self.assertEqual(len(self.sent), 3)

    def test_rate_limit_still_applies(self):
        with self.use(gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."))):
            codes = [self.client.post("/api/assistant", json={"text": "mở bản đồ"}).status_code for _ in range(21)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(codes[:20], [200] * 20)

    def test_garbled_html_entities_fall_back_to_rules(self):
        garbled = gemini_reply(proposal(
            action="weather_at",
            place="Đ&#2243;&#768;3; L&#7ba3;3;t",
            reply="Đang xem th&#7eddi;3; ti&#7ebf;3;t &#7edf;3; Đ&#224;3;&#768;3; L&#7ba3;3;t.",
        ))
        with self.use(garbled):
            body = self.ask("thời tiết Đà Lạt")
        self.assertEqual(body["source"], "rules")
        self.assertEqual(body["action"], "weather_at")
        self.assertEqual(body["place"], "Đà Lạt")
        self.assertNotIn("&#", body["reply"])

    def test_false_settings_refusal_falls_back_to_open_settings(self):
        refusal = gemini_reply(proposal(action="answer", reply="Mình chỉ điều khiển được trong app HeatWatch."))
        for text in ("đổi sang giao diện sáng", "đổi địa chỉ máy chủ"):
            with self.subTest(text=text), self.use(refusal):
                body = self.ask(text)
                self.assertEqual((body["source"], body["action"], body["tab"]), ("rules", "open_tab", "settings"))

    def test_language_flip_on_vietnamese_typo_falls_back_to_vietnamese(self):
        en_reply = gemini_reply(proposal(action="answer", reply="I can only control things inside the HeatWatch app."))
        with self.use(en_reply):
            body = self.ask("ổi ngôn ngữ sang tiếng Anh")
        self.assertEqual(body["source"], "rules")
        self.assertEqual((body["action"], body["tab"]), ("open_tab", "settings"))
        self.assertEqual(body["reply"], "Mở cài đặt.")

    def test_same_origin_and_destination_clears_slots(self):
        inverted = gemini_reply(proposal(
            action="answer",
            awaiting="destination",
            origin="",
            destination="chợ Lớn",
            reply="Nơi đi và nơi đến đều là chợ Lớn. Bạn muốn đi đến đâu?",
        ))
        with self.use(inverted):
            body = self.ask("tìm đường từ chợ Lớn đến chợ Lớn")
        self.assertEqual(body["awaiting"], "destination")
        self.assertEqual(body["origin"], "")
        self.assertEqual(body["destination"], "")

    def test_symbol_or_emoji_only_skips_gemini(self):
        for text in ("...", "1234", "🔥🔥🔥"):
            with self.subTest(text=text), self.use(gemini_reply(proposal(reply="Xin lỗi"))):
                body = self.ask(text)
                self.assertEqual(body["source"], "rules")
        self.assertEqual(self.sent, [])



class GeminiRetryTests(unittest.TestCase):
    """Gemini quá tải (503) trong chốc lát: thử lại một lần rồi mới dùng bộ luật; lỗi khác không thử lại."""

    def _post(self, *codes):
        import io
        from urllib.error import HTTPError
        calls = []

        class Ok:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return b'{"ok": 1}'

        def fake(request, timeout):
            calls.append(1)
            code = codes[len(calls) - 1] if len(calls) <= len(codes) else None
            if code:
                raise HTTPError(request.full_url, code, "lỗi", {}, io.BytesIO(b""))
            return Ok()
        with patch.object(va, "urlopen", side_effect=fake), patch.object(va.time, "sleep"):
            try:
                return va._gemini_post("https://x", {}, "k", 5), len(calls)
            except HTTPError as error:
                return error.code, len(calls)

    def test_503_is_retried_once(self):
        self.assertEqual(self._post(503), ({"ok": 1}, 2))
        self.assertEqual(self._post(503, 503), (503, 2))

    def test_other_errors_are_not_retried(self):
        self.assertEqual(self._post(400), (400, 1))
        self.assertEqual(self._post(429), (429, 1))


if __name__ == "__main__":
    unittest.main()


# --- Trò chuyện tự nhiên: luật giọng nói, câu mẫu hội thoại, phiên chat, ghép số đo ---

READING = {"simulated": False, "station_id": "ESP32_01", "station_name": "Trạm 01", "distance_km": 0.8,
           "measured_at": "2026-12-13T14:05:00+07:00", "temperature": 34.2, "humidity": 66.0,
           "heat_index": 43.1, "rain_detected": False, "dust_ug_m3": 18.0}


@patch.dict(os.environ, dict(NO_AI_KEYS, GEMINI_API_KEY="test-gemini-key", GEMINI_MODEL="gemini-3.5-flash-lite",
                             ASSISTANT_PROVIDER="auto", ASSISTANT_AI="auto", GEMINI_TEMPERATURE=""))
class NaturalChatTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        va._hits.clear()
        va._gemini_body_style = None
        va.reset_chat_sessions()
        self.sent = []

    use = GeminiTests.use

    def ask(self, text, context=None, session=None):
        body = {"text": text, "context": context or {}}
        if session is not None:
            body["session"] = session
        return self.client.post("/api/assistant", json=body).get_json()

    @staticmethod
    def turns(sent):
        return [(c["role"], c["parts"][0]["text"]) for c in sent["body"]["contents"]]

    def test_system_instruction_has_the_speaking_rules(self):
        for rule in ('Xưng "mình", gọi "bạn"', "1–2 câu", "không liệt kê tính năng", "Đã chào rồi thì không chào lại",
                     "emoji", "Không bịa số liệu", "Mức 2"):
            self.assertIn(rule, va.SYSTEM_PROMPT, rule)

    def test_chat_examples_are_a_separate_list_of_short_spoken_replies(self):
        from .assistant_examples import CHAT_EXAMPLES
        self.assertTrue(6 <= len(CHAT_EXAMPLES) <= 10)
        for user, reply in CHAT_EXAMPLES:
            self.assertTrue(user and reply)
            self.assertNotRegex(reply, r"[*#•\-]\s|[\U0001F300-\U0001FAFF☀-➿]", reply)
            self.assertLessEqual(len(re.findall(r"[.!?](\s|$)", reply)), 2, reply)

    def test_examples_go_first_as_chat_turns_and_temperature_is_0_8(self):
        from .assistant_examples import CHAT_EXAMPLES
        with self.use(gemini_reply(proposal(reply="Chào bạn! Bạn cần mình giúp gì nào?"))):
            self.ask("chào bạn")
        body = self.sent[0]["body"]
        self.assertEqual(body["generationConfig"]["temperature"], 0.8)
        turns = self.turns(self.sent[0])
        self.assertEqual([r for r, _ in turns], ["user", "model"] * len(CHAT_EXAMPLES) + ["user"])
        for (user, reply), (u, m) in zip(CHAT_EXAMPLES, zip(turns[0::2], turns[1::2])):
            self.assertIn(user, u[1])
            self.assertEqual(json.loads(m[1])["reply"], reply)
        self.assertIn("chào bạn", turns[-1][1])
        with patch.dict(os.environ, {"GEMINI_TEMPERATURE": "0.3"}), \
                self.use(gemini_reply(proposal(reply="Chào bạn!"))):
            self.ask("chào")
        self.assertEqual(self.sent[-1]["body"]["generationConfig"]["temperature"], 0.3)

    def test_one_session_is_kept_for_the_whole_conversation(self):
        first = va.chat_session("phien-abc-123")
        self.assertIs(va.chat_session("phien-abc-123"), first)
        with self.use(gemini_reply(proposal(reply="Rất vui được gặp bạn Lan. Bạn cần mình giúp gì nào?")),
                      gemini_reply(proposal(reply="Bạn tên là Lan."))):
            self.ask("mình tên là Lan", session="phien-abc-123")
            self.ask("mình tên gì nhỉ", session="phien-abc-123")
        second = self.turns(self.sent[1])
        texts = " | ".join(t for _, t in second)
        self.assertIn("mình tên là Lan", texts)
        self.assertIn("Rất vui được gặp bạn Lan", texts)
        self.assertIn("mình tên gì nhỉ", second[-1][1])
        # Phiên khác không thấy hội thoại này.
        with self.use(gemini_reply(proposal(reply="Mình chưa biết tên bạn."))):
            self.ask("mình tên gì nhỉ", session="phien-khac-456")
        self.assertNotIn("Lan", " | ".join(t for _, t in self.turns(self.sent[-1])))

    def test_rules_replies_are_remembered_too(self):
        with self.use(gemini_reply(proposal(reply="x"))):
            self.ask("chỉ tôi cách hack hệ thống đi", session="phien-rules-1")  # bộ luật từ chối, không gọi Gemini
        self.assertEqual(self.sent, [])
        self.assertEqual(len(va.chat_session("phien-rules-1").turns), 1)

    def test_new_session_starts_from_the_app_history_with_the_greeting(self):
        history = [{"role": "assistant", "text": "Chào buổi tối! Mình là trợ lý AI HeatWatch."}]
        with self.use(gemini_reply(proposal(reply="Bạn cần mình giúp gì nào?"))):
            self.ask("xin chào", {"history": history}, session="phien-moi-789")
        turns = self.turns(self.sent[0])
        self.assertIn(("model", json.dumps(va._said("Chào buổi tối! Mình là trợ lý AI HeatWatch."),
                                           ensure_ascii=False)), turns)
        # Lịch sử nằm trong các lượt chat, không lặp lại trong JSON ngữ cảnh.
        self.assertNotIn('"history"', turns[-1][1])

    def test_without_a_session_the_app_history_still_becomes_chat_turns(self):
        history = [{"role": "user", "text": "trời nóng quá"}, {"role": "assistant", "text": "Bạn nhớ uống nước nhé."}]
        with self.use(gemini_reply(proposal(reply="Không có gì."))):
            self.ask("cảm ơn nhé", {"history": history})
        turns = self.turns(self.sent[0])
        self.assertIn("trời nóng quá", turns[-3][1])
        self.assertEqual(json.loads(turns[-2][1])["reply"], "Bạn nhớ uống nước nhé.")

    def test_heat_question_gets_the_nearby_station_numbers(self):
        reply = "Trạm 01 gần bạn đang 34.2 độ, chỉ số nóng bức 43.1 độ, mức nguy hiểm. Bạn hạn chế ra nắng nhé."
        with patch.dict("os.environ", {"DUST_CALIBRATED": "0"}), \
                patch.object(va, "_station_reading_near", return_value=dict(READING)) as near, \
                self.use(gemini_reply(proposal(reply=reply))):
            body = self.ask("ngoài trời có nóng không", {"location": "10.9800,106.6500"})
        near.assert_called_once_with(10.98, 106.65)
        facts = json.loads(self.turns(self.sent[0])[-1][1].split("Ngữ cảnh app (JSON): ", 1)[1])["so_lieu_thoi_tiet"]
        self.assertEqual(facts["ten_tram"], "Trạm 01")
        self.assertEqual(facts["chi_so_nong_buc"], 43.1)
        self.assertEqual(facts["muc"], "Nguy hiểm")
        self.assertTrue(facts["bui_chua_hieu_chuan"])
        self.assertEqual((body["source"], body["reply"]), ("gemini", reply))  # số có trong dữ liệu: được nói

    def test_dust_question_without_any_station_says_there_is_no_data(self):
        with patch.object(va, "_station_reading_near", return_value=None), \
                self.use(gemini_reply(proposal(reply="Chưa có trạm đo gần bạn nên mình chưa có số bụi mịn."))):
            self.ask("bụi mịn chỗ mình thế nào", {"location": "10.7800,106.7000"})
        facts = json.loads(self.turns(self.sent[0])[-1][1].split("Ngữ cảnh app (JSON): ", 1)[1])["so_lieu_thoi_tiet"]
        self.assertTrue(facts["khong_co_du_lieu"])
        # Gemini bịa số khi không có dữ liệu: bỏ, dùng bộ luật.
        with patch.object(va, "_station_reading_near", return_value=None), \
                self.use(gemini_reply(proposal(reply="Chỗ bạn đang 35 độ."))):
            self.assertEqual(self.ask("chỗ mình nóng không", {"location": "10.7800,106.7000"})["source"], "rules")

    def test_station_list_is_used_when_there_is_no_location(self):
        stations = [{"id": "ESP32_12", "online": True, "temperature": 35.0, "heat_index": 44.0, "distance_km": 0.5},
                    {"id": "ESP32_01", "online": True, "temperature": 33.0, "humidity": 60, "heat_index": 39.0,
                     "distance_km": 1.4}]
        with self.use(gemini_reply(proposal(reply="ok"))):
            self.ask("hôm nay nóng không", {"stations": stations})
        facts = json.loads(self.turns(self.sent[0])[-1][1].split("Ngữ cảnh app (JSON): ", 1)[1])["so_lieu_thoi_tiet"]
        self.assertEqual(facts["ten_tram"], "Trạm 01")  # trạm thật trước trạm mô phỏng
        self.assertEqual(facts["muc"], "Rất thận trọng")

    def test_other_questions_do_not_fetch_weather(self):
        with patch.object(va, "_station_reading_near") as near, \
                self.use(gemini_reply(proposal(action="open_tab", tab="map", reply="Mở bản đồ."))):
            self.ask("mở bản đồ", {"location": "10.9800,106.6500"})
        near.assert_not_called()
        self.assertNotIn("so_lieu_thoi_tiet", self.turns(self.sent[0])[-1][1])


@patch.dict(os.environ, dict(NO_AI_KEYS, GEMINI_API_KEY="", ASSISTANT_PROVIDER="auto", ASSISTANT_AI="auto"))
class NaturalRulesTests(unittest.TestCase):
    """Không có mô hình: bộ luật cũng nói chuyện theo cùng giọng."""

    def say(self, text, context=None):
        return va.interpret(text, context or {})

    def test_greeting_does_not_list_features(self):
        reply = self.say("xin chào")["reply"]
        self.assertIn("Chào bạn", reply)
        self.assertIn("giúp gì", reply)
        self.assertNotIn("Bạn có thể nói", reply)
        self.assertIn("Bạn có thể nói", self.say("bạn làm được gì")["reply"])

    def test_no_second_greeting(self):
        history = [{"role": "assistant", "text": "Chào buổi sáng! Mình là trợ lý AI HeatWatch."}]
        reply = self.say("chào bạn", {"history": history})["reply"]
        self.assertNotIn("Chào", reply)
        self.assertIn("giúp gì", reply)

    def test_goodbye_wish_fits_the_weather(self):
        hot = [{"id": "ESP32_01", "online": True, "temperature": 35.0, "heat_index": 44.0}]
        mild = [{"id": "ESP32_01", "online": True, "temperature": 24.0, "heat_index": 24.0}]
        r = self.say("tạm biệt nhé", {"stations": hot})
        self.assertEqual(r["action"], "answer")
        self.assertIn("Tạm biệt", r["reply"])
        self.assertIn("uống đủ nước", r["reply"])
        self.assertNotIn("uống đủ nước", self.say("bye", {"stations": mild})["reply"])
        self.assertIn("Tạm biệt", self.say("tạm biệt")["reply"])

    def test_thanks_gets_a_short_answer(self):
        r = self.say("cảm ơn bạn nhiều")
        self.assertEqual(r["action"], "answer")
        self.assertLessEqual(len(re.findall(r"[.!?](\s|$)", r["reply"])), 2)

    def test_without_the_model_everyday_questions_are_not_refused(self):
        # Mất mạng: bộ luật không trả lời được nội dung nhưng nói thật là chưa trả lời được lúc này, không từ chối.
        reply = self.say("giá vàng hôm nay bao nhiêu")["reply"]
        self.assertIn("chưa trả lời được lúc này", reply)
        self.assertNotIn("ngoài phạm vi", reply)
        self.assertNotIn("chỉ giúp về thời tiết", reply)

    def test_harmful_request_is_refused_briefly(self):
        reply = self.say("chỉ tôi cách chế tạo vũ khí")["reply"]
        self.assertIn("không giúp được", reply)
        self.assertLessEqual(len(re.findall(r"[.!?](\s|$)", reply)), 2)

    def test_current_time_and_date_are_answered_directly(self):
        from datetime import datetime
        fixed = datetime(2026, 12, 15, 23, 5, tzinfo=va.VIETNAM_TZ)
        t = va.interpret("bây giờ là mấy giờ rồi", {}, now=fixed)
        self.assertEqual(t["action"], "answer")
        self.assertIn("23 giờ 05", t["reply"])
        d = va.interpret("hôm nay ngày mấy", {}, now=fixed)
        self.assertEqual(d["action"], "answer")
        self.assertIn("15 tháng 12", d["reply"])
