"""Liên kết Telegram / Zalo cho từng máy dùng app.

Cách làm giống cấp quyền: app xin một mã 6 số, người dùng mở bot (Telegram hoặc
Zalo Bot) và gửi mã đó. Máy chủ nhận tin nhắn qua getUpdates, ghi lại chat của
người dùng và từ đó gửi cảnh báo nóng bức vào chat này.

- Telegram: ``TELEGRAM_BOT_TOKEN`` (tạo bot bằng @BotFather).
- Zalo: ``ZALO_BOT_TOKEN`` (tạo bot ở https://bot.zaloplatforms.com), tùy chọn
  ``ZALO_BOT_LINK`` là đường dẫn mở chat với bot để app hiện nút mở Zalo,
  ``ZALO_BOT_NAME`` là tên hiển thị của bot (vd. "Bot HeatWatch") để app ghi đúng tên cần tìm.

Liên kết gắn với tài khoản người dùng (backend/accounts.py, bảng MySQL ``user_notify_links``):
chỉ có kênh, mã chat, tên hiển thị và mã tài khoản; không có vị trí. Mọi API ``/api/notify/*``
bắt buộc token đăng nhập. Tệp cũ ``backend/instance/notify_subscribers.json`` (liên kết theo mã máy,
trước khi có tài khoản) không còn được đọc: các liên kết đó đã tắt, người dùng đăng nhập rồi kết nối lại.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
import uuid

from flask import Blueprint, g, jsonify, request

try:
    from .accounts import LOGIN_REQUIRED, AccountLinkStore, login_required
except ImportError:
    from accounts import LOGIN_REQUIRED, AccountLinkStore, login_required

LOGGER = logging.getLogger("heatwatch.notify")
LOCAL_TZ = timezone(timedelta(hours=7))

CHANNELS = {
    "telegram": {
        "name": "Telegram",
        "token_env": "TELEGRAM_BOT_TOKEN",
        "api": "https://api.telegram.org/bot{token}/{method}",
    },
}
LINK_TOKEN_TTL = timedelta(minutes=10)
OTP_TTL = timedelta(minutes=5)
OTP_MAX_TRIES = 5
RESEND_COOLDOWN_SECONDS = 60
CODE_TTL = LINK_TOKEN_TTL
_CODE_RE = re.compile(r"(?<!\d)(\d{6})(?!\d)")
_START_RE = re.compile(r"^/start(?:@[A-Za-z0-9_]+)?(?:\s+([A-Za-z0-9_-]{8,128}))?\s*$", re.I)
_STOP_WORDS = ("/stop", "stop", "dung", "dừng", "huy", "hủy", "tat", "tắt")

LINKED_TEXT = "Liên kết thành công!"
STOPPED_TEXT = "Đã ngừng gửi cảnh báo HeatWatch cho bạn. Muốn nhận lại thì kết nối trong app."
HELP_TEXT = (
    "Chào bạn, đây là bot cảnh báo HeatWatch. Hãy mở app HeatWatch và bấm \"Mở Telegram\" "
    "để nhận mã xác nhận 6 số."
)
EXPIRED_TEXT = "Liên kết đã hết hạn hoặc không hợp lệ. Hãy bấm Gửi lại mã trong app HeatWatch."
TEST_TEXT = "HeatWatch: tin nhắn thử. Bạn đã nhận cảnh báo qua Telegram thành công."
UNLINKED_TEXT = "Bạn đã tắt cảnh báo HeatWatch qua Telegram trong app."


def _now():
    return datetime.now(LOCAL_TZ)


def channel_token(channel):
    spec = CHANNELS.get(channel)
    return os.getenv(spec["token_env"], "").strip() if spec else ""


def bot_display_name(channel, info):
    """Tên bot để app ghi "tìm bot …". Zalo getMe chỉ có account_name (vd. bot.xxxx),
    nên cho đặt tên hiển thị thật qua ZALO_BOT_NAME."""
    info = info or {}
    if info.get("username"):
        return "@" + info["username"]
    if channel == "zalo" and os.getenv("ZALO_BOT_NAME", "").strip():
        return os.getenv("ZALO_BOT_NAME", "").strip()
    return info.get("name", "")


def _plain(text):
    import unicodedata
    text = unicodedata.normalize("NFKC", text or "").strip().lower()
    stripped = unicodedata.normalize("NFD", text)
    return "".join(c for c in stripped if unicodedata.category(c) != "Mn").replace("đ", "d")


# ---------------------------------------------------------------------------
# Lưu người nhận
# ---------------------------------------------------------------------------

class SubscriberStore:
    """Danh sách chat nhận cảnh báo, ghi file JSON (ghi tạm rồi đổi tên)."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            rows = data.get("subscribers") if isinstance(data, dict) else None
            return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
        except (OSError, ValueError):
            return []

    def _write(self, rows):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps({"subscribers": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temp, self.path)

    def all(self):
        with self._lock:
            return self._read()

    def add(self, channel, chat_id, client_id, name=""):
        """Một chat chỉ thuộc một máy; một máy có một chat mỗi kênh."""
        chat_id = str(chat_id)
        with self._lock:
            rows = [r for r in self._read()
                    if not (r.get("channel") == channel
                            and (str(r.get("chat_id")) == chat_id or r.get("client_id") == client_id))]
            rows.append({
                "channel": channel, "chat_id": chat_id, "client_id": client_id,
                "name": (name or "")[:80], "linked_at": _now().isoformat(timespec="seconds"),
            })
            self._write(rows)

    def remove(self, channel, *, chat_id=None, client_id=None):
        """Xóa theo chat hoặc theo máy; trả về các dòng đã xóa."""
        with self._lock:
            rows = self._read()
            gone = [r for r in rows if r.get("channel") == channel and (
                (chat_id is not None and str(r.get("chat_id")) == str(chat_id))
                or (client_id is not None and r.get("client_id") == client_id))]
            if gone:
                self._write([r for r in rows if r not in gone])
            return gone

    def for_client(self, client_id):
        return [r for r in self.all() if r.get("client_id") == client_id]


# ---------------------------------------------------------------------------
# Mã liên kết (chỉ trong bộ nhớ, hết hạn sau 10 phút)
# ---------------------------------------------------------------------------

class LinkCodes:
    """Quản lý link_token (10 phút) và mã OTP 6 số (5 phút, băm SHA-256, tối đa 5 lần sai, dùng 1 lần)."""

    def __init__(self, clock=_now):
        self._clock = clock
        self._tokens = {}  # link_token -> {"client_id", "expires"}
        self._otps = {}    # client_id -> {"chat_id", "name", "salt", "code_hash", "expires", "tries", "used"}
        self._linked = {}  # link_token -> {"client_id", "chat_id", "name", "expires"}
        self._last_chats = {}  # client_id -> (chat_id, name) để hỗ trợ Gửi lại mã
        self._lock = threading.Lock()

    def _prune(self):
        now = self._clock()
        for tok in [t for t, e in self._tokens.items() if e["expires"] <= now]:
            del self._tokens[tok]
        for tok in [t for t, e in self._linked.items() if e["expires"] <= now]:
            del self._linked[tok]
        for cid in [c for c, e in self._otps.items() if e["expires"] + OTP_TTL <= now or e["used"]]:
            del self._otps[cid]

    @staticmethod
    def _hash_code(salt, code):
        return hashlib.sha256(f"{salt}:{code}".encode("utf-8")).hexdigest()

    def _issue_otp(self, client_id, chat_id, name):
        code = f"{secrets.randbelow(1000000):06d}"
        salt = secrets.token_hex(8)
        self._otps[client_id] = {
            "chat_id": str(chat_id),
            "name": (name or "")[:80],
            "salt": salt,
            "code_hash": self._hash_code(salt, code),
            "expires": self._clock() + OTP_TTL,
            "tries": 0,
            "used": False,
        }
        self._last_chats[client_id] = (str(chat_id), (name or "")[:80])
        return code

    def create(self, channel, client_id):
        """Tạo link_token ngẫu nhiên (hết hạn sau 10 phút) cho user."""
        with self._lock:
            self._prune()
            for tok in [t for t, e in self._tokens.items() if e["client_id"] == client_id]:
                del self._tokens[tok]
            token = secrets.token_urlsafe(24)
            self._tokens[token] = {
                "channel": channel,
                "client_id": client_id,
                "expires": self._clock() + LINK_TOKEN_TTL,
            }
            return token

    def handle_start(self, link_token, chat_id, name=""):
        """Nhận /start <link_token>: sinh mã 6 số (5 phút, 1 lần, lưu hash); trả về mã hoặc None."""
        with self._lock:
            self._prune()
            entry = self._tokens.pop(link_token, None)
            if entry is None or entry["expires"] <= self._clock():
                return None
            return self._issue_otp(entry["client_id"], chat_id, name)

    def complete_start(self, link_token, chat_id, name=""):
        """Nhận /start <link_token>: xác nhận liên kết 1 bước luôn, không cần nhập OTP."""
        with self._lock:
            self._prune()
            entry = self._tokens.pop(link_token, None)
            if entry is None or entry["expires"] <= self._clock():
                return None, ""
            clean_name = (name or "")[:80]
            self._linked[link_token] = {
                "client_id": entry["client_id"],
                "chat_id": str(chat_id),
                "name": clean_name,
                "expires": self._clock() + LINK_TOKEN_TTL,
            }
            return entry["client_id"], clean_name

    def linked_info(self, link_token, client_id):
        with self._lock:
            self._prune()
            row = self._linked.get(link_token)
            if row and row["client_id"] == client_id:
                return {"chat_id": row["chat_id"], "name": row["name"]}
            return None

    def resend_to_known_chat(self, client_id):
        """Nếu user đã từng bấm /start, sinh mã 6 số mới để bot gửi lại ngay."""
        with self._lock:
            self._prune()
            last = self._last_chats.get(client_id)
            if not last:
                return None, None
            chat_id, name = last
            code = self._issue_otp(client_id, chat_id, name)
            return chat_id, code

    def verify(self, client_id, code):
        """Kiểm tra mã 6 số: đúng thì trả về (True, msg, info); sai 5 lần thì hủy."""
        if not isinstance(code, str) or not re.fullmatch(r"\d{6}", code.strip()):
            return False, "Mã xác nhận phải gồm 6 chữ số.", None
        code = code.strip()
        with self._lock:
            self._prune()
            entry = self._otps.get(client_id)
            if entry is None or entry["used"]:
                return False, "Chưa có mã xác nhận hoặc mã đã được sử dụng. Hãy bấm Mở Telegram hoặc Gửi lại mã.", None
            if entry["expires"] <= self._clock():
                del self._otps[client_id]
                return False, "Mã xác nhận đã hết hạn (quá 5 phút). Hãy bấm Gửi lại mã.", None
            actual = self._hash_code(entry["salt"], code)
            if secrets.compare_digest(actual, entry["code_hash"]):
                entry["used"] = True
                info = {"chat_id": entry["chat_id"], "name": entry["name"]}
                del self._otps[client_id]
                self._last_chats.pop(client_id, None)
                return True, LINKED_TEXT, info
            entry["tries"] += 1
            if entry["tries"] >= OTP_MAX_TRIES:
                del self._otps[client_id]
                return False, "Bạn đã nhập sai 5 lần. Mã đã bị hủy, hãy bấm Gửi lại mã.", None
            left = OTP_MAX_TRIES - entry["tries"]
            return False, f"Mã xác nhận không đúng. Còn {left} lần thử.", None


# ---------------------------------------------------------------------------
# Gọi API bot (Telegram và Zalo Bot có cùng kiểu getUpdates / sendMessage)
# ---------------------------------------------------------------------------

class BotApiError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _post_multipart(url, fields, file_field, filename, content_type, data_bytes, timeout=20):
    boundary = f"----HeatWatch{uuid.uuid4().hex}"
    parts = []
    for k, v in (fields or {}).items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
    )
    parts.append(data_bytes)
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "HeatWatch-Alert/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as err:
        try:
            return json.loads(err.read().decode("utf-8") or "{}")
        except ValueError:
            return {"ok": False, "error_code": err.code, "description": str(err)}


