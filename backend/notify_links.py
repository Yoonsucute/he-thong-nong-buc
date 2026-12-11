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
    "zalo": {
        "name": "Zalo",
        "token_env": "ZALO_BOT_TOKEN",
        "api": "https://bot-api.zaloplatforms.com/bot{token}/{method}",
    },
}
CODE_TTL = timedelta(minutes=10)
_CODE_RE = re.compile(r"(?<!\d)(\d{6})(?!\d)")
_STOP_WORDS = ("/stop", "stop", "dung", "dừng", "huy", "hủy", "tat", "tắt")

LINKED_TEXT = (
    "Đã kết nối HeatWatch. Bạn sẽ nhận cảnh báo khi trạm đo thấy nóng bức nguy hiểm "
    "hoặc bụi mịn cao. Gửi \"dừng\" để ngừng nhận."
)
STOPPED_TEXT = "Đã ngừng gửi cảnh báo HeatWatch cho bạn. Muốn nhận lại thì kết nối trong app."
HELP_TEXT = (
    "Chào bạn, đây là bot cảnh báo HeatWatch. Mở app HeatWatch, chọn nhận cảnh báo "
    "qua đây rồi gửi mã 6 số app đưa cho bạn."
)
EXPIRED_TEXT = "Mã này không đúng hoặc đã hết hạn. Hãy lấy mã mới trong app HeatWatch."
TEST_TEXT = "HeatWatch: tin nhắn thử. Bạn đã nhận cảnh báo qua kênh này thành công."
UNLINKED_TEXT = "Bạn đã tắt cảnh báo HeatWatch qua kênh này trong app."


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
    def __init__(self, clock=_now):
        self._clock = clock
        self._codes = {}
        self._lock = threading.Lock()

    def _prune(self):
        now = self._clock()
        for code in [c for c, e in self._codes.items() if e["expires"] <= now and e["status"] == "pending"]:
            self._codes[code]["status"] = "expired"
        # Giữ mã đã xong thêm 10 phút để app kịp hỏi trạng thái.
        for code in [c for c, e in self._codes.items() if e["expires"] + CODE_TTL <= now]:
            del self._codes[code]

    def create(self, channel, client_id):
        with self._lock:
            self._prune()
            # Mỗi máy chỉ giữ một mã đang chờ cho mỗi kênh.
            for entry in self._codes.values():
                if entry["channel"] == channel and entry["client_id"] == client_id and entry["status"] == "pending":
                    entry["status"] = "replaced"
            while True:
                code = f"{secrets.randbelow(900000) + 100000}"
                if code not in self._codes:
                    break
            self._codes[code] = {
                "channel": channel, "client_id": client_id, "status": "pending",
                "expires": self._clock() + CODE_TTL, "name": "",
            }
            return code

    def status(self, code):
        with self._lock:
            self._prune()
            entry = self._codes.get(code)
            if entry is None:
                return {"status": "expired"}
            return {"status": entry["status"], "channel": entry["channel"], "name": entry["name"]}

    def owner(self, code):
        with self._lock:
            self._prune()
            entry = self._codes.get(code)
            return entry["client_id"] if entry else None

    def claim(self, channel, code, name=""):
        """Đánh dấu mã đã được gửi tới bot; trả về mã máy hoặc None."""
        with self._lock:
            self._prune()
            entry = self._codes.get(code)
            if entry is None or entry["channel"] != channel or entry["status"] != "pending":
                return None
            entry["status"] = "linked"
            entry["name"] = (name or "")[:80]
            return entry["client_id"]


# ---------------------------------------------------------------------------
# Gọi API bot (Telegram và Zalo Bot có cùng kiểu getUpdates / sendMessage)
# ---------------------------------------------------------------------------

class BotApiError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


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
    def __init__(self, channel, token, post=_post_json):
        self.channel = channel
        self.token = token
        self._post = post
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

    def send(self, chat_id, text):
        payload = {"chat_id": chat_id if self.channel == "telegram" else str(chat_id), "text": text[:2000]}
        self._call("sendMessage", payload)

    def updates(self, timeout=25):
        """Trả về danh sách (chat_id, tên, chữ) mới."""
        if self.channel == "telegram":
            payload = {"timeout": timeout, "allowed_updates": ["message"]}
            if self._offset is not None:
                payload["offset"] = self._offset
            result = self._call("getUpdates", payload, timeout + 10) or []
            out = []
            for update in result if isinstance(result, list) else []:
                if not isinstance(update, dict):
                    continue
                if isinstance(update.get("update_id"), int):
                    self._offset = update["update_id"] + 1
                parsed = _parse_message(update.get("message"))
                if parsed:
                    out.append(parsed)
            return out
        # Zalo Bot: mỗi lần trả một tin (result là object), lỗi 408 = chưa có tin.
        try:
            result = self._call("getUpdates", {"timeout": str(timeout)}, timeout + 10)
        except BotApiError as err:
            if str(err.code) == "408":
                return []
            raise
        items = result if isinstance(result, list) else [result]
        out = []
        for update in items:
            if not isinstance(update, dict):
                continue
            message = update.get("message")
            if update.get("event_name", "message.text.received") != "message.text.received":
                continue
            key = (message or {}).get("message_id") if isinstance(message, dict) else None
            if key is not None:
                if key in self._seen:
                    continue
                self._seen = (self._seen + [key])[-200:]
            parsed = _parse_message(message)
            if parsed:
                out.append(parsed)
        return out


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


