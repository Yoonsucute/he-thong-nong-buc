"""Publish a new HeatWatch Android APK release for OTA in-app updates.

Usage:
    # Auto-bump build number in pubspec.yaml, publish built APK to local backend/instance/releases/:
    python tool/publish_apk.py --changelog "Cập nhật giao diện bản đồ mới"

    # Bump version explicitly (without editing pubspec.yaml if --no-bump):
    python tool/publish_apk.py --version 1.0.2 --build 2 --changelog "Sửa lỗi nhỏ"
"""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
PUBSPEC = ROOT / "pubspec.yaml"
PUBLIC_URL = "https://heatwatch.tail74c864.ts.net"
DEFAULT_APK = ROOT / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk"

sys.path.insert(0, str(ROOT / "backend"))
import app_updates  # noqa: E402


def read_pubspec_version():
    text = PUBSPEC.read_text(encoding="utf-8")
    m = re.search(r"^version:\s*([^\s+]+)\+(\d+)\s*$", text, re.MULTILINE)
    if not m:
        raise RuntimeError("Không đọc được dòng 'version: X.Y.Z+N' trong pubspec.yaml")
    return m.group(1), int(m.group(2))


def write_pubspec_version(version: str, build: int):
    text = PUBSPEC.read_text(encoding="utf-8")
    updated, count = re.subn(
        r"^version:\s*[^\s+]+\+\d+\s*$",
        f"version: {version}+{build}",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise RuntimeError("Không cập nhật được version trong pubspec.yaml")
    PUBSPEC.write_text(updated, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Đẩy bản APK mới lên máy chủ HeatWatch để app tự cập nhật OTA.")
    parser.add_argument("--apk", default=str(DEFAULT_APK), help="Đường dẫn file APK đã build")
    parser.add_argument("--version", default="", help="Tên phiên bản (mặc định lấy từ pubspec.yaml)")
    parser.add_argument("--build", type=int, default=0, help="Số build (mặc định lấy từ pubspec.yaml)")
    parser.add_argument("--bump", action="store_true", help="Tự tăng số build trong pubspec.yaml (+1) trước khi build")
    parser.add_argument("--changelog", default="", help="Ghi chú nội dung cập nhật hiện trên điện thoại")
    parser.add_argument("--mandatory", action="store_true", help="Đánh dấu bắt buộc cập nhật")
    parser.add_argument("--download-url", default=f"{PUBLIC_URL}/api/app/download",
                        help="Link tải APK trả cho app (app cũ còn vào qua ngrok vẫn tải theo link này)")
    args = parser.parse_args()

    cur_ver, cur_build = read_pubspec_version()
    version = args.version.strip() or cur_ver
    build = args.build if args.build > 0 else cur_build

    if args.bump:
        build = cur_build + 1
        write_pubspec_version(version, build)
        print(f"Đã tăng phiên bản pubspec.yaml: {cur_ver}+{cur_build} -> {version}+{build}")
        return

    meta = app_updates.publish_release(
        Path(args.apk),
        version=version,
        build=build,
        changelog=args.changelog,
        mandatory=args.mandatory,
        download_url=args.download_url,
    )
    size_mb = meta["size_bytes"] / (1024 * 1024)
    print(f"Đã phát hành HeatWatch v{meta['version']} (build {meta['build']}) — {size_mb:.2f} MB")
    print(f"SHA-256: {meta['sha256']}")
    print(f"Lưu tại: {app_updates.releases_dir() / meta['filename']}")


if __name__ == "__main__":
    main()
