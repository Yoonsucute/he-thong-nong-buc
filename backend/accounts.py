"""Tài khoản người dùng app HeatWatch: đăng ký bằng số điện thoại, đăng nhập bằng token phiên.

Nghiệp vụ:
- Không đăng nhập vẫn dùng mọi chức năng công khai. Chỉ việc nhận cảnh báo qua Telegram/Zalo
  (``/api/notify/*``) bắt buộc đăng nhập; liên kết gắn với tài khoản, không gắn với máy.
- Số điện thoại Việt Nam chuẩn hóa về dạng ``0xxxxxxxxx``; mỗi số đăng ký một lần.
- Mật khẩu ≥ 8 ký tự, chỉ lưu băm (werkzeug). Token phiên chỉ lưu băm SHA-256, hết hạn sau 30 ngày;
  đổi/đặt lại mật khẩu, khóa hoặc xóa tài khoản thì mọi phiên cũ hết hiệu lực.
- Chống dò: 10 lần đăng nhập sai theo số hoặc theo IP thì khóa 15 phút; đăng ký tối đa 5 lần/giờ/IP;
  xin mã quên mật khẩu tối đa 3 lần/15 phút/số. Lỗi đăng nhập không nói số đã có tài khoản hay chưa.
- Quên mật khẩu: bot Telegram/Zalo đã liên kết gửi mã 6 số (10 phút, sai 5 lần thì hủy); chưa liên kết
  kênh nào thì quản trị viên đặt mật khẩu tạm trên /admin, lần đăng nhập sau bắt buộc đổi.
- Số điện thoại là dữ liệu cá nhân: không ghi log, API công khai không trả về, admin thấy dạng che.

Bảng MySQL (tự tạo khi khởi động, xem SCHEMA_SQL): user_accounts, user_sessions, user_notify_links,
user_avatars (ảnh đại diện, chỉ trả cho chính chủ tài khoản).
Hai bảng cũ app_users / app_sessions không dùng và không bị đụng tới.
"""
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from functools import wraps
import base64
import hashlib
import json as _json
import os
import re
import secrets
import smtplib
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid

from flask import Blueprint, Response, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

LOCAL_TZ = timezone(timedelta(hours=7))
SESSION_TTL = timedelta(days=30)
RESET_TTL = timedelta(minutes=10)
RESET_MAX_TRIES = 5
EMAIL_CODE_WAIT = timedelta(seconds=30)
MIN_PASSWORD = 8
MAX_PASSWORD = 1024
MAX_AVATAR_BYTES = 1536 * 1024
CHANNEL_NAMES = {"telegram": "Telegram", "zalo": "Zalo"}

LOGIN_ERROR = "Số điện thoại hoặc mật khẩu không đúng."
EMAIL_LOGIN_ERROR = "Email hoặc mật khẩu không đúng."
LOCKED_ERROR = "Tài khoản đã bị khóa. Liên hệ quản trị viên."
LOGIN_REQUIRED = "Cần đăng nhập tài khoản HeatWatch để nhận cảnh báo qua Telegram."
SESSION_INVALID = "Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Hãy đăng nhập lại."
CHANGE_REQUIRED = "Bạn đang dùng mật khẩu tạm. Hãy đổi mật khẩu mới trước."
FORGOT_MESSAGE = (
    "Nếu số này có tài khoản, mã đã được gửi qua Telegram/Zalo đã liên kết. "
    "Chưa liên kết kênh nào thì liên hệ quản trị viên để đặt lại mật khẩu."
)
EMAIL_FORGOT_MESSAGE = (
    "Nếu email này đã được đăng ký, liên kết đặt lại mật khẩu đã được gửi tới hộp thư của bạn."
)
RESET_CODE_ERROR = "Mã không đúng hoặc đã hết hạn. Hãy xin mã mới."
RESET_TEXT = ("HeatWatch: mã đặt lại mật khẩu của bạn là {code}. Mã hết hạn sau 10 phút. "
              "Không phải bạn yêu cầu thì bỏ qua tin này, đừng đưa mã cho ai.")