# ---------------------------------------------------------------------------
# Trung tâm: nhận tin, liên kết, gửi cảnh báo
# ---------------------------------------------------------------------------

class NotifyHub:
    def __init__(self, store, codes=None, client_factory=BotClient):
        self.store = store
        self.codes = codes or LinkCodes()
        self._factory = client_factory
        self._clients = {}
        self._lock = threading.Lock()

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
        info = self.bot_info(channel) or {}
        if channel == "telegram" and info.get("username"):
            return f"https://t.me/{info['username']}?start={code}"
        if channel == "zalo":
            return os.getenv("ZALO_BOT_LINK", "").strip() or None
        return None

    def handle_message(self, channel, chat_id, name, text):
        """Xử lý một tin nhắn người dùng gửi bot; trả về câu trả lời (hoặc None)."""
        plain = _plain(text)
        if plain in _STOP_WORDS or plain.startswith("/stop"):
            removed = self.store.remove(channel, chat_id=chat_id)
            return STOPPED_TEXT if removed else HELP_TEXT
        match = _CODE_RE.search(text or "")
        if match:
            client_id = self.codes.claim(channel, match.group(1), name)
            if client_id is None:
                return EXPIRED_TEXT
            if self.store.add(channel, chat_id, client_id, name) is False:
                return EXPIRED_TEXT  # tài khoản đã bị xóa trong lúc chờ mã
            return LINKED_TEXT
        return HELP_TEXT

    def poll_once(self, channel, timeout=25):
        bot = self.client(channel)
        if bot is None:
            return 0
        handled = 0
        for chat_id, name, text in bot.updates(timeout):
            reply = self.handle_message(channel, chat_id, name, text)
            handled += 1
            if reply:
                try:
                    bot.send(chat_id, reply)
                except (BotApiError, OSError, ValueError) as err:
                    LOGGER.warning("Không trả lời được trên %s: %s", channel, err)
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

    def send(self, channel, chat_id, text):
        bot = self.client(channel)
        if bot is None:
            return False
        try:
            bot.send(chat_id, text)
            return True
        except (BotApiError, OSError, ValueError) as err:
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
        out.append({
            "id": channel, "name": spec["name"], "available": available,
            "linked": bool(row) and available, "linked_name": (row or {}).get("name", ""),
        })
    return jsonify({"channels": out})


@bp.post("/api/notify/link")
@_account
def create_link():
    channel = _json_body().get("channel")
    if channel not in CHANNELS:
        return _bad("Kênh phải là telegram hoặc zalo.")
    if not channel_token(channel):
        return _bad(f"Máy chủ chưa cài bot {CHANNELS[channel]['name']}.", 503)
    code = hub().codes.create(channel, g.account["id"])
    info = hub().bot_info(channel) or {}
    return jsonify({
        "channel": channel, "code": code, "url": hub().link_url(channel, code),
        "bot": bot_display_name(channel, info),
        "expires_in": int(CODE_TTL.total_seconds()),
    })


@bp.get("/api/notify/link/<code>")
@_account
def link_status(code):
    if not re.fullmatch(r"\d{6}", code or ""):
        return _bad("Mã phải gồm 6 chữ số.")
    # Mã của tài khoản khác: coi như hết hạn, không lộ gì.
    if hub().codes.owner(code) != g.account["id"]:
        return jsonify({"status": "expired"})
    return jsonify(hub().codes.status(code))


@bp.delete("/api/notify/link")
@_account
def remove_link():
    channel = _json_body().get("channel")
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
        return _bad("Tài khoản này chưa kết nối Telegram hay Zalo.", 404)
    sent = [r["channel"] for r in rows if hub().send(r["channel"], r.get("chat_id"), TEST_TEXT)]
    if not sent:
        return _bad("Không gửi được tin nhắn thử. Kiểm tra mã bot trên máy chủ.", 502)
    return jsonify({"sent": sent})
