"""Tài khoản người dùng app: đăng ký bằng số điện thoại, đăng nhập, Telegram/Zalo gắn với tài khoản.

Chạy: python -m unittest backend.test_accounts
"""
from datetime import timedelta
import base64
import logging
import os
import re
import unittest
from unittest.mock import MagicMock, patch

from werkzeug.security import generate_password_hash

try:
    from . import accounts, admin_auth, notify_links as nl, voice_assistant
    from . import app as api
    from .test_notify_links import FakeBots, tg_update
except ImportError:
    import accounts, admin_auth, notify_links as nl, voice_assistant
    import app as api
    from test_notify_links import FakeBots, tg_update

PHONE = "0912345678"
PASSWORD = "matkhau-123"
ADMIN_PASSWORD = "admin-pass-2026"
GENERIC_LOGIN_ERROR = "Số điện thoại hoặc mật khẩu không đúng."


class AccountCase(unittest.TestCase):
    def setUp(self):
        self.store = accounts.MemoryAccountStore()
        accounts.set_store(self.store)
        accounts.reset_limits()
        self.addCleanup(accounts.set_store, None)
        self.clock = [accounts.now()]
        clock = patch.object(accounts, "now", lambda: self.clock[0])
        clock.start()
        self.addCleanup(clock.stop)
        self.bots = FakeBots()
        self.hub = nl.NotifyHub(
            accounts.AccountLinkStore(),
            nl.LinkCodes(clock=lambda: self.clock[0]),
            client_factory=lambda channel, token: nl.BotClient(channel, token, post=self.bots.post),
        )
        nl.set_hub(self.hub)
        self.addCleanup(nl.set_hub, None)
        env = patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "123:tg", "ZALO_BOT_TOKEN": "456:zl",
                                      "TELEGRAM_CHAT_ID": "", "ZALO_WEBHOOK_URL": "", "ZALO_BOT_LINK": ""})
        env.start()
        self.addCleanup(env.stop)
        config = patch.dict(api.app.config, TESTING=True, SECRET_KEY="acc-test-secret", ADMIN_USER="owner",
                            ADMIN_PASSWORD_HASH=generate_password_hash(ADMIN_PASSWORD))
        config.start()
        self.addCleanup(config.stop)
        admin_auth._attempts.clear()
        self.web = api.app.test_client()

    def advance(self, **delta):
        self.clock[0] = self.clock[0] + timedelta(**delta)

    def register(self, phone=PHONE, password=PASSWORD, confirm=None, ip="10.0.0.1"):
        return self.web.post("/api/account/register", json={
            "phone": phone, "password": password, "password_confirm": password if confirm is None else confirm,
        }, environ_base={"REMOTE_ADDR": ip})

    def login(self, phone=PHONE, password=PASSWORD, ip="10.0.0.1"):
        return self.web.post("/api/account/login", json={"phone": phone, "password": password},
                             environ_base={"REMOTE_ADDR": ip})

    def token(self, phone=PHONE, password=PASSWORD):
        response = self.register(phone, password)
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()["token"]

    @staticmethod
    def auth(token):
        return {"Authorization": f"Bearer {token}"}

    def link(self, token, channel="telegram", chat_id=555, name="Lan"):
        data = self.web.post("/api/notify/link", json={"channel": channel}, headers=self.auth(token)).get_json()
        self.hub.handle_message("telegram", chat_id, name, f"/start {data['link_token']}")
        return data