_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{20,128}$")
_PHONE_RE = re.compile(r"^0[35789]\d{8}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_dummy_hash = generate_password_hash(secrets.token_urlsafe(24))


def now():
    return datetime.now(LOCAL_TZ)


class PhoneError(ValueError):
    pass


def normalize_phone(raw):
    """0912 345 678, +84912345678, 84.912.345.678 … → "0912345678"; sai định dạng thì PhoneError."""
    message = "Số điện thoại không hợp lệ. Nhập số di động Việt Nam 10 số, ví dụ 0912 345 678."
    if not isinstance(raw, str) or len(raw) > 32:
        raise PhoneError(message)
    digits = re.sub(r"[\s.\-()]", "", raw.strip())
    if digits.startswith("+"):
        digits = digits[1:]
        if not digits.startswith("84"):
            raise PhoneError(message)
    if not digits.isdigit():
        raise PhoneError(message)
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    if not _PHONE_RE.match(digits):
        raise PhoneError(message)
    return digits


class EmailError(ValueError):
    pass


def normalize_email(raw):
    """Chuẩn hóa email về chữ thường; sai định dạng thì EmailError."""
    message = "Email không hợp lệ. Ví dụ: ten@gmail.com."
    if not isinstance(raw, str) or len(raw.strip()) > 191:
        raise EmailError(message)
    email = raw.strip().lower()
    if not _EMAIL_RE.match(email):
        raise EmailError(message)
    return email


def mask_email(email):
    """an.nguyen@gmail.com -> an****@gmail.com: hiện cho quản trị viên mà không lộ hết email."""
    email = str(email or "")
    if "@" not in email:
        return ""
    name, domain = email.split("@", 1)
    return f"{name[:2]}****@{domain}"


def mask_phone(phone):
    phone = str(phone or "")
    if not phone:
        return ""
    return f"{phone[:3]}****{phone[-3:]}" if len(phone) >= 7 else "****"


def _send_email(to_email, subject, body_text):
    """Gửi email qua Gmail SMTP cấu hình trong backend/.env."""
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_password = os.environ.get("SMTP_PASSWORD", "").strip()
    if not smtp_user or not smtp_password or not to_email:
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"HeatWatch <{smtp_user}>"
    msg["To"] = to_email
    msg.set_content(body_text)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as smtp:
            smtp.login(smtp_user, smtp_password)
            smtp.send_message(msg)
        return True
    except Exception:
        return False


def _send_email_async(to_email, subject, body_text):
    threading.Thread(
        target=_send_email,
        args=(to_email, subject, body_text),
        daemon=True,
    ).start()


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _iso(value):
    return value.isoformat(timespec="seconds") if value else None


# ---------------------------------------------------------------------------
# Lưu trữ: MemoryAccountStore cho test, MySQLAccountStore cho máy chủ thật
# ---------------------------------------------------------------------------

class MemoryAccountStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._users = {}
        self._sessions = {}
        self._links = []
        self._avatars = {}
        self._next = 1

    def create_user(self, phone=None, password_hash="", *, email=None, full_name="",
                    role="user", email_verified=False):
        with self._lock:
            if phone and any(u.get("phone") == phone for u in self._users.values()):
                return None
            if email and any(u.get("email") == email for u in self._users.values()):
                return None
            uid = self._next
            self._next += 1
            self._users[uid] = {
                "id": uid,
                "uid": str(uuid.uuid4()),
                "phone": phone,
                "email": email,
                "full_name": full_name or "",
                "role": "user" if role != "admin" else "admin",
                "email_verified": bool(email_verified),
                "password_hash": password_hash,
                "must_change_password": False,
                "locked": False,
                "created_at": now(),
            }
            return uid

    def get_by_phone(self, phone):
        with self._lock:
            return next((dict(u) for u in self._users.values() if u.get("phone") == phone), None)

    def get_by_email(self, email):
        with self._lock:
            return next((dict(u) for u in self._users.values() if u.get("email") == email), None)

    def get_by_id(self, uid):
        with self._lock:
            user = self._users.get(uid)
            return dict(user) if user else None

    def set_email_verified(self, uid, verified=True):
        with self._lock:
            if uid in self._users:
                self._users[uid]["email_verified"] = bool(verified)

    def list_users(self):
        with self._lock:
            return [dict(u) for u in sorted(self._users.values(), key=lambda u: u["id"])]

    def set_password(self, uid, password_hash, must_change):
        with self._lock:
            if uid in self._users:
                self._users[uid].update(password_hash=password_hash, must_change_password=bool(must_change))

    def set_locked(self, uid, locked):
        with self._lock:
            if uid in self._users:
                self._users[uid]["locked"] = bool(locked)

    def delete_user(self, uid):
        with self._lock:
            self._users.pop(uid, None)
            self._avatars.pop(uid, None)
            self._sessions = {k: v for k, v in self._sessions.items() if v["user_id"] != uid}
            self._links = [r for r in self._links if r["owner"] != uid]

    def add_session(self, token_hash, uid, expires_at):
        with self._lock:
            self._sessions[token_hash] = {"user_id": uid, "created_at": now(), "expires_at": expires_at}

    def get_session(self, token_hash):
        with self._lock:
            row = self._sessions.get(token_hash)
            return dict(row) if row else None

    def delete_session(self, token_hash):
        with self._lock:
            self._sessions.pop(token_hash, None)

    def delete_sessions(self, uid):
        with self._lock:
            self._sessions = {k: v for k, v in self._sessions.items() if v["user_id"] != uid}

    def links(self, owner=None):
        with self._lock:
            return [dict(r) for r in self._links if owner is None or r["owner"] == owner]

    def add_link(self, owner, channel, chat_id, name):
        with self._lock:
            if owner not in self._users:
                return False
            self._links = [r for r in self._links if not (
                r["channel"] == channel and (r["chat_id"] == chat_id or r["owner"] == owner))]
            self._links.append({"owner": owner, "channel": channel, "chat_id": chat_id,
                                "name": name, "linked_at": _iso(now())})
            return True

    def remove_links(self, channel, chat_id=None, owner=None):
        with self._lock:
            gone = [r for r in self._links if r["channel"] == channel and (
                (chat_id is not None and r["chat_id"] == chat_id) or (owner is not None and r["owner"] == owner))]
            self._links = [r for r in self._links if r not in gone]
            return [dict(r) for r in gone]

    def set_avatar(self, uid, mime, data, version):
        with self._lock:
            self._avatars[uid] = {"mime": mime, "data": data, "version": version}

    def get_avatar(self, uid):
        with self._lock:
            row = self._avatars.get(uid)
            return dict(row) if row else None

    def avatar_version(self, uid):
        row = self.get_avatar(uid)
        return row["version"] if row else None

    def delete_avatar(self, uid):
        with self._lock:
            self._avatars.pop(uid, None)


SCHEMA_SQL = (
    """CREATE TABLE IF NOT EXISTS user_accounts (
        id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        uid VARCHAR(36) NULL UNIQUE,
        full_name VARCHAR(120) NOT NULL DEFAULT '',
        email VARCHAR(191) NULL UNIQUE,
        phone VARCHAR(15) NULL UNIQUE,
        role VARCHAR(16) NOT NULL DEFAULT 'user',
        email_verified BOOLEAN NOT NULL DEFAULT FALSE,
        password_hash VARCHAR(255) NOT NULL,
        must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
        locked BOOLEAN NOT NULL DEFAULT FALSE,
        created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4""",
    """CREATE TABLE IF NOT EXISTS user_sessions (
        token_hash CHAR(64) PRIMARY KEY,
        user_id INT UNSIGNED NOT NULL,
        created_at DATETIME NOT NULL,
        expires_at DATETIME NOT NULL,
        INDEX idx_user_sessions_user (user_id),
        CONSTRAINT fk_user_sessions_user FOREIGN KEY (user_id) REFERENCES user_accounts (id) ON DELETE CASCADE
        ) CHARACTER SET utf8mb4""",
    """CREATE TABLE IF NOT EXISTS user_notify_links (
        id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        user_id INT UNSIGNED NOT NULL,
        channel VARCHAR(16) NOT NULL,
        chat_id VARCHAR(64) NOT NULL,
        name VARCHAR(80) NOT NULL DEFAULT '',
        linked_at DATETIME NOT NULL,
        UNIQUE KEY uq_notify_chat (channel, chat_id),
        UNIQUE KEY uq_notify_user_channel (user_id, channel),
        CONSTRAINT fk_user_notify_links_user FOREIGN KEY (user_id) REFERENCES user_accounts (id) ON DELETE CASCADE
        ) CHARACTER SET utf8mb4""",
    # Ảnh để bảng riêng: các câu SELECT * trên user_accounts không phải kéo theo ảnh.
    """CREATE TABLE IF NOT EXISTS user_avatars (
        user_id INT UNSIGNED PRIMARY KEY,
        mime VARCHAR(32) NOT NULL,
        version CHAR(16) NOT NULL,
        data MEDIUMBLOB NOT NULL,
        CONSTRAINT fk_user_avatars_user FOREIGN KEY (user_id) REFERENCES user_accounts (id) ON DELETE CASCADE
        ) CHARACTER SET utf8mb4""",
)


def _naive(value):
    return value.astimezone(LOCAL_TZ).replace(tzinfo=None)


def _aware(value):
    if value is None:
        return None
    return value.replace(tzinfo=LOCAL_TZ) if value.tzinfo is None else value.astimezone(LOCAL_TZ)


class MySQLAccountStore:
    """Cùng giao diện MemoryAccountStore; ``database`` là context manager trả kết nối pymysql (DictCursor)."""

    def __init__(self, database):
        self._database = database

    def _run(self, sql, args=(), fetch=None):
        with self._database() as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, args)
                result = cursor.fetchone() if fetch == "one" else cursor.fetchall() if fetch == "all" else cursor
                value = result if fetch else (cursor.lastrowid, cursor.rowcount)
            connection.commit()
            return value

    @staticmethod
    def _user(row):
        if not row:
            return None
        return {
            "id": row["id"],
            "uid": row.get("uid") or str(row["id"]),
            "phone": row.get("phone"),
            "email": row.get("email"),
            "full_name": row.get("full_name") or "",
            "role": row.get("role") or "user",
            "email_verified": bool(row.get("email_verified", False)),
            "password_hash": row["password_hash"],
            "must_change_password": bool(row["must_change_password"]),
            "locked": bool(row["locked"]),
            "created_at": _aware(row["created_at"]),
        }

    def create_user(self, phone=None, password_hash="", *, email=None, full_name="",
                    role="user", email_verified=False):
        import pymysql
        try:
            user_uid = str(uuid.uuid4())
            safe_role = "user" if role != "admin" else "admin"
            uid, _ = self._run(
                "INSERT INTO user_accounts (uid, full_name, email, phone, role, email_verified, "
                "password_hash, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (user_uid, full_name or "", email, phone, safe_role, bool(email_verified),
                 password_hash, _naive(now())),
            )
            return uid
        except pymysql.err.IntegrityError:
            return None

    def get_by_phone(self, phone):
        return self._user(self._run("SELECT * FROM user_accounts WHERE phone=%s", (phone,), "one"))

    def get_by_email(self, email):
        return self._user(self._run("SELECT * FROM user_accounts WHERE email=%s", (email,), "one"))

    def get_by_id(self, uid):
        return self._user(self._run("SELECT * FROM user_accounts WHERE id=%s", (uid,), "one"))

    def set_email_verified(self, uid, verified=True):
        self._run("UPDATE user_accounts SET email_verified=%s WHERE id=%s", (bool(verified), uid))

    def list_users(self):
        return [self._user(r) for r in self._run("SELECT * FROM user_accounts ORDER BY id", (), "all")]

    def set_password(self, uid, password_hash, must_change):
        self._run("UPDATE user_accounts SET password_hash=%s, must_change_password=%s WHERE id=%s",
                  (password_hash, bool(must_change), uid))

    def set_locked(self, uid, locked):
        self._run("UPDATE user_accounts SET locked=%s WHERE id=%s", (bool(locked), uid))

    def delete_user(self, uid):
        # Phiên và liên kết tự xóa theo khóa ngoại ON DELETE CASCADE.
        self._run("DELETE FROM user_accounts WHERE id=%s", (uid,))

    def set_avatar(self, uid, mime, data, version):
        self._run("INSERT INTO user_avatars (user_id, mime, version, data) VALUES (%s, %s, %s, %s) "
                  "ON DUPLICATE KEY UPDATE mime=VALUES(mime), version=VALUES(version), data=VALUES(data)",
                  (uid, mime, version, data))

    def get_avatar(self, uid):
        return self._run("SELECT mime, version, data FROM user_avatars WHERE user_id=%s", (uid,), "one")

    def avatar_version(self, uid):
        row = self._run("SELECT version FROM user_avatars WHERE user_id=%s", (uid,), "one")
        return row["version"] if row else None

    def delete_avatar(self, uid):
        self._run("DELETE FROM user_avatars WHERE user_id=%s", (uid,))

    def add_session(self, token_hash, uid, expires_at):
        self._run("INSERT INTO user_sessions (token_hash, user_id, created_at, expires_at) VALUES (%s, %s, %s, %s)",
                  (token_hash, uid, _naive(now()), _naive(expires_at)))

    def get_session(self, token_hash):
        row = self._run("SELECT user_id, created_at, expires_at FROM user_sessions WHERE token_hash=%s",
                        (token_hash,), "one")
        return {"user_id": row["user_id"], "created_at": _aware(row["created_at"]),
                "expires_at": _aware(row["expires_at"])} if row else None

    def delete_session(self, token_hash):
        self._run("DELETE FROM user_sessions WHERE token_hash=%s", (token_hash,))

    def delete_sessions(self, uid):
        self._run("DELETE FROM user_sessions WHERE user_id=%s", (uid,))

    def links(self, owner=None):
        sql = "SELECT user_id, channel, chat_id, name, linked_at FROM user_notify_links"
        rows = self._run(sql + (" WHERE user_id=%s" if owner is not None else "") + " ORDER BY id",
                         (owner,) if owner is not None else (), "all")
        return [{"owner": r["user_id"], "channel": r["channel"], "chat_id": r["chat_id"], "name": r["name"],
                 "linked_at": _iso(_aware(r["linked_at"]))} for r in rows]

    def add_link(self, owner, channel, chat_id, name):
        with self._database() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT id FROM user_accounts WHERE id=%s", (owner,))
                if not cursor.fetchone():
                    return False
                cursor.execute("DELETE FROM user_notify_links WHERE channel=%s AND (chat_id=%s OR user_id=%s)",
                               (channel, chat_id, owner))
                cursor.execute("INSERT INTO user_notify_links (user_id, channel, chat_id, name, linked_at) "
                               "VALUES (%s, %s, %s, %s, %s)", (owner, channel, chat_id, name, _naive(now())))
            connection.commit()
        return True

    def remove_links(self, channel, chat_id=None, owner=None):
        conditions, args = [], [channel]
        if chat_id is not None:
            conditions.append("chat_id=%s")
            args.append(chat_id)
        if owner is not None:
            conditions.append("user_id=%s")
            args.append(owner)
        if not conditions:
            return []
        where = f"channel=%s AND ({' OR '.join(conditions)})"
        with self._database() as connection:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT user_id, channel, chat_id, name FROM user_notify_links WHERE {where}", args)
                gone = [{"owner": r["user_id"], "channel": r["channel"], "chat_id": r["chat_id"], "name": r["name"]}
                        for r in cursor.fetchall()]
                cursor.execute(f"DELETE FROM user_notify_links WHERE {where}", args)
            connection.commit()
        return gone