def _download_bytes(url, timeout=15):
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "HeatWatch-Alert/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers.get("Content-Type", "image/jpeg")
def _post_json(url, payload=None, timeout=10):
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8", "User-Agent": "HeatWatch-Alert/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as err:
        # Cả hai API trả lỗi dạng JSON {"ok": false, "error_code", "description"}.
        try:
            return json.loads(err.read().decode("utf-8") or "{}")
        except ValueError:
            return {"ok": False, "error_code": err.code, "description": str(err)}


class BotClient:
    def __init__(self, channel, token, post=_post_json, multipart=_post_multipart, download=_download_bytes):
        self.channel = channel
        self.token = token
        self._post = post
        self._multipart = multipart
        self._download = download
        self._offset = None
        self._seen = []
        self.info = None

    def _call(self, method, payload=None, timeout=10):
        url = CHANNELS[self.channel]["api"].format(token=self.token, method=method)
        data = self._post(url, payload, timeout)
        if not isinstance(data, dict):
            raise BotApiError(f"{method}: phản hồi không hợp lệ")
        if not data.get("ok"):
            raise BotApiError(f"{method}: {data.get('error_code')} {data.get('description') or ''}".strip(),
                              data.get("error_code"))
        return data.get("result")

    def get_me(self):
        result = self._call("getMe") or {}
        if not isinstance(result, dict):
            result = {}
        self.info = {
            "id": str(result.get("id") or ""),
            "username": str(result.get("username") or ""),
            "name": str(result.get("first_name") or result.get("name")
                        or result.get("account_name") or result.get("display_name") or ""),
        }
        return self.info

    def send(self, chat_id, text, *, parse_mode=None, reply_markup=None):
        payload = {"chat_id": chat_id, "text": text[:4000]}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        self._call("sendMessage", payload)

    def answer_callback_query(self, callback_query_id, text=None):
        payload = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text[:200]
        self._call("answerCallbackQuery", payload)

    def set_profile_photo(self, image_bytes, content_type="image/jpeg", filename="avatar.jpg"):
        url = CHANNELS[self.channel]["api"].format(token=self.token, method="setMyProfilePhoto")
        fields = {"photo": json.dumps({"type": "static", "photo": "attach://avatar"})}
        data = self._multipart(url, fields, "avatar", filename, content_type, image_bytes, 25)
        if not isinstance(data, dict) or not data.get("ok"):
            raise BotApiError(
                f"setMyProfilePhoto: {(data or {}).get('error_code')} {(data or {}).get('description') or ''}".strip(),
                (data or {}).get("error_code"),
            )
        return data.get("result")

    def remove_profile_photo(self):
        return self._call("removeMyProfilePhoto", {})

    def get_profile_photo_bytes(self):
        info = self.info or self.get_me()
        bot_id = info.get("id")
        if not bot_id:
            return None, None
        photos = self._call("getUserProfilePhotos", {"user_id": int(bot_id), "limit": 1}) or {}
        items = photos.get("photos") if isinstance(photos, dict) else None
        if not items or not items[0]:
            return None, None
        file_id = items[0][-1].get("file_id")
        if not file_id:
            return None, None
        file_info = self._call("getFile", {"file_id": file_id}) or {}
        file_path = file_info.get("file_path")
        if not file_path:
            return None, None
        url = f"https://api.telegram.org/file/bot{self.token}/{file_path}"
        return self._download(url, 15)

    def poll_updates(self, timeout=25):
        """Trả về (messages, callbacks) mới từ Telegram getUpdates."""
        payload = {"timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        if self._offset is not None:
            payload["offset"] = self._offset
        result = self._call("getUpdates", payload, timeout + 10) or []
        messages, callbacks = [], []
        for update in result if isinstance(result, list) else []:
            if not isinstance(update, dict):
                continue
            if isinstance(update.get("update_id"), int):
                self._offset = update["update_id"] + 1
            parsed = _parse_message(update.get("message"))
            if parsed:
                messages.append(parsed)
            cb = _parse_callback(update.get("callback_query"))
            if cb:
                callbacks.append(cb)
        return messages, callbacks

    def updates(self, timeout=25):
        """Trả về danh sách (chat_id, tên, chữ) mới."""
        messages, _ = self.poll_updates(timeout)
        return messages


def _parse_message(message):
    if not isinstance(message, dict):
        return None
    chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
    sender = message.get("from") if isinstance(message.get("from"), dict) else {}
    chat_id = chat.get("id", sender.get("id"))
    text = message.get("text")
    if chat_id in (None, "") or not isinstance(text, str):
        return None
    name = sender.get("first_name") or sender.get("name") or sender.get("display_name") or ""
    return chat_id, str(name), text


def _parse_callback(cb):
    if not isinstance(cb, dict):
        return None
    cb_id = cb.get("id")
    data = cb.get("data")
    msg = cb.get("message") if isinstance(cb.get("message"), dict) else {}
    chat = msg.get("chat") if isinstance(msg.get("chat"), dict) else {}
    sender = cb.get("from") if isinstance(cb.get("from"), dict) else {}
    chat_id = chat.get("id", sender.get("id"))
    if not cb_id or chat_id in (None, "") or not isinstance(data, str):
        return None
    return str(cb_id), str(chat_id), data


# ---------------------------------------------------------------------------
# Trung tâm: nhận tin, liên kết, gửi cảnh báo
# ---------------------------------------------------------------------------

class NotifyHub:
    def __init__(self, store, codes=None, client_factory=BotClient):
        self.store = store
        self.codes = codes or LinkCodes()
        self._factory = client_factory
        self._clients = {}
        self._muted_until = {}  # str(chat_id) -> datetime
        self._lock = threading.Lock()

    def mute_user(self, chat_id, hours=2):
        until = _now() + timedelta(hours=hours)
        with self._lock:
            self._muted_until[str(chat_id)] = until
        return until

    def is_muted(self, chat_id):
        with self._lock:
            until = self._muted_until.get(str(chat_id))
            if until is None:
                return False
            if until <= _now():
                del self._muted_until[str(chat_id)]
                return False
            return True

    def client(self, channel):
        token = channel_token(channel)
        if not token:
            return None
        with self._lock:
            current = self._clients.get(channel)
            if current is None or current.token != token:
                current = self._factory(channel, token)
                self._clients[channel] = current
            return current

    def bot_info(self, channel):
        bot = self.client(channel)
        if bot is None:
            return None
        if bot.info is None:
            try:
                bot.get_me()
            except (BotApiError, OSError, ValueError) as err:
                LOGGER.warning("Không đọc được thông tin bot %s: %s", channel, err)
                return {"id": "", "username": "", "name": ""}
        return bot.info

    def link_url(self, channel, code):
        if channel == "telegram":
            username = os.getenv("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@")
            if not username:
                username = (self.bot_info(channel) or {}).get("username", "").lstrip("@")
            if username:
                return f"https://t.me/{username}?start={code}"
        return None

    def handle_message(self, channel, chat_id, name, text):
        """Xử lý một tin nhắn người dùng gửi bot; trả về câu trả lời (hoặc None)."""
        plain = _plain(text)
        if plain in _STOP_WORDS or plain.startswith("/stop"):
            removed = self.store.remove(channel, chat_id=chat_id)
            return STOPPED_TEXT if removed else HELP_TEXT
        start_match = _START_RE.match((text or "").strip())
        if start_match:
            link_token = start_match.group(1)
            if not link_token:
                return HELP_TEXT
            client_id, clean_name = self.codes.complete_start(link_token, chat_id, name)
            if client_id is None:
                return EXPIRED_TEXT
            self.store.add(channel, chat_id, client_id, clean_name)
            return "✅ Liên kết HeatWatch thành công! Bạn sẽ nhận cảnh báo nóng bức qua Telegram tại đây."
        return HELP_TEXT

    def handle_callback(self, channel, cb_id, chat_id, data):
        bot = self.client(channel)
        if data == "mute_2h":
            self.mute_user(chat_id, hours=2)
            if bot:
                try:
                    bot.answer_callback_query(cb_id, "Đã tạm tắt cảnh báo trong 2 giờ.")
                except (BotApiError, OSError, ValueError):
                    pass
                self.send(channel, chat_id, "🔕 Đã tạm tắt cảnh báo nắng nóng trong 2 giờ.")
            return True
        if data == "open_app":
            if bot:
                try:
                    bot.answer_callback_query(cb_id, "Mở app HeatWatch để xem chi tiết trạm đo và chỉ số nóng bức.")
                except (BotApiError, OSError, ValueError):
                    pass
            return True
        return False

    def poll_once(self, channel, timeout=25):
        bot = self.client(channel)
        if bot is None:
            return 0
        handled = 0
        messages, callbacks = bot.poll_updates(timeout)
        for chat_id, name, text in messages:
            reply = self.handle_message(channel, chat_id, name, text)
            handled += 1
            if reply:
                try:
                    bot.send(chat_id, reply)
                except (BotApiError, OSError, ValueError) as err:
                    LOGGER.warning("Không trả lời được trên %s: %s", channel, err)
        for cb_id, chat_id, data in callbacks:
            if self.handle_callback(channel, cb_id, chat_id, data):
                handled += 1
        return handled

    def run_forever(self, channel, stop_event, timeout=25):
        delay = 5
        while not stop_event.is_set():
            try:
                self.poll_once(channel, timeout)
                delay = 5
            except (BotApiError, OSError, ValueError) as err:
                LOGGER.warning("Bot %s chưa nhận được tin: %s", channel, err)
                stop_event.wait(delay)
                delay = min(delay * 2, 120)

    def send(self, channel, chat_id, text, *, parse_mode=None, reply_markup=None):
        bot = self.client(channel)
        if bot is None:
            return False
        try:
            bot.send(chat_id, text, parse_mode=parse_mode, reply_markup=reply_markup)
            return True
        except BotApiError as err:
            if str(err.code) == "403":
                LOGGER.info("User %s đã chặn bot %s (403): tự xóa liên kết.", chat_id, channel)
                self.store.remove(channel, chat_id=chat_id)
            else:
                LOGGER.warning("Gửi %s tới %s thất bại: %s", channel, chat_id, err)
            return False
        except (OSError, ValueError) as err:
            LOGGER.warning("Gửi %s tới %s thất bại: %s", channel, chat_id, err)
            return False

    def broadcast(self, text):
        """Gửi cảnh báo tới mọi chat đã liên kết; trả về số tin gửi được."""
        sent = 0
        for row in self.store.all():
            channel = row.get("channel")
            if channel in CHANNELS and self.send(channel, row.get("chat_id"), text):
                sent += 1
        return sent

    def has_subscribers(self):
        return any(r.get("channel") in CHANNELS and channel_token(r["channel"]) for r in self.store.all())


_HUB = None
_HUB_LOCK = threading.Lock()


def hub():
    global _HUB
    with _HUB_LOCK:
        if _HUB is None:
            _HUB = NotifyHub(AccountLinkStore())
        return _HUB


def set_hub(value):
    """Cho test thay trung tâm khác."""
    global _HUB
    with _HUB_LOCK:
        _HUB = value


def start_bots(logger=None):
    """Chạy luồng nhận tin cho mỗi bot có mã; trả về Event để dừng."""
    stop = threading.Event()
    for channel in CHANNELS:
        if channel_token(channel):
            threading.Thread(target=hub().run_forever, args=(channel, stop),
                             name=f"notify-{channel}", daemon=True).start()
            (logger or LOGGER).info("Đã bật bot %s nhận mã liên kết", CHANNELS[channel]["name"])
    return stop


# ---------------------------------------------------------------------------
# API cho app
# ---------------------------------------------------------------------------

bp = Blueprint("notify_links", __name__)
# Mọi API dưới đây cần token đăng nhập; chủ liên kết là tài khoản (g.account["id"]).
_account = login_required(message=LOGIN_REQUIRED)


def _bad(message, status=400):
    return jsonify({"error": message}), status


def _json_body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


@bp.get("/api/notify/channels")
@_account
def channels():
    linked = {r.get("channel"): r for r in hub().store.for_client(g.account["id"])}
    out = []
    for channel, spec in CHANNELS.items():
        available = bool(channel_token(channel))
        row = linked.get(channel)
        bot_url = ""
        if available and channel == "telegram":
            username = os.getenv("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@")
            if not username:
                username = (hub().bot_info("telegram") or {}).get("username", "").lstrip("@")
            if username:
                bot_url = f"https://t.me/{username}"
        out.append({
            "id": channel, "name": spec["name"], "available": available,
            "linked": bool(row) and available, "linked_name": (row or {}).get("name", ""),
            "telegram_chat_id": (row or {}).get("chat_id") if row else None,
            "bot_url": bot_url,
        })
    return jsonify({"channels": out})


@bp.post("/api/notify/link")
@_account
def create_link():
    body = _json_body()
    channel = body.get("channel") or "telegram"
    if channel not in CHANNELS:
        return _bad("Chỉ hỗ trợ liên kết qua Telegram.")
    if not channel_token(channel):
        return _bad("Máy chủ chưa cài bot Telegram.", 503)
    code_resent = False
    if body.get("resend"):
        chat_id, otp = hub().codes.resend_to_known_chat(g.account["id"])
        if chat_id and otp:
            code_resent = hub().send(
                "telegram",
                chat_id,
                f"Mã xác nhận liên kết HeatWatch mới của bạn là: {otp}\n"
                "Mã có hiệu lực trong 5 phút và chỉ dùng 1 lần.",
            )
    token = hub().codes.create(channel, g.account["id"])
    info = hub().bot_info(channel) or {}
    username = os.getenv("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@") or info.get("username", "")
    bot_name = f"@{username}" if username else bot_display_name(channel, info)
    return jsonify({
        "channel": channel, "link_token": token, "url": hub().link_url(channel, token),
        "bot": bot_name,
        "expires_in": int(LINK_TOKEN_TTL.total_seconds()),
        "resend_cooldown": RESEND_COOLDOWN_SECONDS,
        "code_resent": code_resent,
    })


@bp.get("/api/notify/link/<token>")
@_account
def link_status(token):
    info = hub().codes.linked_info(token, g.account["id"])
    if info:
        return jsonify({"status": "linked", "name": info["name"], "telegram_chat_id": info["chat_id"]})
    row = next((r for r in hub().store.for_client(g.account["id"]) if r.get("channel") == "telegram"), None)
    if row:
        return jsonify({"status": "linked", "name": row.get("name", ""), "telegram_chat_id": row.get("chat_id")})
    return jsonify({"status": "pending"})


@bp.post("/api/notify/verify")
@_account
def verify_link():
    code = _json_body().get("code", "")
    ok, message, info = hub().codes.verify(g.account["id"], code)
    if not ok:
        return _bad(message, 400)
    if hub().store.add("telegram", info["chat_id"], g.account["id"], info["name"]) is False:
        return _bad("Tài khoản không tồn tại.", 404)
    hub().send("telegram", info["chat_id"], LINKED_TEXT)
    return jsonify({
        "linked": True,
        "message": LINKED_TEXT,
        "telegram_chat_id": info["chat_id"],
        "name": info["name"],
    })


@bp.delete("/api/notify/link")
@_account
def remove_link():
    channel = _json_body().get("channel") or "telegram"
    if channel not in CHANNELS:
        return _bad("Thiếu kênh.")
    removed = hub().store.remove(channel, client_id=g.account["id"])
    for row in removed:
        hub().send(channel, row.get("chat_id"), UNLINKED_TEXT)
    return jsonify({"removed": len(removed)})


@bp.post("/api/notify/test")
@_account
def send_test():
    rows = hub().store.for_client(g.account["id"])
    if not rows:
        return _bad("Tài khoản này chưa liên kết Telegram.", 404)
    sent = [r["channel"] for r in rows if hub().send(r["channel"], r.get("chat_id"), TEST_TEXT)]
    if not sent:
        return _bad("Không gửi được tin nhắn thử. Kiểm tra mã bot trên máy chủ.", 502)
    return jsonify({"sent": sent})


MAX_BOT_PHOTO_BYTES = 2 * 1024 * 1024


def _detect_image_type(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "avatar.jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "avatar.png"
    return None, None


def init_admin_routes(app, admin_required):
    """API quản trị cài đặt ảnh đại diện bot Telegram (chỉ admin)."""
    from flask import Response

    @app.get("/api/admin/telegram-bot")
    @admin_required
    def admin_telegram_bot_info():
        bot = hub().client("telegram")
        if bot is None:
            return jsonify({"configured": False, "username": "", "name": "", "has_photo": False, "photo_url": None})
        info = hub().bot_info("telegram") or {}
        has_photo = False
        try:
            raw, _ = bot.get_profile_photo_bytes()
            has_photo = bool(raw)
        except Exception:
            has_photo = False
        return jsonify({
            "configured": True,
            "username": info.get("username", ""),
            "name": info.get("name", ""),
            "has_photo": has_photo,
            "photo_url": f"/api/admin/telegram-bot/photo?v={int(time.time())}" if has_photo else None,
        })

    @app.get("/api/admin/telegram-bot/photo")
    @admin_required
    def admin_telegram_bot_photo():
        bot = hub().client("telegram")
        if bot is None:
            return _bad("Máy chủ chưa cấu hình TELEGRAM_BOT_TOKEN.", 503)
        try:
            raw, ctype = bot.get_profile_photo_bytes()
        except Exception as err:
            return _bad(f"Không tải được ảnh đại diện bot: {err}", 502)
        if not raw:
            return _bad("Bot chưa có ảnh đại diện.", 404)
        return Response(raw, mimetype=ctype or "image/jpeg")

    @app.post("/api/admin/telegram-bot/photo")
    @admin_required
    def admin_telegram_bot_set_photo():
        bot = hub().client("telegram")
        if bot is None:
            return _bad("Máy chủ chưa cấu hình TELEGRAM_BOT_TOKEN.", 503)
        file = request.files.get("photo")
        if file is None:
            return _bad("Vui lòng chọn tệp ảnh (JPG hoặc PNG).", 400)
        raw = file.read(MAX_BOT_PHOTO_BYTES + 1)
        if not raw:
            return _bad("Tệp ảnh rỗng.", 400)
        if len(raw) > MAX_BOT_PHOTO_BYTES:
            return _bad("Ảnh quá lớn (tối đa 2 MB).", 400)
        ctype, filename = _detect_image_type(raw)
        if not ctype:
            return _bad("Chỉ hỗ trợ ảnh định dạng JPG hoặc PNG.", 400)
        try:
            bot.set_profile_photo(raw, content_type=ctype, filename=filename)
        except (BotApiError, OSError, ValueError) as err:
            return _bad(f"Không cập nhật được ảnh đại diện bot: {err}", 502)
        return jsonify({"ok": True, "message": "Đã cập nhật ảnh đại diện bot Telegram."})

    @app.delete("/api/admin/telegram-bot/photo")
    @admin_required
    def admin_telegram_bot_remove_photo():
        bot = hub().client("telegram")
        if bot is None:
            return _bad("Máy chủ chưa cấu hình TELEGRAM_BOT_TOKEN.", 503)
        try:
            bot.remove_profile_photo()
        except (BotApiError, OSError, ValueError) as err:
            return _bad(f"Không xóa được ảnh đại diện bot: {err}", 502)
        return jsonify({"ok": True, "message": "Đã xóa ảnh đại diện bot Telegram."})