class AvatarTests(AccountCase):
    PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40
    JPG = b"\xff\xd8\xff" + b"1" * 40

    def upload(self, token, data):
        return self.web.post("/api/account/avatar", headers=self.auth(token),
                             json={"image": base64.b64encode(data).decode()})

    def test_upload_replace_view_and_remove(self):
        token = self.token()
        headers = self.auth(token)
        self.assertIsNone(self.web.get("/api/account/me", headers=headers).get_json()["avatar_version"])
        self.assertEqual(self.web.get("/api/account/avatar", headers=headers).status_code, 404)
        first = self.upload(token, self.PNG).get_json()["user"]["avatar_version"]
        second = self.upload(token, self.JPG).get_json()["user"]["avatar_version"]
        self.assertTrue(first and second and first != second)
        self.assertEqual(self.web.get("/api/account/me", headers=headers).get_json()["avatar_version"], second)
        image = self.web.get("/api/account/avatar", headers=headers)
        self.assertEqual((image.data, image.mimetype), (self.JPG, "image/jpeg"))
        gone = self.web.delete("/api/account/avatar", headers=headers).get_json()
        self.assertIsNone(gone["user"]["avatar_version"])
        self.assertEqual(self.web.get("/api/account/avatar", headers=headers).status_code, 404)

    def test_requires_login_and_is_private(self):
        self.assertEqual(self.web.get("/api/account/avatar").status_code, 401)
        self.assertEqual(self.web.post("/api/account/avatar", json={"image": "x"}).status_code, 401)
        self.upload(self.token(), self.PNG)
        other = self.token("0987654321")
        self.assertEqual(self.web.get("/api/account/avatar", headers=self.auth(other)).status_code, 404)

    def test_rejects_bad_images(self):
        token = self.token()
        self.assertEqual(self.upload(token, b"<svg onload=alert(1)>").status_code, 400)
        self.assertEqual(self.upload(token, b"").status_code, 400)
        self.assertEqual(self.upload(token, self.JPG + b"0" * accounts.MAX_AVATAR_BYTES).status_code, 413)
        bad = self.web.post("/api/account/avatar", headers=self.auth(token), json={"image": "@@@"})
        self.assertEqual(bad.status_code, 400)

    def test_deleting_account_removes_avatar(self):
        token = self.token()
        self.upload(token, self.PNG)
        self.web.delete("/api/account", headers=self.auth(token), json={"password": PASSWORD})
        self.assertEqual(self.store._avatars, {})


class PhoneTests(unittest.TestCase):
    def test_vietnamese_formats_become_one(self):
        for raw in ("0912345678", "+84912345678", "84912345678", "+84 912 345 678", "091.234.5678",
                    "0912 345 678", "(+84) 912-345-678", " 84 91 234 5678 "):
            with self.subTest(raw=raw):
                self.assertEqual(accounts.normalize_phone(raw), "0912345678")
        self.assertEqual(accounts.normalize_phone("0387654321"), "0387654321")

    def test_wrong_formats_are_rejected_clearly(self):
        for raw in ("", "12345", "091234567", "09123456789", "0212345678", "+1 912 345 678", "abc",
                    "09l2345678", None, 912345678, "0" * 40):
            with self.subTest(raw=raw):
                with self.assertRaises(accounts.PhoneError) as caught:
                    accounts.normalize_phone(raw)
                self.assertIn("Số điện thoại", str(caught.exception))

    def test_masking(self):
        self.assertEqual(accounts.mask_phone("0912345678"), "091****678")