def ensure_schema(cursor):
    """Bổ sung cột uid, full_name, email, role, email_verified nếu bảng cũ chưa có."""
    cursor.execute("SHOW COLUMNS FROM user_accounts")
    cols = {r["Field"]: r for r in cursor.fetchall()}
    if "uid" not in cols:
        cursor.execute("ALTER TABLE user_accounts ADD COLUMN uid VARCHAR(36) NULL UNIQUE AFTER id")
    if "full_name" not in cols:
        cursor.execute("ALTER TABLE user_accounts ADD COLUMN full_name VARCHAR(120) NOT NULL DEFAULT '' AFTER uid")
    if "email" not in cols:
        cursor.execute("ALTER TABLE user_accounts ADD COLUMN email VARCHAR(191) NULL UNIQUE AFTER full_name")
    if "role" not in cols:
        cursor.execute("ALTER TABLE user_accounts ADD COLUMN role VARCHAR(16) NOT NULL DEFAULT 'user' AFTER phone")
    if "email_verified" not in cols:
        cursor.execute("ALTER TABLE user_accounts ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT FALSE AFTER role")
    if "phone" in cols and cols["phone"].get("Null") == "NO":
        cursor.execute("ALTER TABLE user_accounts MODIFY COLUMN phone VARCHAR(15) NULL")


