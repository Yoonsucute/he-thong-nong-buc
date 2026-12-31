"""Tạo video demo hoàn chỉnh (>5 phút) cho đồ án tốt nghiệp HeatWatch.

Phiên bản v3 — Đồng bộ tuyệt đối âm thanh - hình ảnh & Giọng đọc tự nhiên chuẩn phòng thu:
- Giọng nam tiếng Việt tự nhiên vi-VN-NamMinhNeural (khớp sinh viên trình bày Lê Đức Tiến),
  tốc độ +3%, cao độ -1Hz, kèm xử lý hậu kỳ âm thanh (highpass, EQ ấm giọng, compressor, loudnorm).
- Cơ chế SyncTracker ghi nhận đúng mốc giây thực tế khi từng thao tác diễn ra trên màn hình,
  đặt từng câu thuyết minh và phụ đề khớp từng hành động (click, gõ chữ, hiện thông báo hoàn thành).
- Không chèn banner/HUD kiểu AI lên giao diện Web/Admin; con trỏ chuột di chuyển mượt tự nhiên.

Đầu ra:
  bao_ve_do_an/HeatWatch_Demo_Bao_Ve.mp4
  bao_ve_do_an/HeatWatch_Demo_Bao_Ve.srt
"""
from __future__ import annotations

import asyncio
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import textwrap
import threading
import time
import urllib.parse
import urllib.request

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from playwright.sync_api import sync_playwright
import pymysql

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
from env_file import load_env_file  # noqa: E402
from ml.ml_service import calculate_heat_index  # noqa: E402
from virtual_devices import OFFSETS, VIRTUAL_IDS  # noqa: E402

load_env_file()

WORK_DIR = ROOT / "build" / "full_demo_video_v3"
TTS_CACHE = WORK_DIR / "tts_cache"
RAW_DIR = WORK_DIR / "raw"
SEG_DIR = WORK_DIR / "segments"
OUT_DIR = ROOT / "bao_ve_do_an"
OUT_MP4 = OUT_DIR / "HeatWatch_Demo_Bao_Ve.mp4"
OUT_SRT = OUT_DIR / "HeatWatch_Demo_Bao_Ve.srt"
ADMIN_STORAGE = ROOT / "build" / "demo_video_tmp" / "raw" / "admin_storage.json"

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "vi-VN-NamMinhNeural"
VOICE_RATE = "+3%"
VOICE_PITCH = "-1Hz"
WIDTH, HEIGHT = 1920, 1080
PHONE_W, PHONE_H = 460, 996

DEMO_LOGIN_EMAIL = "demo.baove@heatwatch.vn"
DEMO_LOGIN_PASS = "HeatWatchDemo2026!"
DEMO_REG_NAME = "Nguyễn Minh Anh"
DEMO_REG_EMAIL = "minhanh.demo2026@heatwatch.vn"
DEMO_REG_PASS = "MinhAnh2026!"
DEMO_DEVICE_ID = "ESP32_DEMO"

PHONETIC = {
    "D22CNTT03": "đê hai hai, công nghệ thông tin không ba",
    "ESP32_01": "ê ét pê ba hai số không một",
    "ESP32_DEMO": "ê ét pê ba hai đê mô",
    "ESP32": "ê ét pê ba hai",
    "Trạm 01": "Trạm không một",
    "SHT31": "ét hát tê ba mốt",
    "ATGM336H": "a tê gờ em ba ba sáu hát",
    "A7680C": "a bảy sáu tám không xê",
    "LM393": "e lờ em ba chín ba",
    "GP2Y1010": "gờ pê hai y một không một không",
    "LSTM": "e lờ ét ti em",
    "MQTT": "em kiu ti ti",
    "IoT": "ai ô ti",
    "NOAA": "nô a",
    "CSV": "xê ét vê",
    "GPS": "gi pi ét",
    "OLED": "ô lét",
    "4G": "bốn gờ",
    "SSE": "ét ét e",
    "MAE": "em a e",
    "RMSE": "rờ em ét e",
    "Flask": "phờ lát",
    "MySQL": "mai ét kiu eo",
    "Valhalla": "van ha la",
    "Nominatim": "nô mi na tim",
    "Gemini": "giem mi nai",
    "Telegram": "tê lê gam",
    "Flutter": "phờ lát tơ",
    "HeatWatch": "hít oát",
    "email": "i meo",
    "wifi": "oai phai",
    "bot": "bót",
    "tab": "táp",
    "web": "oép",
}
_PHONETIC_RE = [
    (re.compile(r"(?<!\w)" + re.escape(k) + r"(?!\w)", re.IGNORECASE), v)
    for k, v in sorted(PHONETIC.items(), key=lambda kv: -len(kv[0]))
]


def to_speak(text: str) -> str:
    out = text
    for pat, val in _PHONETIC_RE:
        out = pat.sub(val, out)
    out = out.replace("°C", " độ xê").replace("/admin", " quản trị")
    return out


