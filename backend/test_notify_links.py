"""Liên kết Telegram bằng link_token + mã OTP 6 số và gửi cảnh báo tới người đã liên kết."""
from datetime import timedelta
import io
import os
from pathlib import Path
import re
import tempfile
import threading
import unittest
from unittest.mock import patch

try:
    from . import accounts, alerts_notifier, notify_links as nl
    from .app import app
except ImportError:
    import accounts
    import alerts_notifier
    import notify_links as nl
    from app import app

CLIENT = "client-abc123"
OTHER = "client-zzz999"


class FakeBots:
    """Giả API Telegram: ghi lại mọi lệnh gọi, trả tin nhắn theo hàng đợi."""

    def __init__(self):
        self.calls = []
        self.inbox = {"telegram": []}
        self.fail_send = False
        self.fail_me = False

    def post(self, url, payload=None, timeout=10):
        method = url.rsplit("/", 1)[-1]
        self.calls.append(("telegram", method, payload))
        if method == "getMe":
            if self.fail_me:
                return {"ok": False, "error_code": 401, "description": "Unauthorized"}
            return {"ok": True, "result": {"id": 1, "is_bot": True, "first_name": "HeatWatch", "username": "heatwatch_bot"}}
        if method == "sendMessage":
            if self.fail_send:
                return {"ok": False, "error_code": 403, "description": "blocked"}
            return {"ok": True, "result": {"message_id": 1}}
        if method == "getUpdates":
            box = self.inbox["telegram"]
            out, box[:] = list(box), []
            return {"ok": True, "result": out}
        return {"ok": True, "result": True}

    def sent(self, channel=None):
        return [("telegram", str(p["chat_id"]), p["text"]) for _, m, p in self.calls if m == "sendMessage"]


def tg_update(update_id, chat_id, text, name="Lan"):
    return {"update_id": update_id, "message": {"message_id": update_id, "chat": {"id": chat_id, "type": "private"},
                                                "from": {"id": chat_id, "first_name": name}, "text": text}}


def extract_otp(text):
    m = re.search(r"(\d{6})", text or "")
    return m.group(1) if m else None


class HubCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "subs.json"
        self.bots = FakeBots()
        self.now = [nl._now()]
        self.hub = nl.NotifyHub(
            nl.SubscriberStore(self.path),
            nl.LinkCodes(clock=lambda: self.now[0]),
            client_factory=lambda channel, token: nl.BotClient(channel, token, post=self.bots.post),
        )
        nl.set_hub(self.hub)
        self.env = patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "123:tg", "TELEGRAM_BOT_USERNAME": "heatwatch_bot",
                                           "TELEGRAM_CHAT_ID": ""})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        nl.set_hub(None)
        self.tmp.cleanup()

    def link_user(self, client_id, chat_id, name="Lan"):
        token = self.hub.codes.create("telegram", client_id)
        reply = self.hub.handle_message("telegram", chat_id, name, f"/start {token}")
        self.assertIn("thành công", reply.lower())


