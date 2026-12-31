"""Render standalone static frontend/index.html & frontend/admin.html and sync static assets.

Usage:
    python tool/sync_frontend.py
"""
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
STATIC_SRC = BACKEND_DIR / "static"
STATIC_DST = FRONTEND_DIR / "static"

sys.path.insert(0, str(BACKEND_DIR))
from flask import render_template  # noqa: E402
import app as backend_app  # noqa: E402


BRIDGE_SCRIPTS = (
    '  <script src="config.js"></script>\n'
    '  <script src="api_bridge.js"></script>\n'
)


def rewrite_html(html: str, is_admin: bool) -> str:
    # Convert /static/... to relative static/... so it works under any sub-path or static host
    html = html.replace('href="/static/', 'href="static/')
    html = html.replace('src="/static/', 'src="static/')
    # Link between public and admin standalone pages
    html = html.replace('href="/admin"', 'href="admin.html"')
    html = html.replace('href="/admin/login"', 'href="admin_login.html"')
    html = re.sub(r'href="/"(?=\s|>)', 'href="index.html"', html)
    # Inject config.js + api_bridge.js right before </head>
    if "api_bridge.js" not in html:
        html = html.replace("</head>", BRIDGE_SCRIPTS + "</head>", 1)
    # Mark admin view on <body> so api_bridge.js fetches /api/admin/session & CSRF
    if is_admin and 'data-admin-view="1"' not in html:
        html = html.replace("<body", '<body data-admin-view="1"', 1)
    return html


def main():
    FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
    if STATIC_DST.exists():
        shutil.rmtree(STATIC_DST)
    shutil.copytree(STATIC_SRC, STATIC_DST)

    with backend_app.app.test_request_context("/"):
        public_html = render_template("index.html", admin_view=False)
        admin_html = render_template("index.html", admin_view=True)

    (FRONTEND_DIR / "index.html").write_text(rewrite_html(public_html, is_admin=False), encoding="utf-8")
    (FRONTEND_DIR / "admin.html").write_text(rewrite_html(admin_html, is_admin=True), encoding="utf-8")
    print(f"Synced static assets -> {STATIC_DST}")
    print(f"Generated {FRONTEND_DIR / 'index.html'} and {FRONTEND_DIR / 'admin.html'}")


if __name__ == "__main__":
    main()
