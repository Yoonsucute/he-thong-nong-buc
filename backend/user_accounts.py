"""Tai khoan nguoi dung app Flutter, luu trong MySQL.

Bao mat:
- Mat khau chi luu dang bam (werkzeug scrypt/pbkdf2), khong bao gio tra ve client.
- Dang nhap cap token ngau nhien (Bearer); DB chi luu SHA-256 cua token, het han sau 30 ngay.
- Moi API /api/app/me* chi doc/ghi du lieu cua chinh tai khoan so huu token
  (user_id lay tu token, khong lay tu tham so client gui len).
- Gioi han so lan dang nhap sai theo IP + email.
"""
from datetime import datetime, timedelta
import base64
import binascii
import hashlib
import json
import os
import re
import secrets
import threading
import time

import pymysql
from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

user_api = Blueprint("user_api", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
SESSION_DAYS = 30
MAX_AVATAR_BYTES = 1_500_000
MAX_SETTINGS_CHARS = 4_000
MAX_PLACES_CHARS = 20_000
LOGIN_WINDOW = 15 * 60
LOGIN_MAX_FAILS = 10

_db_config = None
_schema_ready = False
_schema_lock = threading.Lock()
_fail_lock = threading.Lock()
_login_fails = {}  # (ip, email) -> [count, first_ts]


def init_user_accounts(app, db_config):
    """Gan cau hinh MySQL va dang ky blueprint."""
    global _db_config
    _db_config = dict(db_config)
    app.register_blueprint(user_api)


# ---------------------------------------------------------------- DB helpers
def _connect():
    connection = pymysql.connect(**_db_config)
    try:
        _ensure_schema(connection)
        return connection
    except Exception:
        connection.close()
        raise


def _ensure_schema(connection):
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if _schema_ready:
            return
        with connection.cursor() as cursor:
            cursor.execute("""CREATE TABLE IF NOT EXISTS app_users (
                id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                email VARCHAR(190) NOT NULL UNIQUE,
                display_name VARCHAR(120) NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role VARCHAR(16) NOT NULL DEFAULT 'user',
                avatar MEDIUMBLOB NULL,
                preset_avatar TINYINT UNSIGNED NOT NULL DEFAULT 0,
                birth_year SMALLINT UNSIGNED NULL,
                settings_json TEXT NULL,
                recent_places_json MEDIUMTEXT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) CHARACTER SET utf8mb4""")
            cursor.execute("""CREATE TABLE IF NOT EXISTS app_sessions (
                token_hash CHAR(64) PRIMARY KEY,
                user_id INT UNSIGNED NOT NULL,
                created_at DATETIME NOT NULL,
                expires_at DATETIME NOT NULL,
                INDEX idx_app_sessions_user (user_id),
                CONSTRAINT fk_app_sessions_user FOREIGN KEY (user_id)
                    REFERENCES app_users(id) ON DELETE CASCADE
                ) CHARACTER SET utf8mb4""")
            cursor.execute("SHOW COLUMNS FROM app_users LIKE 'birth_year'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE app_users ADD COLUMN birth_year SMALLINT UNSIGNED NULL AFTER preset_avatar")
            _seed_admin(cursor)
        connection.commit()
        _schema_ready = True


def _seed_admin(cursor):
    """Tao tai khoan admin app tu backend/.env neu chua co (khong ghi de)."""
    email = os.getenv("APP_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("APP_ADMIN_PASSWORD", "")
    if not email or not password:
        return
    name = os.getenv("APP_ADMIN_NAME", "Quản trị viên").strip() or "Quản trị viên"
    cursor.execute("SELECT id FROM app_users WHERE email=%s", (email,))
    if cursor.fetchone():
        cursor.execute("UPDATE app_users SET role='admin' WHERE email=%s", (email,))
        return
    cursor.execute(
        "INSERT INTO app_users (email, display_name, password_hash, role) VALUES (%s,%s,%s,'admin')",
        (email, name, generate_password_hash(password)),
    )


def _db_error(error):
    from flask import current_app
    current_app.logger.error("app accounts DB error: %s", type(error).__name__)
    return jsonify(error="Không kết nối được cơ sở dữ liệu. Vui lòng thử lại sau."), 503


def _parse_birth_year(value):
    """Năm sinh hợp lệ (tuổi 1–120) hoặc None; ném ValueError nếu sai."""
    if value in (None, ""):
        return None
    year = int(value)
    current = datetime.now().year
    if year < current - 120 or year > current - 1:
        raise ValueError("bad year")
    return year


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _user_json(row):
    def _load(raw, default):
        try:
            return json.loads(raw) if raw else default
        except (TypeError, ValueError):
            return default

    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "role": row["role"],
        "preset_avatar": row["preset_avatar"],
        "birth_year": row.get("birth_year"),
        "age": (datetime.now().year - row["birth_year"]) if row.get("birth_year") else None,
        "avatar": base64.b64encode(row["avatar"]).decode() if row.get("avatar") else None,
        "settings": _load(row.get("settings_json"), {}),
        "recent_places": _load(row.get("recent_places_json"), []),
    }


def _issue_session(cursor, user_id):
    token = secrets.token_urlsafe(32)
    now = datetime.now()
    cursor.execute(
        "INSERT INTO app_sessions (token_hash, user_id, created_at, expires_at) VALUES (%s,%s,%s,%s)",
        (_hash_token(token), user_id, now, now + timedelta(days=SESSION_DAYS)),
    )
    # Don phien het han cua chinh tai khoan nay.
    cursor.execute("DELETE FROM app_sessions WHERE user_id=%s AND expires_at < %s", (user_id, now))
    return token


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _validate_password(password):
    if not isinstance(password, str) or len(password) < 6:
        return "Mật khẩu phải có ít nhất 6 ký tự."
    if len(password) > 128:
        return "Mật khẩu quá dài (tối đa 128 ký tự)."
    return None


def login_required(view):
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header[7:].strip() if header.lower().startswith("bearer ") else ""
        if not token:
            return jsonify(error="Bạn cần đăng nhập.", code="auth_required"), 401
        try:
            connection = _connect()
        except pymysql.MySQLError as error:
            return _db_error(error)
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT u.* FROM app_sessions s JOIN app_users u ON u.id = s.user_id
                       WHERE s.token_hash=%s AND s.expires_at > %s""",
                    (_hash_token(token), datetime.now()),
                )
                user = cursor.fetchone()
            if not user:
                return jsonify(error="Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
                               code="auth_expired"), 401
            g.app_user = user
            g.app_token_hash = _hash_token(token)
            g.db = connection
            return view(*args, **kwargs)
        except pymysql.MySQLError as error:
            connection.rollback()
            return _db_error(error)
        finally:
            connection.close()

    return wrapper


def email_registered(email):
    """Dung cho OTP quen mat khau: chi gui ma toi email da dang ky."""
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM app_users WHERE email=%s", (email.strip().lower(),))
            return cursor.fetchone() is not None
    finally:
        connection.close()


def reset_password_for(email, new_password):
    """Dat lai mat khau sau khi OTP hop le; dang xuat moi thiet bi cu."""
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM app_users WHERE email=%s", (email.strip().lower(),))
            row = cursor.fetchone()
            if not row:
                return False
            cursor.execute("UPDATE app_users SET password_hash=%s WHERE id=%s",
                           (generate_password_hash(new_password), row["id"]))
            cursor.execute("DELETE FROM app_sessions WHERE user_id=%s", (row["id"],))
        connection.commit()
        return True
    finally:
        connection.close()


# ---------------------------------------------------------------- endpoints
@user_api.post("/api/app/register")
def register():
    body = _body()
    name = str(body.get("display_name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    password = body.get("password", "")
    if not name or len(name) > 120:
        return jsonify(error="Vui lòng nhập họ tên (tối đa 120 ký tự)."), 400
    if not EMAIL_RE.match(email) or len(email) > 190:
        return jsonify(error="Email không hợp lệ. Dùng email thật để nhận mã khi quên mật khẩu."), 400
    problem = _validate_password(password)
    if problem:
        return jsonify(error=problem), 400
    try:
        birth_year = _parse_birth_year(body.get("birth_year"))
    except (TypeError, ValueError):
        return jsonify(error="Năm sinh không hợp lệ."), 400
    try:
        connection = _connect()
    except pymysql.MySQLError as error:
        return _db_error(error)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM app_users WHERE email=%s", (email,))
            if cursor.fetchone():
                return jsonify(error="Email này đã được đăng ký."), 409
            cursor.execute(
                "INSERT INTO app_users (email, display_name, password_hash, birth_year) VALUES (%s,%s,%s,%s)",
                (email, name, generate_password_hash(password), birth_year),
            )
            user_id = cursor.lastrowid
            token = _issue_session(cursor, user_id)
            cursor.execute("SELECT * FROM app_users WHERE id=%s", (user_id,))
            user = cursor.fetchone()
        connection.commit()
        return jsonify(token=token, user=_user_json(user)), 201
    except pymysql.MySQLError as error:
        connection.rollback()
        return _db_error(error)
    finally:
        connection.close()


@user_api.post("/api/app/login")
def login():
    body = _body()
    email = str(body.get("email", "")).strip().lower()
    password = body.get("password", "")
    if not email or not isinstance(password, str) or not password:
        return jsonify(error="Vui lòng nhập đầy đủ email và mật khẩu."), 400
    key = (request.remote_addr or "?", email)
    now = time.time()
    with _fail_lock:
        count, first = _login_fails.get(key, (0, now))
        if now - first > LOGIN_WINDOW:
            count, first = 0, now
        if count >= LOGIN_MAX_FAILS:
            wait = int((LOGIN_WINDOW - (now - first)) // 60) + 1
            return jsonify(error=f"Đăng nhập sai quá nhiều lần. Thử lại sau {wait} phút."), 429
    try:
        connection = _connect()
    except pymysql.MySQLError as error:
        return _db_error(error)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM app_users WHERE email=%s", (email,))
            user = cursor.fetchone()
            ok = check_password_hash(user["password_hash"], password) if user else False
            if not ok:
                with _fail_lock:
                    count, first = _login_fails.get(key, (0, now))
                    if now - first > LOGIN_WINDOW:
                        count, first = 0, now
                    _login_fails[key] = (count + 1, first)
                return jsonify(error="Email hoặc mật khẩu không đúng."), 401
            with _fail_lock:
                _login_fails.pop(key, None)
            token = _issue_session(cursor, user["id"])
        connection.commit()
        return jsonify(token=token, user=_user_json(user))
    except pymysql.MySQLError as error:
        connection.rollback()
        return _db_error(error)
    finally:
        connection.close()


@user_api.post("/api/app/logout")
@login_required
def logout():
    with g.db.cursor() as cursor:
        cursor.execute("DELETE FROM app_sessions WHERE token_hash=%s", (g.app_token_hash,))
    g.db.commit()
    return jsonify(ok=True)


@user_api.get("/api/app/me")
@login_required
def me():
    return jsonify(user=_user_json(g.app_user))


@user_api.patch("/api/app/me")
@login_required
def update_me():
    body = _body()
    user = g.app_user
    fields, values = [], []

    if "display_name" in body:
        name = str(body.get("display_name") or "").strip()
        if not name or len(name) > 120:
            return jsonify(error="Họ tên không hợp lệ (1–120 ký tự)."), 400
        fields.append("display_name=%s"); values.append(name)

    if "email" in body:
        email = str(body.get("email") or "").strip().lower()
        if email != user["email"]:
            if not EMAIL_RE.match(email) or len(email) > 190:
                return jsonify(error="Email không hợp lệ."), 400
            with g.db.cursor() as cursor:
                cursor.execute("SELECT 1 FROM app_users WHERE email=%s AND id<>%s", (email, user["id"]))
                if cursor.fetchone():
                    return jsonify(error="Email này đã được tài khoản khác sử dụng."), 409
            fields.append("email=%s"); values.append(email)

    if "birth_year" in body:
        try:
            year = _parse_birth_year(body.get("birth_year"))
        except (TypeError, ValueError):
            return jsonify(error="Năm sinh không hợp lệ."), 400
        fields.append("birth_year=%s"); values.append(year)

    if "preset_avatar" in body:
        try:
            preset = int(body.get("preset_avatar"))
        except (TypeError, ValueError):
            return jsonify(error="Ảnh mẫu không hợp lệ."), 400
        fields.append("preset_avatar=%s"); values.append(max(0, min(preset, 20)))

    if "avatar" in body:
        raw = body.get("avatar")
        if raw in (None, ""):
            fields.append("avatar=NULL")
        else:
            try:
                data = base64.b64decode(str(raw), validate=True)
            except (binascii.Error, ValueError):
                return jsonify(error="Ảnh đại diện không hợp lệ."), 400
            if len(data) > MAX_AVATAR_BYTES:
                return jsonify(error="Ảnh quá lớn, chọn ảnh dưới 1,5 MB."), 413
            fields.append("avatar=%s"); values.append(data)

    if "settings" in body:
        settings = body.get("settings")
        if not isinstance(settings, dict):
            return jsonify(error="Cài đặt không hợp lệ."), 400
        clean = {}
        if settings.get("theme") in ("light", "dark"):
            clean["theme"] = settings["theme"]
        if settings.get("language") in ("vi", "en"):
            clean["language"] = settings["language"]
        if isinstance(settings.get("age_alerts"), bool):
            clean["age_alerts"] = settings["age_alerts"]
        merged = {**_user_json(user)["settings"], **clean}
        encoded = json.dumps(merged, ensure_ascii=False)
        if len(encoded) > MAX_SETTINGS_CHARS:
            return jsonify(error="Cài đặt quá lớn."), 413
        fields.append("settings_json=%s"); values.append(encoded)

    if "recent_places" in body:
        places = body.get("recent_places")
        if not isinstance(places, list):
            return jsonify(error="Danh sách địa điểm không hợp lệ."), 400
        encoded = json.dumps(places[:10], ensure_ascii=False)
        if len(encoded) > MAX_PLACES_CHARS:
            return jsonify(error="Danh sách địa điểm quá lớn."), 413
        fields.append("recent_places_json=%s"); values.append(encoded)

    if fields:
        with g.db.cursor() as cursor:
            # Chi cap nhat dung tai khoan so huu token.
            cursor.execute(f"UPDATE app_users SET {', '.join(fields)} WHERE id=%s", (*values, user["id"]))
        g.db.commit()
    with g.db.cursor() as cursor:
        cursor.execute("SELECT * FROM app_users WHERE id=%s", (user["id"],))
        fresh = cursor.fetchone()
    return jsonify(user=_user_json(fresh))


@user_api.post("/api/app/password")
@login_required
def change_password():
    body = _body()
    current = body.get("current_password", "")
    new = body.get("new_password", "")
    if not isinstance(current, str) or not check_password_hash(g.app_user["password_hash"], current):
        return jsonify(error="Mật khẩu hiện tại không đúng."), 400
    problem = _validate_password(new)
    if problem:
        return jsonify(error=problem), 400
    if new == current:
        return jsonify(error="Mật khẩu mới phải khác mật khẩu hiện tại."), 400
    with g.db.cursor() as cursor:
        cursor.execute("UPDATE app_users SET password_hash=%s WHERE id=%s",
                       (generate_password_hash(new), g.app_user["id"]))
        # Giu phien hien tai, dang xuat cac thiet bi khac.
        cursor.execute("DELETE FROM app_sessions WHERE user_id=%s AND token_hash<>%s",
                       (g.app_user["id"], g.app_token_hash))
    g.db.commit()
    return jsonify(ok=True)
