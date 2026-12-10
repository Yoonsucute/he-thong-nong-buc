"""Vẽ biểu đồ thực nghiệm (matplotlib) từ ket_qua_danh_gia.json và backend/ml/evaluation_metrics*.json.

Chạy sau danh_gia_lai.py:  python bao_ve_do_an/cong_cu/ve_bieu_do.py
Ảnh ra: bao_ve_do_an/bieu_do/*.png (200 dpi).
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(os.path.dirname(HERE), "bieu_do")
os.makedirs(OUT, exist_ok=True)

NAVY, BLUE, TEAL, ORANGE = "#0D2545", "#0F5696", "#176B87", "#EA620E"
GREY, LIGHT, INK, MUTED = "#9AA7B8", "#DCE6F2", "#1B2A3F", "#5B6B80"

plt.rcParams.update({
    "font.family": "Arial", "font.size": 12, "axes.edgecolor": "#B8C4D3", "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.titleweight": "bold", "axes.titlesize": 13,
    "axes.titlecolor": NAVY, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#E6ECF3", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 100,
})

R = json.load(open(os.path.join(HERE, "ket_qua_danh_gia.json"), encoding="utf-8"))
PRE_BASE = json.load(open(os.path.join(ROOT, "backend", "ml", "evaluation_metrics_pretrained.json"), encoding="utf-8"))
MODELS = [("persistence", "Persistence\n($\\hat{y} = y_t$)", GREY), ("pretrained", "LSTM chưa\nFine-tune", BLUE),
          ("finetuned", "LSTM sau\nFine-tune", ORANGE)]
H = ["+1h", "+2h", "+3h", "+4h", "+5h"]


def vn(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", path)


def label_bars(ax, bars, fmt, pad=0.04, color=INK, size=11):
    top = ax.get_ylim()[1]
    for b in bars:
        v = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, v + top * pad * 0.5, fmt(v), ha="center", va="bottom",
                fontsize=size, color=color, fontweight="bold")


# 1. So sánh tổng thể 3 mô hình: MAE, RMSE (°C) và R².
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.6), gridspec_kw={"width_ratios": [1.6, 1]})
x = np.arange(2)
w = 0.26
for i, (key, name, col) in enumerate(MODELS):
    o = R[key]["overall"]
    bars = a1.bar(x + (i - 1) * w, [o["mae"], o["rmse"]], w, color=col, label=name.replace("\n", " "))
    a1.set_ylim(0, 4.6)
    label_bars(a1, bars, lambda v: vn(v))
a1.set_xticks(x, ["MAE (°C)", "RMSE (°C)"])
a1.set_title("Sai số trên tập test Phú Hòa (thấp hơn là tốt hơn)", loc="left")
a1.legend(loc="upper left", ncol=3, fontsize=11)
r2 = [R[k]["overall"]["r2"] for k, _, _ in MODELS]
bars = a2.bar(range(3), r2, 0.55, color=[c for _, _, c in MODELS])
a2.set_ylim(0, 0.8)
label_bars(a2, bars, lambda v: vn(v, 4))
a2.set_xticks(range(3), [n for _, n, _ in MODELS], fontsize=11)
a2.set_title("Hệ số xác định R² (cao hơn là tốt hơn)", loc="left")
fig.tight_layout()
save(fig, "c1_so_sanh_3_mo_hinh.png")

# 2. Theo mốc dự báo: sai số (MAE, RMSE) và tỷ lệ đạt ngưỡng.
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.6))
hx = np.arange(1, 6)
ft = R["finetuned"]["per_horizon"]
pre = R["pretrained"]["per_horizon"]
a1.plot(hx, [h["mae"] for h in ft], "-o", color=ORANGE, lw=2.6, ms=7, label="MAE sau Fine-tune")
a1.plot(hx, [h["rmse"] for h in ft], "-s", color=NAVY, lw=2.6, ms=7, label="RMSE sau Fine-tune")
a1.plot(hx, [h["mae"] for h in pre], "--o", color=ORANGE, alpha=0.45, lw=1.8, ms=5, label="MAE trước Fine-tune")
a1.plot(hx, [h["rmse"] for h in pre], "--s", color=NAVY, alpha=0.45, lw=1.8, ms=5, label="RMSE trước Fine-tune")
for h, v in zip(hx, [h["mae"] for h in ft]):
    a1.annotate(vn(v), (h, v), textcoords="offset points", xytext=(0, -18), ha="center", fontsize=10,
                color=ORANGE, fontweight="bold")
a1.set_xticks(hx, H)
a1.set_ylim(0, 5)
a1.set_ylabel("°C")
a1.set_title("Sai số tăng dần theo chân trời dự báo", loc="left")
a1.legend(fontsize=10, loc="upper left", ncol=2)
w = 0.36
b1 = a2.bar(hx - w / 2, [h["pct_1"] for h in ft], w, color=TEAL, label="|sai số| ≤ 1 °C")
b2 = a2.bar(hx + w / 2, [h["pct_2"] for h in ft], w, color=ORANGE, label="|sai số| ≤ 2 °C")
a2.set_ylim(0, 100)
label_bars(a2, b1, lambda v: vn(v, 1), size=10)
label_bars(a2, b2, lambda v: vn(v, 1), size=10)
a2.set_xticks(hx, H)
a2.set_ylabel("% điểm dự báo")
a2.set_title("Tỷ lệ dự báo đạt ngưỡng (LSTM sau Fine-tune)", loc="left")
a2.legend(fontsize=10, loc="upper right")
fig.tight_layout()
save(fig, "c2_theo_moc_du_bao.png")

# 3. Đường dự báo +1h so với thực tế trên toàn bộ tập test.
s = R["series"]
t = pd.to_datetime(s["time"])
fig, ax = plt.subplots(figsize=(12.5, 4.2))
ax.plot(t, s["actual_h1"], color=NAVY, lw=2.2, label="Thực tế")
ax.plot(t, s["finetuned_h1"], color=ORANGE, lw=2.0, label="LSTM sau Fine-tune (+1h)")
ax.plot(t, s["persistence_h1"], color=GREY, lw=1.2, ls="--", label="Persistence (+1h)")
ax.set_ylabel("Chỉ số nóng bức (°C)")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
ax.set_title("Dự báo +1 giờ so với thực tế, tập test Phú Hòa (213 giờ, 21–30/11/2026)", loc="left")
ax.legend(loc="upper right", ncol=3, fontsize=11)
fig.tight_layout()
save(fig, "c3_du_bao_vs_thuc_te.png")

# 4. Mô hình nền: chất lượng trên tập nền và khi áp sang Phú Hòa (chưa tinh chỉnh).
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.6))
base = PRE_BASE["metrics"]["per_horizon"]
b1 = a1.bar(hx - w / 2, [h["mae"] for h in base], w, color=BLUE, label="MAE")
b2 = a1.bar(hx + w / 2, [h["rmse"] for h in base], w, color=NAVY, label="RMSE")
a1.set_ylim(0, 2.2)
label_bars(a1, b1, lambda v: vn(v), size=10)
label_bars(a1, b2, lambda v: vn(v), size=10)
a1.set_xticks(hx, H)
a1.set_ylabel("°C")
a1.set_title("Pre-train trên tập nền (55.217 mẫu test)", loc="left")
a1.legend(fontsize=10, loc="upper left")
a2.axhline(0, color="#B8C4D3", lw=1)
a2.plot(hx, [h["r2"] for h in base], "-o", color=BLUE, lw=2.6, ms=7, label="Tập nền (55.217 mẫu)")
a2.plot(hx, [h["r2"] for h in pre], "-o", color=GREY, lw=2.6, ms=7, label="Phú Hòa, chưa Fine-tune")
a2.plot(hx, [h["r2"] for h in ft], "-o", color=ORANGE, lw=2.6, ms=7, label="Phú Hòa, sau Fine-tune")
for h, v in zip(hx, [h["r2"] for h in pre]):
    a2.annotate(vn(v), (h, v), textcoords="offset points", xytext=(0, -17), ha="center", fontsize=10, color=MUTED)
a2.set_xticks(hx, H)
a2.set_ylim(-0.45, 1.05)
a2.set_ylabel("R²")
a2.set_title("R² theo mốc: lệch miền dữ liệu khi chưa tinh chỉnh", loc="left")
a2.legend(fontsize=10, loc="lower left")
fig.tight_layout()
save(fig, "c4_mo_hinh_nen.png")

# 5. Phân bố |sai số| của 1.065 điểm dự báo, so với ngưỡng 1 / 1,5 / 2 °C.
fig, ax = plt.subplots(figsize=(7.2, 4.6))
bins = np.arange(0, 10.5, 0.5)
for key, name, col in (("persistence", "Persistence", GREY), ("finetuned", "LSTM sau Fine-tune", ORANGE)):
    e = np.abs(np.asarray(R["errors"][key])).ravel()
    ax.hist(e, bins=bins, color=col, alpha=0.75 if key == "finetuned" else 0.55, label=name,
            edgecolor="white", linewidth=0.6)
for eps, ls in ((1.0, "-"), (1.5, "--"), (2.0, ":")):
    ax.axvline(eps, color=NAVY, ls=ls, lw=1.6)
    ax.text(eps + 0.08, ax.get_ylim()[1] * 0.93, f"ε = {vn(eps, 1)} °C", color=NAVY, fontsize=10, fontweight="bold")
ax.set_xlabel("|yᵢ − ŷᵢ| (°C)")
ax.set_ylabel("Số điểm dự báo")
ax.set_title("Phân bố sai số tuyệt đối (1.065 điểm)", loc="left")
ax.legend(loc="center right", fontsize=11)
fig.tight_layout()
save(fig, "c5_phan_bo_sai_so.png")

# 6. Bản nhỏ cho slide 20: MAE (đường, khung trên) + tỷ lệ đạt ngưỡng (cột, khung dưới) theo mốc.
fig, (axm, ax) = plt.subplots(2, 1, figsize=(7.0, 3.4), sharex=True, gridspec_kw={"height_ratios": [1, 2.4]})
maes = [h["mae"] for h in ft]
axm.plot(hx, maes, "-o", color=NAVY, lw=2.2, ms=6)
for xx, v in zip(hx, maes):
    axm.text(xx, v + 0.22, vn(v, 2) + " °C", ha="center", va="bottom", fontsize=9.5, color=NAVY, fontweight="bold")
axm.set_ylim(0.6, 3.4)
axm.set_yticks([1, 2, 3])
axm.set_ylabel("MAE (°C)", fontsize=9.5)
axm.set_title("MAE và tỷ lệ đạt ngưỡng theo mốc dự báo", loc="left", fontsize=12)
w = 0.36
b1 = ax.bar(hx - w / 2, [h["pct_1"] for h in ft], w, color=TEAL, label="|sai số| ≤ 1 °C")
b2 = ax.bar(hx + w / 2, [h["pct_2"] for h in ft], w, color=ORANGE, label="|sai số| ≤ 2 °C")
ax.set_ylim(0, 112)
ax.set_yticks(range(0, 101, 20))
label_bars(ax, b1, lambda v: vn(v, 1), size=9.5)
label_bars(ax, b2, lambda v: vn(v, 1), size=9.5)
ax.set_xticks(hx, H)
ax.set_ylabel("% điểm dự báo", fontsize=9.5)
ax.legend(loc="upper right", ncol=2, fontsize=9.5, frameon=False)
fig.tight_layout(h_pad=0.4)
save(fig, "c6_nguong_va_mae_theo_moc.png")

# 7. Bản nhỏ cho slide 20: dự báo +1h so với thực tế.
fig, ax = plt.subplots(figsize=(7.0, 3.4))
ax.plot(t, s["actual_h1"], color=NAVY, lw=1.8, label="Thực tế")
ax.plot(t, s["finetuned_h1"], color=ORANGE, lw=1.6, label="LSTM +1h")
ax.plot(t, s["persistence_h1"], color=GREY, lw=1.0, ls="--", label="Persistence")
ax.set_ylabel("Heat Index (°C)")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.xaxis.set_major_locator(mdates.DayLocator(interval=2))
ax.set_title("Dự báo +1 giờ so với thực tế (213 giờ test)", loc="left", fontsize=12)
ax.legend(loc="upper right", ncol=3, fontsize=10)
fig.tight_layout()
save(fig, "c7_du_bao_vs_thuc_te_nho.png")
