"""Yêu cầu hỗ trợ từ người dùng app/web và hộp thư xử lý của quản trị viên."""
from datetime import datetime, timedelta, timezone
import os
import threading

from flask import Blueprint, jsonify, request

try:
    from . import accounts
    from .notify_links import hub as notify_hub
except ImportError:
    import accounts
    from notify_links import hub as notify_hub

LOCAL_TZ = timezone(timedelta(hours=7))
CATEGORIES = ("Lỗi app", "Không nhận cảnh báo", "Tài khoản", "Khác")
STATUSES = ("Mới", "Đang xử lý", "Đã xong")

SCHEMA_SQL = (
    """CREATE TABLE IF NOT EXISTS support_requests (
        id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        user_id BIGINT UNSIGNED NULL,
        phone_masked VARCHAR(32) NULL,
        telegram_chat_id VARCHAR(64) NULL,
        category VARCHAR(64) NOT NULL,
        description TEXT NOT NULL,
        status VARCHAR(32) NOT NULL DEFAULT 'Mới',
        admin_reply TEXT NULL,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_support_status_time (status, created_at)
    ) CHARACTER SET utf8mb4""",
)


def _now():
    return datetime.now(LOCAL_TZ)


def _naive(dt):
    return dt.astimezone(LOCAL_TZ).replace(tzinfo=None) if dt.tzinfo else dt


def _aware(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=LOCAL_TZ) if dt.tzinfo is None else dt.astimezone(LOCAL_TZ)


def _iso(dt):
    return _aware(dt).isoformat(timespec="seconds") if dt else None


class MemorySupportStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._rows = {}
        self._next = 1

    def create(self, *, user_id, phone_masked, telegram_chat_id, category, description):
        with self._lock:
            rid = self._next
            self._next += 1
            now = _now()
            row = {
                "id": rid,
                "user_id": user_id,
                "phone_masked": phone_masked,
                "telegram_chat_id": telegram_chat_id,
                "category": category,
                "description": description,
                "status": "Mới",
                "admin_reply": "",
                "created_at": _iso(now),
                "updated_at": _iso(now),
            }
            self._rows[rid] = row
            return dict(row)

    def list_all(self):
        with self._lock:
            return [dict(r) for r in sorted(self._rows.values(), key=lambda x: x["id"], reverse=True)]

    def get(self, rid):
        with self._lock:
            row = self._rows.get(rid)
            return dict(row) if row else None

    def update(self, rid, *, status=None, admin_reply=None):
        with self._lock:
            row = self._rows.get(rid)
            if not row:
                return None
            if status is not None:
                row["status"] = status
            if admin_reply is not None:
                row["admin_reply"] = admin_reply
            row["updated_at"] = _iso(_now())
            return dict(row)


class MySQLSupportStore:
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
    def _row(r):
        if not r:
            return None
        return {
            "id": r["id"],
            "user_id": r["user_id"],
            "phone_masked": r["phone_masked"] or "Khách",
            "telegram_chat_id": r["telegram_chat_id"],
            "category": r["category"],
            "description": r["description"],
            "status": r["status"],
            "admin_reply": r["admin_reply"] or "",
            "created_at": _iso(r["created_at"]),
            "updated_at": _iso(r["updated_at"]),
        }

    def create(self, *, user_id, phone_masked, telegram_chat_id, category, description):
        now = _naive(_now())
        rid, _ = self._run(
            "INSERT INTO support_requests (user_id, phone_masked, telegram_chat_id, category, description, status, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (user_id, phone_masked, telegram_chat_id, category, description, "Mới", now, now),
        )
        return self.get(rid)

    def list_all(self):
        rows = self._run("SELECT * FROM support_requests ORDER BY id DESC LIMIT 200", (), "all")
        return [self._row(r) for r in rows]

    def get(self, rid):
        return self._row(self._run("SELECT * FROM support_requests WHERE id=%s", (rid,), "one"))

    def update(self, rid, *, status=None, admin_reply=None):
        fields, args = [], []
        if status is not None:
            fields.append("status=%s")
            args.append(status)
        if admin_reply is not None:
            fields.append("admin_reply=%s")
            args.append(admin_reply)
        if not fields:
            return self.get(rid)
        fields.append("updated_at=%s")
        args.append(_naive(_now()))
        args.append(rid)
        self._run(f"UPDATE support_requests SET {', '.join(fields)} WHERE id=%s", tuple(args))
        return self.get(rid)