class RegisterLoginTests(AccountCase):
    def test_register_returns_session_and_stores_only_a_hash(self):
        response = self.register("+84 912 345 678")
        self.assertEqual(response.status_code, 201)
        data = response.get_json()
        self.assertRegex(data["token"], r"^[A-Za-z0-9_-]{40,}$")
        self.assertEqual(data["user"]["phone_masked"], "091****678")
        self.assertFalse(data["user"]["must_change_password"])
        body = response.get_data(as_text=True)
        self.assertNotIn(PASSWORD, body)
        self.assertNotIn(PHONE, body)
        user = self.store.get_by_phone(PHONE)
        self.assertNotEqual(user["password_hash"], PASSWORD)
        self.assertTrue(user["password_hash"].startswith(("scrypt:", "pbkdf2:")))
        # Phiên lưu bằng băm, không lưu token gốc.
        self.assertNotIn(data["token"], repr(self.store.__dict__))

    def test_register_validation(self):
        cases = [
            (dict(phone="12345"), "Số điện thoại"),
            (dict(password="ngan123", confirm="ngan123"), "8 ký tự"),
            (dict(confirm="khac-hoan-toan"), "không khớp"),
        ]
        for kwargs, message in cases:
            with self.subTest(kwargs=kwargs):
                response = self.register(**kwargs)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.get_json()["error"])
        self.assertEqual(self.web.post("/api/account/register", data="x").status_code, 400)

    def test_one_phone_registers_once_in_any_format(self):
        self.token()
        response = self.register("84 912 345 678", ip="10.0.0.2")
        self.assertEqual(response.status_code, 409)
        self.assertIn("đã được đăng ký", response.get_json()["error"])

    def test_register_rate_limited_per_ip(self):
        for i in range(5):
            self.assertEqual(self.register(f"09123456{i:02d}").status_code, 201)
        response = self.register("0912345699")
        self.assertEqual(response.status_code, 429)
        self.advance(hours=1, minutes=1)
        self.assertEqual(self.register("0912345699").status_code, 201)

    def test_login_any_format_and_generic_errors(self):
        self.token()
        ok = self.login("+84912345678")
        self.assertEqual(ok.status_code, 200)
        self.assertRegex(ok.get_json()["token"], r"^[A-Za-z0-9_-]{40,}$")
        wrong = self.login(password="sai-mat-khau")
        unknown = self.login(phone="0987654321")
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(unknown.status_code, 401)
        # Không lộ số nào đã có tài khoản.
        self.assertEqual(wrong.get_json(), unknown.get_json())
        self.assertEqual(wrong.get_json()["error"], GENERIC_LOGIN_ERROR)
        self.assertEqual(self.login(phone="abc").status_code, 400)

    def test_locks_phone_for_15_minutes_after_10_failures(self):
        self.token()
        for i in range(10):
            self.assertEqual(self.login(password="sai", ip=f"10.1.0.{i}").status_code, 401)
        blocked = self.login(ip="10.1.1.1")  # kể cả mật khẩu đúng, từ IP khác
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("15 phút", blocked.get_json()["error"])
        self.assertEqual(blocked.headers.get("Retry-After"), "900")
        self.advance(minutes=15, seconds=1)
        self.assertEqual(self.login(ip="10.1.1.1").status_code, 200)

    def test_locks_ip_after_10_failures_across_phones(self):
        self.token()
        for i in range(10):
            self.login(phone=f"09876543{i:02d}", password="sai", ip="10.2.0.1")
        self.assertEqual(self.login(ip="10.2.0.1").status_code, 429)
        self.assertEqual(self.login(ip="10.2.0.2").status_code, 200)

    def test_success_resets_failure_count(self):
        self.token()
        for _ in range(9):
            self.login(password="sai")
        self.assertEqual(self.login().status_code, 200)
        for _ in range(9):
            self.login(password="sai")
        self.assertEqual(self.login().status_code, 200)

    def test_phone_and_password_never_logged(self):
        records = []
        handler = logging.Handler(level=logging.DEBUG)
        handler.emit = records.append
        root = logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        try:
            token = self.token()
            self.login(password="sai")
            self.login()
            self.web.post("/api/account/forgot", json={"phone": PHONE})
            self.web.post("/api/account/logout", headers=self.auth(token))
        finally:
            root.removeHandler(handler)
            root.setLevel(old_level)
        text = "\n".join(record.getMessage() for record in records)
        for secret in (PHONE, "912345678", PASSWORD, "sai-mat-khau"):
            self.assertNotIn(secret, text)


class SessionTests(AccountCase):
    def test_me_requires_valid_token(self):
        token = self.token()
        me = self.web.get("/api/account/me", headers=self.auth(token))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["phone_masked"], "091****678")
        self.assertEqual(me.get_json()["links"], [])
        for headers in ({}, self.auth("khong-hop-le"), {"Authorization": token}):
            self.assertEqual(self.web.get("/api/account/me", headers=headers).status_code, 401)

    def test_token_expires_after_30_days(self):
        token = self.token()
        self.advance(days=29, hours=23)
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(token)).status_code, 200)
        self.advance(hours=2)
        response = self.web.get("/api/account/me", headers=self.auth(token))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["code"], "login_required")

    def test_logout_ends_only_this_session(self):
        first = self.token()
        second = self.login().get_json()["token"]
        self.assertEqual(self.web.post("/api/account/logout", headers=self.auth(first)).status_code, 200)
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(first)).status_code, 401)
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(second)).status_code, 200)

    def test_change_password_ends_every_old_session(self):
        first = self.token()
        second = self.login().get_json()["token"]
        bad = self.web.post("/api/account/password", headers=self.auth(first), json={
            "current_password": "sai", "new_password": "moi-12345", "new_password_confirm": "moi-12345"})
        self.assertEqual(bad.status_code, 401)
        mismatch = self.web.post("/api/account/password", headers=self.auth(first), json={
            "current_password": PASSWORD, "new_password": "moi-12345", "new_password_confirm": "moi-99999"})
        self.assertEqual(mismatch.status_code, 400)
        ok = self.web.post("/api/account/password", headers=self.auth(first), json={
            "current_password": PASSWORD, "new_password": "moi-12345", "new_password_confirm": "moi-12345"})
        self.assertEqual(ok.status_code, 200)
        fresh = ok.get_json()["token"]
        for old in (first, second):
            self.assertEqual(self.web.get("/api/account/me", headers=self.auth(old)).status_code, 401)
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(fresh)).status_code, 200)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login(password="moi-12345").status_code, 200)

    def test_public_apis_still_need_no_login(self):
        db = patch.object(api, "get_db_connection", return_value=MagicMock())
        db.start()
        self.addCleanup(db.stop)
        self.assertEqual(self.web.get("/api/account/config").status_code, 200)
        channels = self.web.get("/api/account/config").get_json()["channels"]
        self.assertEqual([(c["id"], c["available"]) for c in channels], [("telegram", True)])
        answer = self.web.post("/api/assistant", json={"text": "mở bản đồ"})
        self.assertEqual(answer.status_code, 200)


