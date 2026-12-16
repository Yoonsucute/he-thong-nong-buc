# -*- coding: utf-8 -*-
"""Vẽ 3 sơ đồ minh họa cho Chương 2 (MQTT, kiến trúc LSTM, luồng trợ lý giọng nói).

Chạy: python ve_hinh_chuong2.py <thư mục ra>
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = "Times New Roman"

BLUE, BLUE_BG = "#1F4E79", "#DEEAF6"
ORANGE, ORANGE_BG = "#C55A11", "#FBE5D6"
GREEN, GREEN_BG = "#375623", "#E2EFDA"
GREY, GREY_BG = "#404040", "#F2F2F2"


def box(ax, x, y, w, h, title, sub="", ec=BLUE, fc=BLUE_BG, size=18):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                ec=ec, fc=fc, lw=1.8))
    if sub:
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=size, weight="bold", color=ec)
        ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center", fontsize=size - 2.5, color="#222222",
                linespacing=1.25)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=size, weight="bold", color=ec)


def arrow(ax, x1, y1, x2, y2, text="", color=GREY, dy=0.16, size=14, style="-|>"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=18, lw=1.8, color=color))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, text, ha="center", va="bottom", fontsize=size, color=color,
                style="italic", linespacing=1.2)


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off")
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", pad_inches=0.06, facecolor="white")
    plt.close(fig)
    print("saved", OUT / name)


# ---------------------------------------------------------------- 1. MQTT publish/subscribe
fig, ax = canvas(10.6, 2.65)
box(ax, 0.1, 0.25, 2.65, 1.6, "Trạm đo ESP32", "SHT31, GPS, mưa, bụi\nmô-đun 4G A7680C")
box(ax, 4.0, 0.25, 2.5, 1.6, "MQTT Broker", "broker.emqx.io\ncổng 1883", ec=ORANGE, fc=ORANGE_BG)
box(ax, 7.9, 0.25, 2.6, 1.6, "Máy chủ Flask", "thư viện paho-mqtt\nlưu vào MySQL", ec=GREEN, fc=GREEN_BG)
arrow(ax, 2.8, 1.05, 3.95, 1.05, "publish\n10 giây/lần")
arrow(ax, 6.55, 1.05, 7.85, 1.05, "subscribe\nnhận bản tin")
ax.text(1.4, 2.13, "Publisher", ha="center", fontsize=15, color=BLUE, weight="bold")
ax.text(9.2, 2.13, "Subscriber", ha="center", fontsize=15, color=GREEN, weight="bold")
save(fig, "h2_mqtt.png")

# ---------------------------------------------------------------- 2. Kiến trúc LSTM
fig, ax = canvas(11.4, 2.2)
layers = [("Đầu vào", "12 giờ × 1\n(chỉ số nóng bức)", GREY, GREY_BG),
          ("LSTM 64", "return_sequences\n+ Dropout 0,2", BLUE, BLUE_BG),
          ("LSTM 32", "vectơ trạng thái\n+ Dropout 0,2", BLUE, BLUE_BG),
          ("Dense 16", "hàm kích hoạt\nReLU", ORANGE, ORANGE_BG),
          ("Dense 5", "dự báo\n5 giờ tới", GREEN, GREEN_BG)]
w, gap, x = 1.9, 0.38, 0.05
for i, (t, s, ec, fc) in enumerate(layers):
    box(ax, x, 0.3, w, 1.5, t, s, ec=ec, fc=fc, size=17)
    if i < len(layers) - 1:
        arrow(ax, x + w + 0.03, 1.05, x + w + gap - 0.03, 1.05)
    x += w + gap
save(fig, "h2_lstm.png")

# ---------------------------------------------------------------- 3. Luồng trợ lý giọng nói
fig, ax = canvas(11, 3.6)
box(ax, 0.05, 1.6, 1.85, 1.4, "Giọng nói", "người dùng\nbấm nút mic", ec=GREY, fc=GREY_BG, size=16)
box(ax, 2.35, 1.6, 2.0, 1.4, "Chuyển thành\nchữ", "", ec=BLUE, fc=BLUE_BG, size=16)
box(ax, 4.8, 1.6, 2.0, 1.4, "Hiểu yêu cầu", "Gemini API\nhoặc bộ luật", ec=ORANGE, fc=ORANGE_BG, size=16)
box(ax, 7.25, 1.6, 1.75, 1.4, "Kiểm tra", "quy tắc\nnghiệp vụ", ec=ORANGE, fc=ORANGE_BG, size=16)
box(ax, 9.4, 1.6, 1.55, 1.4, "Trả lời", "chữ + giọng\nđọc", ec=GREEN, fc=GREEN_BG, size=16)
for x1, x2 in ((1.92, 2.33), (4.37, 4.78), (6.82, 7.23), (9.02, 9.38)):
    arrow(ax, x1, 2.3, x2, 2.3)
ax.text(3.35, 1.25, "Vosk trên Android,\nGemini Live", ha="center", va="top", fontsize=13,
        color=BLUE, linespacing=1.3)
ax.text(5.8, 1.25, "hỏi thời tiết,\ntìm đường", ha="center", va="top", fontsize=13, color=ORANGE,
        linespacing=1.3)
ax.text(10.17, 1.25, "flutter_tts,\nedge-tts / Piper", ha="center", va="top", fontsize=13, color=GREEN,
        linespacing=1.3)
ax.text(5.5, 3.3, "Hết hạn mức Gemini hoặc mất mạng: trợ lý tự chuyển sang bộ hiểu lệnh tiếng Việt có sẵn",
        ha="center", fontsize=13.5, color="#333333", style="italic")
save(fig, "h2_tro_ly.png")

# ---------------------------------------------------------------- 4. Linh kiện trạm đo (ghép ảnh có sẵn)
from PIL import Image
LK = Path(__file__).resolve().parents[2] / "firmware" / "so_do_chan" / "hinh_linh_kien"
parts = [("esp32.png", "ESP32 DevKit"), ("sht31.png", "SHT31"), ("atgm336h.png", "GPS ATGM336H"),
         ("a7680c.png", "4G SIMCom A7680C"), ("mua_fc37.png", "Cảm biến mưa LM393"),
         ("gp2y1010.png", "Bụi GP2Y1010AU0F"), ("oled.png", "OLED SSD1306")]
fig, axes = plt.subplots(2, 4, figsize=(11, 5.6), dpi=200)
for ax in axes.flat: ax.axis("off")
for ax, (f, name) in zip(axes.flat, parts):
    im = Image.open(LK / f).convert("RGBA")
    bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
    ax.imshow(bg.convert("RGB")); ax.set_title(name, fontsize=15, y=-0.16)
plt.subplots_adjust(wspace=0.25, hspace=0.35)
save(fig, "h2_linh_kien.png")

# ---------------------------------------------------------------- 5. Flutter: một mã nguồn, hai nền tảng
fig, ax = canvas(10.6, 3.4)
box(ax, 0.1, 0.75, 2.9, 1.9, "Mã nguồn Flutter", "ngôn ngữ Dart\n(thư mục lib/)", ec=BLUE, fc=BLUE_BG)
box(ax, 4.0, 1.85, 2.6, 1.15, "Ứng dụng Android", "tệp APK", ec=GREEN, fc=GREEN_BG, size=16)
box(ax, 4.0, 0.35, 2.6, 1.15, "Ứng dụng Web", "chạy trên trình duyệt", ec=GREEN, fc=GREEN_BG, size=16)
box(ax, 7.6, 0.75, 2.9, 1.9, "Máy chủ Flask", "REST API (JSON)\nWebSocket giọng nói", ec=ORANGE, fc=ORANGE_BG)
arrow(ax, 3.05, 1.9, 3.95, 2.4)
arrow(ax, 3.05, 1.5, 3.95, 0.95)
arrow(ax, 6.65, 2.4, 7.55, 1.9, style="<|-|>")
arrow(ax, 6.65, 0.95, 7.55, 1.5, style="<|-|>")
ax.text(3.5, 2.75, "biên dịch", ha="center", fontsize=13, color=GREY, style="italic")
ax.text(7.1, 2.75, "HTTPS", ha="center", fontsize=13, color=GREY, style="italic")
save(fig, "h2_flutter.png")

# ---------------------------------------------------------------- 6. Ảnh "Giới thiệu ..." ghép từ logo (anh/logo/)
LOGO_DIR = Path(__file__).resolve().parents[1] / "anh" / "logo"


def flat(im):
    im = im.convert("RGBA")
    bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
    bg = bg.convert("RGB")
    # cắt viền trắng
    from PIL import ImageChops
    diff = ImageChops.difference(bg, Image.new("RGB", bg.size, "white"))
    box_ = diff.getbbox()
    return bg.crop(box_) if box_ else bg


def lockup(name, parts, height=260, gap=110):
    """Đặt các logo/ảnh cạnh nhau, cùng chiều cao, nền trắng."""
    ims = []
    for f, h in parts:
        im = flat(Image.open(f))
        hh = int(height * h)
        ims.append(im.resize((max(1, int(im.width * hh / im.height)), hh), Image.LANCZOS))
    W = sum(i.width for i in ims) + gap * (len(ims) - 1) + 40
    H = max(i.height for i in ims) + 40
    out = Image.new("RGB", (W, H), "white")
    x = 20
    for i in ims:
        out.paste(i, (x, (H - i.height) // 2)); x += i.width + gap
    out.save(OUT / name)
    print("saved", OUT / name)


lockup("gt_esp32_arduino.png", [(LK / "esp32.png", 1.6), (LOGO_DIR / "arduino.png", 0.9)])
lockup("gt_mqtt.png", [(LOGO_DIR / "mqtt.png", 0.6)])
lockup("gt_python_flask.png", [(LOGO_DIR / "python.png", 0.75), (LOGO_DIR / "flask.png", 0.75)])
lockup("gt_mysql.png", [(LOGO_DIR / "mysql.png", 0.8)])
lockup("gt_tensorflow_keras.png", [(LOGO_DIR / "tensorflow.png", 0.9), (LOGO_DIR / "keras.png", 0.9)])
lockup("gt_flutter.png", [(LOGO_DIR / "flutter.png", 0.7)])
lockup("gt_osm.png", [(LOGO_DIR / "osm.png", 1.0)])
lockup("gt_gemini.png", [(LOGO_DIR / "gemini.png", 0.9)])
lockup("gt_telegram.png", [(LOGO_DIR / "telegram.png", 0.9)])