_STORE = None
_STORE_LOCK = threading.Lock()


def set_store(value):
    global _STORE
    with _STORE_LOCK:
        _STORE = value


def store():
    with _STORE_LOCK:
        if _STORE is None:
            raise RuntimeError("Support store chưa được khởi tạo.")
        return _STORE


def _admin_chat_id():
    return (os.getenv("TELEGRAM_ADMIN_CHAT_ID", "").strip() or os.getenv("TELEGRAM_CHAT_ID", "").strip())


bp = Blueprint("support", __name__)



@bp.post("/api/support")
def submit_support():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Dữ liệu không hợp lệ."}), 400
    category = str(body.get("category") or "").strip()
    description = str(body.get("description") or "").strip()
    if category not in CATEGORIES:
        return jsonify({"error": "Loại vấn đề không hợp lệ."}), 400
    if not description or len(description) > 2000:
        return jsonify({"error": "Vui lòng nhập mô tả (tối đa 2000 ký tự)."}), 400

    user, _ = accounts.session_user()
    user_id = user["id"] if user else None
    phone_masked = (accounts.mask_phone(user.get("phone")) or accounts.mask_email(user.get("email"))
                    or "Người dùng")[:32] if user else "Khách"  # cột phone_masked dài 32
    tg_chat_id = None
    if user_id is not None:
        tg_row = next((r for r in notify_hub().store.for_client(user_id) if r.get("channel") == "telegram"), None)
        if tg_row:
            tg_chat_id = str(tg_row.get("chat_id"))

    created = store().create(
        user_id=user_id,
        phone_masked=phone_masked,
        telegram_chat_id=tg_chat_id,
        category=category,
        description=description,
    )

    admin_chat = _admin_chat_id()
    if admin_chat:
        notify_hub().send(
            "telegram",
            admin_chat,
            f"📩 Có yêu cầu hỗ trợ mới từ {phone_masked} (#{created['id']})\n"
            f"Loại: {category}\n"
            f"Nội dung: {description[:500]}",
        )

    return jsonify({"id": created["id"], "status": created["status"], "message": "Đã gửi yêu cầu hỗ trợ."}), 201


def init_admin_routes(app, admin_required):
    @app.get("/api/admin/support")
    @admin_required
    def admin_support_list():
        return jsonify({"requests": store().list_all()})

    @app.post("/api/admin/support/<int:req_id>")
    @admin_required
    def admin_support_update(req_id):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": "Dữ liệu không hợp lệ."}), 400
        existing = store().get(req_id)
        if existing is None:
            return jsonify({"error": "Không tìm thấy yêu cầu hỗ trợ."}), 404

        status = body.get("status")
        if status is not None and status not in STATUSES:
            return jsonify({"error": "Trạng thái không hợp lệ."}), 400
        admin_reply = body.get("reply")
        if admin_reply is not None:
            admin_reply = str(admin_reply).strip()[:2000]

        updated = store().update(req_id, status=status, admin_reply=admin_reply)
        telegram_sent = False
        if admin_reply:
            chat_id = updated.get("telegram_chat_id")
            if not chat_id and updated.get("user_id") is not None:
                tg_row = next(
                    (r for r in notify_hub().store.for_client(updated["user_id"]) if r.get("channel") == "telegram"),
                    None,
                )
                if tg_row:
                    chat_id = str(tg_row.get("chat_id"))
            if chat_id:
                telegram_sent = notify_hub().send(
                    "telegram",
                    chat_id,
                    f"💬 Phản hồi hỗ trợ từ HeatWatch (#{req_id}):\n{admin_reply}",
                )
        return jsonify({"request": updated, "telegram_sent": telegram_sent})