class NotifyRequiresAccountTests(AccountCase):
    def test_notify_apis_reject_requests_without_token(self):
        calls = [
            ("get", "/api/notify/channels", None),
            ("post", "/api/notify/link", {"channel": "telegram"}),
            ("post", "/api/notify/verify", {"code": "123456"}),
            ("delete", "/api/notify/link", {"channel": "telegram"}),
            ("post", "/api/notify/test", {}),
        ]
        for method, path, body in calls:
            for headers in ({}, self.auth("gia-mao")):
                with self.subTest(path=path, method=method, headers=headers):
                    response = getattr(self.web, method)(path, json=body, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.get_json()["code"], "login_required")
        # Mã máy cũ (client) không còn mở được gì.
        old = self.web.post("/api/notify/link", json={"channel": "telegram", "client": "client-abc123"})
        self.assertEqual(old.status_code, 401)

    def test_link_belongs_to_account_not_device(self):
        token = self.token()
        self.link(token, "telegram", 555, "Lan")
        other_device = self.login().get_json()["token"]
        data = self.web.get("/api/notify/channels", headers=self.auth(other_device)).get_json()
        self.assertEqual([(c["id"], c["linked"], c["linked_name"]) for c in data["channels"]],
                         [("telegram", True, "Lan")])
        self.bots.calls.clear()
        sent = self.web.post("/api/notify/test", headers=self.auth(other_device)).get_json()
        self.assertEqual(sent["sent"], ["telegram"])

    def test_link_code_status_only_for_its_owner(self):
        mine = self.token()
        other = self.token("0987654321")
        link_token = self.web.post("/api/notify/link", json={"channel": "telegram"}, headers=self.auth(mine)).get_json()["link_token"]
        otp = self.hub.codes.handle_start(link_token, 555, "Lan")
        self.assertIsNotNone(otp)
        self.assertEqual(self.web.post("/api/notify/verify", json={"code": otp}, headers=self.auth(other)).status_code, 400)
        self.assertEqual(self.web.post("/api/notify/verify", json={"code": otp}, headers=self.auth(mine)).status_code, 200)

    def test_one_chat_belongs_to_one_account(self):
        first = self.token()
        second = self.token("0987654321")
        self.link(first, "telegram", 555)
        self.link(second, "telegram", 555)
        self.assertEqual([r["owner"] for r in self.hub.store.all()], [self.store.get_by_phone("0987654321")["id"]])

    def test_unlink(self):
        token = self.token()
        self.link(token)
        self.bots.calls.clear()
        res = self.web.delete("/api/notify/link", json={"channel": "telegram"}, headers=self.auth(token))
        self.assertEqual(res.get_json(), {"removed": 1})
        self.assertEqual(self.bots.sent(), [("telegram", "555", nl.UNLINKED_TEXT)])

    def test_alerts_reach_linked_accounts(self):
        self.link(self.token(), "telegram", 1)
        self.link(self.token("0987654321"), "telegram", 2)
        self.bots.calls.clear()
        self.assertEqual(self.hub.broadcast("x"), 2)

    def test_default_hub_uses_accounts_not_the_old_device_file(self):
        nl.set_hub(None)
        self.assertIsInstance(nl.hub().store, accounts.AccountLinkStore)


