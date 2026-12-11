"""Liên kết Telegram / Zalo bằng mã 6 số và gửi cảnh báo tới người đã liên kết."""
from datetime import timedelta
import json
import os
from pathlib import Path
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
    """Giả API Telegram / Zalo: ghi lại mọi lệnh gọi, trả tin nhắn theo hàng đợi."""

    def __init__(self):
        self.calls = []
        self.inbox = {"telegram": [], "zalo": []}
        self.fail_send = False
        self.fail_me = False

    def post(self, url, payload=None, timeout=10):
        channel = "telegram" if "api.telegram.org" in url else "zalo"
        method = url.rsplit("/", 1)[-1]
        self.calls.append((channel, method, payload))
        if method == "getMe":
            if self.fail_me:
                return {"ok": False, "error_code": 401, "description": "Unauthorized"}
            if channel == "telegram":
                return {"ok": True, "result": {"id": 1, "is_bot": True, "first_name": "HeatWatch", "username": "heatwatch_bot"}}
            return {"ok": True, "result": {"id": "99", "name": "HeatWatch Zalo"}}
        if method == "sendMessage":
            if self.fail_send:
                return {"ok": False, "error_code": 403, "description": "blocked"}
            return {"ok": True, "result": {"message_id": 1}}
        if method == "getUpdates":
            box = self.inbox[channel]
            if channel == "telegram":
                out, box[:] = list(box), []
                return {"ok": True, "result": out}
            if not box:
                return {"ok": False, "error_code": 408, "description": "Request timeout"}
            return {"ok": True, "result": box.pop(0)}
        return {"ok": True, "result": True}

    def sent(self, channel=None):
        return [(c, str(p["chat_id"]), p["text"]) for c, m, p in self.calls
                if m == "sendMessage" and (channel is None or c == channel)]


def tg_update(update_id, chat_id, text, name="Lan"):
    return {"update_id": update_id, "message": {"message_id": update_id, "chat": {"id": chat_id, "type": "private"},
                                                "from": {"id": chat_id, "first_name": name}, "text": text}}


def zalo_update(message_id, chat_id, text, name="Minh", event="message.text.received"):
    return {"event_name": event, "message": {"message_id": message_id, "from": {"id": chat_id, "name": name},
                                             "chat": {"id": chat_id, "chat_type": "PRIVATE"}, "date": 0, "text": text}}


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
        self.env = patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "123:tg", "ZALO_BOT_TOKEN": "456:zl",
                                           "TELEGRAM_CHAT_ID": "", "ZALO_WEBHOOK_URL": "", "ZALO_BOT_LINK": ""})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        nl.set_hub(None)
        self.tmp.cleanup()


