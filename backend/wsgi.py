"""Production WSGI entry point for running HeatWatch Backend 24/7.

Run with a SINGLE worker process and multiple threads so MQTT ingestion,
Telegram bot polling, and in-memory caches run exactly once:

    gunicorn --workers 1 --threads 8 --bind 0.0.0.0:5000 backend.wsgi:app
"""
from pathlib import Path
import sys

_BACKEND_DIR = str(Path(__file__).resolve().parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import app as _backend_app  # noqa: E402

app = _backend_app.app
_backend_app.start_mqtt()
_backend_app.start_virtual_devices()
_backend_app.start_notify_bots(app.logger)
_backend_app.start_voice_warm_up(app.logger)