class DeleteAccountTests(AccountCase):
    def test_delete_removes_links_sessions_and_frees_phone(self):
        token = self.token()
        self.link(token, "telegram", 555)
        self.assertEqual(self.web.delete("/api/account", json={"password": "sai"}, headers=self.auth(token)).status_code, 401)
        self.bots.calls.clear()
        res = self.web.delete("/api/account", json={"password": PASSWORD}, headers=self.auth(token))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.hub.store.all(), [])
        self.assertEqual([c for c, _, _ in self.bots.sent()], ["telegram"])
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(token)).status_code, 401)
        self.assertIsNone(self.store.get_by_phone(PHONE))
        self.assertEqual(self.register(ip="10.0.0.9").status_code, 201)


class ForgotPasswordTests(AccountCase):
    SAME = "Nếu số này có tài khoản, mã đã được gửi qua Telegram/Zalo đã liên kết."

    def forgot(self, phone=PHONE, ip="10.0.0.1"):
        return self.web.post("/api/account/forgot", json={"phone": phone}, environ_base={"REMOTE_ADDR": ip})

    def reset(self, code, password="moi-12345", confirm=None, phone=PHONE):
        return self.web.post("/api/account/reset", json={
            "phone": phone, "code": code, "new_password": password,
            "new_password_confirm": password if confirm is None else confirm})

    def sent_code(self):
        texts = [text for _, _, text in self.bots.sent()]
        self.assertTrue(texts, "bot chưa gửi mã")
        return re.search(r"\b(\d{6})\b", texts[-1]).group(1)

    def test_same_answer_whether_or_not_the_phone_exists(self):
        token = self.token()
        self.link(token)
        self.token("0987654321")  # có tài khoản nhưng chưa liên kết kênh nào
        answers = [self.forgot(p) for p in (PHONE, "0987654321", "0911111111")]
        self.assertEqual({r.status_code for r in answers}, {200})
        self.assertEqual(len({r.get_data(as_text=True) for r in answers}), 1)
        self.assertIn(self.SAME, answers[0].get_json()["message"])
        self.assertIn("quản trị viên", answers[0].get_json()["message"])
        self.assertEqual(self.forgot("abc").status_code, 400)

    def test_code_sent_by_every_linked_bot_and_resets_password(self):
        token = self.token()
        self.link(token, "telegram", 555)
        other_session = self.login().get_json()["token"]
        self.bots.calls.clear()
        self.forgot()
        self.assertEqual([c for c, _, _ in self.bots.sent()], ["telegram"])
        code = self.sent_code()
        self.assertIn("10 phút", self.bots.sent()[0][2])
        self.assertEqual(self.reset(code, confirm="khac-12345").status_code, 400)
        res = self.reset(code)
        self.assertEqual(res.status_code, 200)
        for old in (token, other_session):
            self.assertEqual(self.web.get("/api/account/me", headers=self.auth(old)).status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login(password="moi-12345").status_code, 200)
        self.assertEqual(self.reset(code, password="lan-nua-123").status_code, 400)  # mã dùng một lần

    def test_code_expires_after_10_minutes(self):
        self.link(self.token())
        self.bots.calls.clear()
        self.forgot()
        code = self.sent_code()
        self.advance(minutes=10, seconds=1)
        self.assertEqual(self.reset(code).status_code, 400)

    def test_five_wrong_codes_cancel_the_code(self):
        self.link(self.token())
        self.bots.calls.clear()
        self.forgot()
        code = self.sent_code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.reset(wrong).status_code, 400)
        self.assertEqual(self.reset(code).status_code, 400)
        self.assertEqual(self.login().status_code, 200)

    def test_at_most_three_requests_per_15_minutes_per_phone(self):
        self.link(self.token())
        for _ in range(3):
            self.assertEqual(self.forgot().status_code, 200)
        self.assertEqual(self.forgot(ip="10.9.9.9").status_code, 429)
        self.advance(minutes=15, seconds=1)
        self.assertEqual(self.forgot().status_code, 200)

    def test_reset_for_unknown_phone_fails_like_a_wrong_code(self):
        self.assertEqual(self.reset("123456", phone="0911111111").status_code, 400)


