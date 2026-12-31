"""Kiểm tra mã bot Telegram/Zalo trong backend/.env mà không in mã ra màn hình.

Chạy: python tool/check_notify_bots.py
Với mỗi kênh có mã: gọi getMe, báo tên bot, đường dẫn mở chat và số người đã liên kết.
Thêm --gui <chat_id> --kenh telegram|zalo để gửi một tin thử tới chat đó.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from env_file import load_env_file  # noqa: E402

load_env_file()

import notify_links  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kenh", choices=sorted(notify_links.CHANNELS))
    parser.add_argument("--gui", metavar="CHAT_ID")
    args = parser.parse_args()

    hub = notify_links.hub()
    subscribers = hub.store.all()
    loi = 0
    for channel, spec in notify_links.CHANNELS.items():
        token = notify_links.channel_token(channel)
        if not token:
            print(f"{spec['name']}: chưa có {spec['token_env']} trong backend/.env")
            continue
        try:
            info = notify_links.BotClient(channel, token).get_me()
        except (notify_links.BotApiError, OSError, ValueError) as err:
            # Thông báo lỗi chỉ có mã lỗi và mô tả của API, không chứa mã bot.
            print(f"{spec['name']}: mã bot KHÔNG dùng được ({err})")
            loi += 1
            continue
        ten = info.get("name") or info.get("username") or info.get("id")
        print(f"{spec['name']}: mã bot hợp lệ, bot \"{ten}\"")
        if channel == "telegram" and info.get("username"):
            print(f"  Mở chat: https://t.me/{info['username']}")
        if channel == "zalo":
            link = notify_links.os.getenv("ZALO_BOT_LINK", "").strip()
            print(f"  ZALO_BOT_LINK: {link or 'chưa điền (app sẽ không có nút mở Zalo, người dùng tự tìm bot)'}")
        so = sum(1 for r in subscribers if r.get("channel") == channel)
        print(f"  Đã liên kết: {so} chat")

    if args.gui:
        if not args.kenh:
            parser.error("--gui cần kèm --kenh")
        ok = hub.send(args.kenh, args.gui, "HeatWatch: tin thử từ máy chủ. Bạn sẽ nhận cảnh báo nóng bức tại đây.")
        print("Gửi tin thử:", "thành công" if ok else "thất bại (xem log ở trên)")
        loi += 0 if ok else 1
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main())
