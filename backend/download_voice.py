"""Tải giọng đọc tiếng Việt Piper (miễn phí, chạy offline) cho trợ lý.

    python backend/download_voice.py

Tải khoảng 63 MB từ kho giọng chính thức của Piper (rhasspy/piper-voices trên
Hugging Face) vào backend/voices/. Chỉ cần chạy một lần.
"""

import sys
import urllib.request
from pathlib import Path

try:
    from .cloud_voice import PIPER_DOWNLOAD, PIPER_VOICE_DIR
except ImportError:
    from cloud_voice import PIPER_DOWNLOAD, PIPER_VOICE_DIR


def download():
    PIPER_VOICE_DIR.mkdir(parents=True, exist_ok=True)
    for url in (PIPER_DOWNLOAD, PIPER_DOWNLOAD + ".json"):
        target = PIPER_VOICE_DIR / url.rsplit("/", 1)[1]
        if target.exists() and target.stat().st_size > 0:
            print(f"Đã có {target.name}")
            continue
        print(f"Đang tải {target.name}…")
        partial = target.with_suffix(target.suffix + ".part")
        urllib.request.urlretrieve(url, partial)
        partial.replace(target)
    print(f"Xong. Giọng đọc nằm trong {PIPER_VOICE_DIR}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    download()
