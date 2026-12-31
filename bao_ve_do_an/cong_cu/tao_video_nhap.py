"""Dựng video NHÁP 5 phút từ bộ kịch bản: mỗi cảnh một khung hướng dẫn quay + giọng đọc + phụ đề in trên hình.

Dùng để xem trước nhịp, lời và phụ đề trước khi quay thật. Khung của cảnh cần quay ghi rõ
"BẢN NHÁP" và mô tả hình ảnh/hành động; khi có cảnh quay thật thì thay khung đó.

Chạy (sau tao_kich_ban_video_demo.py): python bao_ve_do_an/cong_cu/tao_video_nhap.py
Đầu ra: bao_ve_do_an/video_demo/Video_Demo_HeatWatch_BAN_NHAP.mp4
"""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys
import textwrap

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tao_kich_ban_video_demo import SCENES  # noqa: E402

OUT_DIR = ROOT / "bao_ve_do_an" / "video_demo"
SRT = OUT_DIR / "Video_Demo_HeatWatch.srt"
VOICE = OUT_DIR / "Loi_doc_thuyet_minh.m4a"
OUT = OUT_DIR / "Video_Demo_HeatWatch_BAN_NHAP.mp4"
ARCH = ROOT / "bao_ve_do_an" / "anh" / "chuong2" / "h2_kien_truc.png"
WORK = ROOT / "build" / "video_nhap"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1920, 1080
BG = (15, 23, 42)
SUB_ZONE = 230  # chừa đáy cho phụ đề


def font(size: int, bold: bool = False):
    return ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf", size)


def srt_starts() -> list[float]:
    starts = []
    for block in SRT.read_text("utf-8-sig").strip().split("\n\n"):
        a = block.split("\n")[1].split(" --> ")[0]
        h, m, rest = a.split(":")
        s, ms = rest.split(",")
        starts.append(int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000)
    return starts


def audio_len() -> float:
    p = subprocess.run([FFMPEG, "-i", str(VOICE), "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="ignore")
    t = p.stderr.rsplit("time=", 1)[1].split()[0]
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def draw_wrapped(d, xy, text, f, fill, width_chars, gap=10):
    x, y = xy
    for line in textwrap.wrap(text, width_chars):
        d.text((x, y), line, font=f, fill=fill)
        y += f.size + gap
    return y


def card_title(lines) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    total = sum(s + 28 for _, s, _ in lines)
    y = (H - SUB_ZONE - total) // 2
    for text, size, color in lines:
        f = font(size, bold=size >= 60)
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=color)
        y += size + 28
    return img


def card_scene(i: int, sc: dict, a: float, b: float) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=(30, 41, 59))
    d.text((60, 22), f"Cảnh {i + 1}/{len(SCENES)} · {int(a)//60}:{int(a)%60:02d}–{int(b)//60}:{int(b)%60:02d}",
           font=font(36, True), fill=(56, 189, 248))
    tag = "BẢN NHÁP · thay khung này bằng cảnh quay thật"
    f = font(30, True)
    d.text((W - 60 - d.textlength(tag, font=f), 26), tag, font=f, fill=(251, 146, 60))
    y = 130
    y = draw_wrapped(d, (60, y), sc["title"], font(64, True), (248, 250, 252), 50) + 6
    y = draw_wrapped(d, (60, y), f"Nghiệp vụ: {sc['uc']}", font(36), (94, 234, 212), 90) + 24
    d.text((60, y), "HÌNH ẢNH CẦN QUAY", font=font(30, True), fill=(148, 163, 184)); y += 44
    y = draw_wrapped(d, (60, y), sc["visual"], font(34), (226, 232, 240), 95) + 20
    d.text((60, y), "HÀNH ĐỘNG", font=font(30, True), fill=(148, 163, 184)); y += 44
    y = draw_wrapped(d, (60, y), sc["action"], font(34), (226, 232, 240), 95) + 20
    draw_wrapped(d, (60, y), f"Nguồn quay: {sc['source']}", font(28), (148, 163, 184), 110)
    return img


def card_arch(i: int, sc: dict, a: float, b: float) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 22), f"Cảnh {i + 1}/{len(SCENES)} · {sc['title']}", font=font(36, True), fill=(56, 189, 248))
    pic = Image.open(ARCH).convert("RGB")
    box_w, box_h = W - 120, H - SUB_ZONE - 100
    pic.thumbnail((box_w, box_h))
    bg = Image.new("RGB", (pic.width + 24, pic.height + 24), (255, 255, 255))
    bg.paste(pic, (12, 12))
    img.paste(bg, ((W - bg.width) // 2, 90))
    return img


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    starts = srt_starts()
    total = audio_len()
    # mốc bắt đầu cảnh = mốc câu đầu của cảnh − lead (đúng cách script kịch bản dựng dòng thời gian)
    first, scene_start = 0, []
    for sc in SCENES:
        scene_start.append(0.0 if first == 0 else starts[first] - sc["lead"])
        first += len(sc["cues"])
    spans = [(scene_start[k], scene_start[k + 1] if k + 1 < len(SCENES) else total) for k in range(len(SCENES))]

    lines = []
    for i, sc in enumerate(SCENES):
        a, b = spans[i]
        if i == 0:
            img = card_title([("HEATWATCH", 110, (56, 189, 248)),
                              ("Hệ thống IoT theo dõi và dự báo chỉ số nóng bức", 52, (248, 250, 252)),
                              ("Lê Đức Tiến · MSSV 2224802010896 · Lớp D22CNTT03", 38, (148, 163, 184)),
                              ("Video demo đồ án tốt nghiệp", 34, (94, 234, 212))])
        elif i == len(SCENES) - 1:
            img = card_title([("Đã trình diễn", 44, (148, 163, 184)),
                              ("✓ Đo và gửi số liệu   ✓ Dự báo LSTM 5 giờ   ✓ Tìm đường tránh nóng", 40, (248, 250, 252)),
                              ("✓ Trợ lý giọng nói   ✓ Cảnh báo Telegram   ✓ Trang quản trị", 40, (248, 250, 252)),
                              ("CẢM ƠN QUÝ THẦY CÔ ĐÃ THEO DÕI", 66, (56, 189, 248))])
        elif ARCH.exists() and "Kiến trúc" in sc["title"]:
            img = card_arch(i, sc, a, b)
        else:
            img = card_scene(i, sc, a, b)
        name = f"c{i:02d}.png"
        img.save(WORK / name)
        lines.append(f"file '{name}'\nduration {b - a:.3f}")
    lines.append(f"file 'c{len(SCENES) - 1:02d}.png'")  # concat cần lặp khung cuối
    (WORK / "list.txt").write_text("\n".join(lines) + "\n", "utf-8")
    shutil.copy(SRT, WORK / "sub.srt")
    shutil.copy(VOICE, WORK / "voice.m4a")

    style = ("FontName=Segoe UI,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             "BorderStyle=3,BackColour=&H99000000,Outline=1,Shadow=0,MarginV=22")
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt", "-i", "voice.m4a",
           "-vf", f"fps=30,format=yuv420p,subtitles=sub.srt:force_style='{style}'",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
           "-t", f"{total:.3f}", "-movflags", "+faststart", "out.mp4"]
    subprocess.run(cmd, cwd=WORK, check=True)
    shutil.copy(WORK / "out.mp4", OUT)
    print(f"Đã ghi {OUT} ({total:.1f} s, {len(SCENES)} cảnh)")


if __name__ == "__main__":
    main()