class LinkFlowTests(HubCase):
    def test_telegram_code_links_chat(self):
        code = self.hub.codes.create("telegram", CLIENT)
        self.bots.inbox["telegram"].append(tg_update(10, 555, f"/start {code}"))
        self.assertEqual(self.hub.poll_once("telegram", timeout=0), 1)
        self.assertEqual(self.hub.codes.status(code)["status"], "linked")
        self.assertEqual(self.hub.codes.status(code)["name"], "Lan")
        rows = self.hub.store.for_client(CLIENT)
        self.assertEqual([(r["channel"], r["chat_id"], r["name"]) for r in rows], [("telegram", "555", "Lan")])
        self.assertEqual(self.bots.sent(), [("telegram", "555", nl.LINKED_TEXT)])

    def test_telegram_offset_acknowledges_updates(self):
        self.bots.inbox["telegram"].append(tg_update(41, 1, "xin chào"))
        self.hub.poll_once("telegram", timeout=0)
        self.hub.poll_once("telegram", timeout=0)
        offsets = [p.get("offset") for c, m, p in self.bots.calls if m == "getUpdates"]
        self.assertEqual(offsets, [None, 42])

    def test_zalo_code_typed_in_sentence(self):
        code = self.hub.codes.create("zalo", CLIENT)
        self.bots.inbox["zalo"].append(zalo_update("m1", "u-77", f"mã của mình là {code} nhé"))
        self.hub.poll_once("zalo", timeout=0)
        self.assertEqual(self.hub.store.for_client(CLIENT)[0]["chat_id"], "u-77")
        self.assertEqual(self.bots.sent("zalo"), [("zalo", "u-77", nl.LINKED_TEXT)])

    def test_zalo_timeout_means_no_message(self):
        self.assertEqual(self.hub.poll_once("zalo", timeout=0), 0)
        self.assertEqual(self.bots.sent(), [])

    def test_zalo_repeated_message_handled_once(self):
        code = self.hub.codes.create("zalo", CLIENT)
        update = zalo_update("same", "u-1", code)
        self.bots.inbox["zalo"] += [update, update]
        self.hub.poll_once("zalo", timeout=0)
        self.hub.poll_once("zalo", timeout=0)
        self.assertEqual(len(self.bots.sent("zalo")), 1)

    def test_zalo_sticker_ignored(self):
        self.bots.inbox["zalo"].append(zalo_update("s", "u-1", None, event="message.sticker.received"))
        self.assertEqual(self.hub.poll_once("zalo", timeout=0), 0)

    def test_wrong_or_expired_code(self):
        code = self.hub.codes.create("telegram", CLIENT)
        wrong = "111111" if code != "111111" else "222222"
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", wrong), nl.EXPIRED_TEXT)
        self.now[0] += nl.CODE_TTL + timedelta(seconds=1)
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", code), nl.EXPIRED_TEXT)
        self.assertEqual(self.hub.codes.status(code)["status"], "expired")
        self.assertEqual(self.hub.store.all(), [])

    def test_code_for_other_channel_rejected(self):
        code = self.hub.codes.create("zalo", CLIENT)
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", code), nl.EXPIRED_TEXT)
        self.assertEqual(self.hub.codes.status(code)["status"], "pending")

    def test_code_used_once(self):
        code = self.hub.codes.create("telegram", CLIENT)
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", code), nl.LINKED_TEXT)
        self.assertEqual(self.hub.handle_message("telegram", 2, "B", code), nl.EXPIRED_TEXT)
        self.assertEqual([r["chat_id"] for r in self.hub.store.all()], ["1"])

    def test_new_code_replaces_old(self):
        old = self.hub.codes.create("telegram", CLIENT)
        new = self.hub.codes.create("telegram", CLIENT)
        self.assertEqual(self.hub.codes.status(old)["status"], "replaced")
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", old), nl.EXPIRED_TEXT)
        self.assertEqual(self.hub.handle_message("telegram", 1, "A", new), nl.LINKED_TEXT)

    def test_unknown_code_status_is_expired(self):
        self.assertEqual(self.hub.codes.status("123456"), {"status": "expired"})

    def test_relink_replaces_chat(self):
        for chat in (1, 2):
            self.hub.handle_message("telegram", chat, "A", self.hub.codes.create("telegram", CLIENT))
        self.assertEqual([r["chat_id"] for r in self.hub.store.all()], ["2"])

    def test_one_chat_moves_to_new_phone(self):
        self.hub.handle_message("telegram", 7, "A", self.hub.codes.create("telegram", CLIENT))
        self.hub.handle_message("telegram", 7, "A", self.hub.codes.create("telegram", OTHER))
        self.assertEqual([(r["client_id"], r["chat_id"]) for r in self.hub.store.all()], [(OTHER, "7")])

    def test_both_channels_for_one_phone(self):
        self.hub.handle_message("telegram", 1, "A", self.hub.codes.create("telegram", CLIENT))
        self.hub.handle_message("zalo", "z1", "A", self.hub.codes.create("zalo", CLIENT))
        self.assertEqual(sorted(r["channel"] for r in self.hub.store.for_client(CLIENT)), ["telegram", "zalo"])

    def test_stop_words_unlink(self):
        for word in ("/stop", "dừng", "DUNG", "Hủy", "tắt", "stop"):
            with self.subTest(word=word):
                self.hub.handle_message("telegram", 9, "A", self.hub.codes.create("telegram", CLIENT))
                self.assertEqual(self.hub.handle_message("telegram", 9, "A", word), nl.STOPPED_TEXT)
                self.assertEqual(self.hub.store.all(), [])

    def test_stop_when_not_linked_and_chatter(self):
        self.assertEqual(self.hub.handle_message("telegram", 9, "A", "dừng"), nl.HELP_TEXT)
        for text in ("xin chào", "/start", "", "12345", "1234567", "🙂"):
            with self.subTest(text=text):
                self.assertEqual(self.hub.handle_message("telegram", 9, "A", text), nl.HELP_TEXT)

    def test_reply_failure_does_not_crash_poll(self):
        self.bots.fail_send = True
        code = self.hub.codes.create("telegram", CLIENT)
        self.bots.inbox["telegram"].append(tg_update(1, 5, code))
        self.assertEqual(self.hub.poll_once("telegram", timeout=0), 1)
        self.assertEqual(len(self.hub.store.all()), 1)

    def test_garbage_updates_skipped(self):
        self.bots.inbox["telegram"] += [None, {"update_id": 3}, {"update_id": 4, "message": {"text": "x"}},
                                         {"update_id": 5, "message": {"chat": {"id": 1}, "text": 5}}]
        self.assertEqual(self.hub.poll_once("telegram", timeout=0), 0)

    def test_no_token_no_client(self):
        with patch.dict(os.environ, {"ZALO_BOT_TOKEN": ""}):
            self.assertIsNone(self.hub.client("zalo"))
            self.assertEqual(self.hub.poll_once("zalo"), 0)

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