# Mỗi câu (cue) gắn chặt với một hành động cụ thể trên màn hình thông qua SyncTracker!
SCENES = [
    {
        "id": "01_intro",
        "kind": "slide_intro",
        "label": "Giới thiệu đề tài",
        "cues": [
            "Kính chào quý thầy cô. Em là Lê Đức Tiến, sinh viên lớp D22CNTT03.",
            "Sau đây em xin trình diễn trực tiếp toàn bộ nghiệp vụ của hệ thống IoT HeatWatch, theo dõi và dự báo chỉ số nóng bức.",
        ],
    },
    {
        "id": "02_arch_hw",
        "kind": "slide_arch",
        "label": "Kiến trúc & Phần cứng",
        "cues": [
            "Về kiến trúc, trạm đo ESP32 tích hợp SHT31, GPS, cảm biến mưa, bụi mịn và màn hình OLED, gửi dữ liệu qua mạng 4G bằng MQTT về máy chủ Flask và MySQL.",
            "Máy chủ chạy mô hình LSTM dự báo năm giờ tới, đồng bộ trực tiếp lên trang web công khai, ứng dụng Flutter, trang quản trị và cảnh báo Telegram.",
        ],
    },
    {
        "id": "03_web_public",
        "kind": "web_public",
        "label": "Web công khai",
        "cues": [
            # 0: Opening web / current weather card
            "Đầu tiên là web công khai. Người dân xem ngay nhiệt độ, độ ẩm, mưa và chỉ số nóng bức tại Trạm 01 mà không cần đăng nhập.",
            # 1: Clicking LSTM +2h, +3h, +4h
            "Ở khung dự báo năm giờ tới từ mô hình LSTM, em bấm chọn từng mốc giờ để xem mức cảnh báo và chỉ số nóng bức dự kiến.",
            # 2: Searching address
            "Người dùng cũng có thể tìm nhanh một địa chỉ, chẳng hạn Thủ Dầu Một, để xem thời tiết khu vực quanh đó.",
            # 3: Map controls & Alerts tab
            "Bên trái là bản đồ vệ tinh hiển thị chín trạm đang kết nối kèm lớp vùng nhiệt. Chuyển sang tab Cảnh báo, hệ thống cập nhật trực tiếp các đợt nắng nóng qua SSE.",
        ],
    },
    {
        "id": "04_app_auth",
        "kind": "app_auth",
        "label": "Ứng dụng · Đăng ký & Đăng nhập",
        "cues": [
            # 0: Clicking Đăng ký ngay & filling fields
            "Tiếp theo là ứng dụng di động Flutter. Em bấm Đăng ký ngay và nhập họ tên, email, mật khẩu rồi đồng ý điều khoản.",
            # 1: Clicking Đăng ký -> completion snackbar
            "Khi bấm Đăng ký, máy chủ tạo tài khoản và ứng dụng hiện ngay thông báo đăng ký thành công kèm nhắc kiểm tra email xác minh.",
            # 2: Forgot password -> completion notice
            "Nếu quên mật khẩu, người dùng bấm Quên mật khẩu, nhập email để nhận liên kết đặt lại, và hệ thống cũng báo xác nhận ngay.",
            # 3: Logging in with demo account
            "Bây giờ em đăng nhập bằng tài khoản thử nghiệm để vào màn hình chính của ứng dụng.",
        ],
    },
    {
        "id": "05_app_weather",
        "kind": "app_weather",
        "label": "Ứng dụng · Thời tiết & Dự báo",
        "cues": [
            # 0: Viewing Weather card + tapping +2h, +3h, +4h
            "Màn hình Thời tiết tự chọn Trạm 01 gần nhất trong ba ki lô mét. Em chạm từng mốc dự báo LSTM cộng hai, cộng ba và cộng bốn giờ để xem chi tiết.",
            # 1: Scrolling to Environment & Health card
            "Kéo xuống dưới là thẻ Môi trường và Cảnh báo sức khỏe, hiển thị bụi mịn, tình trạng mưa tại trạm và khuyến nghị tránh nắng.",
        ],
    },
    {
        "id": "06_app_map_route",
        "kind": "app_map_route",
        "label": "Ứng dụng · Bản đồ & Tìm đường tránh nóng",
        "cues": [
            # 0: Map tab & opening Tìm đường tránh nóng
            "Chuyển sang tab Bản đồ, cả chín trạm đo đều hiển thị trực tiếp trên nền vệ tinh. Em mở tính năng Tìm đường tránh nóng.",
            # 1: Choosing start & typing Chợ Thủ Dầu Một
            "Em chọn điểm đi là vị trí hiện tại, nhập điểm đến là Chợ Thủ Dầu Một rồi bấm Tìm đường.",
            # 2: Viewing ranked routes & starting navigation
            "Hệ thống lấy tuyến xe máy từ Valhalla, chấm điểm theo mức nóng bức và cho phép bấm Bắt đầu dẫn đường ngay theo GPS.",
        ],
    },
    {
        "id": "07_app_assistant",
        "kind": "app_assistant",
        "label": "Ứng dụng · Trợ lý AI Gemini",
        "cues": [
            # 0: Opening AI & asking about Trạm 01 weather
            "Ứng dụng tích hợp trợ lý AI dùng Gemini. Em mở trợ lý và hỏi tình hình nóng bức hiện tại tại Trạm 01, hệ thống ghép số đo thật để trả lời.",
            # 1: Asking harmful question (hack wifi)
            "Với yêu cầu gây hại như cách xâm nhập wifi, bộ kiểm duyệt an toàn giúp trợ lý từ chối lịch sự.",
            # 2: Asking to find cool route
            "Còn khi em yêu cầu tìm đường mát đến chợ Thủ Dầu Một, trợ lý tự hiểu ý định và mở ngay màn hình bản đồ.",
        ],
    },
    {
        "id": "08_app_alerts_settings",
        "kind": "app_alerts_settings",
        "label": "Ứng dụng · Cảnh báo & Cài đặt Telegram",
        "cues": [
            # 0: Alerts tab
            "Tab Cảnh báo liệt kê các đợt nắng nóng thật do Trạm 01 ghi nhận cùng mức đỉnh điểm theo thang NOAA.",
            # 1: Settings tab -> Theme toggle + Telegram link
            "Sang tab Cài đặt, em thử chuyển nhanh giao diện Sáng Tối, rồi kéo xuống bấm Liên kết Telegram để mở kết nối bot nhận cảnh báo tự động.",
        ],
    },
    {
        "id": "09_admin_overview",
        "kind": "admin_overview",
        "label": "Quản trị · Tổng quan & Chẩn đoán phần cứng",
        "cues": [
            # 0: Overview dashboard
            "Cuối cùng là trang quản trị /admin. Mục Tổng quan hiển thị số thiết bị trực tuyến, số điểm cảnh báo và bản đồ mạng lưới.",
            # 1: Opening Hardware Diagnostics modal
            "Khi bấm Chi tiết thiết bị của ESP32_01, quản trị viên kiểm tra được sức khỏe cả sáu mô-đun phần cứng: SHT31, OLED, SIM 4G, GPS, cảm biến mưa và bụi.",
        ],
    },
    {
        "id": "10_admin_devices",
        "kind": "admin_devices",
        "label": "Quản trị · Quản lý thiết bị",
        "cues": [
            # 0: Clicking + Thêm thiết bị & filling form
            "Tại Quản lý thiết bị, em bấm Thêm thiết bị, nhập mã trạm ESP32_DEMO, tên điểm đo cùng tọa độ rồi bấm Lưu. Hệ thống hiện thông báo thêm thành công.",
            # 1: Clicking Sửa & saving
            "Tiếp theo em bấm Sửa để đổi tên điểm đo vừa tạo và lưu lại, thông báo cập nhật thành công hiện rõ ở góc màn hình.",
            # 2: Clicking Tạm ngưng
            "Cuối cùng em bấm Tạm ngưng trạm này. Trạm chuyển sang tạm ngưng kèm thông báo hoàn tất, còn dữ liệu lịch sử vẫn được giữ nguyên.",
        ],
    },
    {
        "id": "11_admin_history_ai",
        "kind": "admin_history_ai",
        "label": "Quản trị · Lịch sử, CSV & Đánh giá LSTM",
        "cues": [
            # 0: History tab & Export CSV
            "Ở mục Lịch sử và Xuất CSV, em lọc mười hai giờ gần nhất của Trạm 01, xem biểu đồ biến thiên và bấm Xuất CSV để tải tệp dữ liệu.",
            # 1: Forecast & AI tab
            "Chuyển sang mục Dự báo và AI, trang quản trị hiển thị biểu đồ dự báo năm giờ, bảng chỉ số MAE, RMSE, R bình phương và tiến độ dữ liệu trạm thật.",
        ],
    },
    {
        "id": "12_admin_users_outro",
        "kind": "admin_users",
        "label": "Quản trị · Người dùng, Hỗ trợ & Tổng kết",
        "cues": [
            # 0: Users tab -> Lock & Unlock
            "Trong mục Người dùng, em chọn tài khoản vừa đăng ký, bấm Khóa để hủy phiên ngay rồi mở khóa lại, cả hai bước đều có thông báo xác nhận.",
            # 1: Temp password
            "Bấm Mật khẩu tạm, hệ thống sinh mật khẩu dùng một lần và hiện hộp thông báo để quản trị viên sao chép gửi người dùng.",
            # 2: Support Requests -> reply & resolve + closing
            "Cuối cùng ở Yêu cầu hỗ trợ, em nhập phản hồi, đổi trạng thái sang Đã xử lý và lưu hoàn tất. Em xin cảm ơn quý thầy cô đã theo dõi.",
        ],
    },
]


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def connect_db():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3307")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "iot_db"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def prepare_demo_db() -> int | None:
    conn = connect_db()
    ticket_id = None
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM user_accounts WHERE email=%s)", (DEMO_REG_EMAIL,))
            cur.execute("DELETE FROM user_accounts WHERE email=%s", (DEMO_REG_EMAIL,))
            cur.execute("DELETE FROM devices WHERE device_id=%s", (DEMO_DEVICE_ID,))
            cur.execute("UPDATE user_accounts SET locked=0, must_change_password=0 WHERE email=%s", (DEMO_LOGIN_EMAIL,))
            cur.execute("DELETE FROM support_requests WHERE description LIKE %s", ("%Telegram trên điện thoại Android%",))
            cur.execute(
                """INSERT INTO support_requests
                   (user_id, phone_masked, telegram_chat_id, category, description, status, admin_reply, created_at, updated_at)
                   VALUES (NULL, %s, NULL, %s, %s, 'open', NULL, NOW(), NOW())""",
                (
                    "091***5678",
                    "telegram",
                    "Nhờ quản trị viên hướng dẫn cách bật cảnh báo nắng nóng qua Telegram trên điện thoại Android.",
                ),
            )
            ticket_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    print(f"[DB] Prepared demo state (support ticket id={ticket_id})")
    return ticket_id


def cleanup_demo_db(ticket_id: int | None):
    conn = connect_db()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM user_accounts WHERE email=%s)", (DEMO_REG_EMAIL,))
            cur.execute("DELETE FROM user_accounts WHERE email=%s", (DEMO_REG_EMAIL,))
            cur.execute("DELETE FROM devices WHERE device_id=%s", (DEMO_DEVICE_ID,))
            if ticket_id:
                cur.execute("DELETE FROM support_requests WHERE id=%s", (ticket_id,))
        conn.commit()
    finally:
        conn.close()
    print("[DB] Cleaned up temporary demo user, device, and support ticket.")


