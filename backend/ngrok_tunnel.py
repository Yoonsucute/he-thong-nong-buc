"""Tự bật ngrok chạy ngầm khi máy chủ Flask khởi động.

Điện thoại ở xa (không cùng Wi-Fi) vào máy chủ qua link ngrok cố định. Trước
đây phải mở thêm một cửa sổ ngrok bằng tay; giờ Flask tự bật ngrok ở chế độ ẩn
(không có cửa sổ) nếu ngrok chưa chạy. Ngrok đã chạy sẵn thì không bật thêm.

Biến môi trường:
  NGROK_AUTOSTART=0   tắt tính năng này (mặc định bật).
  NGROK_DOMAIN        tên miền ngrok cố định của tài khoản.
  NGROK_BIN           đường dẫn ngrok.exe nếu không có trong PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

DEFAULT_DOMAIN = "epiphloedal-lovably-charise.ngrok-free.dev"
INSPECT_URL = "http://127.0.0.1:4040/api/tunnels"
ROOT = Path(__file__).resolve().parent.parent


def running_tunnels(timeout: float = 1.5) -> list[str] | None:
    """Danh sách link công khai của ngrok đang chạy, None nếu ngrok chưa chạy."""
    try:
        with urllib.request.urlopen(INSPECT_URL, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    return [t.get("public_url", "") for t in data.get("tunnels", [])]


def ngrok_command(port: int, domain: str, binary: str) -> list[str]:
    return [binary, "http", f"--url={domain}", str(port), "--log=stdout"]


def start_ngrok(port: int, logger=None) -> str:
    """Bật ngrok chạy ngầm. Trả về trạng thái: disabled, running, missing, started, failed."""
    if os.getenv("NGROK_AUTOSTART", "1").strip() == "0":
        return "disabled"
    domain = os.getenv("NGROK_DOMAIN", DEFAULT_DOMAIN).strip() or DEFAULT_DOMAIN
    tunnels = running_tunnels()
    if tunnels is not None:
        if logger:
            logger.info("ngrok đã chạy sẵn: %s", ", ".join(tunnels) or "(chưa có đường hầm)")
        return "running"
    binary = os.getenv("NGROK_BIN", "").strip() or shutil.which("ngrok")
    if not binary:
        if logger:
            logger.warning("Không tìm thấy ngrok, điện thoại ở xa sẽ không vào được máy chủ.")
        return "missing"
    flags = 0
    if sys.platform == "win32":
        # Không mở cửa sổ, và tách khỏi Flask để tắt Flask không làm rớt đường hầm.
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        log = open(ROOT / "ngrok.log", "ab")
        subprocess.Popen(
            ngrok_command(port, domain, binary),
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            cwd=str(ROOT),
            creationflags=flags,
            close_fds=True,
        )
    except OSError as exc:
        if logger:
            logger.warning("Không bật được ngrok: %s", exc)
        return "failed"
    if logger:
        logger.info("Đã bật ngrok chạy ngầm: https://%s -> cổng %s", domain, port)
    return "started"
