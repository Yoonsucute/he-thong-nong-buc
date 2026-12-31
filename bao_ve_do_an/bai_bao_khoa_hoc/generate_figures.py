# -*- coding: utf-8 -*-
"""Generate publication-quality figures for the HeatWatch scientific paper."""
import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

OUT_DIR = os.path.join(
    os.getcwd(), "he_thong_nong_buc", "bao_ve_do_an", "bai_bao_khoa_hoc", "figures"
)
os.makedirs(OUT_DIR, exist_ok=True)

# Global academic typography
plt.rcParams["font.family"] = "DejaVu Serif"
plt.rcParams["axes.edgecolor"] = "#333333"
plt.rcParams["axes.linewidth"] = 0.8


def draw_box(ax, x, y, w, h, title, subtitle="", facecolor="#FFFFFF", edgecolor="#333333",
             lw=1.0, title_size=8.5, sub_size=7.2, bold=True, radius=0.015):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.008,rounding_size={radius}",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=lw, zorder=3
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(
            x + w / 2, y + h * 0.63, title,
            ha="center", va="center", fontsize=title_size,
            fontweight="bold" if bold else "normal", color="#111111", zorder=4
        )
        ax.text(
            x + w / 2, y + h * 0.28, subtitle,
            ha="center", va="center", fontsize=sub_size,
            color="#444444", zorder=4, linespacing=1.2
        )
    else:
        ax.text(
            x + w / 2, y + h / 2, title,
            ha="center", va="center", fontsize=title_size,
            fontweight="bold" if bold else "normal", color="#111111", zorder=4
        )


def draw_arrow(ax, x1, y1, x2, y2, label="", label_offset=(0, 0.025), style="->",
               rad=0.0, ls="-", color="#222222", lw=1.0):
    arrow = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=5,head_width=3",
        connectionstyle=f"arc3,rad={rad}",
        color=color, linewidth=lw, linestyle=ls, zorder=5
    )
    ax.add_patch(arrow)
    if label:
        mx = (x1 + x2) / 2 + label_offset[0]
        my = (y1 + y2) / 2 + label_offset[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=7.0,
                style="italic", color="#333333", zorder=6)