class AdminUserTests(AccountCase):
    def setUp(self):
        super().setUp()
        db = patch.object(api, "get_db_connection", return_value=MagicMock())
        db.start()
        self.addCleanup(db.stop)

    def admin_login(self):
        page = self.web.get("/admin/login")
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', page.get_data(as_text=True)).group(1)
        self.web.post("/admin/login", data={"username": "owner", "password": ADMIN_PASSWORD, "csrf_token": csrf})
        html = self.web.get("/admin").get_data(as_text=True)
        return re.search(r'id="admin-csrf" name="csrf-token" content="([^"]+)"', html).group(1)

    def user_id(self, phone=PHONE):
        return self.store.get_by_phone(phone)["id"]

    def test_user_admin_requires_admin(self):
        self.token()
        uid = self.user_id()
        for method, path in (("get", "/api/admin/users"), ("get", f"/api/admin/users/{uid}/phone"),
                             ("post", f"/api/admin/users/{uid}/reset-password"),
                             ("post", f"/api/admin/users/{uid}/lock")):
            with self.subTest(path=path):
                self.assertEqual(getattr(self.web, method)(path, json={}).status_code, 401)

    def test_list_masks_phones_and_shows_links(self):
        token = self.token()
        self.link(token, "telegram", 555)
        self.token("0987654321")
        csrf = self.admin_login()
        res = self.web.get("/api/admin/users")
        body = res.get_data(as_text=True)
        self.assertNotIn(PHONE, body)
        self.assertNotIn("0987654321", body)
        users = {u["phone_masked"]: u for u in res.get_json()["users"]}
        self.assertEqual(users["091****678"]["links"], {"telegram": True, "zalo": False})
        self.assertEqual(users["098****321"]["links"], {"telegram": False, "zalo": False})
        self.assertIn("created_at", users["091****678"])
        reveal = self.web.get(f"/api/admin/users/{self.user_id()}/phone")
        self.assertEqual(reveal.get_json()["phone"], PHONE)
        self.assertTrue(csrf)

    def test_list_shows_name_and_masked_email_for_email_accounts(self):
        accounts.store().create_user(email="an.nguyen@gmail.com", full_name="Nguyễn An", password_hash="x")
        self.admin_login()
        res = self.web.get("/api/admin/users")
        self.assertNotIn("an.nguyen@gmail.com", res.get_data(as_text=True))
        user = next(u for u in res.get_json()["users"] if u["full_name"] == "Nguyễn An")
        self.assertEqual(user["email_masked"], "an****@gmail.com")
        self.assertEqual(user["phone_masked"], "")

    def test_temporary_password_forces_change(self):
        token = self.token()
        csrf = self.admin_login()
        uid = self.user_id()
        self.assertEqual(self.web.post(f"/api/admin/users/{uid}/reset-password").status_code, 403)  # thiếu CSRF
        res = self.web.post(f"/api/admin/users/{uid}/reset-password", headers={"X-CSRF-Token": csrf})
        temp = res.get_json()["temporary_password"]
        self.assertGreaterEqual(len(temp), 8)
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(token)).status_code, 401)
        self.assertNotIn(temp, repr(self.store.get_by_id(uid)))
        login = self.login(password=temp)
        self.assertEqual(login.status_code, 200)
        temp_token = login.get_json()["token"]
        self.assertTrue(login.get_json()["user"]["must_change_password"])
        blocked = self.web.post("/api/notify/link", json={"channel": "telegram"}, headers=self.auth(temp_token))
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.get_json()["code"], "password_change_required")
        changed = self.web.post("/api/account/password", headers=self.auth(temp_token), json={
            "current_password": temp, "new_password": "moi-12345", "new_password_confirm": "moi-12345"})
        fresh = changed.get_json()["token"]
        self.assertFalse(changed.get_json()["user"]["must_change_password"])
        ok = self.web.post("/api/notify/link", json={"channel": "telegram"}, headers=self.auth(fresh))
        self.assertEqual(ok.status_code, 200)

    def test_lock_and_unlock(self):
        token = self.token()
        csrf = self.admin_login()
        uid = self.user_id()
        res = self.web.post(f"/api/admin/users/{uid}/lock", json={"locked": True}, headers={"X-CSRF-Token": csrf})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(token)).status_code, 401)
        locked = self.login()
        self.assertEqual(locked.status_code, 403)
        self.assertIn("bị khóa", locked.get_json()["error"])
        self.assertEqual(self.login(password="sai").get_json()["error"], GENERIC_LOGIN_ERROR)
        self.web.post(f"/api/admin/users/{uid}/lock", json={"locked": False}, headers={"X-CSRF-Token": csrf})
        self.assertEqual(self.login().status_code, 200)


