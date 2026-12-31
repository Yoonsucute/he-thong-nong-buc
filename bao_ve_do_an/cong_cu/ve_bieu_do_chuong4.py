"""Vẽ 3 biểu đồ cho Chương 4 của báo cáo (cỡ chữ đủ đọc khi in rộng 15,5 cm).

Dữ liệu: ket_qua_bo_sung.json (sinh bởi danh_gia_bo_sung.py) và ket_qua_danh_gia.json (chuỗi dự báo +1 giờ).
Chạy: python bao_ve_do_an/cong_cu/ve_bieu_do_chuong4.py
Ảnh ra: bao_ve_do_an/bieu_do/b4_*.png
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
OUT = os.path.join(os.path.dirname(HERE), "bieu_do")
os.makedirs(OUT, exist_ok=True)

NAVY, BLUE, TEAL, ORANGE, GREY = "#0D2545", "#0F5696", "#2A9D8F", "#EA620E", "#8C99AA"
plt.rcParams.update({
    "font.family": "Arial", "font.size": 13, "axes.titlesize": 14, "axes.titleweight": "bold",
    "axes.titlecolor": NAVY, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#E6ECF3", "axes.axisbelow": True, "legend.frameon": False, "axes.edgecolor": "#B8C4D3",
})
B = json.load(open(os.path.join(HERE, "ket_qua_bo_sung.json"), encoding="utf-8"))["full"]
S = json.load(open(os.path.join(HERE, "ket_qua_danh_gia.json"), encoding="utf-8"))["series"]
M = [("lstm_ft", "LSTM tinh chỉnh", ORANGE), ("lstm_pre", "LSTM chưa tinh chỉnh", BLUE),
     ("persistence", "Persistence", GREY), ("seasonal24", "Cùng giờ hôm trước", TEAL)]


def vn(x, d=2):
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", p)


# 1. MAE, RMSE và R² của bốn phương pháp
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 4.3), gridspec_kw={"width_ratios": [1.7, 1]})
x = np.arange(2); w = 0.2
for i, (k, name, c) in enumerate(M):
    o = B[k]["overall"]
    bars = a1.bar(x + (i - 1.5) * w, [o["mae"], o["rmse"]], w, color=c, label=name)
    for b in bars:
        a1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.05, vn(b.get_height()), ha="center",
                va="bottom", fontsize=10.5)
a1.set_xticks(x, ["MAE (°C)", "RMSE (°C)"]); a1.set_ylim(0, 4.6)
a1.set_title("Sai số (thấp hơn là tốt hơn)", loc="left")
r2 = [B[k]["overall"]["r2"] for k, _, _ in M]
bars = a2.bar(range(4), r2, 0.62, color=[c for _, _, c in M])
for b in bars:
    a2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.012, vn(b.get_height()), ha="center",
            va="bottom", fontsize=11)
a2.set_xticks(range(4), ["LSTM\ntinh chỉnh", "LSTM chưa\ntinh chỉnh", "Persis-\ntence", "Cùng giờ\nhôm trước"],
              fontsize=11)
a2.set_ylim(0, 0.75); a2.set_title("Hệ số R² (cao hơn là tốt hơn)", loc="left")
fig.legend(*a1.get_legend_handles_labels(), loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.06), fontsize=12)
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "b4_so_sanh_phuong_phap.png")

# 2. MAE theo từng mốc dự báo
fig, ax = plt.subplots(figsize=(9.6, 4.2))
hs = np.arange(1, 6)
for k, name, c in M:
    v = [h["mae"] for h in B[k]["per_h"]]
    ax.plot(hs, v, marker="o", lw=2.6 if k == "lstm_ft" else 2.0, color=c, label=name,
            ls="--" if k in ("persistence", "lstm_pre") else "-")
    if k in ("lstm_ft", "seasonal24"):
        for h, y in zip(hs, v):
            up = (k == "lstm_ft") == (h >= 3)  # nhãn của đường nằm trên thì đặt phía trên, tránh chồng nhau
            ax.annotate(vn(y), (h, y), textcoords="offset points", xytext=(0, 9 if up else -19),
                        ha="center", fontsize=11, color=c, fontweight="bold")
ax.set_xticks(hs, [f"+{h} giờ" for h in hs]); ax.set_ylabel("MAE (°C)"); ax.set_ylim(0, 4.6)
ax.set_title("Sai số tuyệt đối trung bình theo mốc dự báo", loc="left")
ax.legend(loc="upper left", ncol=2, fontsize=12)
fig.tight_layout()
save(fig, "b4_mae_theo_moc.png")

# 3. Dự báo +1 giờ so với thực tế
t = pd.to_datetime(S["time"])
fig, ax = plt.subplots(figsize=(9.6, 4.0))
ax.plot(t, S["actual_h1"], color=NAVY, lw=2.0, label="Thực tế")
ax.plot(t, S["finetuned_h1"], color=ORANGE, lw=1.8, label="LSTM tinh chỉnh (+1 giờ)")
ax.plot(t, S["persistence_h1"], color=GREY, lw=1.1, ls="--", label="Persistence (+1 giờ)")
ax.set_ylabel("Chỉ số nóng bức (°C)")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
ax.set_title("Tập kiểm tra Phú Hòa, 213 giờ (21/11 – 30/11/2026)", loc="left")
ax.legend(loc="upper center", ncol=3, fontsize=11.5, bbox_to_anchor=(0.5, -0.12))
fig.tight_layout()
save(fig, "b4_du_bao_vs_thuc_te.png")
