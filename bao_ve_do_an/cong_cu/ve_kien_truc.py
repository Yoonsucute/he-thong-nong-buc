# -*- coding: utf-8 -*-
"""Vẽ sơ đồ kiến trúc bốn lớp của hệ thống HeatWatch (Hình 2.1 của báo cáo).

Chạy: python ve_kien_truc.py <thư mục ra>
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
PURPLE, PURPLE_BG = "#5B2C6F", "#EDE3F2"
GREY = "#404040"

W, H = 11.0, 11.2
fig, ax = plt.subplots(figsize=(W, H), dpi=200)
ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")


def band(y, h, label, ec):
    ax.add_patch(FancyBboxPatch((0.05, y), W - 0.1, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                ec=ec, fc="white", lw=1.6, ls="--"))
    ax.text(0.22, y + h - 0.12, label, ha="left", va="top", fontsize=15, weight="bold", color=ec)


def box(x, y, w, h, title, sub, ec, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1", ec=ec, fc=fc, lw=1.6))
    ax.text(x + w / 2, y + h * 0.68, title, ha="center", va="center", fontsize=14, weight="bold", color=ec)
    ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center", fontsize=11.5, color="#222222", linespacing=1.2)


def arrow(x1, y1, x2, y2, text="", both=False, dx=0.12):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="<|-|>" if both else "-|>", mutation_scale=16,
                                 lw=1.6, color=GREY))
    if text:
        ax.text(x1 + dx, (y1 + y2) / 2, text, ha="left", va="center", fontsize=11.5, color=GREY, style="italic")


# Lớp 4: ứng dụng người dùng (trên cùng)
band(9.05, 2.1, "Lớp 4 – Ứng dụng người dùng", PURPLE)
box(0.35, 9.15, 2.45, 1.4, "Website công khai", "bản đồ trạm, số đo,\ndự báo 5 giờ", PURPLE, PURPLE_BG)
box(3.0, 9.15, 2.45, 1.4, "Ứng dụng Flutter", "Android và Web: cảnh báo,\ntìm đường, trợ lý", PURPLE, PURPLE_BG)
box(5.65, 9.15, 2.45, 1.4, "Trang quản trị", "trạm, người dùng,\nlịch sử, mô hình", PURPLE, PURPLE_BG)
box(8.3, 9.15, 2.45, 1.4, "Bot Telegram", "tin cảnh báo,\ntạm tắt 2 giờ", PURPLE, PURPLE_BG)

# Lớp 3: máy chủ và AI
band(4.1, 4.3, "Lớp 3 – Máy chủ và trí tuệ nhân tạo", GREEN)
box(0.35, 6.4, 10.4, 1.35, "Máy chủ Flask",
    "REST API, nhận bản tin MQTT, tính và phân loại chỉ số nóng bức, gửi cảnh báo, quản lý tài khoản",
    GREEN, GREEN_BG)
box(1.55, 4.25, 2.9, 1.45, "MySQL iot_db", "7 bảng: số đo, trạm, tài khoản,\nphiên, liên kết cảnh báo",
    GREEN, GREEN_BG)
box(4.65, 4.25, 2.6, 1.45, "Mô hình LSTM", "chuỗi 12 giờ gần nhất\n→ dự báo 5 giờ tới", GREEN, GREEN_BG)
box(7.45, 4.25, 3.3, 1.45, "Dịch vụ bên ngoài", "Valhalla, Nominatim (OSM),\nGemini API, Telegram Bot API",
    GREEN, GREEN_BG)
for x in (3.0, 5.95, 9.1):
    arrow(x, 5.72, x, 6.38, both=True)
for x in (1.575, 4.225, 6.875, 9.525):
    arrow(x, 8.4 + 0.0, x, 9.13, both=True) if False else arrow(x, 7.77, x, 9.13, both=True)
ax.text(1.7, 8.75, "REST API", ha="left", va="center", fontsize=11.5, color=GREY, style="italic",
        bbox=dict(fc="white", ec="none", pad=1))

# Lớp 2: truyền thông
band(2.15, 1.55, "Lớp 2 – Truyền thông", ORANGE)
box(0.35, 2.25, 7.1, 1.0, "MQTT broker (broker.emqx.io, cổng 1883)", "chủ đề iot/heatindex/tien01/data, bản tin JSON",
    ORANGE, ORANGE_BG)
arrow(0.9, 3.27, 0.9, 6.38, "")
ax.text(1.0, 3.75, "paho-mqtt\n(subscribe)", ha="left", va="center", fontsize=11.5, color=GREY, style="italic",
        bbox=dict(fc="white", ec="none", pad=1))

# Lớp 1: thiết bị đo
band(0.05, 1.75, "Lớp 1 – Thiết bị đo", BLUE)
box(0.9, 0.15, 3.4, 1.15, "Trạm thật ESP32_01", "SHT31, GPS, mưa, bụi,\nOLED, 4G A7680C", BLUE, BLUE_BG)
box(7.3, 0.15, 3.4, 1.15, "Trạm mô phỏng ESP32_11 – 18", "máy chủ sinh số liệu,\ngắn nhãn “Trạm mô phỏng”", BLUE,
    BLUE_BG)
arrow(2.6, 1.32, 2.6, 2.23, "")
ax.text(2.7, 1.62, "4G, mỗi 10 giây (publish)", ha="left", va="center", fontsize=11.5, color=GREY, style="italic",
        bbox=dict(fc="white", ec="none", pad=1))

fig.savefig(OUT / "h2_kien_truc.png", bbox_inches="tight", pad_inches=0.06, facecolor="white")
print("saved", OUT / "h2_kien_truc.png")