def make_fig1():
    """Hình 1: Kiến trúc tổng thể hệ thống HeatWatch (2 luồng giống mẫu bài báo)."""
    fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Panel (a) background
    panel_a = FancyBboxPatch(
        (0.015, 0.56), 0.97, 0.41,
        boxstyle="round,pad=0.005,rounding_size=0.02",
        facecolor="#F7F8FA", edgecolor="#CCCCCC", linewidth=0.9, zorder=1
    )
    ax.add_patch(panel_a)
    ax.text(
        0.032, 0.935,
        "(a) Luồng thu thập dữ liệu đo thực tế tại chỗ — chu kỳ 10 giây/lần",
        fontsize=9.0, fontweight="bold", color="#1A1A1A", ha="left", va="center", zorder=4
    )

    # Panel (a) boxes
    draw_box(ax, 0.035, 0.62, 0.21, 0.25,
             "Trạm IoT ESP32",
             "SHT31 (Nhiệt, Ẩm)\nGPS ATGM336H, Mưa, Bụi\nTính Heat Index tại mạch",
             facecolor="#FFFFFF", edgecolor="#2C3E50", lw=1.1)
    draw_box(ax, 0.29, 0.62, 0.19, 0.25,
             "Truyền 4G & MQTT",
             "Module SIM A7680C\nGói JSON qua LTE\nChu kỳ 10 giây",
             facecolor="#FFFFFF", edgecolor="#2C3E50", lw=1.1)
    draw_box(ax, 0.525, 0.62, 0.20, 0.25,
             "Tiền xử lý Máy chủ",
             "Flask + paho-mqtt\nKiểm tra ngưỡng vật lý\nLọc lỗi phần cứng",
             facecolor="#FFFFFF", edgecolor="#2C3E50", lw=1.1)
    draw_box(ax, 0.77, 0.62, 0.195, 0.25,
             "CSDL MySQL",
             "Lưu bản ghi thô &\ngom trung bình 1 giờ\n(90 ngày = 2.160 giờ)",
             facecolor="#E8EEF5", edgecolor="#2C3E50", lw=1.2)

    draw_arrow(ax, 0.245, 0.745, 0.29, 0.745)
    draw_arrow(ax, 0.48, 0.745, 0.525, 0.745)
    draw_arrow(ax, 0.725, 0.745, 0.77, 0.745)

    # Panel (b) background
    panel_b = FancyBboxPatch(
        (0.015, 0.03), 0.97, 0.48,
        boxstyle="round,pad=0.005,rounding_size=0.02",
        facecolor="#F7F8FA", edgecolor="#CCCCCC", linewidth=0.9, zorder=1
    )
    ax.add_patch(panel_b)
    ax.text(
        0.16, 0.475,
        "(b) Luồng dự báo ngắn hạn 5 giờ bằng LSTM học chuyển giao & cảnh báo đa kênh",
        fontsize=9.0, fontweight="bold", color="#1A1A1A", ha="left", va="center", zorder=4
    )

    # Panel (b) boxes
    draw_box(ax, 0.035, 0.12, 0.185, 0.25,
             "Chuỗi giờ liên tục",
             "Cửa sổ 12 giờ gần nhất\nNội suy tối đa ≤ 2 giờ\nChuẩn hóa Min-Max",
             facecolor="#FFFFFF", edgecolor="#2C3E50", lw=1.1)
    draw_box(ax, 0.26, 0.12, 0.225, 0.25,
             "LSTM Học chuyển giao",
             "Nền: 279.660 giờ khí tượng\nTinh chỉnh: 90 ngày (2.160 giờ)\nLSTM 64→32→Dense 16→5",
             facecolor="#E8EEF5", edgecolor="#2C3E50", lw=1.2)
    draw_box(ax, 0.525, 0.12, 0.175, 0.25,
             "Dự báo & Phân mức",
             "5 mốc +1h đến +5h\nThang NOAA 5 mức\n(27 / 32 / 41 / 54 °C)",
             facecolor="#FFFFFF", edgecolor="#2C3E50", lw=1.1)

    # Right outputs (stacked)
    draw_box(ax, 0.775, 0.275, 0.19, 0.135,
             "Web & Ứng dụng Flutter",
             "Bản đồ nhiệt, SSE trực tiếp,\ntìm đường tránh nóng, trợ lý AI",
             facecolor="#FFFFFF", edgecolor="#2C3E50", lw=1.0, title_size=8.0, sub_size=6.8)
    draw_box(ax, 0.775, 0.075, 0.19, 0.135,
             "Cảnh báo Telegram",
             "Gửi tự động khi HI ≥ 41 °C\nTối đa 1 tin / 30 phút / trạm",
             facecolor="#F2F2F2", edgecolor="#2C3E50", lw=1.0, title_size=8.0, sub_size=6.8)

    draw_arrow(ax, 0.22, 0.245, 0.26, 0.245)
    draw_arrow(ax, 0.485, 0.245, 0.525, 0.245)
    draw_arrow(ax, 0.70, 0.285, 0.775, 0.34, label="cập nhật", label_offset=(0.004, 0.044))
    draw_arrow(ax, 0.70, 0.205, 0.775, 0.14, label="vượt ngưỡng", label_offset=(0.015, -0.056))

    # Clean orthogonal dashed connector between Panel (a) MySQL and Panel (b) Chuỗi giờ liên tục
    ax.plot([0.867, 0.867, 0.127, 0.127], [0.62, 0.535, 0.535, 0.39],
            color="#555555", linewidth=0.95, linestyle="--", zorder=2)
    draw_arrow(ax, 0.127, 0.405, 0.127, 0.372, color="#555555", lw=0.95)
    ax.text(0.50, 0.535, "truy xuất chuỗi 12 giờ gần nhất & cập nhật tinh chỉnh định kỳ",
            ha="center", va="center", fontsize=7.2, style="italic", color="#444444",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#DDDDDD", lw=0.6),
            zorder=6)

    plt.tight_layout(pad=0.2)
    path = os.path.join(OUT_DIR, "fig1_kien_truc_heatwatch.png")
    plt.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved:", path)


