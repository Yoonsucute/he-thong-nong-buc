"""Kiểm tra chức năng Cần hỗ trợ: gửi yêu cầu, thông báo Telegram admin, admin xử lý và trả lời về Telegram."""
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

try:
    from . import accounts, admin_auth, notify_links as nl, support
    from .app import app
except ImportError:
    import accounts
    import admin_auth
    import notify_links as nl
    import support
    from app import app


class FakeBots:
    def __init__(self):
        self.calls = []

    def post(self, url, payload=None, timeout=10):
        method = url.rsplit("/", 1)[-1]
        self.calls.append((method, payload))
        return {"ok": True, "result": {"message_id": 1}}

    def sent(self):
        return [(str(p["chat_id"]), p["text"]) for m, p in self.calls if m == "sendMessage"]


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bots = FakeBots()
        self.accounts = accounts.MemoryAccountStore()
        accounts.set_store(self.accounts)
        accounts.reset_limits()
        self.support = support.MemorySupportStore()
        support.set_store(self.support)
        self.hub = nl.NotifyHub(
            accounts.AccountLinkStore(),
            nl.LinkCodes(),
            client_factory=lambda ch, tok: nl.BotClient(ch, tok, post=self.bots.post),
        )
        nl.set_hub(self.hub)
        self.env = patch.dict(os.environ, {
            "TELEGRAM_BOT_TOKEN": "123:tg",
            "TELEGRAM_ADMIN_CHAT_ID": "9999",
        })
        self.env.start()
        self.web = app.test_client()
        self.uid = self.accounts.create_user("0912345678", "hash")
        with app.app_context():
            self.token = accounts.start_session(self.accounts.get_by_id(self.uid))["token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self):
        self.env.stop()
        nl.set_hub(None)
        support.set_store(None)
        accounts.set_store(None)
        self.tmp.cleanup()

    def admin_login(self):
        with self.web.session_transaction() as sess:
            sess["admin_user"] = app.config["ADMIN_USER"]
            with app.app_context():
                sess["admin_tag"] = admin_auth.credential_tag()
            sess["csrf_token"] = "csrf-support"
        return {"X-CSRF-Token": "csrf-support"}

    def test_submit_support_saves_and_notifies_admin_and_admin_replies_to_user_telegram(self):
        # Liên kết Telegram cho user (1 bước qua /start <link_token>)
        link = self.web.post("/api/notify/link", json={"channel": "telegram"}, headers=self.headers).get_json()
        self.hub.handle_message("telegram", 555, "Lan", f"/start {link['link_token']}")
        self.bots.calls.clear()

        # User gửi yêu cầu hỗ trợ
        res = self.web.post("/api/support", json={
            "category": "Không nhận cảnh báo",
            "description": "Mình đã bật cảnh báo nhưng chưa thấy tin.",
        }, headers=self.headers)
        self.assertEqual(res.status_code, 201)
        body = res.get_json()
        self.assertEqual(body["status"], "Mới")
        self.assertEqual(len(self.bots.sent()), 1)
        self.assertEqual(self.bots.sent()[0][0], "9999")
        self.assertIn("Có yêu cầu hỗ trợ mới", self.bots.sent()[0][1])

        # Không có quyền admin -> bị chặn
        self.assertEqual(self.web.get("/api/admin/support").status_code, 401)

        # Admin xem, đổi trạng thái và trả lời -> gửi về Telegram của user
        admin_headers = self.admin_login()
        listed = self.web.get("/api/admin/support").get_json()["requests"]
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["status"], "Mới")

        self.bots.calls.clear()
        upd = self.web.post(f"/api/admin/support/{body['id']}", json={
            "status": "Đã xong",
            "reply": "Mình đã kiểm tra và kích hoạt lại thông báo cho bạn rồi nhé.",
        }, headers=admin_headers)
        self.assertEqual(upd.status_code, 200)
        self.assertTrue(upd.get_json()["telegram_sent"])
        self.assertEqual(upd.get_json()["request"]["status"], "Đã xong")
        self.assertEqual(self.bots.sent()[0][0], "555")
        self.assertIn("Phản hồi hỗ trợ từ HeatWatch", self.bots.sent()[0][1])


if __name__ == "__main__":
    unittest.main()