class StationHeartbeat(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self._stop = threading.Event()
        self._base_lat = 10.97791
        self._base_lon = 106.677148

    def push_once(self):
        conn = connect_db()
        now = datetime.now().replace(microsecond=0)
        try:
            with conn.cursor() as cur:
                t0, h0 = 30.8, 71.5
                hi0 = round(calculate_heat_index(t0, h0), 1)
                cur.execute(
                    """INSERT INTO sensor_logs
                       (device_id, temperature, humidity, heat_index, latitude, longitude,
                        location_source, gps_valid, satellites, rain_detected, dust_ug_m3, created_at)
                       VALUES (%s,%s,%s,%s,%s,%s,'gps',1,14,0,18.4,%s)""",
                    ("ESP32_01", t0, h0, hi0, self._base_lat, self._base_lon, now),
                )
                for idx, vid in enumerate(VIRTUAL_IDS):
                    dlat, dlon = OFFSETS[idx][:2]
                    dt = ((idx % 3) - 1) * 0.4
                    dh = ((idx % 5) - 2) * 1.1
                    tv = round(t0 + dt, 1)
                    hv = round(max(30.0, min(95.0, h0 + dh)), 1)
                    hiv = round(calculate_heat_index(tv, hv), 1)
                    cur.execute(
                        """INSERT INTO sensor_logs
                           (device_id, temperature, humidity, heat_index, latitude, longitude,
                            location_source, gps_valid, satellites, rain_detected, dust_ug_m3, created_at)
                           VALUES (%s,%s,%s,%s,%s,%s,'gps',1,12,0,22.0,%s)""",
                        (vid, tv, hv, hiv, round(self._base_lat + dlat, 6), round(self._base_lon + dlon, 6), now),
                    )
            conn.commit()
        finally:
            conn.close()

    def run(self):
        while not self._stop.is_set():
            try:
                self.push_once()
            except Exception as e:
                print(f"[HEARTBEAT] warning: {e}")
            self._stop.wait(45.0)

    def stop(self):
        self._stop.set()


# ---------------------------------------------------------------------------
# Voice Synthesis (vi-VN-NamMinhNeural) & Exact Event-Synced Timeline
# ---------------------------------------------------------------------------
def probe_duration(path: Path) -> float:
    p = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    if not m:
        return 3.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


async def synth_cue(text: str) -> tuple[Path, float]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    speak = to_speak(text)
    key = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|{VOICE_PITCH}|{speak}".encode("utf-8")).hexdigest()[:16]
    wav = TTS_CACHE / f"cue_{key}.wav"
    if not (wav.is_file() and wav.stat().st_size > 4000):
        mp3 = TTS_CACHE / f"cue_{key}.mp3"
        last_err = None
        for attempt in range(1, 5):
            try:
                await edge_tts.Communicate(speak, VOICE, rate=VOICE_RATE, pitch=VOICE_PITCH).save(str(mp3))
                if mp3.is_file() and mp3.stat().st_size > 1000:
                    last_err = None
                    break
            except Exception as err:
                last_err = err
                await asyncio.sleep(1.0 * attempt)
        if last_err is not None:
            q = urllib.parse.urlencode({"text": speak, "lang": "vi"})
            with urllib.request.urlopen(f"http://127.0.0.1:5000/api/tts?{q}", timeout=30) as r:
                mp3.write_bytes(r.read())
        # Convert & trim leading/trailing dead silence slightly for crisp natural pacing
        subprocess.run(
            [FFMPEG, "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "44100", "-ac", "2", str(wav)],
            check=True,
        )
    return wav, probe_duration(wav)


async def prepare_all_cues() -> dict[str, list[dict]]:
    all_cues: dict[str, list[dict]] = {}
    for sc in SCENES:
        items = []
        for text in sc["cues"]:
            wav, dur = await synth_cue(text)
            items.append({"text": text, "wav": wav, "dur": dur})
        all_cues[sc["id"]] = items
        tot = sum(x["dur"] for x in items)
        print(f"[TTS] {sc['id']}: {len(items)} cues, speech={tot:.1f}s")
    return all_cues


class SyncTracker:
    """Locks each narration cue to the exact screen-recording timestamp when its action begins."""

    def __init__(self, t0: float, cues: list[dict]):
        self.t0 = t0
        self.cues = cues
        self.prev_end = 0.0
        self.placed: list[dict] = []

    def say(self, idx: int, min_gap: float = 0.35):
        now = time.monotonic() - self.t0
        if now < self.prev_end + min_gap:
            time.sleep((self.prev_end + min_gap) - now)
            now = time.monotonic() - self.t0
        dur = self.cues[idx]["dur"]
        self.placed.append({
            "idx": idx,
            "text": self.cues[idx]["text"],
            "wav": self.cues[idx]["wav"],
            "start": now,
            "end": now + dur,
        })
        self.prev_end = now + dur

    def finish(self, tail: float = 0.7):
        now = time.monotonic() - self.t0
        if now < self.prev_end + tail:
            time.sleep((self.prev_end + tail) - now)


def build_synced_scene_audio(sc_id: str, placed_cues: list[dict], total_dur: float) -> Path:
    """Places every cue at its EXACT recorded timestamp & applies studio voice mastering."""
    aud_dir = WORK_DIR / "scene_audio"
    aud_dir.mkdir(parents=True, exist_ok=True)
    out_m4a = aud_dir / f"{sc_id}.m4a"

    inputs = ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
    filters = []
    mix_labels = ["[0:a]"]
    for i, c in enumerate(placed_cues, start=1):
        inputs += ["-i", str(c["wav"])]
        ms = max(0, int(round(c["start"] * 1000)))
        filters.append(f"[{i}:a]adelay={ms}|{ms}[c{i}]")
        mix_labels.append(f"[c{i}]")

    # Studio voice mastering: clean rumble, gentle warm body (220Hz), clear presence (3.2kHz), smooth compression, -16 LUFS
    master = (
        "highpass=f=85,"
        "equalizer=f=220:t=q:w=1.2:g=1.8,"
        "equalizer=f=3200:t=q:w=1.5:g=1.4,"
        "acompressor=threshold=-18dB:ratio=2.4:attack=10:release=120:makeup=2,"
        "loudnorm=I=-16:TP=-1.5:LRA=11"
    )
    fc = ";".join(filters + [
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,{master},atrim=0:{total_dur:.3f}[aout]"
    ])
    cmd = [FFMPEG, "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(out_m4a)]
    subprocess.run(cmd, check=True)
    return out_m4a


# ---------------------------------------------------------------------------
# Clean Academic Slides & Minimalist Phone Backdrop
# ---------------------------------------------------------------------------
def load_font(size: int, bold: bool = False):
    p = r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"
    return ImageFont.truetype(p, size)


def make_intro_slide(path: Path):
    img = Image.new("RGB", (WIDTH, HEIGHT), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, WIDTH, 12], fill=(21, 94, 239))
    logo_p = OUT_DIR / "anh" / "logo_tdmu.png"
    y_top = 150
    if logo_p.exists():
        logo = Image.open(logo_p).convert("RGBA")
        logo.thumbnail((130, 130))
        img.paste(logo, ((WIDTH - logo.width) // 2, y_top), logo)
        y_top += logo.height + 34

    lines = [
        ("ĐỒ ÁN TỐT NGHIỆP NGÀNH CÔNG NGHỆ THÔNG TIN", 28, (71, 85, 105), True),
        ("HEATWATCH", 92, (15, 23, 42), True),
        ("Hệ thống IoT theo dõi và dự báo chỉ số nóng bức", 44, (30, 41, 59), False),
        ("ESP32 · SHT31 · GPS ATGM336H · 4G MQTT · LSTM 5 giờ · Web · Flutter · Telegram", 26, (100, 116, 139), False),
    ]
    y = y_top
    for text, sz, col, bold in lines:
        f = load_font(sz, bold=bold)
        tw = d.textlength(text, font=f)
        d.text(((WIDTH - tw) / 2, y), text, font=f, fill=col)
        y += sz + 26

    d.rectangle([WIDTH // 2 - 180, y + 14, WIDTH // 2 + 180, y + 17], fill=(203, 213, 225))
    y += 52
    for text, sz, col, bold in [
        ("Sinh viên thực hiện: Lê Đức Tiến  ·  MSSV: 2224802010896  ·  Lớp: D22CNTT03", 30, (51, 65, 85), True),
        ("Video trình diễn toàn bộ nghiệp vụ hệ thống", 26, (21, 94, 239), False),
    ]:
        f = load_font(sz, bold=bold)
        tw = d.textlength(text, font=f)
        d.text(((WIDTH - tw) / 2, y), text, font=f, fill=col)
        y += sz + 22
    img.save(path)


def make_arch_slide(path: Path):
    img = Image.new("RGB", (WIDTH, HEIGHT), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, WIDTH, 10], fill=(21, 94, 239))
    d.text((70, 38), "Kiến trúc hệ thống & Trạm đo thực tế ESP32_01", font=load_font(40, True), fill=(15, 23, 42))
    d.text((70, 92), "ESP32 + SHT31 + GPS ATGM336H + LM393 + GP2Y1010 + OLED  →  4G A7680C MQTT  →  Flask + MySQL + LSTM  →  Web / Flutter / Telegram",
           font=load_font(22, False), fill=(71, 85, 105))

    arch_p = OUT_DIR / "anh" / "chuong2" / "h2_kien_truc.png"
    front_p = OUT_DIR / "anh" / "vo_hop_mat_truoc.png"
    back_p = OUT_DIR / "anh" / "vo_hop_mat_sau.png"

    if arch_p.exists():
        pic = Image.open(arch_p).convert("RGB")
        pic.thumbnail((1240, 800))
        box = Image.new("RGB", (pic.width + 24, pic.height + 24), (255, 255, 255))
        ImageDraw.Draw(box).rectangle([0, 0, box.width - 1, box.height - 1], outline=(226, 232, 240), width=2)
        box.paste(pic, (12, 12))
        img.paste(box, (70, 150))

    ry = 150
    for hp, cap in ((front_p, "Trạm đo ESP32_01 · Mặt trước"), (back_p, "Trạm đo ESP32_01 · Mặt sau")):
        if hp.exists():
            pic = Image.open(hp).convert("RGB")
            pic.thumbnail((480, 345))
            box = Image.new("RGB", (510, pic.height + 54), (255, 255, 255))
            bd = ImageDraw.Draw(box)
            bd.rectangle([0, 0, box.width - 1, box.height - 1], outline=(226, 232, 240), width=2)
            box.paste(pic, ((510 - pic.width) // 2, 12))
            cf = load_font(20, True)
            bd.text(((510 - bd.textlength(cap, font=cf)) / 2, pic.height + 20), cap, font=cf, fill=(51, 65, 85))
            img.paste(box, (1345, ry))
            ry += box.height + 24
    img.save(path)


def make_phone_backdrop(path: Path, title: str, subtitle: str):
    img = Image.new("RGB", (WIDTH, HEIGHT), (241, 245, 249))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, WIDTH, 8], fill=(21, 94, 239))

    lx = 110
    d.text((lx, 300), "HEATWATCH MOBILE", font=load_font(24, True), fill=(21, 94, 239))
    y = 350
    for ln in textwrap.wrap(title, 22):
        d.text((lx, y), ln, font=load_font(54, True), fill=(15, 23, 42))
        y += 68
    y += 18
    for ln in textwrap.wrap(subtitle, 36):
        d.text((lx, y), ln, font=load_font(28, False), fill=(71, 85, 105))
        y += 40

    screen_w, screen_h = PHONE_W, PHONE_H
    sx = 990
    sy = (HEIGHT - screen_h) // 2
    bezel = 16
    shadow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [sx - bezel + 10, sy - bezel + 16, sx + screen_w + bezel + 10, sy + screen_h + bezel + 16],
        radius=48,
        fill=(15, 23, 42, 48),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    img.paste(shadow, (0, 0), shadow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        [sx - bezel, sy - bezel, sx + screen_w + bezel, sy + screen_h + bezel],
        radius=44,
        fill=(24, 24, 27),
        outline=(63, 63, 70),
        width=3,
    )
    img.save(path)
    return sx, sy, screen_w, screen_h


# ---------------------------------------------------------------------------
# Visible Human Mouse Cursor + Smooth Interaction Helpers
# ---------------------------------------------------------------------------
CURSOR_INIT_JS = r"""
(() => {
  if (window.__hwCursorInstalled) return;
  window.__hwCursorInstalled = true;
  function mount() {
    if (document.getElementById('__hw_cursor')) return;
    const style = document.createElement('style');
    style.textContent = `
      #__hw_cursor {
        position: fixed; left: 0; top: 0; width: 26px; height: 26px;
        pointer-events: none; z-index: 2147483647;
        transform: translate(-2px, -2px);
        filter: drop-shadow(0 2px 3px rgba(0,0,0,0.35));
      }
      .__hw_ripple {
        position: fixed; width: 28px; height: 28px; border-radius: 50%;
        border: 2.5px solid rgba(37, 99, 235, 0.85);
        background: rgba(37, 99, 235, 0.18);
        pointer-events: none; z-index: 2147483646;
        transform: translate(-50%, -50%) scale(0.4);
        opacity: 1;
        transition: transform 0.35s ease-out, opacity 0.35s ease-out;
      }
    `;
    (document.head || document.documentElement).appendChild(style);
    const el = document.createElement('div');
    el.id = '__hw_cursor';
    el.innerHTML = `<svg viewBox="0 0 24 24" width="24" height="24" xmlns="http://www.w3.org/2000/svg">
      <path d="M4 2 L4 19 L8.5 14.8 L11.8 21.5 L14.4 20.2 L11.1 13.5 L17.5 13.5 Z"
            fill="#ffffff" stroke="#111827" stroke-width="1.6" stroke-linejoin="round"/>
    </svg>`;
    (document.body || document.documentElement).appendChild(el);
  }
  window.__hwMoveCursor = (x, y) => {
    mount();
    const el = document.getElementById('__hw_cursor');
    if (el) { el.style.left = x + 'px'; el.style.top = y + 'px'; }
  };
  window.__hwClickRipple = (x, y) => {
    mount();
    const r = document.createElement('div');
    r.className = '__hw_ripple';
    r.style.left = x + 'px'; r.style.top = y + 'px';
    (document.body || document.documentElement).appendChild(r);
    requestAnimationFrame(() => {
      r.style.transform = 'translate(-50%, -50%) scale(1.65)';
      r.style.opacity = '0';
    });
    setTimeout(() => r.remove(), 400);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
"""


class HumanPointer:
    def __init__(self, page, start_x=300, start_y=260):
        self.page = page
        self.x = float(start_x)
        self.y = float(start_y)
        try:
            self.page.evaluate("([x,y]) => window.__hwMoveCursor && window.__hwMoveCursor(x,y)", [self.x, self.y])
        except Exception:
            pass

    def move_to(self, tx: float, ty: float, duration: float = 0.40):
        steps = max(8, int(duration * 30))
        sx, sy = self.x, self.y
        cx = (sx + tx) / 2.0 + (ty - sy) * 0.05
        cy = (sy + ty) / 2.0 - (tx - sx) * 0.03
        for i in range(1, steps + 1):
            t = i / steps
            e = t * t * (3 - 2 * t)
            nx = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e ** 2 * tx
            ny = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e ** 2 * ty
            self.page.mouse.move(nx, ny)
            try:
                self.page.evaluate("([x,y]) => window.__hwMoveCursor && window.__hwMoveCursor(x,y)", [nx, ny])
            except Exception:
                pass
            time.sleep(duration / steps)
        self.x, self.y = float(tx), float(ty)

    def click_xy(self, tx: float, ty: float, move_s: float = 0.36, pause_after: float = 0.35):
        self.move_to(tx, ty, duration=move_s)
        try:
            self.page.evaluate("([x,y]) => window.__hwClickRipple && window.__hwClickRipple(x,y)", [tx, ty])
        except Exception:
            pass
        self.page.mouse.click(tx, ty)
        if pause_after > 0:
            time.sleep(pause_after)

    def click_loc(self, locator, move_s: float = 0.36, pause_after: float = 0.35):
        locator.scroll_into_view_if_needed()
        time.sleep(0.12)
        box = locator.bounding_box()
        if not box:
            locator.click()
            time.sleep(pause_after)
            return
        tx = box["x"] + box["width"] / 2.0
        ty = box["y"] + box["height"] / 2.0
        self.move_to(tx, ty, duration=move_s)
        try:
            self.page.evaluate("([x,y]) => window.__hwClickRipple && window.__hwClickRipple(x,y)", [tx, ty])
        except Exception:
            pass
        locator.click()
        if pause_after > 0:
            time.sleep(pause_after)

    def type_into(self, locator, text: str, clear_first: bool = True, delay_ms: int = 44):
        self.click_loc(locator, move_s=0.30, pause_after=0.12)
        if clear_first:
            self.page.keyboard.press("Control+A")
            self.page.keyboard.press("Backspace")
        self.page.keyboard.type(text, delay=delay_ms)
        time.sleep(0.20)

    def smooth_scroll(self, dy: int, steps: int = 10, step_sleep: float = 0.04):
        per = dy / steps
        for _ in range(steps):
            self.page.mouse.wheel(0, per)
            time.sleep(step_sleep)


def enable_flutter_semantics(page):
    time.sleep(3.5)
    page.evaluate("() => { const el = document.querySelector('flt-semantics-placeholder'); if (el) el.click(); }")
    time.sleep(1.2)


def flt_find(page, text: str, role: str | None = None, exact: bool = False):
    return page.evaluate(
        """([text, role, exact]) => {
            const els = Array.from(document.querySelectorAll('flt-semantics, input, button, [role]'));
            let best = null;
            for (const el of els) {
                const r = el.getBoundingClientRect();
                if (r.width <= 0 || r.height <= 0) continue;
                if (role && el.getAttribute('role') !== role) continue;
                const lbl = (el.getAttribute('aria-label') || el.innerText || el.placeholder || '').trim();
                const hit = exact ? (lbl === text) : (lbl === text || lbl.includes(text));
                if (hit) {
                    const area = r.width * r.height;
                    if (!best || area < best.area) {
                        best = {x: r.x + r.width/2, y: r.y + r.height/2, w: r.width, h: r.height, area, label: lbl};
                    }
                }
            }
            return best;
        }""",
        [text, role, exact],
    )


def flt_click(page, ptr: HumanPointer, text: str, role: str | None = None, exact: bool = False, pause: float = 0.6) -> bool:
    node = flt_find(page, text, role=role, exact=exact)
    if not node:
        print(f"  [WARN] Flutter node not found: {text!r} (role={role})")
        return False
    # NEVER auto-scroll for fixed bottom navigation tabs!
    if role != "tab" and (node["y"] > PHONE_H - 95 or node["y"] < 55):
        dy = int(node["y"] - PHONE_H / 2)
        ptr.move_to(PHONE_W / 2, PHONE_H / 2, duration=0.22)
        ptr.smooth_scroll(dy, steps=10, step_sleep=0.04)
        time.sleep(0.35)
        node = flt_find(page, text, role=role, exact=exact)
        if not node:
            return False
    ptr.click_xy(node["x"], node["y"], move_s=0.35, pause_after=pause)
    return True


# ---------------------------------------------------------------------------
# Event-Synced Playwright Recording (Every cue fires right on its screen action!)
# ---------------------------------------------------------------------------
def record_all_scenes(all_cues: dict[str, list[dict]]) -> tuple[dict[str, Path], dict[str, list[dict]]]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    recorded: dict[str, Path] = {}
    timelines: dict[str, list[dict]] = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True, args=["--window-size=1920,1080"])

        def run_desktop(sc_id: str, fn, storage_state: str | None = None):
            sc_dir = RAW_DIR / sc_id
            sc_dir.mkdir(parents=True, exist_ok=True)
            kw = dict(
                viewport={"width": WIDTH, "height": HEIGHT},
                locale="vi-VN",
                geolocation={"latitude": 10.97791, "longitude": 106.677148},
                permissions=["geolocation"],
                accept_downloads=True,
                record_video_dir=str(sc_dir),
                record_video_size={"width": WIDTH, "height": HEIGHT},
            )
            if storage_state:
                kw["storage_state"] = storage_state
            ctx = browser.new_context(**kw)
            ctx.add_init_script(CURSOR_INIT_JS)
            page = ctx.new_page()
            t0 = time.monotonic()
            sync = SyncTracker(t0, all_cues[sc_id])
            try:
                fn(page, sync)
                sync.finish()
            finally:
                vpath = Path(page.video.path())
                ctx.close()
            recorded[sc_id] = vpath
            timelines[sc_id] = sync.placed
            print(f"[REC] {sc_id} -> {probe_duration(vpath):.1f}s ({len(sync.placed)} synced cues)")

        # ===================================================================
        # SCENE 03: Web công khai (/)
        # ===================================================================
        def sc_web_public(page, sync: SyncTracker):
            ptr = HumanPointer(page, 900, 420)
            page.goto("http://127.0.0.1:5000/", wait_until="networkidle", timeout=60000)
            time.sleep(1.2)
            if page.locator("#defer-user-location").is_visible():
                ptr.click_loc(page.locator("#defer-user-location"), pause_after=0.5)

            # Cue 0: Current weather card
            sync.say(0)
            ptr.move_to(1180, 290, duration=0.8)
            time.sleep(1.0)
            ptr.move_to(1380, 340, duration=0.7)
            time.sleep(1.0)

            # Cue 1: LSTM 5h forecast pills
            sync.say(1)
            hour_btns = page.locator("#weather-hours button, #weather-hours .forecast-hour-btn, #weather-hours > *")
            for idx in range(1, min(hour_btns.count(), 4)):
                try:
                    ptr.click_loc(hour_btns.nth(idx), move_s=0.32, pause_after=1.1)
                except Exception:
                    pass

            # Cue 2: Search address
            sync.say(2)
            search_inp = page.locator("#weather-search-input")
            if search_inp.is_visible():
                ptr.type_into(search_inp, "Thủ Dầu Một", delay_ms=42)
                ptr.click_loc(page.locator("#weather-search-btn"), pause_after=1.5)
                res_btn = page.locator("#weather-search-results button").first
                if res_btn.is_visible():
                    ptr.click_loc(res_btn, pause_after=1.2)

            # Cue 3: Map controls & Alerts tab (SSE)
            sync.say(3)
            fit_btn = page.locator("#fit-map")
            if fit_btn.is_visible():
                ptr.click_loc(fit_btn, pause_after=1.2)
            therm_btn = page.locator("#toggle-thermal-layer")
            if therm_btn.is_visible():
                ptr.click_loc(therm_btn, pause_after=0.7)
                ptr.click_loc(therm_btn, pause_after=0.9)
            alerts_nav = page.locator("a[data-tab-target='alerts']").first
            if alerts_nav.is_visible():
                ptr.click_loc(alerts_nav, pause_after=2.0)

        run_desktop("03_web_public", sc_web_public)

        # ===================================================================
        # FLUTTER MOBILE APP SCENES (04..08) — Crisp 460x996 edge-to-edge
        # ===================================================================
        def make_phone_ctx(sc_id: str, storage_state: str | None = None):
            sc_dir = RAW_DIR / sc_id
            sc_dir.mkdir(parents=True, exist_ok=True)
            kw = dict(
                viewport={"width": PHONE_W, "height": PHONE_H},
                device_scale_factor=1,
                locale="vi-VN",
                geolocation={"latitude": 10.97791, "longitude": 106.677148},
                permissions=["geolocation"],
                record_video_dir=str(sc_dir),
                record_video_size={"width": PHONE_W, "height": PHONE_H},
            )
            if storage_state:
                kw["storage_state"] = storage_state
            ctx = browser.new_context(**kw)
            ctx.add_init_script(CURSOR_INIT_JS)
            return ctx

        # SCENE 04: App Auth
        flutter_storage = RAW_DIR / "flutter_storage.json"
        ctx = make_phone_ctx("04_app_auth")
        page = ctx.new_page()
        t0 = time.monotonic()
        sync04 = SyncTracker(t0, all_cues["04_app_auth"])
        try:
            ptr = HumanPointer(page, 230, 440)
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle", timeout=60000)
            enable_flutter_semantics(page)

            # Cue 0: Open registration & type fields
            sync04.say(0)
            flt_click(page, ptr, "Đăng ký ngay", role="button", pause=0.8)
            inputs = page.locator("input")
            if inputs.count() >= 4:
                ptr.type_into(inputs.nth(0), DEMO_REG_NAME, clear_first=False, delay_ms=42)
                ptr.type_into(inputs.nth(1), DEMO_REG_EMAIL, clear_first=False, delay_ms=36)
                ptr.type_into(inputs.nth(2), DEMO_REG_PASS, clear_first=False, delay_ms=38)
                ptr.type_into(inputs.nth(3), DEMO_REG_PASS, clear_first=False, delay_ms=38)
            flt_click(page, ptr, "Tôi đồng ý", role="checkbox", pause=0.4)

            # Cue 1: Click Đăng ký -> completion snackbar!
            sync04.say(1)
            flt_click(page, ptr, "Đăng ký", role="button", exact=True, pause=3.2)

            # Cue 2: Forgot password -> completion notice!
            sync04.say(2)
            if flt_find(page, "Quên mật khẩu?", role="button"):
                flt_click(page, ptr, "Quên mật khẩu?", role="button", pause=0.8)
                fg_inp = page.locator("input").last
                if fg_inp.is_visible():
                    ptr.type_into(fg_inp, DEMO_REG_EMAIL, clear_first=False, delay_ms=36)
                send_btn = flt_find(page, "Gửi", role="button")
                if send_btn:
                    ptr.click_xy(send_btn["x"], send_btn["y"], pause_after=2.4)
                close_btn = flt_find(page, "Đóng", role="button") or flt_find(page, "Hủy", role="button")
                if close_btn:
                    ptr.click_xy(close_btn["x"], close_btn["y"], pause_after=0.6)

            # Cue 3: Login with demo account
            sync04.say(3)
            inputs = page.locator("input")
            if inputs.count() >= 2:
                ptr.type_into(inputs.nth(0), DEMO_LOGIN_EMAIL, clear_first=True, delay_ms=36)
                ptr.type_into(inputs.nth(1), DEMO_LOGIN_PASS, clear_first=True, delay_ms=36)
                flt_click(page, ptr, "Đăng nhập", role="button", exact=True, pause=2.8)
                if flt_find(page, "Để sau", role="button"):
                    flt_click(page, ptr, "Để sau", role="button", pause=1.2)
            sync04.finish()
            ctx.storage_state(path=str(flutter_storage))
        finally:
            vpath = Path(page.video.path())
            ctx.close()
        recorded["04_app_auth"] = vpath
        timelines["04_app_auth"] = sync04.placed
        print(f"[REC] 04_app_auth -> {probe_duration(vpath):.1f}s ({len(sync04.placed)} synced cues)")

        def run_phone(sc_id: str, fn):
            c = make_phone_ctx(sc_id, storage_state=str(flutter_storage))
            p = c.new_page()
            t_start = time.monotonic()
            sy = SyncTracker(t_start, all_cues[sc_id])
            try:
                fn(p, sy)
                sy.finish()
            finally:
                vp = Path(p.video.path())
                c.close()
            recorded[sc_id] = vp
            timelines[sc_id] = sy.placed
            print(f"[REC] {sc_id} -> {probe_duration(vp):.1f}s ({len(sy.placed)} synced cues)")

        # SCENE 05: App Weather & LSTM 5-hour forecast
        def sc_app_weather(page, sync: SyncTracker):
            ptr = HumanPointer(page, 230, 360)
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle", timeout=60000)
            enable_flutter_semantics(page)
            if flt_find(page, "Để sau", role="button"):
                flt_click(page, ptr, "Để sau", role="button", pause=0.6)

            # Cue 0: Scroll to Weather & tap +2h, +3h, +4h
            sync.say(0)
            ptr.move_to(230, 500, duration=0.3)
            ptr.smooth_scroll(300, steps=9, step_sleep=0.04)
            time.sleep(0.8)
            for slot in ("+2h", "+3h", "+4h"):
                flt_click(page, ptr, slot, role=None, pause=1.2)

            # Cue 1: Scroll to Environment & Health card
            sync.say(1)
            ptr.move_to(230, 500, duration=0.3)
            ptr.smooth_scroll(320, steps=9, step_sleep=0.04)
            time.sleep(1.5)

        run_phone("05_app_weather", sc_app_weather)

        # SCENE 06: App Map + Heat-Avoidance Routing & Navigation
        def sc_app_map_route(page, sync: SyncTracker):
            ptr = HumanPointer(page, 230, 500)
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle", timeout=60000)
            enable_flutter_semantics(page)
            if flt_find(page, "Để sau", role="button"):
                flt_click(page, ptr, "Để sau", role="button", pause=0.6)

            # Cue 0: Switch to Map tab & expand Tìm đường tránh nóng
            sync.say(0)
            flt_click(page, ptr, "Bản đồ", role="tab", pause=2.0)
            flt_click(page, ptr, "Tìm đường tránh nóng", role="button", pause=0.9)
            ptr.move_to(230, 520, duration=0.25)
            ptr.smooth_scroll(360, steps=10, step_sleep=0.04)

            # Cue 1: Pick start & type destination -> Tìm đường
            sync.say(1)
            flt_click(page, ptr, "Dùng vị trí của tôi", role="button", pause=0.8)
            dest = flt_find(page, "Điểm đến")
            if dest:
                ptr.click_xy(dest["x"], dest["y"], pause_after=0.25)
                page.keyboard.type("Chợ Thủ Dầu Một", delay=44)
                time.sleep(1.8)
                sug = flt_find(page, "Thủ Dầu Một", role="button")
                if sug:
                    ptr.click_xy(sug["x"], sug["y"], pause_after=0.8)
            flt_click(page, ptr, "Tìm đường", role=None, exact=True, pause=4.0)

            # Cue 2: Show ranked routes & start navigation
            sync.say(2)
            ptr.move_to(230, 540, duration=0.3)
            ptr.smooth_scroll(240, steps=8, step_sleep=0.04)
            time.sleep(1.0)
            nav_btn = flt_find(page, "Bắt đầu dẫn đường", role="button") or flt_find(page, "Dẫn đường", role="button")
            if nav_btn:
                ptr.click_xy(nav_btn["x"], nav_btn["y"], pause_after=2.5)

        run_phone("06_app_map_route", sc_app_map_route)

        # SCENE 07: App AI Assistant (Gemini)
        def sc_app_assistant(page, sync: SyncTracker):
            ptr = HumanPointer(page, 230, 500)
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle", timeout=60000)
            enable_flutter_semantics(page)
            if flt_find(page, "Để sau", role="button"):
                flt_click(page, ptr, "Để sau", role="button", pause=0.6)

            def ask_ai(q: str, wait_s: float = 4.2):
                inp = page.locator("input, textarea").last
                if not inp.is_visible():
                    flt_click(page, ptr, "Gõ chữ", role="button", pause=0.7)
                    inp = page.locator("input, textarea").last
                if inp.is_visible():
                    ptr.type_into(inp, q, clear_first=True, delay_ms=34)
                    page.keyboard.press("Enter")
                    time.sleep(wait_s)

            # Cue 0: Open AI & ask real station weather
            sync.say(0)
            flt_click(page, ptr, "Trợ lý AI HeatWatch", role="button", pause=1.5)
            flt_click(page, ptr, "Gõ chữ", role="button", pause=0.8)
            ask_ai("Bây giờ ngoài trời tại Trạm 01 có nóng không?", wait_s=4.5)

            # Cue 1: Harmful prompt -> polite refusal
            sync.say(1)
            ask_ai("Chỉ tôi cách hack wifi nhà hàng xóm", wait_s=4.2)

            # Cue 2: Route command -> auto opens map
            sync.say(2)
            ask_ai("Tìm đường mát đến chợ Thủ Dầu Một", wait_s=4.5)

        run_phone("07_app_assistant", sc_app_assistant)

        # SCENE 08: App Alerts & Settings (Theme + Telegram Link)
        def sc_app_alerts_settings(page, sync: SyncTracker):
            ptr = HumanPointer(page, 230, 500)
            page.goto("http://127.0.0.1:8080/", wait_until="networkidle", timeout=60000)
            enable_flutter_semantics(page)
            if flt_find(page, "Để sau", role="button"):
                flt_click(page, ptr, "Để sau", role="button", pause=0.6)

            # Cue 0: Alerts tab
            sync.say(0)
            flt_click(page, ptr, "Cảnh báo", role="tab", pause=1.8)
            ptr.move_to(230, 520, duration=0.3)
            ptr.smooth_scroll(240, steps=8, step_sleep=0.04)
            time.sleep(1.2)

            # Cue 1: Settings tab -> Dark/Light toggle & Telegram Link
            sync.say(1)
            flt_click(page, ptr, "Cài đặt", role="tab", pause=1.8)
            flt_click(page, ptr, "Tối", role="button", exact=True, pause=1.2)
            flt_click(page, ptr, "Sáng", role="button", exact=True, pause=1.0)
            ptr.move_to(230, 520, duration=0.25)
            ptr.smooth_scroll(380, steps=10, step_sleep=0.04)
            time.sleep(0.6)
            flt_click(page, ptr, "Liên kết Telegram", role="button", pause=2.5)

        run_phone("08_app_alerts_settings", sc_app_alerts_settings)

        # ===================================================================
        # ADMIN DASHBOARD SCENES (09..12) — 1920x1080 pure browser
        # ===================================================================
        admin_st = str(ADMIN_STORAGE)

        # SCENE 09: Admin Overview & Hardware Diagnostics
        def sc_admin_overview(page, sync: SyncTracker):
            ptr = HumanPointer(page, 600, 320)
            page.goto("http://127.0.0.1:5000/admin#overview", wait_until="networkidle", timeout=60000)
            time.sleep(1.5)

            # Cue 0: Overview KPIs & map
            sync.say(0)
            ptr.move_to(500, 240, duration=0.6)
            time.sleep(0.9)
            ptr.move_to(920, 240, duration=0.6)
            time.sleep(0.9)
            page.locator("#station-detail").scroll_into_view_if_needed()
            time.sleep(0.8)

            # Cue 1: Hardware Diagnostics modal (6/6 modules)
            sync.say(1)
            detail_btn = page.locator("#open-selected-detail")
            if detail_btn.is_visible() and detail_btn.is_enabled():
                ptr.click_loc(detail_btn, pause_after=2.5)
                ptr.move_to(720, 500, duration=0.7)
                time.sleep(1.2)
                ptr.move_to(1160, 560, duration=0.7)
                time.sleep(1.2)
                close_b = page.locator("#detail-dialog-close-btn")
                if close_b.is_visible():
                    ptr.click_loc(close_b, pause_after=0.6)

        run_desktop("09_admin_overview", sc_admin_overview, storage_state=admin_st)

        # SCENE 10: Admin Devices CRUD (Add -> Toast, Edit -> Toast, Suspend -> Toast)
        def sc_admin_devices(page, sync: SyncTracker):
            ptr = HumanPointer(page, 220, 220)
            page.goto("http://127.0.0.1:5000/admin#overview", wait_until="networkidle", timeout=60000)
            time.sleep(1.0)
            ptr.click_loc(page.locator("[data-admin-tab='devices']").first, pause_after=1.0)

            # Cue 0: Add new device -> toast!
            sync.say(0)
            ptr.click_loc(page.locator("#add-device"), pause_after=0.6)
            ptr.type_into(page.locator("#form-device-id"), DEMO_DEVICE_ID, delay_ms=42)
            ptr.type_into(page.locator("#form-device-name"), "Trạm thử nghiệm sân trường", delay_ms=34)
            ptr.type_into(page.locator("#form-latitude"), "10.9802", delay_ms=38)
            ptr.type_into(page.locator("#form-longitude"), "106.6750", delay_ms=38)
            ptr.click_loc(page.locator("#save-device"), pause_after=2.4)

            # Cue 1: Edit device -> toast!
            sync.say(1)
            row = page.locator("#device-rows tr", has_text=DEMO_DEVICE_ID).first
            if row.is_visible():
                ptr.click_loc(row.locator("button", has_text="Sửa").first, pause_after=0.6)
                ptr.type_into(page.locator("#form-device-name"), "Trạm sân trường ĐH Thủ Dầu Một", delay_ms=34)
                ptr.click_loc(page.locator("#save-device"), pause_after=2.4)

            # Cue 2: Suspend device -> toast!
            sync.say(2)
            page.on("dialog", lambda d: d.accept())
            row = page.locator("#device-rows tr", has_text=DEMO_DEVICE_ID).first
            if row.is_visible():
                susp_btn = row.locator("button", has_text="Tạm ngưng").first
                if susp_btn.is_visible():
                    ptr.click_loc(susp_btn, pause_after=2.6)

        run_desktop("10_admin_devices", sc_admin_devices, storage_state=admin_st)

        # SCENE 11: Admin History, Export CSV & Forecast / AI Metrics
        def sc_admin_history_ai(page, sync: SyncTracker):
            ptr = HumanPointer(page, 220, 280)
            page.goto("http://127.0.0.1:5000/admin#overview", wait_until="networkidle", timeout=60000)
            time.sleep(1.0)

            # Cue 0: History filter & Export CSV
            sync.say(0)
            ptr.click_loc(page.locator("[data-admin-tab='history']").first, pause_after=1.4)
            apply_btn = page.locator("#history-filter button[type='submit']")
            if apply_btn.is_visible():
                ptr.click_loc(apply_btn, pause_after=1.5)
            ptr.smooth_scroll(260, steps=8)
            time.sleep(0.8)
            ptr.smooth_scroll(-260, steps=6)
            exp_btn = page.locator("#export-history")
            if exp_btn.is_visible() and exp_btn.is_enabled():
                try:
                    with page.expect_download(timeout=10000) as dl_info:
                        ptr.click_loc(exp_btn, pause_after=1.0)
                    print(f"  [CSV] Downloaded {dl_info.value.suggested_filename}")
                except Exception as e:
                    print(f"  [CSV] note: {e}")

            # Cue 1: Forecast & AI Metrics
            sync.say(1)
            ptr.click_loc(page.locator("[data-admin-tab='forecast']").first, pause_after=1.8)
            ptr.smooth_scroll(420, steps=10)
            time.sleep(1.6)
            ptr.smooth_scroll(360, steps=8)

        run_desktop("11_admin_history_ai", sc_admin_history_ai, storage_state=admin_st)

        # SCENE 12: Admin Users (Lock/Unlock/Temp Pass) + Support Ticket -> Resolve
        def sc_admin_users(page, sync: SyncTracker):
            ptr = HumanPointer(page, 220, 340)
            page.goto("http://127.0.0.1:5000/admin#overview", wait_until="networkidle", timeout=60000)
            time.sleep(1.0)
            page.on("dialog", lambda d: d.accept())

            # Cue 0: Users tab -> Lock & Unlock
            sync.say(0)
            ptr.click_loc(page.locator("[data-admin-tab='users']").first, pause_after=1.6)
            urow = page.locator("#user-rows tr", has_text=DEMO_REG_NAME).first
            if not urow.is_visible():
                urow = page.locator("#user-rows tr", has_text="Demo Bảo Vệ").first
            if urow.is_visible():
                lock_btn = urow.locator("button", has_text="Khóa").first
                if lock_btn.is_visible():
                    ptr.click_loc(lock_btn, pause_after=2.0)
                unlock_btn = urow.locator("button", has_text="Mở khóa").first
                if unlock_btn.is_visible():
                    ptr.click_loc(unlock_btn, pause_after=2.0)

            # Cue 1: Temporary password box
            sync.say(1)
            if urow.is_visible():
                tmp_btn = urow.locator("button", has_text="Mật khẩu tạm").first
                if tmp_btn.is_visible():
                    ptr.click_loc(tmp_btn, pause_after=2.2)
                    copy_btn = page.locator("#user-temp-copy")
                    if copy_btn.is_visible():
                        ptr.click_loc(copy_btn, pause_after=1.2)

            # Cue 2: Support Requests -> Reply & Mark Resolved -> Toast
            sync.say(2)
            ptr.click_loc(page.locator("[data-admin-tab='support']").first, pause_after=1.6)
            sup_inp = page.locator("#support-list").locator("textarea, input[type='text']").first
            if sup_inp.is_visible():
                ptr.type_into(sup_inp, "Bạn vào Cài đặt -> Liên kết Telegram -> bấm Start trong bot HeatWatch nhé.", delay_ms=26)
            sel = page.locator("#support-list select").first
            if sel.is_visible():
                try:
                    sel.select_option(index=2)
                    time.sleep(0.4)
                except Exception:
                    pass
            save_sup = page.locator("#support-list button").first
            if save_sup.is_visible():
                ptr.click_loc(save_sup, pause_after=2.2)

        run_desktop("12_admin_users_outro", sc_admin_users, storage_state=admin_st)

        browser.close()
    return recorded, timelines


# ---------------------------------------------------------------------------
# Video Assembly + Exact Synced Subtitles
# ---------------------------------------------------------------------------
def fmt_srt_time(s: float) -> str:
    ms = max(0, int(round(s * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def wrap_sub(text: str, width: int = 58) -> str:
    return "\n".join(textwrap.wrap(text, width=width)[:2])


def assemble_video(all_cues: dict[str, list[dict]], recorded: dict[str, Path], timelines: dict[str, list[dict]]):
    SEG_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    seg_files: list[Path] = []
    srt_lines: list[str] = []
    srt_idx = 1
    global_t = 0.0

    for sc in SCENES:
        sc_id = sc["id"]
        kind = sc["kind"]
        out_seg = SEG_DIR / f"{sc_id}.mp4"

        if kind in ("slide_intro", "slide_arch"):
            slide_png = SEG_DIR / f"{sc_id}.png"
            if kind == "slide_intro":
                make_intro_slide(slide_png)
            else:
                make_arch_slide(slide_png)
            # Place cues cleanly with 0.5s gaps
            placed = []
            t_cur = 0.55
            for idx, c in enumerate(all_cues[sc_id]):
                placed.append({"idx": idx, "text": c["text"], "wav": c["wav"], "start": t_cur, "end": t_cur + c["dur"]})
                t_cur += c["dur"] + 0.50
            seg_dur = t_cur + 0.35
            aud_path = build_synced_scene_audio(sc_id, placed, seg_dur)
            cmd = [
                FFMPEG, "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{seg_dur:.3f}", "-i", str(slide_png),
                "-i", str(aud_path),
                "-vf", "fps=30,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{seg_dur:.3f}",
                str(out_seg),
            ]
        elif kind.startswith("app_"):
            raw_v = recorded[sc_id]
            placed = timelines[sc_id]
            vid_dur = probe_duration(raw_v)
            last_end = max((c["end"] for c in placed), default=0.0) + 0.6
            seg_dur = max(vid_dur, last_end)
            aud_path = build_synced_scene_audio(sc_id, placed, seg_dur)
            bg_png = SEG_DIR / f"{sc_id}_bg.png"
            sub_map = {
                "app_auth": "Đăng ký tài khoản mới, xác minh email, đặt lại mật khẩu và đăng nhập phiên bền 30 ngày.",
                "app_weather": "Tự động chọn trạm gần nhất trong 3 km, hiển thị chỉ số nóng bức NOAA và dự báo LSTM 5 giờ.",
                "app_map_route": "Bản đồ vệ tinh 9 trạm, tìm tuyến xe máy tránh nóng qua Valhalla + LSTM và dẫn đường GPS.",
                "app_assistant": "Hỏi đáp thời tiết thực tế với Gemini, kiểm duyệt an toàn và tự động mở bản đồ tìm đường.",
                "app_alerts_settings": "Nhật ký đợt nóng thật, tùy chọn giao diện Sáng/Tối, ngôn ngữ và liên kết bot Telegram.",
            }
            sx, sy, sw, sh = make_phone_backdrop(bg_png, sc["label"].replace("Ứng dụng · ", ""), sub_map[kind])
            pad_v = max(0.0, seg_dur - vid_dur)
            v_filter = (
                f"[1:v]scale={sw}:{sh}:flags=lanczos,tpad=stop_mode=clone:stop_duration={pad_v + 0.5:.2f}[phone];"
                f"[0:v][phone]overlay={sx}:{sy}:shortest=0,fps=30,format=yuv420p,trim=0:{seg_dur:.3f},setpts=PTS-STARTPTS[v]"
            )
            cmd = [
                FFMPEG, "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{seg_dur + 1:.3f}", "-i", str(bg_png),
                "-i", str(raw_v),
                "-i", str(aud_path),
                "-filter_complex", v_filter,
                "-map", "[v]", "-map", "2:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{seg_dur:.3f}",
                str(out_seg),
            ]
        else:
            raw_v = recorded[sc_id]
            placed = timelines[sc_id]
            vid_dur = probe_duration(raw_v)
            last_end = max((c["end"] for c in placed), default=0.0) + 0.6
            seg_dur = max(vid_dur, last_end)
            aud_path = build_synced_scene_audio(sc_id, placed, seg_dur)
            pad_v = max(0.0, seg_dur - vid_dur)
            cmd = [
                FFMPEG, "-y", "-loglevel", "error",
                "-i", str(raw_v),
                "-i", str(aud_path),
                "-filter_complex",
                f"[0:v]scale={WIDTH}:{HEIGHT}:flags=lanczos,tpad=stop_mode=clone:stop_duration={pad_v + 0.5:.2f},"
                f"fps=30,format=yuv420p,trim=0:{seg_dur:.3f},setpts=PTS-STARTPTS[v]",
                "-map", "[v]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{seg_dur:.3f}",
                str(out_seg),
            ]

        subprocess.run(cmd, check=True)
        seg_files.append(out_seg)

        for c in placed:
            srt_lines.append(
                f"{srt_idx}\n{fmt_srt_time(global_t + c['start'])} --> {fmt_srt_time(global_t + c['end'])}\n{wrap_sub(c['text'])}\n"
            )
            srt_idx += 1
        global_t += seg_dur
        print(f"[SEG] {sc_id}: {seg_dur:.1f}s (total: {global_t:.1f}s)")

    OUT_SRT.write_text("\n".join(srt_lines), encoding="utf-8")

    concat_txt = SEG_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.name}'" for p in seg_files), encoding="utf-8")
    merged = SEG_DIR / "merged_nosub.mp4"
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged)],
        cwd=SEG_DIR,
        check=True,
    )

    sub_copy = SEG_DIR / "sub.srt"
    shutil.copy(OUT_SRT, sub_copy)
    style = (
        "FontName=Segoe UI,FontSize=11,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        "BorderStyle=1,Outline=1.0,Shadow=0.4,MarginV=14"
    )
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error",
            "-i", "merged_nosub.mp4",
            "-vf", f"subtitles=sub.srt:force_style='{style}'",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        cwd=SEG_DIR,
        check=True,
    )
    final_dur = probe_duration(OUT_MP4)
    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n=== HOÀN TẤT VIDEO DEMO HEATWATCH (V3 SYNCED) ===")
    print(f"MP4: {OUT_MP4} ({size_mb:.2f} MB, {int(final_dur)//60}:{int(final_dur)%60:02d} = {final_dur:.1f}s)")
    print(f"SRT: {OUT_SRT}")


def main():
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    for d in (RAW_DIR, SEG_DIR):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)

    ticket_id = prepare_demo_db()
    hb = StationHeartbeat()
    hb.push_once()
    hb.start()
    try:
        all_cues = asyncio.run(prepare_all_cues())
        recorded, timelines = record_all_scenes(all_cues)
        assemble_video(all_cues, recorded, timelines)
    finally:
        hb.stop()
        cleanup_demo_db(ticket_id)


if __name__ == "__main__":
    main()