_STORE = None
_STORE_LOCK = threading.Lock()


def set_store(value):
    global _STORE
    with _STORE_LOCK:
        _STORE = value


def store():
    if _STORE is None:
        raise RuntimeError("Chưa cấu hình nơi lưu tài khoản (accounts.set_store).")
    return _STORE


class AccountLinkStore:
    """Nơi lưu liên kết Telegram/Zalo cho NotifyHub: chủ liên kết là mã tài khoản (user id)."""

    def all(self):
        return store().links()

    def add(self, channel, chat_id, owner, name=""):
        return store().add_link(owner, channel, str(chat_id), (name or "")[:80])

    def remove(self, channel, *, chat_id=None, client_id=None):
        return store().remove_links(channel, chat_id=None if chat_id is None else str(chat_id), owner=client_id)

    def for_client(self, owner):
        return store().links(owner)


# ---------------------------------------------------------------------------
# Giới hạn tần suất (trong bộ nhớ, giống đăng nhập admin)
# ---------------------------------------------------------------------------

class Limiter:
    def __init__(self, limit, window):
        self.limit, self.window = limit, window
        self._hits = OrderedDict()
        self._lock = threading.Lock()

    def _prune(self, current):
        for key, (_, started) in list(self._hits.items()):
            if current - started >= self.window:
                del self._hits[key]

    def blocked(self, key):
        with self._lock:
            self._prune(now())
            return self._hits.get(key, (0, None))[0] >= self.limit

    def hit(self, key):
        with self._lock:
            current = now()
            self._prune(current)
            count, started = self._hits.get(key, (0, current))
            self._hits[key] = (count + 1, started)
            self._hits.move_to_end(key)
            while len(self._hits) > 8192:
                self._hits.popitem(last=False)

    def clear(self, key):
        with self._lock:
            self._hits.pop(key, None)

    def reset(self):
        with self._lock:
            self._hits.clear()


LOGIN_BY_PHONE = Limiter(10, timedelta(minutes=15))
LOGIN_BY_IP = Limiter(10, timedelta(minutes=15))
REGISTER_BY_IP = Limiter(5, timedelta(hours=1))
FORGOT_BY_PHONE = Limiter(3, timedelta(minutes=15))
FORGOT_BY_IP = Limiter(20, timedelta(minutes=15))


class ResetCodes:
    """Mã 6 số đặt lại mật khẩu, mỗi tài khoản một mã, trong bộ nhớ."""

    def __init__(self):
        self._codes = {}
        self._lock = threading.Lock()

    def create(self, uid):
        code = f"{secrets.randbelow(900000) + 100000}"
        with self._lock:
            self._codes[uid] = {"code": code, "expires": now() + RESET_TTL, "tries": 0}
        return code

    def check(self, uid, code):
        with self._lock:
            entry = self._codes.get(uid)
            if entry is None or entry["expires"] <= now():
                self._codes.pop(uid, None)
                return False
            if not secrets.compare_digest(entry["code"], code):
                entry["tries"] += 1
                if entry["tries"] >= RESET_MAX_TRIES:
                    del self._codes[uid]
                return False
            del self._codes[uid]
            return True

    def reset(self):
        with self._lock:
            self._codes.clear()


RESET_CODES = ResetCodes()


class _EmailTokenStore:
    def __init__(self, ttl):
        self._ttl = ttl
        self._items = {}
        self._lock = threading.Lock()

    def create(self, uid):
        token = secrets.token_urlsafe(32)
        with self._lock:
            current = now()
            self._items = {k: v for k, v in self._items.items() if v["expires_at"] > current}
            self._items[token] = {"uid": uid, "expires_at": current + self._ttl}
        return token

    def consume(self, token):
        if not token:
            return None
        with self._lock:
            row = self._items.pop(token, None)
            if not row or row["expires_at"] <= now():
                return None
            return row["uid"]

    def peek(self, token):
        if not token:
            return None
        with self._lock:
            row = self._items.get(token)
            if not row or row["expires_at"] <= now():
                return None
            return row["uid"]

    def reset(self):
        with self._lock:
            self._items.clear()


EMAIL_VERIFY_TOKENS = _EmailTokenStore(timedelta(hours=24))
EMAIL_RESET_TOKENS = _EmailTokenStore(timedelta(minutes=15))


class EmailCodes(ResetCodes):
    """Mã 6 số xác minh email: hiệu lực 10 phút, sai 5 lần thì hủy, cách 30 giây mới gửi lại."""

    def __init__(self):
        super().__init__()
        self._sent = {}

    def reserve(self, uid):
        """0: được gửi ngay (và ghi nhận lượt gửi). Lớn hơn 0: còn phải chờ bấy nhiêu giây."""
        with self._lock:
            sent = self._sent.get(uid)
            left = (sent + EMAIL_CODE_WAIT - now()).total_seconds() if sent else 0
            if left > 0:
                return max(1, round(left))
            self._sent[uid] = now()
            return 0

    def release(self, uid):
        with self._lock:
            self._sent.pop(uid, None)
            self._codes.pop(uid, None)

    def reset(self):
        super().reset()
        with self._lock:
            self._sent.clear()


EMAIL_CODES = EmailCodes()


EMAIL_CODE_BY_USER = Limiter(10, timedelta(hours=1))


