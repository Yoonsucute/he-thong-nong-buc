"""Câu mẫu nghiệp vụ (assistant_examples.py): bộ luật phải làm đúng như câu mẫu dạy Claude."""

import json
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock

try:
    from backend import voice_assistant as va
    from backend.assistant_examples import EXAMPLE_TIME, EXAMPLES, GROUPS
except ImportError:  # chạy trong thư mục backend
    import voice_assistant as va
    from assistant_examples import EXAMPLE_TIME, EXAMPLES, GROUPS

NOW = datetime(*EXAMPLE_TIME, tzinfo=va.VIETNAM_TZ)
EMPTY = {"origin": "", "destination": "", "place": "", "tab": "none", "awaiting": "", "depart_minutes": 0}


class AssistantExampleTests(unittest.TestCase):
    def test_examples_are_valid_outputs(self):
        for name, text, _context, want in EXAMPLES:
            self.assertIn(want["action"], va.ACTIONS, text)
            self.assertTrue(want.get("reply"), text)
            self.assertLessEqual(set(want) - {"action", "reply"}, set(EMPTY), text)
            self.assertIn(want.get("tab", "none"), va.TABS, text)
            self.assertIn(want.get("awaiting", ""), va.AWAITING, text)
            self.assertTrue(name and text, text)

    def test_rules_do_what_the_examples_teach(self):
        # Bộ luật và Claude cùng một nghiệp vụ: câu mẫu dạy Claude thế nào thì bộ luật cũng làm vậy.
        failures = []
        for _name, text, context, want in EXAMPLES:
            result = va.parse_rules(text, context, now=NOW)
            expected = dict(EMPTY, **{k: v for k, v in want.items() if k != "reply"})
            got = {k: result[k] for k in expected}
            if got != expected:
                failures.append(f"{text!r} {context or ''}: {got} (mong đợi {expected})")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_every_group_of_the_business_rules_has_examples(self):
        groups = [name for name, *_ in EXAMPLES]
        self.assertEqual(set(groups), set(GROUPS))  # đủ 17 nhóm, không có nhóm lạ
        for group in GROUPS:  # mỗi nhóm có nhiều cách nói
            self.assertGreaterEqual(groups.count(group), 2, group)
        actions = {want["action"] for *_, want in EXAMPLES}
        self.assertEqual(actions, set(va.ACTIONS))
        asked = {want.get("awaiting") for *_, want in EXAMPLES} - {None}
        self.assertLessEqual({"destination", "departure", "intent", "confirm_route", "confirm_weather", "plan_time",
                              "confirm_origin", "origin"}, asked)

    def test_examples_are_not_near_duplicates(self):
        # Không thêm câu chỉ khác vài chữ: mỗi cặp (câu nói, ngữ cảnh) xuất hiện một lần.
        seen = set()
        for _name, text, context, _want in EXAMPLES:
            key = (va._plain(text), json.dumps(context, sort_keys=True, ensure_ascii=False))
            if key in seen:
                self.fail(f"câu mẫu trùng: {text!r}")
            seen.add(key)

    def test_examples_are_in_the_claude_prompt(self):
        for _name, text, _context, want in EXAMPLES:
            self.assertIn(f"Câu nói: {text}\n", va.SYSTEM_PROMPT)
            self.assertIn(f"Kết quả: {json.dumps(want, ensure_ascii=False)}", va.SYSTEM_PROMPT)
        # Ngữ cảnh viết đúng tên trường Claude nhận ("chuyen_cho", "tram_do"), không phải tên trường app gửi.
        self.assertIn('"chuyen_cho": {"origin": "", "destination": "chợ Bến Thành"', va.SYSTEM_PROMPT)
        self.assertIn('"tram_do"', va.SYSTEM_PROMPT)
        self.assertNotIn('"stations"', va.SYSTEM_PROMPT)

    def test_prompt_is_cached(self):
        reply = {"action": "answer", "origin": "", "destination": "", "place": "", "tab": "none",
                 "reply": "Chào bạn.", "awaiting": "", "depart_minutes": 0}
        response = SimpleNamespace(stop_reason="end_turn",
                                   content=[SimpleNamespace(type="text", text=json.dumps(reply))])
        client = mock.Mock()
        client.messages.create.return_value = response
        client.beta.messages.create.return_value = response
        with mock.patch.object(va, "_get_client", return_value=client):
            self.assertEqual(va.parse_claude("chào bạn")["reply"], "Chào bạn.")
        calls = client.messages.create.call_args_list + client.beta.messages.create.call_args_list
        system = calls[0].kwargs["system"]
        self.assertEqual(system[0]["text"], va.SYSTEM_PROMPT)
        self.assertEqual(system[0]["cache_control"], {"type": "ephemeral"})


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
