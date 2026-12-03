"""Gui ma OTP quen mat khau qua email that (Gmail SMTP + App Password).

Cau hinh (backend/.env hoac bien moi truong):
    SMTP_USER=ten@gmail.com
    SMTP_PASSWORD=<mat khau ung dung 16 ky tu>
    SMTP_HOST=smtp.gmail.com   (mac dinh)
    SMTP_PORT=465              (mac dinh, SSL)
"""
from email.message import EmailMessage
from pathlib import Path
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import threading
import time

from flask import Blueprint, current_app, jsonify, request

OTP_TTL_SECONDS = 5 * 60
RESEND_SECONDS = 60
MAX_ATTEMPTS = 5
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

RESET_TOKEN_SECONDS = 10 * 60

email_otp_api = Blueprint("email_otp_api", __name__)
_lock = threading.Lock()
_codes = {}  # email -> {"hash", "expires", "sent", "attempts"}
_reset_tokens = {}  # email -> (sha256(token), expires)

# Gan tu app.py: kiem tra email da dang ky / dat lai mat khau trong MySQL.
account_exists = None
apply_password_reset = None


def load_env_file(path=None):
    """Nap backend/.env (khong ghi de bien da co san trong moi truong)."""
    env_path = Path(path) if path else Path(__file__).resolve().parent / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _hash(email, code):
    return hashlib.sha256(f"{email}:{code}".encode()).hexdigest()


def _smtp_config():
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip()
    host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT", "465"))
    return user, password, host, port


def _send_mail(to_email, code):
    user, password, host, port = _smtp_config()
    msg = EmailMessage()
    msg["Subject"] = f"HeatWatch - Mã xác nhận đặt lại mật khẩu: {code}"
    msg["From"] = f"HeatWatch <{user}>"
    msg["To"] = to_email
    minutes = OTP_TTL_SECONDS // 60
    msg.set_content(
        f"Mã xác nhận (OTP) để đặt lại mật khẩu HeatWatch của bạn là: {code}\n\n"
        f"Mã có hiệu lực trong {minutes} phút. Nếu bạn không yêu cầu, hãy bỏ qua email này."
    )
    msg.add_alternative(
        f"""<div style="font-family:Arial,sans-serif;max-width:420px;margin:auto;padding:24px;
border:1px solid #e2e8f0;border-radius:14px">
<h2 style="color:#2563eb;margin:0 0 12px">HeatWatch</h2>
<p>Mã xác nhận để đặt lại mật khẩu của bạn:</p>
<p style="font-size:32px;font-weight:800;letter-spacing:10px;color:#0f172a;margin:16px 0">{code}</p>
<p style="color:#475569;font-size:13px">Mã có hiệu lực trong {minutes} phút.
Nếu bạn không yêu cầu đặt lại mật khẩu, hãy bỏ qua email này.</p></div>""",
        subtype="html",
    )
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=20) as smtp:
            smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=20) as smtp:
            smtp.starttls()
            smtp.login(user, password)
            smtp.send_message(msg)