class LinkFlowTests(HubCase):
    def test_telegram_start_sends_otp_and_verifies(self):
        # Luồng 1 bước qua bot /start <link_token>
        token = self.hub.codes.create("telegram", CLIENT)
        self.bots.inbox["telegram"].append(tg_update(10, 555, f"/start {token}"))
        self.assertEqual(self.hub.poll_once("telegram", timeout=0), 1)
        sent = self.bots.sent()
        self.assertEqual(len(sent), 1)
        self.assertIn("thành công", sent[0][2].lower())
        rows = self.hub.store.for_client(CLIENT)
        self.assertEqual([(r["channel"], r["chat_id"], r["name"]) for r in rows], [("telegram", "555", "Lan")])

        # Kiểm tra lưu OTP dạng hash và verify trên LinkCodes
        token_otp = self.hub.codes.create("telegram", "client-otp")
        otp = self.hub.codes.handle_start(token_otp, 777, "Minh")
        self.assertIsNotNone(otp)
        entry = self.hub.codes._otps["client-otp"]
        self.assertNotEqual(entry["code_hash"], otp)
        ok, msg, info = self.hub.codes.verify("client-otp", otp)
        self.assertTrue(ok)
        self.assertEqual(msg, nl.LINKED_TEXT)
        self.assertEqual(info["chat_id"], "777")

    def test_telegram_offset_acknowledges_updates(self):
        self.bots.inbox["telegram"].append(tg_update(41, 1, "xin chào"))
        self.hub.poll_once("telegram", timeout=0)
        self.hub.poll_once("telegram", timeout=0)
        offsets = [p.get("offset") for _, m, p in self.bots.calls if m == "getUpdates"]
        self.assertEqual(offsets, [None, 42])

    def test_expired_link_token_and_expired_otp(self):
        token = self.hub.codes.create("telegram", CLIENT)
        self.now[0] += nl.LINK_TOKEN_TTL + timedelta(seconds=1)
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", f"/start {token}"), nl.EXPIRED_TEXT)

        token2 = self.hub.codes.create("telegram", CLIENT)
        otp = self.hub.codes.handle_start(token2, 1, "A")
        self.now[0] += nl.OTP_TTL + timedelta(seconds=1)
        ok, msg, _ = self.hub.codes.verify(CLIENT, otp)
        self.assertFalse(ok)
        self.assertIn("hết hạn", msg)

    def test_otp_used_once_and_cancelled_after_5_wrong_tries(self):
        token = self.hub.codes.create("telegram", CLIENT)
        otp = self.hub.codes.handle_start(token, 1, "A")
        wrong = "000000" if otp != "000000" else "111111"
        for i in range(4):
            ok, msg, _ = self.hub.codes.verify(CLIENT, wrong)
            self.assertFalse(ok)
            self.assertIn(f"Còn {4 - i} lần thử", msg)
        # Lần sai thứ 5 -> hủy mã
        ok, msg, _ = self.hub.codes.verify(CLIENT, wrong)
        self.assertFalse(ok)
        self.assertIn("hủy", msg)
        # Đúng mã cũng không dùng được nữa
        ok, _, _ = self.hub.codes.verify(CLIENT, otp)
        self.assertFalse(ok)

    def test_otp_single_use(self):
        token = self.hub.codes.create("telegram", CLIENT)
        otp = self.hub.codes.handle_start(token, 1, "A")
        ok, _, _ = self.hub.codes.verify(CLIENT, otp)
        self.assertTrue(ok)
        ok2, _, _ = self.hub.codes.verify(CLIENT, otp)
        self.assertFalse(ok2)

    def test_stop_words_unlink(self):
        for word in ("/stop", "dừng", "DUNG", "Hủy", "tắt", "stop"):
            with self.subTest(word=word):
                self.link_user(CLIENT, 9, "A")
                self.assertEqual(self.hub.handle_message("telegram", 9, "A", word), nl.STOPPED_TEXT)
                self.assertEqual(self.hub.store.all(), [])

    def test_stop_when_not_linked_and_chatter(self):
        self.assertEqual(self.hub.handle_message("telegram", 9, "A", "dừng"), nl.HELP_TEXT)
        for text in ("xin chào", "/start", "", "12345", "1234567", "🙂"):
            with self.subTest(text=text):
                self.assertEqual(self.hub.handle_message("telegram", 9, "A", text), nl.HELP_TEXT)

    def test_run_forever_backs_off_then_stops(self):
        stop = threading.Event()
        calls = []

        def boom(channel, timeout):
            calls.append(1)
            if len(calls) == 2:
                stop.set()
            raise nl.BotApiError("x")
        self.hub.poll_once = boom
        with patch.object(stop, "wait", lambda delay: None):
            self.hub.run_forever("telegram", stop, timeout=0)
        self.assertEqual(len(calls), 2)