class AdminUsersPageTests(AdminUserTests):
    def test_admin_page_has_users_section_and_public_page_does_not(self):
        self.admin_login()
        html = self.web.get("/admin").get_data(as_text=True)
        self.assertIn('data-admin-tab="users"', html)
        self.assertIn('data-admin-panel="users"', html)
        self.assertIn('id="user-rows"', html)
        public = self.web.get("/").get_data(as_text=True)
        self.assertNotIn('data-admin-panel="users"', public)
        self.assertNotIn("user-rows", public)

    def test_dashboard_script_manages_users(self):
        from pathlib import Path
        js = (Path(api.__file__).resolve().parent / "static" / "dashboard.js").read_text(encoding="utf-8")
        for needle in ('"/api/admin/users"', "/phone`", "/reset-password`", "/lock`", "temporary_password",
                       "phone_masked"):
            self.assertTrue(needle in js, f"dashboard.js thiếu {needle}")
        # Tab "users" được bật như các tab quản trị khác.
        self.assertGreaterEqual(js.count('"alerts", "users"'), 3)
        self.assertTrue('users: "Người dùng"' in js, "thiếu tiêu đề tab Người dùng")
        css = (Path(api.__file__).resolve().parent / "static" / "admin.css").read_text(encoding="utf-8")
        self.assertTrue('body.admin-view[data-active-tab="users"] [data-admin-panel="users"]' in css, "admin.css")


class AssistantNotifyTests(unittest.TestCase):
    def test_turning_on_zalo_alerts_needs_login(self):
        for text in ("bật cảnh báo Zalo", "nhận cảnh báo qua telegram", "turn on Zalo alerts"):
            with self.subTest(text=text):
                result = voice_assistant.interpret(text, {"signed_in": False})
                self.assertEqual((result["action"], result["tab"]), ("open_tab", "settings"))
                self.assertRegex(result["reply"].lower(), r"đăng nhập|sign in")
        result = voice_assistant.interpret("bật cảnh báo Zalo", {"signed_in": True})
        self.assertEqual((result["action"], result["tab"]), ("open_tab", "settings"))
        self.assertNotIn("đăng nhập", result["reply"])
        self.assertIn("Kết nối", result["reply"])

    def test_opening_the_zalo_app_is_still_outside_the_app(self):
        result = voice_assistant.interpret("mở Zalo", {})
        self.assertNotEqual(result["tab"], "settings")


class EmailCodeTests(AccountCase):
    def setUp(self):
        super().setUp()
        with patch.object(accounts, "_send_email_async"):
            self.bearer = self.auth(self.web.post("/api/account/register", json={
                "full_name": "Lan", "email": "lan@example.com", "password": PASSWORD,
                "password_confirm": PASSWORD, "terms_accepted": True}).get_json()["token"])
        self.sent = []
        self.works = True

        def send(to, subject, body):
            self.sent.append((to, re.search(r"là: (\d{6})\n", body).group(1)))
            return self.works
        mail = patch.object(accounts, "_send_email", side_effect=send)
        mail.start()
        self.addCleanup(mail.stop)

    def ask(self):
        return self.web.post("/api/account/email-code", json={}, headers=self.bearer)

    def check(self, code):
        return self.web.post("/api/account/verify-email-code", json={"code": code}, headers=self.bearer)

    def verified(self):
        return self.web.get("/api/account/me", headers=self.bearer).get_json()["email_verified"]

    def test_code_goes_to_registered_email_and_verifies(self):
        self.assertEqual(self.ask().get_json(), {"sent": True, "retry_after": 30})
        to, code = self.sent[0]
        self.assertEqual(to, "lan@example.com")
        wrong = "111111" if code != "111111" else "222222"
        self.assertEqual(self.check(wrong).status_code, 400)
        self.assertFalse(self.verified())
        self.assertTrue(self.check(code).get_json()["user"]["email_verified"])
        self.assertTrue(self.verified())
        self.assertTrue(self.ask().get_json()["verified"])
        self.assertEqual(len(self.sent), 1)

    def test_resend_waits_30_seconds_and_replaces_old_code(self):
        self.ask()
        self.advance(seconds=10)
        self.assertEqual(self.ask().get_json(), {"sent": False, "retry_after": 20})
        self.assertEqual(len(self.sent), 1)
        self.advance(seconds=20)
        with patch.object(accounts.secrets, "randbelow", return_value=5):
            self.assertTrue(self.ask().get_json()["sent"])
        self.assertEqual(self.check(self.sent[1][1]).status_code, 200)

    def test_code_expires_and_dies_after_five_wrong_tries(self):
        self.ask()
        self.advance(minutes=11)
        self.assertEqual(self.check(self.sent[0][1]).status_code, 400)
        self.ask()
        code = self.sent[1][1]
        for _ in range(5):
            self.check("111111" if code != "111111" else "222222")
        self.assertEqual(self.check(code).status_code, 400)
        self.assertFalse(self.verified())

    def test_failed_email_can_be_retried_at_once(self):
        self.works = False
        self.assertEqual(self.ask().status_code, 502)
        self.works = True
        self.assertTrue(self.ask().get_json()["sent"])

    def test_hourly_limit_and_login(self):
        for _ in range(10):
            self.assertEqual(self.ask().status_code, 200)
            self.advance(seconds=31)
        self.assertEqual(self.ask().status_code, 429)
        self.assertEqual(self.web.post("/api/account/email-code", json={}).status_code, 401)
        self.assertEqual(self.web.post("/api/account/verify-email-code", json={"code": "123456"}).status_code, 401)