def reset_limits():
    """Cho test: xóa bộ đếm giới hạn và mã đặt lại."""
    for limiter in (LOGIN_BY_PHONE, LOGIN_BY_IP, REGISTER_BY_IP, FORGOT_BY_PHONE, FORGOT_BY_IP,
                    EMAIL_CODE_BY_USER):
        limiter.reset()
    EMAIL_CODES.reset()
    RESET_CODES.reset()
    EMAIL_VERIFY_TOKENS.reset()
    EMAIL_RESET_TOKENS.reset()


# ---------------------------------------------------------------------------
# Phiên đăng nhập
# ---------------------------------------------------------------------------

def _error(message, status, code=None, **headers):
    response = jsonify({"error": message, **({"code": code} if code else {})})
    response.status_code = status
    for key, value in headers.items():
        response.headers[key.replace("_", "-")] = value
    return response


def public_user(user):
    tg_row = next((r for r in store().links(user["id"]) if r.get("channel") == "telegram"), None)
    return {
        "uid": user.get("uid") or str(user["id"]),
        "full_name": user.get("full_name") or "",
        "email": user.get("email") or "",
        "role": user.get("role") or "user",
        "email_verified": bool(user.get("email_verified", False)),
        "phone_masked": mask_phone(user.get("phone")) if user.get("phone") else "",
        "created_at": _iso(user.get("created_at")),
        "must_change_password": bool(user.get("must_change_password")),
        "telegram_chat_id": tg_row.get("chat_id") if tg_row else None,
        "telegram_name": tg_row.get("name", "") if tg_row else "",
        "avatar_version": store().avatar_version(user["id"]),
    }


def start_session(user):
    token = secrets.token_urlsafe(32)
    expires = now() + SESSION_TTL
    store().add_session(_token_hash(token), user["id"], expires)
    return {"token": token, "expires_at": _iso(expires), "user": public_user(user)}


def _bearer():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    return token if _TOKEN_RE.match(token) else None


def session_user():
    """(user, token_hash) của token Bearer hợp lệ, hoặc (None, None)."""
    token = _bearer()
    if not token:
        return None, None
    digest = _token_hash(token)
    row = store().get_session(digest)
    if not row or row["expires_at"] <= now():
        if row:
            store().delete_session(digest)
        return None, None
    user = store().get_by_id(row["user_id"])
    if not user or user["locked"]:
        return None, None
    return user, digest