class EndpointTests(HubCase):
    """API /api/notify/* với token tài khoản (backend/accounts.py)."""

    def setUp(self):
        super().setUp()
        self.accounts = accounts.MemoryAccountStore()
        accounts.set_store(self.accounts)
        accounts.reset_limits()
        self.addCleanup(accounts.set_store, None)
        self.hub.store = accounts.AccountLinkStore()
        self.web = app.test_client()
        self.uid = self.accounts.create_user("0912345678", "hash")
        user = self.accounts.get_by_id(self.uid)
        with app.app_context():
            token = accounts.start_session(user)["token"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path):
        return self.web.get(path, headers=self.headers)

    def post(self, path, body):
        return self.web.post(path, json=body, headers=self.headers)

    def test_channels_and_telegram_otp_link_flow(self):
        data = self.get("/api/notify/channels").get_json()
        self.assertEqual([(c["id"], c["available"], c["linked"]) for c in data["channels"]],
                         [("telegram", True, False)])
        link = self.post("/api/notify/link", {"channel": "telegram"}).get_json()
        self.assertTrue(len(link["link_token"]) >= 20)
        self.assertEqual(link["url"], f"https://t.me/heatwatch_bot?start={link['link_token']}")
        self.assertEqual(link["bot"], "@heatwatch_bot")
        self.assertEqual(link["expires_in"], 600)
        self.assertEqual(link["resend_cooldown"], 60)

        reply = self.hub.handle_message("telegram", 8, "Lan", f"/start {link['link_token']}")
        self.assertIn("thành công", reply.lower())

        data = self.get("/api/notify/channels").get_json()
        self.assertEqual(data["channels"][0]["linked"], True)
        self.assertEqual(data["channels"][0]["linked_name"], "Lan")
        self.assertEqual(data["channels"][0]["telegram_chat_id"], "8")

        # User profile cũng có telegram_chat_id
        me = self.get("/api/account/me").get_json()
        self.assertEqual(me["telegram_chat_id"], "8")

    def test_resend_sends_new_otp_to_known_chat(self):
        link = self.post("/api/notify/link", {"channel": "telegram"}).get_json()
        self.hub.codes.handle_start(link["link_token"], 8, "Lan")
        self.bots.calls.clear()
        resend = self.post("/api/notify/link", {"channel": "telegram", "resend": True}).get_json()
        self.assertTrue(resend["code_resent"])
        otp2 = extract_otp(self.bots.sent()[0][2])
        self.assertEqual(self.post("/api/notify/verify", {"code": otp2}).status_code, 200)

    def test_unlink_and_test_message(self):
        self.assertEqual(self.post("/api/notify/test", {}).status_code, 404)
        self.link_user(self.uid, 8, "Lan")
        self.bots.calls.clear()
        res = self.post("/api/notify/test", {})
        self.assertEqual(res.get_json(), {"sent": ["telegram"]})
        self.assertEqual(self.bots.sent(), [("telegram", "8", nl.TEST_TEXT)])
        res = self.web.delete("/api/notify/link", json={"channel": "telegram"}, headers=self.headers)
        self.assertEqual(res.get_json(), {"removed": 1})
        self.assertEqual(self.bots.sent(), [("telegram", "8", nl.TEST_TEXT), ("telegram", "8", nl.UNLINKED_TEXT)])


class HtmlAlertTests(HubCase):
    def setUp(self):
        super().setUp()
        alerts_notifier._user_level_sent.clear()
        alerts_notifier._hot_devices.clear()

    def test_gui_canh_bao_html_format_and_inline_keyboard(self):
        self.link_user(CLIENT, 777, "Hoa")
        self.bots.calls.clear()
        ok = alerts_notifier.guiCanhBaoTelegram(
            {"chat_id": "777"},
            {"device_id": "ESP32_01", "temperature": 36.2, "humidity": 68, "heat_index": 43.5, "area": "Thủ Dầu Một"},
        )
        self.assertTrue(ok)
        send_calls = [p for _, m, p in self.bots.calls if m == "sendMessage"]
        self.assertEqual(len(send_calls), 1)
        payload = send_calls[0]
        self.assertEqual(payload["parse_mode"], "HTML")
        self.assertIn("🔴 Nguy hiểm", payload["text"])
        self.assertIn("Thủ Dầu Một", payload["text"])
        self.assertIn("Cảm giác như", payload["text"])
        self.assertIn("Bạn nên làm gì", payload["text"])
        buttons = payload["reply_markup"]["inline_keyboard"][0]
        self.assertEqual([b["text"] for b in buttons], ["Xem chi tiết trong app", "Tắt cảnh báo 2 giờ"])
        self.assertEqual(buttons[1]["callback_data"], "mute_2h")

    def test_anti_spam_30_min_per_level_and_different_level_allowed(self):
        t0 = nl._now()
        hot = {"device_id": "ESP32_01", "temperature": 35.0, "humidity": 65, "heat_index": 39.0}
        self.assertTrue(alerts_notifier.guiCanhBaoTelegram({"chat_id": "777"}, hot, now=t0))
        # Cùng mức trong 30 phút -> chặn
        self.assertFalse(alerts_notifier.guiCanhBaoTelegram({"chat_id": "777"}, hot, now=t0 + timedelta(minutes=10)))
        # Khác mức (Nguy hiểm) -> gửi được
        danger = {"device_id": "ESP32_01", "temperature": 37.0, "humidity": 70, "heat_index": 44.0}
        self.assertTrue(alerts_notifier.guiCanhBaoTelegram({"chat_id": "777"}, danger, now=t0 + timedelta(minutes=10)))
        # Sau 30 phút cùng mức -> gửi lại được
        self.assertTrue(alerts_notifier.guiCanhBaoTelegram({"chat_id": "777"}, hot, now=t0 + timedelta(minutes=31)))

    def test_mute_2h_callback_pauses_alerts(self):
        self.link_user(CLIENT, 777, "Hoa")
        self.bots.inbox["telegram"] = []
        self.hub.handle_callback("telegram", "cb-1", "777", "mute_2h")
        self.assertTrue(self.hub.is_muted("777"))
        self.bots.calls.clear()
        ok = alerts_notifier.guiCanhBaoTelegram(
            {"chat_id": "777"},
            {"device_id": "ESP32_01", "temperature": 37.0, "humidity": 70, "heat_index": 44.0},
        )
        self.assertFalse(ok)
        self.assertEqual(self.bots.sent(), [])

    def test_403_auto_unlinks_user(self):
        self.link_user(CLIENT, 777, "Hoa")
        self.bots.fail_send = True
        ok = alerts_notifier.guiCanhBaoTelegram(
            {"chat_id": "777"},
            {"device_id": "ESP32_01", "temperature": 37.0, "humidity": 70, "heat_index": 44.0},
        )
        self.assertFalse(ok)
        self.assertEqual(self.hub.store.for_client(CLIENT), [])

    def test_recovery_message_when_heat_drops(self):
        self.link_user(CLIENT, 777, "Hoa")
        started = []
        with patch.object(alerts_notifier.threading, "Thread",
                          lambda target, daemon: started.append(target) or type("T", (), {"start": lambda s: None})()):
            alerts_notifier.dispatch_alert_async("ESP32_01", {"temperature": 36, "humidity": 70, "heat_index": 43})
            for t in started:
                t()
            started.clear()
            self.bots.calls.clear()
            alerts_notifier.dispatch_alert_async("ESP32_01", {"temperature": 27, "humidity": 60, "heat_index": 27})
            for t in started:
                t()
        self.assertEqual(self.bots.sent(), [("telegram", "777", "🟢 Nhiệt độ đã trở lại an toàn")])