class StoreTests(HubCase):
    def test_survives_restart_and_bad_file(self):
        self.hub.handle_message("telegram", 1, "A", self.hub.codes.create("telegram", CLIENT))
        again = nl.SubscriberStore(self.path)
        self.assertEqual(again.for_client(CLIENT)[0]["chat_id"], "1")
        for bad in ("", "{", "[]", '{"subscribers": 5}', '{"subscribers": [1, "x"]}'):
            with self.subTest(bad=bad):
                self.path.write_text(bad, encoding="utf-8")
                self.assertEqual(again.all(), [])

    def test_missing_folder_created(self):
        store = nl.SubscriberStore(Path(self.tmp.name) / "a" / "b.json")
        store.add("zalo", "x", CLIENT)
        self.assertEqual(len(store.all()), 1)

    def test_concurrent_adds(self):
        store = nl.SubscriberStore(self.path)
        threads = [threading.Thread(target=store.add, args=("telegram", i, f"client-{i:06d}")) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(store.all()), 20)


class AlertDeliveryTests(HubCase):
    def reading(self, hi=42.5):
        return {"heat_index": hi, "temperature": 35, "humidity": 70}

    def run_dispatch(self, device="ESP32_01", reading=None):
        alerts_notifier._last_sent.clear()
        started = []
        with patch.object(alerts_notifier.threading, "Thread",
                          lambda target, daemon: started.append(target) or type("T", (), {"start": lambda s: None})()):
            result = alerts_notifier.dispatch_alert_async(device, reading or self.reading())
        for target in started:
            target()
        return result

    def test_alert_reaches_every_linked_chat(self):
        self.hub.handle_message("telegram", 1, "A", self.hub.codes.create("telegram", CLIENT))
        self.hub.handle_message("zalo", "z", "B", self.hub.codes.create("zalo", OTHER))
        self.bots.calls.clear()
        self.assertTrue(self.run_dispatch())
        sent = self.bots.sent()
        self.assertEqual(sorted((c, chat) for c, chat, _ in sent), [("telegram", "1"), ("zalo", "z")])
        self.assertTrue(all("CẢNH BÁO HEATWATCH [Trạm 01]" in text for _, _, text in sent))

    def test_no_alert_below_threshold_or_without_receivers(self):
        self.hub.handle_message("telegram", 1, "A", self.hub.codes.create("telegram", CLIENT))
        self.bots.calls.clear()
        self.assertFalse(self.run_dispatch(reading=self.reading(30)))
        self.hub.store.remove("telegram", client_id=CLIENT)
        self.assertFalse(self.run_dispatch())
        self.assertEqual(self.bots.sent(), [])

    def test_token_removed_stops_delivery(self):
        self.hub.handle_message("zalo", "z", "B", self.hub.codes.create("zalo", CLIENT))
        with patch.dict(os.environ, {"ZALO_BOT_TOKEN": ""}):
            self.assertFalse(self.hub.has_subscribers())
            self.assertFalse(self.run_dispatch())

    def test_one_failing_chat_does_not_block_others(self):
        self.hub.handle_message("telegram", 1, "A", self.hub.codes.create("telegram", CLIENT))
        self.hub.handle_message("zalo", "z", "B", self.hub.codes.create("zalo", OTHER))
        original = self.bots.post

        def post(url, payload=None, timeout=10):
            if "api.telegram.org" in url and url.endswith("sendMessage"):
                raise OSError("network down")
            return original(url, payload, timeout)
        self.bots.post = post
        self.hub._clients.clear()
        self.hub._factory = lambda channel, token: nl.BotClient(channel, token, post=post)
        self.assertEqual(self.hub.broadcast("x"), 1)