def make_fig2():
    """Hình 2: So sánh hiệu năng MAE, RMSE và R² giữa 4 cấu hình trên tập kiểm thử."""
    configs = [
        "C1\nPersistence",
        "C2\nChu kỳ 24h",
        "C3\nLSTM nền\n(Zero-shot)",
        "C4\nLSTM tinh chỉnh\n(Đề xuất)"
    ]
    mae = [2.82, 1.90, 2.69, 1.90]
    rmse = [3.86, 2.69, 3.54, 2.52]
    r2 = [0.09, 0.56, 0.24, 0.61]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.0), dpi=300,
                                   gridspec_kw={"width_ratios": [1.35, 1.0]})

    x = np.arange(len(configs))
    w = 0.34

    # Left: MAE & RMSE
    b1 = ax1.bar(x - w / 2, mae, w, label="MAE (°C)", color="#B0BEC5", edgecolor="#222222", linewidth=0.8, hatch="///")
    b2 = ax1.bar(x + w / 2, rmse, w, label="RMSE (°C)", color="#37474F", edgecolor="#222222", linewidth=0.8)

    for bar in b1:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.08, f"{h:.2f}".replace(".", ","),
                 ha="center", va="bottom", fontsize=8.0, color="#111111")
    for bar in b2:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.08, f"{h:.2f}".replace(".", ","),
                 ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#111111")

    ax1.set_xticks(x)
    ax1.set_xticklabels(configs, fontsize=8.2)
    ax1.set_ylabel("Sai số (°C) — thấp hơn là tốt hơn", fontsize=8.8)
    ax1.set_title("(a) Sai số MAE và RMSE tổng thể 5 giờ", fontsize=9.2, fontweight="bold", pad=8)
    ax1.set_ylim(0, 4.45)
    ax1.grid(axis="y", linestyle="--", alpha=0.45, color="#888888")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(frameon=False, fontsize=8.2, loc="upper right")

    # Right: R²
    colors_r2 = ["#CFD8DC", "#90A4AE", "#B0BEC5", "#263238"]
    b3 = ax2.bar(x, r2, 0.52, color=colors_r2, edgecolor="#222222", linewidth=0.8)
    for bar in b3:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.02, f"{h:.2f}".replace(".", ","),
                 ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#111111")

    ax2.set_xticks(x)
    ax2.set_xticklabels(configs, fontsize=8.2)
    ax2.set_ylabel("Hệ số xác định R² — cao hơn là tốt hơn", fontsize=8.8)
    ax2.set_title("(b) Hệ số xác định R² tổng thể 5 giờ", fontsize=9.2, fontweight="bold", pad=8)
    ax2.set_ylim(0, 0.78)
    ax2.grid(axis="y", linestyle="--", alpha=0.45, color="#888888")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(w_pad=2.0)
    path = os.path.join(OUT_DIR, "fig2_so_sanh_cau_hinh.png")
    plt.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved:", path)