class AdminBotPhotoTests(HubCase):
    def setUp(self):
        super().setUp()
        self.web = app.test_client()

    def admin_login(self):
        with app.app_context():
            tag = __import__("backend.admin_auth", fromlist=["credential_tag"]).credential_tag()
        with self.web.session_transaction() as sess:
            sess["admin_user"] = app.config["ADMIN_USER"]
            sess["admin_tag"] = tag
            sess["csrf_token"] = "test-csrf"
        return {"X-CSRF-Token": "test-csrf"}

    def test_requires_admin(self):
        self.assertEqual(self.web.get("/api/admin/telegram-bot").status_code, 401)
        self.assertEqual(self.web.post("/api/admin/telegram-bot/photo").status_code, 401)
        self.assertEqual(self.web.delete("/api/admin/telegram-bot/photo").status_code, 401)

    def test_rejects_bad_format_and_oversized_file(self):
        headers = self.admin_login()
        res_txt = self.web.post(
            "/api/admin/telegram-bot/photo",
            data={"photo": (io.BytesIO(b"not-an-image"), "a.txt")},
            content_type="multipart/form-data",
            headers=headers,
        )
        self.assertEqual(res_txt.status_code, 400)
        self.assertIn("JPG hoặc PNG", res_txt.get_json()["error"])

        big = b"\xff\xd8\xff" + b"0" * (nl.MAX_BOT_PHOTO_BYTES + 10)
        res_big = self.web.post(
            "/api/admin/telegram-bot/photo",
            data={"photo": (io.BytesIO(big), "big.jpg")},
            content_type="multipart/form-data",
            headers=headers,
        )
        self.assertEqual(res_big.status_code, 400)
        self.assertIn("quá lớn", res_big.get_json()["error"])

    def test_set_and_remove_bot_photo(self):
        headers = self.admin_login()
        multipart_calls = []

        def fake_multipart(url, fields, file_field, filename, content_type, data_bytes, timeout=20):
            multipart_calls.append((url, fields, filename, content_type, len(data_bytes)))
            return {"ok": True, "result": True}

        self.hub._factory = lambda channel, token: nl.BotClient(
            channel, token, post=self.bots.post, multipart=fake_multipart
        )
        self.hub._clients.clear()

        png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 32
        res_set = self.web.post(
            "/api/admin/telegram-bot/photo",
            data={"photo": (io.BytesIO(png_bytes), "bot.png")},
            content_type="multipart/form-data",
            headers=headers,
        )
        self.assertEqual(res_set.status_code, 200)
        self.assertTrue(multipart_calls[0][0].endswith("/setMyProfilePhoto"))

        res_del = self.web.delete("/api/admin/telegram-bot/photo", headers=headers)
        self.assertEqual(res_del.status_code, 200)
        self.assertTrue(any(m == "removeMyProfilePhoto" for _, m, _ in self.bots.calls))


if __name__ == "__main__":
    unittest.main()