class EmailAuthTests(AccountCase):
    def test_email_register_forces_role_user_and_verifies_email(self):
        sent = []
        with patch.object(accounts, "_send_email_async", side_effect=lambda to, subj, body: sent.append((to, subj, body))):
            res = self.web.post("/api/account/register", json={
                "full_name": "Nguyễn Văn A",
                "email": "User@Example.COM",
                "password": PASSWORD,
                "password_confirm": PASSWORD,
                "terms_accepted": True,
                "role": "admin",
            })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertEqual(data["user"]["email"], "user@example.com")
        self.assertEqual(data["user"]["full_name"], "Nguyễn Văn A")
        self.assertEqual(data["user"]["role"], "user")
        self.assertFalse(data["user"]["email_verified"])
        self.assertTrue(data["user"]["uid"])
        self.assertEqual(len(sent), 1)
        self.assertIn("/api/account/verify-email?token=", sent[0][2])

        # Verify email link marks account verified
        token_match = re.search(r"token=([A-Za-z0-9_-]+)", sent[0][2])
        self.assertIsNotNone(token_match)
        vres = self.web.get(f"/api/account/verify-email?token={token_match.group(1)}")
        self.assertEqual(vres.status_code, 200)
        me = self.web.get("/api/account/me", headers=self.auth(data["token"]))
        self.assertTrue(me.get_json()["email_verified"])

        # Duplicate email fails clearly
        dup = self.web.post("/api/account/register", json={
            "full_name": "Khác",
            "email": "user@example.com",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
            "terms_accepted": True,
        })
        self.assertEqual(dup.status_code, 409)
        self.assertIn("Email này đã được đăng ký", dup.get_json()["error"])

    def test_email_login_forgot_and_reset_page(self):
        with patch.object(accounts, "_send_email_async"):
            reg = self.web.post("/api/account/register", json={
                "full_name": "Trần B",
                "email": "tranb@example.com",
                "password": PASSWORD,
                "password_confirm": PASSWORD,
                "terms_accepted": True,
            }).get_json()
        old_token = reg["token"]

        bad = self.web.post("/api/account/login", json={"email": "tranb@example.com", "password": "sai-mat-khau"})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.get_json()["error"], accounts.EMAIL_LOGIN_ERROR)

        ok = self.web.post("/api/account/login", json={"email": "tranb@example.com", "password": PASSWORD})
        self.assertEqual(ok.status_code, 200)

        sent = []
        with patch.object(accounts, "_send_email_async", side_effect=lambda to, subj, body: sent.append((to, subj, body))):
            fg = self.web.post("/api/account/forgot", json={"email": "tranb@example.com"})
        self.assertEqual(fg.status_code, 200)
        self.assertEqual(len(sent), 1)
        rtok = re.search(r"token=([A-Za-z0-9_-]+)", sent[0][2]).group(1)

        page = self.web.get(f"/api/account/reset-page?token={rtok}")
        self.assertEqual(page.status_code, 200)
        reset_res = self.web.post("/api/account/reset-page", data={
            "token": rtok,
            "password": "new-password-123",
            "confirm": "new-password-123",
        })
        self.assertEqual(reset_res.status_code, 200)
        # Old sessions invalidated
        self.assertEqual(self.web.get("/api/account/me", headers=self.auth(old_token)).status_code, 401)
        self.assertEqual(
            self.web.post("/api/account/login", json={"email": "tranb@example.com", "password": "new-password-123"}).status_code,
            200,
        )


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