class EndpointTests(HubCase):
    """API /api/notify/* với token tài khoản (backend/accounts.py); liên kết gắn với tài khoản."""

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

    def test_channels_and_link_flow(self):
        data = self.get("/api/notify/channels").get_json()
        self.assertEqual([(c["id"], c["available"], c["linked"]) for c in data["channels"]],
                         [("telegram", True, False), ("zalo", True, False)])
        link = self.post("/api/notify/link", {"channel": "telegram"}).get_json()
        self.assertRegex(link["code"], r"^\d{6}$")
        self.assertEqual(link["url"], f"https://t.me/heatwatch_bot?start={link['code']}")
        self.assertEqual(link["bot"], "@heatwatch_bot")
        self.assertEqual(link["expires_in"], 600)
        self.assertEqual(self.get(f"/api/notify/link/{link['code']}").get_json()["status"], "pending")
        self.hub.handle_message("telegram", 8, "Lan", link["code"])
        self.assertEqual(self.get(f"/api/notify/link/{link['code']}").get_json(),
                         {"status": "linked", "channel": "telegram", "name": "Lan"})
        data = self.get("/api/notify/channels").get_json()
        self.assertEqual(data["channels"][0]["linked"], True)
        self.assertEqual(data["channels"][0]["linked_name"], "Lan")

    def test_zalo_link_uses_env_link(self):
        with patch.dict(os.environ, {"ZALO_BOT_LINK": "https://zalo.me/123", "ZALO_BOT_NAME": ""}):
            link = self.post("/api/notify/link", {"channel": "zalo"}).get_json()
        self.assertEqual(link["url"], "https://zalo.me/123")
        self.assertEqual(link["bot"], "HeatWatch Zalo")
        link = self.post("/api/notify/link", {"channel": "zalo"}).get_json()
        self.assertIsNone(link["url"])

    def test_bot_unreachable_still_gives_code(self):
        self.bots.fail_me = True
        link = self.post("/api/notify/link", {"channel": "telegram"})
        self.assertEqual(link.status_code, 200)
        self.assertIsNone(link.get_json()["url"])

    def test_channel_not_configured(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": ""}):
            data = self.get("/api/notify/channels").get_json()
            self.assertEqual(data["channels"][0]["available"], False)
            res = self.post("/api/notify/link", {"channel": "telegram"})
            self.assertEqual(res.status_code, 503)
            self.assertIn("Telegram", res.get_json()["error"])

    def test_bad_requests(self):
        for body in ({"channel": "sms"}, {}, {"channel": 5}):
            with self.subTest(body=body):
                self.assertEqual(self.post("/api/notify/link", body).status_code, 400)
        bad = self.web.post("/api/notify/link", data="x", content_type="text/plain", headers=self.headers)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.web.post("/api/notify/link", json=[1, 2], headers=self.headers).status_code, 400)
        self.assertEqual(self.get("/api/notify/link/12ab56").status_code, 400)
        self.assertEqual(self.get("/api/notify/link/1234567").status_code, 400)

    def test_unlink_and_test_message(self):
        self.assertEqual(self.post("/api/notify/test", {}).status_code, 404)
        self.hub.handle_message("telegram", 8, "Lan", self.hub.codes.create("telegram", self.uid))
        self.bots.calls.clear()
        res = self.post("/api/notify/test", {})
        self.assertEqual(res.get_json(), {"sent": ["telegram"]})
        self.assertEqual(self.bots.sent(), [("telegram", "8", nl.TEST_TEXT)])
        self.bots.fail_send = True
        self.assertEqual(self.post("/api/notify/test", {}).status_code, 502)
        self.bots.fail_send = False
        self.bots.calls.clear()
        res = self.web.delete("/api/notify/link", json={"channel": "telegram"}, headers=self.headers)
        self.assertEqual(res.get_json(), {"removed": 1})
        self.assertEqual(self.bots.sent(), [("telegram", "8", nl.UNLINKED_TEXT)])
        res = self.web.delete("/api/notify/link", json={"channel": "telegram"}, headers=self.headers)
        self.assertEqual(res.get_json(), {"removed": 0})
        self.assertEqual(self.web.delete("/api/notify/link", json={"channel": "x"}, headers=self.headers).status_code, 400)

    def test_code_for_a_deleted_account_is_refused(self):
        code = self.hub.codes.create("telegram", self.uid)
        self.accounts.delete_user(self.uid)
        self.assertEqual(self.hub.handle_message("telegram", 8, "Lan", code), nl.EXPIRED_TEXT)
        self.assertEqual(self.hub.store.all(), [])


class BotDisplayNameTest(unittest.TestCase):
    def test_zalo_uses_configured_name(self):
        with patch.dict(os.environ, {"ZALO_BOT_NAME": "Bot HeatWatch"}):
            self.assertEqual(nl.bot_display_name("zalo", {"name": "bot.abc"}), "Bot HeatWatch")
        with patch.dict(os.environ, {"ZALO_BOT_NAME": ""}):
            self.assertEqual(nl.bot_display_name("zalo", {"name": "bot.abc"}), "bot.abc")

    def test_telegram_uses_username(self):
        self.assertEqual(nl.bot_display_name("telegram", {"username": "hw_bot", "name": "HW"}), "@hw_bot")

