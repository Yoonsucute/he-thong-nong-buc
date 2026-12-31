"""Tự động tạo video demo báo cáo đồ án HeatWatch (1080p MP4 + giọng HoaiMy + phụ đề tiếng Việt).

Chạy từ thư mục gốc he_thong_nong_buc:
    python tool/make_demo_video.py

Đầu ra:
    bao_ve_do_an/HeatWatch_Demo_Bao_Ve.mp4
    bao_ve_do_an/HeatWatch_Demo_Bao_Ve.srt
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WORK_DIR = ROOT / "build" / "demo_video_tmp"
OUT_DIR = ROOT / "bao_ve_do_an"
OUT_MP4 = OUT_DIR / "HeatWatch_Demo_Bao_Ve.mp4"
OUT_SRT = OUT_DIR / "HeatWatch_Demo_Bao_Ve.srt"

CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "vi-VN-HoaiMyNeural"
WIDTH, HEIGHT = 1920, 1080

DEMO_EMAIL = "demo.baove@heatwatch.vn"
DEMO_PASS = "HeatWatchDemo2026!"
ADMIN_USER = os.environ.get("HEATWATCH_DEMO_ADMIN_USER", "")
ADMIN_PASS = os.environ.get("HEATWATCH_DEMO_ADMIN_PASS", "")

SCENES = [
    {
        "id": "01_intro",
        "title": "HeatWatch — Demo Hệ Thống IoT Theo Dõi & Dự Báo Nóng Bức",
        "subtitle": "Hệ thống IoT HeatWatch: theo dõi thời tiết thực tế 12 giờ qua & dự báo chỉ số nóng bức 5 giờ tới bằng LSTM.",
        "narration": (
            "Xin chào quý thầy cô. Sau đây là video demo hệ thống HeatWatch, "
            "hệ thống IoT theo dõi và dự báo chỉ số nóng bức bằng mô hình LSTM, "
            "sử dụng dữ liệu thực tế mười hai giờ gần nhất tại Phú Hòa, Thủ Dầu Một."
        ),
        "kind": "card",
        "card_lines": [
            ("HEATWATCH", 92, (56, 189, 248)),
            ("Hệ thống IoT theo dõi & dự báo chỉ số nóng bức", 48, (248, 250, 252)),
            ("Trạm ESP32_01 · SHT31 · GPS ATGM336H · 4G MQTT · LSTM 5 giờ", 32, (148, 163, 184)),
            ("Dữ liệu thực tế 12 giờ gần nhất · Phú Hòa, Thủ Dầu Một", 30, (94, 234, 212)),
        ],
    },
    {
        "id": "02_web_weather_lstm",
        "title": "Web công khai · Thời tiết & Dự báo LSTM",
        "subtitle": "Web công khai: số đo trực tiếp từ trạm ESP32_01 & dự báo chỉ số nóng bức 5 giờ tới bằng mô hình LSTM.",
        "narration": (
            "Trên giao diện web công khai, trạm đo ESP32 01 hiển thị trực tiếp nhiệt độ, độ ẩm, "
            "chỉ số nóng bức và cảm biến mưa. Dựa trên chuỗi mười hai giờ dữ liệu liên tiếp, "
            "mô hình LSTM tự động dự báo chỉ số nóng bức cho năm giờ tiếp theo."
        ),
        "kind": "web_weather",
    },
    {
        "id": "03_web_map",
        "title": "Web công khai · Bản đồ 9 trạm đo",
        "subtitle": "Bản đồ tương tác hiển thị 9/9 trạm đo đang kết nối cùng định vị GPS 14 vệ tinh của Trạm 01.",
        "narration": (
            "Bản đồ tương tác hiển thị toàn bộ chín trạm đo đang trực tuyến quanh khu vực Phú Hòa, "
            "kèm thông tin định vị GPS mười bốn vệ tinh của trạm chính ESP32 01."
        ),
        "kind": "web_map",
    },
    {
        "id": "04_web_alerts",
        "title": "Web công khai · Cảnh báo nắng nóng",
        "subtitle": "Cảnh báo thời gian thực (SSE): ghi nhận đợt nóng đỉnh 36,8 °C trong ngày 19/12/2026.",
        "narration": (
            "Tại mục cảnh báo, hệ thống duy trì theo dõi thời gian thực và ghi nhận tự động "
            "các đợt nóng vượt ngưỡng an toàn trong ngày, như đợt nóng ba mươi sáu phẩy tám độ C vào trưa hôm nay."
        ),
        "kind": "web_alerts",
    },
    {
        "id": "04b_admin_overview_hw",
        "title": "Trang quản trị /admin · Tổng quan & Chẩn đoán phần cứng",
        "subtitle": "Trang quản trị /admin: tổng quan 9 trạm trực tuyến, chi tiết trạm ESP32_01 và chẩn đoán phần cứng.",
        "narration": (
            "Tiếp theo là trang quản trị hệ thống. Sau khi đăng nhập quản trị viên, "
            "bảng điều khiển hiển thị tổng quan toàn bộ chín trạm đang hoạt động, "
            "thông số chi tiết của trạm ESP32 01 và tình trạng chẩn đoán phần cứng từng cảm biến."
        ),
        "kind": "admin_overview",
    },
    {
        "id": "04c_admin_devices_history",
        "title": "Trang quản trị /admin · Quản lý trạm & Lịch sử 12 giờ",
        "subtitle": "Trang quản trị /admin: bảng quản lý thiết bị IoT và lịch sử số đo 12 giờ liên tiếp phục vụ LSTM.",
        "narration": (
            "Quản trị viên có thể thêm, sửa hoặc tạm ngưng từng trạm đo trong bảng thiết bị, "
            "đồng thời theo dõi lịch sử số đo mười hai giờ liên tiếp và xuất dữ liệu phục vụ huấn luyện mô hình."
        ),
        "kind": "admin_history",
    },
    {
        "id": "05_app_home",
        "title": "Ứng dụng Flutter · Đăng nhập & Trang chủ",
        "subtitle": "Ứng dụng Flutter: đăng nhập tài khoản, xem chỉ số nóng bức, khuyến nghị sức khỏe & dự báo LSTM 5 giờ.",
        "narration": (
            "Chuyển sang ứng dụng di động Flutter. Sau khi đăng nhập tài khoản người dùng, "
            "màn hình chính hiển thị trực quan chỉ số nóng bức hiện tại, khuyến nghị sức khỏe và dự báo năm giờ tới."
        ),
        "kind": "app_home",
    },
    {
        "id": "06_app_map_route",
        "title": "Ứng dụng Flutter · Bản đồ & Tìm đường tránh nóng",
        "subtitle": "Ứng dụng Flutter: bản đồ mạng lưới trạm đo trực quan & tính năng tìm đường tránh nắng nóng.",
        "narration": (
            "Ở mục bản đồ trên ứng dụng, người dùng có thể theo dõi trực quan các trạm đo xung quanh "
            "và sử dụng tính năng tìm đường xe máy tránh các khu vực nắng nóng."
        ),
        "kind": "app_map",
    },
    {
        "id": "07_app_alerts_settings",
        "title": "Ứng dụng Flutter · Cảnh báo & Trợ lý AI",
        "subtitle": "Ứng dụng Flutter: đồng bộ cảnh báo nóng bức, cài đặt thông báo Telegram & trợ lý AI tiếng Việt.",
        "narration": (
            "Ứng dụng đồng bộ tức thời danh sách cảnh báo nóng bức, hỗ trợ kết nối thông báo qua tin nhắn "
            "và tích hợp trợ lý trí tuệ nhân tạo tiếng Việt giúp tra cứu nhanh tình trạng thời tiết."
        ),
        "kind": "app_alerts",
    },
    {
        "id": "08_outro",
        "title": "Tổng kết demo HeatWatch",
        "subtitle": "Cảm ơn quý thầy cô đã theo dõi phần demo hệ thống HeatWatch!",
        "narration": (
            "Phần demo hệ thống HeatWatch xin được kết thúc tại đây. "
            "Xin cảm ơn quý thầy cô đã lắng nghe và theo dõi."
        ),
        "kind": "card",
        "card_lines": [
            ("CẢM ƠN QUÝ THẦY CÔ ĐÃ THEO DÕI", 68, (248, 250, 252)),
            ("HeatWatch · Hệ thống IoT theo dõi & dự báo nóng bức", 40, (56, 189, 248)),
            ("ESP32_01 + 8 trạm · 12h dữ liệu thật · LSTM +1h..+5h · Web, Admin & App Flutter", 30, (148, 163, 184)),
        ],
    },
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def probe_duration(media_path: Path) -> float:
    proc = subprocess.run(
        [FFMPEG, "-i", str(media_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return 5.0
    h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mi * 60 + s


async def generate_all_tts(audio_dir: Path) -> dict[str, tuple[Path, float]]:
    audio_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, tuple[Path, float]] = {}
    for sc in SCENES:
        mp3 = audio_dir / f"{sc['id']}.mp3"
        if mp3.is_file() and mp3.stat().st_size > 2000:
            dur = probe_duration(mp3)
            results[sc["id"]] = (mp3, dur)
            print(f"[TTS] {sc['id']}: {dur:.2f}s (cached)")
            continue
        last_err = None
        for attempt in range(1, 6):
            try:
                comm = edge_tts.Communicate(sc["narration"], VOICE, rate="+4%")
                await comm.save(str(mp3))
                if mp3.is_file() and mp3.stat().st_size > 2000:
                    last_err = None
                    break
            except Exception as err:
                last_err = err
                print(f"[TTS] Retry {attempt}/5 for {sc['id']}: {err}")
                await asyncio.sleep(1.5 * attempt)
        if last_err is not None:
            # Fallback to local Flask /api/tts (Piper offline / edge-tts)
            import urllib.parse, urllib.request
            q = urllib.parse.urlencode({"text": sc["narration"], "lang": "vi"})
            with urllib.request.urlopen(f"http://127.0.0.1:5000/api/tts?{q}", timeout=30) as r:
                mp3.write_bytes(r.read())
            print(f"[TTS] {sc['id']}: used local /api/tts fallback")
        dur = probe_duration(mp3)
        results[sc["id"]] = (mp3, dur)
        print(f"[TTS] {sc['id']}: {dur:.2f}s")
        await asyncio.sleep(0.8)
    return results


def render_card_png(path: Path, lines: list[tuple[str, int, tuple[int, int, int]]]):
    img = Image.new("RGB", (WIDTH, HEIGHT), (15, 23, 42))
    draw = ImageDraw.Draw(img)
    # Subtle gradient-like decorative bands
    for y in range(0, HEIGHT, 4):
        ratio = y / HEIGHT
        r = int(15 + 10 * ratio)
        g = int(23 + 22 * ratio)
        b = int(42 + 30 * ratio)
        draw.rectangle([(0, y), (WIDTH, y + 4)], fill=(r, g, b))
    # Accent line
    draw.rectangle([(WIDTH // 2 - 220, 290), (WIDTH // 2 + 220, 296)], fill=(20, 184, 166))

    total_h = sum(size + 36 for _, size, _ in lines)
    y = (HEIGHT - total_h) // 2 - 20
    for idx, (text, size, color) in enumerate(lines):
        font = load_font(size, bold=(idx == 0))
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((WIDTH - tw) // 2, y), text, font=font, fill=color)
        y += size + 38
    img.save(path)


def render_subtitle_overlay(path: Path, header: str, subtitle: str):
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Top-left clean chapter pill
    h_font = load_font(26, bold=True)
    hb = draw.textbbox((0, 0), header, font=h_font)
    hw, hh = hb[2] - hb[0], hb[3] - hb[1]
    draw.rounded_rectangle([(32, 24), (32 + hw + 44, 24 + hh + 24)], radius=16, fill=(15, 23, 42, 210))
    draw.rounded_rectangle([(32, 24), (40, 24 + hh + 24)], radius=4, fill=(20, 184, 166, 255))
    draw.text((54, 34), header, font=h_font, fill=(248, 250, 252, 255))

    # Bottom centered subtitle bar (auto-wrap if wide)
    s_font = load_font(30, bold=False)
    words = subtitle.split()
    wrapped: list[str] = []
    cur = ""
    for w in words:
        cand = (cur + " " + w).strip()
        if draw.textbbox((0, 0), cand, font=s_font)[2] <= WIDTH - 220:
            cur = cand
        else:
            if cur:
                wrapped.append(cur)
            cur = w
    if cur:
        wrapped.append(cur)

    line_h = 42
    box_h = len(wrapped) * line_h + 32
    max_w = max(draw.textbbox((0, 0), ln, font=s_font)[2] for ln in wrapped)
    box_w = min(WIDTH - 120, max_w + 72)
    bx0 = (WIDTH - box_w) // 2
    by0 = HEIGHT - box_h - 32
    draw.rounded_rectangle([(bx0, by0), (bx0 + box_w, by0 + box_h)], radius=18, fill=(15, 23, 42, 220))

    ty = by0 + 16
    for ln in wrapped:
        lw = draw.textbbox((0, 0), ln, font=s_font)[2]
        draw.text(((WIDTH - lw) // 2, ty), ln, font=s_font, fill=(255, 255, 255, 255))
        ty += line_h

    img.save(path)


def wait_remaining(start_t: float, target_s: float):
    rem = target_s - (time.monotonic() - start_t)
    if rem > 0:
        time.sleep(rem)


def record_playwright_scenes(raw_dir: Path, durations: dict[str, tuple[Path, float]]) -> dict[str, Path]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    recorded: dict[str, Path] = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=CHROME_EXE,
            headless=True,
            args=["--window-size=1920,1080"],
        )

        # --- Helper to record a single scene into its own webm file ---
        def run_scene(scene_id: str, fn, viewport=(WIDTH, HEIGHT)):
            sc_dir = raw_dir / scene_id
            sc_dir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": viewport[0], "height": viewport[1]},
                record_video_dir=str(sc_dir),
                record_video_size={"width": viewport[0], "height": viewport[1]},
            )
            page = ctx.new_page()
            dur = durations[scene_id][1] + 0.8
            try:
                fn(page, dur)
            finally:
                video_path = Path(page.video.path())
                ctx.close()
            recorded[scene_id] = video_path
            print(f"[REC] {scene_id} -> {video_path.name}")

        # Scene 2: Web weather + LSTM forecast
        def sc_web_weather(page, dur):
            t0 = time.monotonic()
            page.goto("http://127.0.0.1:5000/#weather", wait_until="networkidle")
            if page.locator("#defer-user-location").is_visible():
                page.locator("#defer-user-location").click()
            time.sleep(max(3.0, dur * 0.42))
            page.evaluate("window.scrollTo({top: 560, behavior: 'smooth'})")
            wait_remaining(t0, dur)

        run_scene("02_web_weather_lstm", sc_web_weather)

        # Scene 3: Web map (9 stations)
        def sc_web_map(page, dur):
            t0 = time.monotonic()
            page.goto("http://127.0.0.1:5000/#weather", wait_until="networkidle")
            if page.locator("#defer-user-location").is_visible():
                page.locator("#defer-user-location").click()
            page.locator("#station-map").scroll_into_view_if_needed()
            time.sleep(1.5)
            fit_btn = page.get_by_text("Xem tất cả trạm")
            if fit_btn.count() > 0:
                fit_btn.first.click()
            time.sleep(2.2)
            # Click first station item to highlight Trạm 01
            st_item = page.locator(".station-item").first
            if st_item.is_visible():
                st_item.click()
            wait_remaining(t0, dur)

        run_scene("03_web_map", sc_web_map)

        # Scene 4: Web alerts
        def sc_web_alerts(page, dur):
            t0 = time.monotonic()
            page.goto("http://127.0.0.1:5000/#alerts", wait_until="networkidle")
            if page.locator("#defer-user-location").is_visible():
                page.locator("#defer-user-location").click()
            time.sleep(2.5)
            page.evaluate("window.scrollTo({top: 260, behavior: 'smooth'})")
            wait_remaining(t0, dur)

        run_scene("04_web_alerts", sc_web_alerts)

        # --- Admin Dashboard (/admin) ---
        if ADMIN_USER and ADMIN_PASS:
            admin_login_ctx = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT})
            ap = admin_login_ctx.new_page()
            ap.goto("http://127.0.0.1:5000/admin/login", wait_until="networkidle")
            ap.locator("#username").fill(ADMIN_USER)
            ap.locator("#password").fill(ADMIN_PASS)
            ap.get_by_role("button", name="Đăng nhập", exact=True).click()
            ap.wait_for_url("**/admin", timeout=15000)
            time.sleep(2.0)
            admin_storage = raw_dir / "admin_storage.json"
            admin_login_ctx.storage_state(path=str(admin_storage))
            admin_login_ctx.close()

            def run_admin_scene(scene_id: str, fn):
                sc_dir = raw_dir / scene_id
                sc_dir.mkdir(parents=True, exist_ok=True)
                ctx = browser.new_context(
                    viewport={"width": WIDTH, "height": HEIGHT},
                    storage_state=str(admin_storage),
                    record_video_dir=str(sc_dir),
                    record_video_size={"width": WIDTH, "height": HEIGHT},
                )
                page = ctx.new_page()
                dur = durations[scene_id][1] + 0.8
                try:
                    fn(page, dur)
                finally:
                    video_path = Path(page.video.path())
                    ctx.close()
                recorded[scene_id] = video_path
                print(f"[REC] {scene_id} -> {video_path.name}")

            def sc_admin_overview(page, dur):
                t0 = time.monotonic()
                page.goto("http://127.0.0.1:5000/admin#overview", wait_until="networkidle")
                time.sleep(max(3.5, dur * 0.48))
                page.evaluate("window.scrollTo({top: 620, behavior: 'smooth'})")
                wait_remaining(t0, dur)

            def sc_admin_history(page, dur):
                t0 = time.monotonic()
                page.goto("http://127.0.0.1:5000/admin#devices", wait_until="networkidle")
                nav_dev = page.locator('a[href="#devices"]').first
                if nav_dev.is_visible():
                    nav_dev.click()
                time.sleep(max(3.5, dur * 0.45))
                nav_hist = page.locator('a[href="#history"]').first
                if nav_hist.is_visible():
                    nav_hist.click()
                time.sleep(1.0)
                page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                wait_remaining(t0, dur)

            run_admin_scene("04b_admin_overview_hw", sc_admin_overview)
            run_admin_scene("04c_admin_devices_history", sc_admin_history)

        # --- Flutter Web App (logged-in session across scenes 5, 6, 7) ---
        # Record a continuous Flutter session then split OR record 3 clean scenes
        # after logging in via localStorage / UI! Let's log in cleanly once and reuse storage_state!
        login_ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        lp = login_ctx.new_page()
        lp.goto("http://127.0.0.1:8080/", wait_until="networkidle")
        time.sleep(4.0)
        # Enable Flutter semantics tree so inputs/buttons are accessible
        lp.evaluate("""() => {
            const p = document.querySelector('flt-semantics-placeholder');
            if (p) p.click();
        }""")
        time.sleep(1.5)
        inputs = lp.locator("input")
        print(f"[APP] Login inputs found: {inputs.count()}")
        if inputs.count() >= 2:
            inputs.nth(0).click()
            inputs.nth(0).fill(DEMO_EMAIL)
            inputs.nth(1).click()
            inputs.nth(1).fill(DEMO_PASS)
            lp.keyboard.press("Enter")
            time.sleep(4.0)
        storage_path = raw_dir / "flutter_storage.json"
        login_ctx.storage_state(path=str(storage_path))
        login_ctx.close()

        def enable_semantics(page):
            time.sleep(3.5)
            page.evaluate("""() => {
                const p = document.querySelector('flt-semantics-placeholder');
                if (p) p.click();
            }""")
            time.sleep(1.0)

        def click_flutter_nav(page, index: int, total: int = 4):
            # Bottom NavigationBar sits along the bottom ~64px of the viewport
            x = int((WIDTH * (index + 0.5)) / total)
            y = HEIGHT - 36
            page.mouse.click(x, y)

        def run_flutter_scene(scene_id: str, fn):
            sc_dir = raw_dir / scene_id
            sc_dir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": WIDTH, "height": HEIGHT},
                storage_state=str(storage_path),
                record_video_dir=str(sc_dir),
                record_video_size={"width": WIDTH, "height": HEIGHT},
            )
            page = ctx.new_page()
            dur = durations[scene_id][1] + 0.8
            try:
                fn(page, dur)
            finally:
                video_path = Path(page.video.path())
                ctx.close()
            recorded[scene_id] = video_path
            print(f"[REC] {scene_id} -> {video_path.name}")

        # Scene 5: App Home (Weather + LSTM)
        def sc_app_home(page, dur):
            t0 = time.monotonic()
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle")
            enable_semantics(page)
            # Scroll down gently inside Flutter canvas using mouse wheel
            time.sleep(2.5)
            page.mouse.move(WIDTH // 2, HEIGHT // 2)
            for _ in range(5):
                page.mouse.wheel(0, 140)
                time.sleep(0.35)
            wait_remaining(t0, dur)

        run_flutter_scene("05_app_home", sc_app_home)

        # Scene 6: App Map & Route
        def sc_app_map(page, dur):
            t0 = time.monotonic()
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle")
            enable_semantics(page)
            click_flutter_nav(page, 1, 4)  # Tab 2: Bản đồ
            time.sleep(3.5)
            wait_remaining(t0, dur)

        run_flutter_scene("06_app_map_route", sc_app_map)

        # Scene 7: App Alerts, Settings & AI Assistant
        def sc_app_alerts(page, dur):
            t0 = time.monotonic()
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle")
            enable_semantics(page)
            click_flutter_nav(page, 2, 4)  # Tab 3: Cảnh báo
            time.sleep(2.5)
            click_flutter_nav(page, 3, 4)  # Tab 4: Cài đặt
            time.sleep(2.2)
            # Bấm mở Trợ lý AI ở góc dưới bên phải
            page.mouse.click(WIDTH - 44, HEIGHT - 120)
            wait_remaining(t0, dur)

        run_flutter_scene("07_app_alerts_settings", sc_app_alerts)

        browser.close()
    return recorded


def format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_final_mp4(
    durations: dict[str, tuple[Path, float]],
    recorded: dict[str, Path],
):
    seg_dir = WORK_DIR / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    segment_files: list[Path] = []
    srt_entries: list[str] = []
    cursor_t = 0.0

    for idx, sc in enumerate(SCENES, start=1):
        sc_id = sc["id"]
        mp3_path, audio_dur = durations[sc_id]
        seg_dur = audio_dur + 0.7
        overlay_png = seg_dir / f"{sc_id}_sub.png"
        render_subtitle_overlay(overlay_png, sc["title"], sc["subtitle"])
        out_seg = seg_dir / f"{sc_id}.mp4"

        if sc["kind"] == "card":
            card_png = seg_dir / f"{sc_id}_card.png"
            render_card_png(card_png, sc["card_lines"])
            cmd = [
                FFMPEG, "-y",
                "-loop", "1", "-t", f"{seg_dur:.2f}", "-i", str(card_png),
                "-i", str(overlay_png),
                "-i", str(mp3_path),
                "-filter_complex", "[0:v][1:v]overlay=0:0,fps=30,format=yuv420p[v]",
                "-map", "[v]", "-map", "2:a",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{seg_dur:.2f}",
                str(out_seg),
            ]
        else:
            raw_webm = recorded[sc_id]
            cmd = [
                FFMPEG, "-y",
                "-i", str(raw_webm),
                "-i", str(overlay_png),
                "-i", str(mp3_path),
                "-filter_complex",
                f"[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
                f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=#0f172a,fps=30[base];"
                f"[base][1:v]overlay=0:0,format=yuv420p[v]",
                "-map", "[v]", "-map", "2:a",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{seg_dur:.2f}",
                str(out_seg),
            ]

        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg failed on {sc_id}:\n{proc.stderr[-1000:]}")
        segment_files.append(out_seg)

        srt_entries.append(
            f"{idx}\n{format_srt_time(cursor_t)} --> {format_srt_time(cursor_t + seg_dur - 0.1)}\n{sc['subtitle']}\n"
        )
        cursor_t += seg_dur
        print(f"[SEG] {sc_id}: {seg_dur:.2f}s OK")

    concat_list = seg_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.name}'" for p in segment_files),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [
            FFMPEG, "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c", "copy",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg concat failed:\n{proc.stderr[-1000:]}")

    OUT_SRT.write_text("\n".join(srt_entries), encoding="utf-8")
    final_dur = probe_duration(OUT_MP4)
    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n=== HOÀN TẤT VIDEO DEMO ===")
    print(f"MP4: {OUT_MP4} ({size_mb:.2f} MB, {final_dur:.1f}s)")
    print(f"SRT: {OUT_SRT}")


def main():
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    for sub in ("raw", "segments"):
        p = WORK_DIR / sub
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    durations = asyncio.run(generate_all_tts(WORK_DIR / "audio"))
    recorded = record_playwright_scenes(WORK_DIR / "raw", durations)
    build_final_mp4(durations, recorded)


if __name__ == "__main__":
    main()