def login_required(*, allow_temporary=False, message=SESSION_INVALID):
    """Bắt buộc token Bearer hợp lệ; mật khẩu tạm chỉ được đổi mật khẩu, xem, đăng xuất, xóa tài khoản."""
    def decorate(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user, digest = session_user()
            if user is None:
                return _error(message, 401, "login_required")
            if user["must_change_password"] and not allow_temporary:
                return _error(CHANGE_REQUIRED, 403, "password_change_required")
            g.account, g.session_hash = user, digest
            return view(*args, **kwargs)
        return wrapped
    return decorate


def _body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


def _password_problem(password, confirm):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD:
        return f"Mật khẩu phải có ít nhất {MIN_PASSWORD} ký tự."
    if len(password) > MAX_PASSWORD:
        return "Mật khẩu quá dài."
    if password != confirm:
        return "Hai lần nhập mật khẩu không khớp."
    return None


def _client_ip():
    return request.remote_addr or "unknown"


def _hub():
    try:
        from . import notify_links
    except ImportError:
        import notify_links
    return notify_links.hub()


def _say_unlinked(rows):
    try:
        from .notify_links import UNLINKED_TEXT
    except ImportError:
        from notify_links import UNLINKED_TEXT
    for row in rows:
        _hub().send(row["channel"], row["chat_id"], UNLINKED_TEXT)


# ---------------------------------------------------------------------------
# API cho app
# ---------------------------------------------------------------------------

bp = Blueprint("accounts", __name__)


@bp.get("/api/account/config")
def config():
    """Kênh nào máy chủ đã cài bot (công khai, không cần đăng nhập)."""
    try:
        from .notify_links import CHANNELS, channel_token
    except ImportError:
        from notify_links import CHANNELS, channel_token
    return jsonify({"channels": [{"id": c, "name": spec["name"], "available": bool(channel_token(c))}
                                 for c, spec in CHANNELS.items()],
                    "min_password": MIN_PASSWORD})


@bp.post("/api/account/register")
def register():
    ip = _client_ip()
    if REGISTER_BY_IP.blocked(ip):
        return _error("Đăng ký quá nhiều lần. Thử lại sau 1 giờ.", 429, Retry_After="3600")
    REGISTER_BY_IP.hit(ip)
    body = _body()
    if body is None:
        return _error("Dữ liệu gửi lên không hợp lệ.", 400)
    if "email" in body or "phone" not in body:
        full_name = body.get("full_name")
        full_name = full_name.strip() if isinstance(full_name, str) else ""
        if not full_name or len(full_name) > 120:
            return _error("Vui lòng nhập họ và tên hợp lệ.", 400, "invalid_name")
        try:
            email = normalize_email(body.get("email"))
        except EmailError as err:
            return _error(str(err), 400, "invalid_email")
        if body.get("terms_accepted") is not True:
            return _error("Vui lòng đồng ý với điều khoản sử dụng.", 400, "terms_required")
        problem = _password_problem(body.get("password"), body.get("password_confirm"))
        if problem:
            return _error(problem, 400, "invalid_password")
        uid = store().create_user(
            None,
            generate_password_hash(body["password"]),
            email=email,
            full_name=full_name,
            role="user",
            email_verified=False,
        )
        if uid is None:
            return _error("Email này đã được đăng ký. Hãy đăng nhập.", 409, "email_taken")
        vtok = EMAIL_VERIFY_TOKENS.create(uid)
        verify_url = f"{request.host_url.rstrip('/')}/api/account/verify-email?token={vtok}"
        _send_email_async(
            email,
            "HeatWatch - Xác minh địa chỉ email",
            f"Xin chào {full_name},\n\n"
            f"Cảm ơn bạn đã đăng ký tài khoản HeatWatch.\n"
            f"Vui lòng bấm vào liên kết sau để xác minh email của bạn (hiệu lực 24 giờ):\n"
            f"{verify_url}\n\n"
            f"Nếu bạn không thực hiện đăng ký này, vui lòng bỏ qua email này.",
        )
        payload = start_session(store().get_by_id(uid))
        payload["verification_sent"] = True
        response = jsonify(payload)
        response.status_code = 201
        return response
    try:
        phone = normalize_phone(body.get("phone"))
    except PhoneError as err:
        return _error(str(err), 400, "invalid_phone")
    problem = _password_problem(body.get("password"), body.get("password_confirm"))
    if problem:
        return _error(problem, 400, "invalid_password")
    uid = store().create_user(phone, generate_password_hash(body["password"]), role="user")
    if uid is None:
        return _error("Số điện thoại này đã được đăng ký. Hãy đăng nhập.", 409, "phone_taken")
    response = jsonify(start_session(store().get_by_id(uid)))
    response.status_code = 201
    return response


@bp.post("/api/account/login")
def login():
    body = _body()
    if body is None:
        return _error("Dữ liệu gửi lên không hợp lệ.", 400)
    ip = _client_ip()
    password = body.get("password")
    password = password if isinstance(password, str) and len(password) <= MAX_PASSWORD else ""
    if "email" in body or "phone" not in body:
        try:
            email = normalize_email(body.get("email"))
        except EmailError as err:
            return _error(str(err), 400, "invalid_email")
        if LOGIN_BY_PHONE.blocked(email) or LOGIN_BY_IP.blocked(ip):
            return _error("Đăng nhập sai quá nhiều lần. Thử lại sau 15 phút.", 429, "too_many_attempts",
                          Retry_After="900")
        user = store().get_by_email(email)
        correct = check_password_hash(user["password_hash"] if user else _dummy_hash, password) and user is not None
        if not correct:
            LOGIN_BY_PHONE.hit(email)
            LOGIN_BY_IP.hit(ip)
            return _error(EMAIL_LOGIN_ERROR, 401, "wrong_credentials")
        LOGIN_BY_PHONE.clear(email)
        LOGIN_BY_IP.clear(ip)
        if user["locked"]:
            return _error(LOCKED_ERROR, 403, "account_locked")
        return jsonify(start_session(user))
    try:
        phone = normalize_phone(body.get("phone"))
    except PhoneError as err:
        return _error(str(err), 400, "invalid_phone")
    if LOGIN_BY_PHONE.blocked(phone) or LOGIN_BY_IP.blocked(ip):
        return _error("Đăng nhập sai quá nhiều lần. Thử lại sau 15 phút.", 429, "too_many_attempts",
                      Retry_After="900")
    user = store().get_by_phone(phone)
    correct = check_password_hash(user["password_hash"] if user else _dummy_hash, password) and user is not None
    if not correct:
        LOGIN_BY_PHONE.hit(phone)
        LOGIN_BY_IP.hit(ip)
        return _error(LOGIN_ERROR, 401, "wrong_credentials")
    LOGIN_BY_PHONE.clear(phone)
    LOGIN_BY_IP.clear(ip)
    if user["locked"]:
        return _error(LOCKED_ERROR, 403, "account_locked")
    return jsonify(start_session(user))


@bp.post("/api/account/google")
def google_login():
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return _error(
            "Đăng nhập bằng Google chưa được cấu hình trên máy chủ. Vui lòng dùng Email và mật khẩu.",
            501,
            "google_not_configured",
        )
    body = _body() or {}
    id_token = body.get("id_token")
    if not isinstance(id_token, str) or not id_token.strip():
        return _error("Thiếu mã xác thực Google.", 400, "invalid_google_token")
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": id_token.strip()})
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            info = _json.loads(resp.read().decode("utf-8"))
    except Exception:
        return _error("Không thể xác minh tài khoản Google. Vui lòng thử lại.", 401, "invalid_google_token")
    if info.get("aud") != client_id or info.get("email_verified") not in (True, "true"):
        return _error("Tài khoản Google chưa được xác minh hoặc không hợp lệ.", 401, "invalid_google_token")
    try:
        email = normalize_email(info.get("email"))
    except EmailError:
        return _error("Email Google không hợp lệ.", 400, "invalid_email")
    user = store().get_by_email(email)
    if user is None:
        full_name = str(info.get("name") or email.split("@", 1)[0])[:120]
        uid = store().create_user(
            None,
            generate_password_hash(secrets.token_urlsafe(32)),
            email=email,
            full_name=full_name,
            role="user",
            email_verified=True,
        )
        user = store().get_by_id(uid)
    elif not user.get("email_verified"):
        store().set_email_verified(user["id"], True)
        user = store().get_by_id(user["id"])
    if user["locked"]:
        return _error(LOCKED_ERROR, 403, "account_locked")
    return jsonify(start_session(user))


@bp.get("/api/account/verify-email")
def verify_email():
    token = request.args.get("token", "").strip()
    uid = EMAIL_VERIFY_TOKENS.consume(token)
    if uid is None:
        return (
            "<!doctype html><html lang='vi'><meta charset='utf-8'>"
            "<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;text-align:center'>"
            "<h2>Liên kết không hợp lệ hoặc đã hết hạn</h2>"
            "<p>Vui lòng mở app HeatWatch và yêu cầu gửi lại email xác minh.</p></body></html>",
            400,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    store().set_email_verified(uid, True)
    return (
        "<!doctype html><html lang='vi'><meta charset='utf-8'>"
        "<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;text-align:center'>"
        "<h2>Xác minh email thành công!</h2>"
        "<p>Tài khoản HeatWatch của bạn đã được xác minh. Bạn có thể quay lại ứng dụng.</p></body></html>",
        200,
        {"Content-Type": "text/html; charset=utf-8"},
    )


@bp.post("/api/account/resend-verification")
@login_required(allow_temporary=True)
def resend_verification():
    email = g.account.get("email")
    if not email:
        return _error("Tài khoản này chưa có email.", 400, "no_email")
    if g.account.get("email_verified"):
        return jsonify({"message": "Email đã được xác minh."})
    vtok = EMAIL_VERIFY_TOKENS.create(g.account["id"])
    verify_url = f"{request.host_url.rstrip('/')}/api/account/verify-email?token={vtok}"
    _send_email_async(
        email,
        "HeatWatch - Xác minh địa chỉ email",
        f"Xin chào {g.account.get('full_name') or 'bạn'},\n\n"
        f"Vui lòng bấm vào liên kết sau để xác minh email của bạn:\n{verify_url}\n",
    )
    return jsonify({"message": "Đã gửi lại email xác minh."})


@bp.post("/api/account/email-code")
@login_required(allow_temporary=True)
def send_email_code():
    """Gửi mã 6 số về email đã đăng ký. Chờ gửi xong mới trả lời để app báo đúng kết quả."""
    uid, email = g.account["id"], g.account.get("email")
    if not email:
        return _error("Tài khoản này chưa có email.", 400, "no_email")
    if g.account.get("email_verified"):
        return jsonify({"verified": True, "user": public_user(g.account)})
    if EMAIL_CODE_BY_USER.blocked(uid):
        return _error("Bạn đã xin mã quá nhiều lần. Thử lại sau 1 giờ.", 429, "too_many", Retry_After="3600")
    wait = EMAIL_CODES.reserve(uid)
    if wait:
        return jsonify({"sent": False, "retry_after": wait})
    code = EMAIL_CODES.create(uid)
    if not _send_email(
        email,
        f"HeatWatch - Mã xác minh {code}",
        f"Xin chào {g.account.get('full_name') or 'bạn'},\n\n"
        f"Mã xác minh email HeatWatch của bạn là: {code}\n"
        f"Mã có hiệu lực trong 10 phút.\n\n"
        f"Nếu bạn không yêu cầu, hãy bỏ qua email này và đừng đưa mã cho ai.",
    ):
        EMAIL_CODES.release(uid)
        return _error("Chưa gửi được email. Vui lòng thử lại sau ít phút.", 502, "email_failed")
    EMAIL_CODE_BY_USER.hit(uid)
    return jsonify({"sent": True, "retry_after": int(EMAIL_CODE_WAIT.total_seconds())})


@bp.post("/api/account/verify-email-code")
@login_required(allow_temporary=True)
def check_email_code():
    uid = g.account["id"]
    if not g.account.get("email_verified"):
        code = (_body() or {}).get("code")
        if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
            return _error("Nhập đủ 6 chữ số của mã.", 400, "invalid_code")
        if not EMAIL_CODES.check(uid, code):
            return _error("Mã không đúng hoặc đã hết hạn. Kiểm tra lại hoặc gửi mã mới.", 400, "invalid_code")
        store().set_email_verified(uid, True)
    return jsonify({"verified": True, "user": public_user(store().get_by_id(uid))})


@bp.post("/api/account/logout")
@login_required(allow_temporary=True)
def logout():
    store().delete_session(g.session_hash)
    return jsonify({"ok": True})


@bp.get("/api/account/me")
@login_required(allow_temporary=True)
def me():
    links = [{"channel": r["channel"], "name": r["name"]} for r in store().links(g.account["id"])]
    return jsonify({**public_user(g.account), "links": links})


def _image_mime(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@bp.get("/api/account/avatar")
@login_required(allow_temporary=True)
def get_avatar():
    """Ảnh đại diện của chính người đang đăng nhập."""
    row = store().get_avatar(g.account["id"])
    if not row:
        return _error("Bạn chưa đặt ảnh đại diện.", 404, "no_avatar")
    response = Response(row["data"], mimetype=row["mime"])
    response.headers["Cache-Control"] = "private, max-age=86400"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@bp.post("/api/account/avatar")
@login_required()
def set_avatar():
    raw = (_body() or {}).get("image")
    if not isinstance(raw, str) or not raw:
        return _error("Hãy chọn một ảnh.", 400, "invalid_image")
    if len(raw) > MAX_AVATAR_BYTES * 4 // 3 + 4:
        return _error("Ảnh quá lớn (tối đa 1,5 MB).", 413, "image_too_large")
    try:
        data = base64.b64decode(raw, validate=True)
    except ValueError:
        return _error("Ảnh không hợp lệ.", 400, "invalid_image")
    mime = _image_mime(data)
    if not mime:
        return _error("Chỉ hỗ trợ ảnh JPG, PNG hoặc WebP.", 400, "invalid_image")
    store().set_avatar(g.account["id"], mime, data, hashlib.sha256(data).hexdigest()[:16])
    return jsonify({"user": public_user(g.account)})


@bp.delete("/api/account/avatar")
@login_required()
def remove_avatar():
    store().delete_avatar(g.account["id"])
    return jsonify({"user": public_user(g.account)})


@bp.post("/api/account/password")
@login_required(allow_temporary=True)
def change_password():
    body = _body() or {}
    current = body.get("current_password")
    if not isinstance(current, str) or len(current) > MAX_PASSWORD or not check_password_hash(
            g.account["password_hash"], current):
        return _error("Mật khẩu hiện tại không đúng.", 401, "wrong_password")
    problem = _password_problem(body.get("new_password"), body.get("new_password_confirm"))
    if problem:
        return _error(problem, 400, "invalid_password")
    uid = g.account["id"]
    store().set_password(uid, generate_password_hash(body["new_password"]), False)
    store().delete_sessions(uid)
    return jsonify(start_session(store().get_by_id(uid)))


@bp.delete("/api/account")
@login_required(allow_temporary=True)
def delete_account():
    body = _body() or {}
    password = body.get("password")
    if not isinstance(password, str) or len(password) > MAX_PASSWORD or not check_password_hash(
            g.account["password_hash"], password):
        return _error("Mật khẩu không đúng.", 401, "wrong_password")
    uid = g.account["id"]
    links = store().links(uid)
    store().delete_user(uid)
    _say_unlinked(links)
    return jsonify({"deleted": True})


@bp.post("/api/account/forgot")
def forgot():
    body = _body()
    if body is None:
        return _error("Dữ liệu gửi lên không hợp lệ.", 400)
    ip = _client_ip()
    if "email" in body or "phone" not in body:
        try:
            email = normalize_email(body.get("email"))
        except EmailError as err:
            return _error(str(err), 400, "invalid_email")
        if FORGOT_BY_PHONE.blocked(email) or FORGOT_BY_IP.blocked(ip):
            return _error("Bạn đã yêu cầu quá nhiều lần. Thử lại sau 15 phút.", 429, "too_many_requests",
                          Retry_After="900")
        FORGOT_BY_PHONE.hit(email)
        FORGOT_BY_IP.hit(ip)
        user = store().get_by_email(email)
        if user and not user["locked"]:
            rtok = EMAIL_RESET_TOKENS.create(user["id"])
            reset_url = f"{request.host_url.rstrip('/')}/api/account/reset-page?token={rtok}"
            _send_email_async(
                email,
                "HeatWatch - Đặt lại mật khẩu",
                f"Xin chào {user.get('full_name') or 'bạn'},\n\n"
                f"Bạn đã yêu cầu đặt lại mật khẩu HeatWatch.\n"
                f"Bấm vào liên kết sau để đặt mật khẩu mới (hiệu lực 15 phút):\n"
                f"{reset_url}\n\n"
                f"Nếu không phải bạn yêu cầu, vui lòng bỏ qua email này.",
            )
        return jsonify({"message": EMAIL_FORGOT_MESSAGE})
    try:
        phone = normalize_phone(body.get("phone"))
    except PhoneError as err:
        return _error(str(err), 400, "invalid_phone")
    if FORGOT_BY_PHONE.blocked(phone) or FORGOT_BY_IP.blocked(ip):
        return _error("Bạn đã xin mã quá nhiều lần. Thử lại sau 15 phút.", 429, "too_many_requests",
                      Retry_After="900")
    FORGOT_BY_PHONE.hit(phone)
    FORGOT_BY_IP.hit(ip)
    user = store().get_by_phone(phone)
    links = store().links(user["id"]) if user and not user["locked"] else []
    if links:
        code = RESET_CODES.create(user["id"])
        for row in links:
            _hub().send(row["channel"], row["chat_id"], RESET_TEXT.format(code=code))
    return jsonify({"message": FORGOT_MESSAGE})


@bp.route("/api/account/reset-page", methods=["GET", "POST"])
def reset_page():
    token = (request.args.get("token") or request.form.get("token") or "").strip()
    if request.method == "GET":
        if EMAIL_RESET_TOKENS.peek(token) is None:
            return (
                "<!doctype html><html lang='vi'><meta charset='utf-8'>"
                "<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;text-align:center'>"
                "<h2>Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn</h2></body></html>",
                400,
                {"Content-Type": "text/html; charset=utf-8"},
            )
        return (
            "<!doctype html><html lang='vi'><meta charset='utf-8'>"
            "<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;max-width:420px;margin:auto'>"
            "<h2>Đặt lại mật khẩu HeatWatch</h2>"
            "<form method='post'>"
            f"<input type='hidden' name='token' value='{token}'>"
            "<label>Mật khẩu mới (tối thiểu 8 ký tự)</label><br>"
            "<input type='password' name='password' minlength='8' required style='width:100%;padding:10px;margin:8px 0'><br>"
            "<label>Nhập lại mật khẩu</label><br>"
            "<input type='password' name='confirm' minlength='8' required style='width:100%;padding:10px;margin:8px 0'><br>"
            "<button type='submit' style='padding:10px 18px;background:#38bdf8;color:#0f172a;border:0;border-radius:8px;font-weight:bold'>Lưu mật khẩu</button>"
            "</form></body></html>",
            200,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    pw = request.form.get("password", "")
    cf = request.form.get("confirm", "")
    problem = _password_problem(pw, cf)
    if problem:
        return (
            f"<!doctype html><html lang='vi'><meta charset='utf-8'>"
            f"<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;text-align:center'>"
            f"<h3>{problem}</h3><a href='javascript:history.back()' style='color:#38bdf8'>Quay lại</a></body></html>",
            400,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    uid = EMAIL_RESET_TOKENS.consume(token)
    if uid is None:
        return (
            "<!doctype html><html lang='vi'><meta charset='utf-8'>"
            "<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;text-align:center'>"
            "<h2>Liên kết đã hết hạn</h2></body></html>",
            400,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    store().set_password(uid, generate_password_hash(pw), False)
    store().delete_sessions(uid)
    return (
        "<!doctype html><html lang='vi'><meta charset='utf-8'>"
        "<body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px;text-align:center'>"
        "<h2>Đặt lại mật khẩu thành công!</h2>"
        "<p>Bạn có thể mở app HeatWatch và đăng nhập bằng mật khẩu mới.</p></body></html>",
        200,
        {"Content-Type": "text/html; charset=utf-8"},
    )


@bp.post("/api/account/reset")
def reset_password():
    body = _body()
    if body is None:
        return _error("Dữ liệu gửi lên không hợp lệ.", 400)
    try:
        phone = normalize_phone(body.get("phone"))
    except PhoneError as err:
        return _error(str(err), 400, "invalid_phone")
    problem = _password_problem(body.get("new_password"), body.get("new_password_confirm"))
    if problem:
        return _error(problem, 400, "invalid_password")
    code = body.get("code")
    user = store().get_by_phone(phone)
    if not (isinstance(code, str) and re.fullmatch(r"\d{6}", code) and user and RESET_CODES.check(user["id"], code)):
        return _error(RESET_CODE_ERROR, 400, "invalid_code")
    store().set_password(user["id"], generate_password_hash(body["new_password"]), False)
    store().delete_sessions(user["id"])
    return jsonify({"message": "Đã đặt lại mật khẩu. Hãy đăng nhập bằng mật khẩu mới."})


# Endpoint POST/DELETE không cần phiên admin (tự kiểm tra token Bearer hoặc là đăng ký/đăng nhập).
PUBLIC_ENDPOINTS = frozenset({
    "accounts.register", "accounts.login", "accounts.google_login", "accounts.logout",
    "accounts.change_password", "accounts.delete_account", "accounts.forgot",
    "accounts.reset_password", "accounts.verify_email", "accounts.resend_verification",
    "accounts.send_email_code", "accounts.check_email_code", "accounts.set_avatar", "accounts.remove_avatar",
    "accounts.reset_page",
})


# ---------------------------------------------------------------------------
# Quản trị viên: /api/admin/users
# ---------------------------------------------------------------------------

def _temporary_password():
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(10))


def init_admin_routes(app, admin_required):
    @app.get("/api/admin/users")
    @admin_required
    def admin_users():
        links = {}
        for row in store().links():
            links.setdefault(row["owner"], set()).add(row["channel"])
        return jsonify({"users": [{
            "id": u["id"], "phone_masked": mask_phone(u.get("phone")), "created_at": _iso(u["created_at"]),
            "full_name": u.get("full_name") or "", "email_masked": mask_email(u.get("email")),
            "locked": u["locked"], "must_change_password": u["must_change_password"],
            "links": {c: c in links.get(u["id"], set()) for c in CHANNEL_NAMES},
        } for u in store().list_users()]})

    @app.get("/api/admin/users/<int:uid>/phone")
    @admin_required
    def admin_user_phone(uid):
        user = store().get_by_id(uid)
        if not user:
            return _error("Không tìm thấy người dùng.", 404)
        return jsonify({"phone": user["phone"]})

    @app.post("/api/admin/users/<int:uid>/reset-password")
    @admin_required
    def admin_user_reset(uid):
        if not store().get_by_id(uid):
            return _error("Không tìm thấy người dùng.", 404)
        temp = _temporary_password()
        store().set_password(uid, generate_password_hash(temp), True)
        store().delete_sessions(uid)
        return jsonify({"temporary_password": temp})

    @app.post("/api/admin/users/<int:uid>/lock")
    @admin_required
    def admin_user_lock(uid):
        if not store().get_by_id(uid):
            return _error("Không tìm thấy người dùng.", 404)
        locked = bool((_body() or {}).get("locked", True))
        store().set_locked(uid, locked)
        if locked:
            store().delete_sessions(uid)
        return jsonify({"locked": locked})
