"""In-app OTA update endpoints for HeatWatch Android APK.

Public endpoints (used by the Flutter app on startup / Settings):
  - GET /api/app/version   -> latest release metadata (version, build, sha256, size_bytes, changelog)
  - GET /api/app/download  -> streams the latest APK binary with Content-Length

Release files are stored in ``backend/instance/releases/`` (overrideable via
``APP_RELEASES_DIR`` or ``set_releases_dir`` in tests).
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from flask import Blueprint, jsonify, request, send_file

bp = Blueprint("app_updates", __name__)
_LOCAL_TZ = timezone(timedelta(hours=7))
_DEFAULT_DIR = Path(__file__).resolve().parent / "instance" / "releases"
_releases_dir = None

_SAFE_VERSION_RE = re.compile(r"^[0-9A-Za-z._-]{1,32}$")


def releases_dir() -> Path:
    if _releases_dir is not None:
        return _releases_dir
    custom = os.getenv("APP_RELEASES_DIR", "").strip()
    return Path(custom) if custom else _DEFAULT_DIR


def set_releases_dir(path):
    global _releases_dir
    _releases_dir = Path(path) if path is not None else None


def _meta_path() -> Path:
    return releases_dir() / "latest.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_latest():
    """Return latest release dict if metadata and APK file both exist, else None."""
    meta_file = _meta_path()
    if not meta_file.exists():
        return None
    try:
        data = json.loads(meta_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    filename = str(data.get("filename") or "").strip()
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return None
    apk_path = releases_dir() / filename
    if not apk_path.is_file():
        return None
    data["apk_path"] = apk_path
    return data


def publish_release(apk_source: Path, version: str, build: int, changelog: str = "", mandatory: bool = False,
                    download_url: str = "") -> dict:
    """Copy an APK into releases_dir, compute SHA-256, and update latest.json."""
    apk_source = Path(apk_source)
    if not apk_source.is_file():
        raise FileNotFoundError(f"APK không tồn tại: {apk_source}")
    version = str(version or "").strip()
    if not _SAFE_VERSION_RE.match(version):
        raise ValueError("Phiên bản không hợp lệ (ví dụ: 1.0.2).")
    build = int(build)
    if build < 1:
        raise ValueError("Số build phải >= 1.")

    target_dir = releases_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"heatwatch-{version}-b{build}.apk"
    dest = target_dir / filename
    if apk_source.resolve() != dest.resolve():
        shutil.copy2(apk_source, dest)

    meta = {
        "version": version,
        "build": build,
        "filename": filename,
        "size_bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "changelog": str(changelog or "").strip(),
        "mandatory": bool(mandatory),
        "download_url": str(download_url or "").strip(),
        "released_at": datetime.now(_LOCAL_TZ).isoformat(timespec="seconds"),
    }
    _meta_path().write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


@bp.get("/api/app/version")
def app_version():
    latest = load_latest()
    if latest is None:
        return jsonify({"available": False})
    return jsonify({
        "available": True,
        "version": latest["version"],
        "build": int(latest["build"]),
        "filename": latest["filename"],
        "size_bytes": int(latest["size_bytes"]),
        "sha256": latest["sha256"],
        "changelog": latest.get("changelog", ""),
        "mandatory": bool(latest.get("mandatory", False)),
        "released_at": latest.get("released_at", ""),
        "download_url": latest.get("download_url") or "/api/app/download",
    })


@bp.get("/api/app/download")
def app_download():
    latest = load_latest()
    if latest is None:
        return jsonify({"error": "Chưa có bản cập nhật nào trên máy chủ."}), 404
    apk_path: Path = latest["apk_path"]
    return send_file(
        apk_path,
        mimetype="application/vnd.android.package-archive",
        as_attachment=True,
        download_name=f"HeatWatch-v{latest['version']}.apk",
    )


def init_admin_routes(app, admin_required):
    @app.post("/api/admin/app/release")
    @admin_required
    def admin_upload_release():
        # Cho phép upload file APK lớn (tối đa 250 MB) từ trang quản trị / script.
        file = request.files.get("apk")
        if file is None or not file.filename:
            return jsonify({"error": "Thiếu tệp APK (trường 'apk')."}), 400
        if not file.filename.lower().endswith(".apk"):
            return jsonify({"error": "Chỉ chấp nhận tệp .apk."}), 400
        version = (request.form.get("version") or "").strip()
        try:
            build = int(request.form.get("build") or "0")
        except ValueError:
            return jsonify({"error": "Số build không hợp lệ."}), 400
        changelog = (request.form.get("changelog") or "").strip()
        mandatory = (request.form.get("mandatory") or "0").lower() in ("1", "true", "yes")

        target_dir = releases_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = target_dir / f".upload-{os.getpid()}.apk"
        try:
            file.save(tmp_path)
            meta = publish_release(tmp_path, version=version, build=build, changelog=changelog, mandatory=mandatory)
        except ValueError as err:
            return jsonify({"error": str(err)}), 400
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        return jsonify({"ok": True, "release": meta}), 201