def make_fig3():
    """Hình 3: Biến thiên MAE và R² theo mốc dự báo (+1h..+5h) của 4 cấu hình."""
    horizons = ["+1h", "+2h", "+3h", "+4h", "+5h"]
    xh = np.arange(1, 6)

    mae_c1 = [1.31, 2.17, 2.91, 3.56, 4.15]
    mae_c2 = [1.91, 1.90, 1.89, 1.89, 1.89]
    mae_c3 = [1.49, 2.21, 2.79, 3.29, 3.67]
    mae_c4 = [1.22, 1.72, 2.05, 2.17, 2.37]

    r2_c1 = [0.80, 0.48, 0.12, -0.26, -0.64]
    r2_c2 = [0.55, 0.56, 0.56, 0.57, 0.57]
    r2_c3 = [0.77, 0.51, 0.23, -0.04, -0.28]
    r2_c4 = [0.83, 0.69, 0.57, 0.52, 0.46]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.0), dpi=300)

    # Panel (a): MAE
    ax1.plot(xh, mae_c1, "o--", color="#78909C", lw=1.4, ms=5, label="C1 – Persistence")
    ax1.plot(xh, mae_c2, "s:", color="#546E7A", lw=1.5, ms=5, label="C2 – Chu kỳ 24h")
    ax1.plot(xh, mae_c3, "^-.", color="#455A64", lw=1.4, ms=5, label="C3 – LSTM nền")
    ax1.plot(xh, mae_c4, "D-", color="#111111", lw=2.1, ms=5.5, label="C4 – LSTM tinh chỉnh")
    for idx, (xi, yi) in enumerate(zip(xh, mae_c4)):
        dy = -13 if idx < 2 else 8
        ax1.annotate(f"{yi:.2f}".replace(".", ","), (xi, yi), textcoords="offset points",
                     xytext=(0, dy), ha="center", fontsize=7.8, fontweight="bold")
    ax1.set_xticks(xh)
    ax1.set_xticklabels(horizons, fontsize=8.5)
    ax1.set_xlabel("Mốc thời gian dự báo", fontsize=8.8)
    ax1.set_ylabel("MAE (°C)", fontsize=8.8)
    ax1.set_title("(a) Biến thiên MAE theo mốc dự báo", fontsize=9.2, fontweight="bold", pad=8)
    ax1.set_ylim(0.8, 4.55)
    ax1.grid(True, linestyle="--", alpha=0.45, color="#888888")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(frameon=False, fontsize=7.8, loc="upper left")

    # Panel (b): R²
    ax2.axhline(0, color="#999999", lw=0.9, ls="-")
    ax2.plot(xh, r2_c1, "o--", color="#78909C", lw=1.4, ms=5, label="C1 – Persistence")
    ax2.plot(xh, r2_c2, "s:", color="#546E7A", lw=1.5, ms=5, label="C2 – Chu kỳ 24h")
    ax2.plot(xh, r2_c3, "^-.", color="#455A64", lw=1.4, ms=5, label="C3 – LSTM nền")
    ax2.plot(xh, r2_c4, "D-", color="#111111", lw=2.1, ms=5.5, label="C4 – LSTM tinh chỉnh")
    for idx, (xi, yi) in enumerate(zip(xh, r2_c4)):
        dy = 7 if idx < 3 else -14
        ax2.annotate(f"{yi:.2f}".replace(".", ","), (xi, yi), textcoords="offset points",
                     xytext=(0, dy), ha="center", fontsize=7.8, fontweight="bold")
    ax2.set_xticks(xh)
    ax2.set_xticklabels(horizons, fontsize=8.5)
    ax2.set_xlabel("Mốc thời gian dự báo", fontsize=8.8)
    ax2.set_ylabel("Hệ số xác định R²", fontsize=8.8)
    ax2.set_title("(b) Biến thiên R² theo mốc dự báo", fontsize=9.2, fontweight="bold", pad=8)
    ax2.set_ylim(-0.80, 1.00)
    ax2.grid(True, linestyle="--", alpha=0.45, color="#888888")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(frameon=False, fontsize=7.8, loc="lower left")

    plt.tight_layout(w_pad=2.0)
    path = os.path.join(OUT_DIR, "fig3_theo_moc_du_bao.png")
    plt.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved:", path)


def make_fig4():
    """Hình 4: Đối chiếu chuỗi Heat Index thực đo và dự báo +1h của C4 trong 96 giờ."""
    data_path = os.path.join(
        os.getcwd(), "he_thong_nong_buc", "bao_ve_do_an", "cong_cu", "ket_qua_danh_gia.json"
    )
    with open(data_path, "r", encoding="utf-8") as f:
        d = json.load(f)
    actual = d["series"]["actual_h1"][:96]
    pred = d["series"]["finetuned_h1"][:96]
    hrs = np.arange(len(actual))

    fig, ax = plt.subplots(figsize=(10.2, 3.6), dpi=300)
    ax.axhspan(32, 41, color="#EFEFEF", alpha=0.7, zorder=0, label="Ngưỡng Rất thận trọng NOAA (32–41 °C)")
    ax.axhline(32, color="#777777", lw=0.8, ls="--", zorder=1)
    ax.plot(hrs, actual, color="#111111", lw=1.6, label="Giá trị đo thực tế (SHT31)", zorder=3)
    ax.plot(hrs, pred, color="#546E7A", lw=1.5, ls="--", label="Dự báo LSTM tinh chỉnh (+1h)", zorder=4)

    ax.set_xlabel("Thời gian quan trắc liên tục (giờ)", fontsize=8.8)
    ax.set_ylabel("Chỉ số nóng bức (°C)", fontsize=8.8)
    ax.set_xlim(0, 95)
    ax.set_ylim(23.5, 41.5)
    ax.set_xticks(np.arange(0, 97, 12))
    ax.grid(True, linestyle=":", alpha=0.5, color="#999999")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=8.2, loc="upper right", ncol=3)

    plt.tight_layout()
    path = os.path.join(OUT_DIR, "fig4_thuc_te_vs_du_bao.png")
    plt.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved:", path)


if __name__ == "__main__":
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