@email_otp_api.post("/api/auth/otp/send")
def send_otp():
    body = request.get_json(silent=True) or {}
    email = str(body.get("email", "")).strip().lower()
    if not EMAIL_RE.match(email):
        return jsonify(error="Email không hợp lệ."), 400
    user, password, _, _ = _smtp_config()
    if not user or not password:
        return jsonify(error="Máy chủ chưa cấu hình email gửi (SMTP_USER / SMTP_PASSWORD)."), 503
    if account_exists is not None:
        try:
            registered = account_exists(email)
        except Exception as exc:
            current_app.logger.error("OTP: khong kiem tra duoc tai khoan: %s", type(exc).__name__)
            return jsonify(error="Không kết nối được cơ sở dữ liệu. Vui lòng thử lại sau."), 503
        if not registered:
            return jsonify(error="Email này chưa đăng ký tài khoản."), 404

    now = time.time()
    with _lock:
        entry = _codes.get(email)
        if entry and now - entry["sent"] < RESEND_SECONDS:
            wait = int(RESEND_SECONDS - (now - entry["sent"]))
            return jsonify(error=f"Vui lòng đợi {wait} giây rồi gửi lại mã.", retry_after=wait), 429
        code = f"{secrets.randbelow(900000) + 100000}"
        _codes[email] = {"hash": _hash(email, code), "expires": now + OTP_TTL_SECONDS,
                         "sent": now, "attempts": 0}
    try:
        _send_mail(email, code)
    except smtplib.SMTPAuthenticationError:
        current_app.logger.error("OTP email: SMTP dang nhap that bai (kiem tra App Password)")
        with _lock:
            _codes.pop(email, None)
        return jsonify(error="Máy chủ email từ chối đăng nhập. Kiểm tra lại App Password."), 502
    except Exception as exc:  # mang, DNS, ...
        current_app.logger.error("OTP email: gui that bai: %s", exc)
        with _lock:
            _codes.pop(email, None)
        return jsonify(error="Không gửi được email. Vui lòng thử lại sau."), 502
    return jsonify(ok=True, expires_in=OTP_TTL_SECONDS, resend_after=RESEND_SECONDS)


@email_otp_api.post("/api/auth/otp/verify")
def verify_otp():
    body = request.get_json(silent=True) or {}
    email = str(body.get("email", "")).strip().lower()
    code = str(body.get("code", "")).strip()
    with _lock:
        entry = _codes.get(email)
        if not entry or time.time() > entry["expires"]:
            _codes.pop(email, None)
            return jsonify(error="Mã OTP đã hết hạn hoặc chưa được gửi. Vui lòng gửi lại mã."), 400
        if entry["attempts"] >= MAX_ATTEMPTS:
            _codes.pop(email, None)
            return jsonify(error="Nhập sai quá nhiều lần. Vui lòng gửi lại mã mới."), 429
        if not hmac.compare_digest(entry["hash"], _hash(email, code)):
            entry["attempts"] += 1
            left = MAX_ATTEMPTS - entry["attempts"]
            return jsonify(error=f"Mã OTP không đúng. Còn {left} lần thử."), 400
        _codes.pop(email, None)
        # Ma dung -> cap ve dat lai mat khau dung 1 lan, han 10 phut.
        reset_token = secrets.token_urlsafe(24)
        _reset_tokens[email] = (_hash(email, reset_token), time.time() + RESET_TOKEN_SECONDS)
    return jsonify(ok=True, reset_token=reset_token)


@email_otp_api.post("/api/auth/password/reset")
def reset_password():
    body = request.get_json(silent=True) or {}
    email = str(body.get("email", "")).strip().lower()
    token = str(body.get("reset_token", ""))
    new_password = body.get("new_password", "")
    if not isinstance(new_password, str) or len(new_password) < 6 or len(new_password) > 128:
        return jsonify(error="Mật khẩu mới phải có từ 6 đến 128 ký tự."), 400
    with _lock:
        entry = _reset_tokens.get(email)
        valid = (entry is not None and time.time() <= entry[1]
                 and hmac.compare_digest(entry[0], _hash(email, token)))
        if not valid:
            return jsonify(error="Phiên đặt lại mật khẩu đã hết hạn. Vui lòng gửi lại mã OTP."), 400
        _reset_tokens.pop(email, None)
    if apply_password_reset is None:
        return jsonify(error="Máy chủ chưa hỗ trợ đặt lại mật khẩu."), 503
    try:
        if not apply_password_reset(email, new_password):
            return jsonify(error="Email này chưa đăng ký tài khoản."), 404
    except Exception as exc:
        current_app.logger.error("Reset password loi: %s", type(exc).__name__)
        return jsonify(error="Không kết nối được cơ sở dữ liệu. Vui lòng thử lại sau."), 503
    return jsonify(ok=True)
