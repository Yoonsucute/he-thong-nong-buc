"""Vẽ bảng chỉ số nóng bức (Rothfusz) cho slide Đặt vấn đề, tô màu theo thang 5 mức của HeatWatch."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

plt.rcParams["font.family"] = "Arial"

def hi(tc, rh):
    t = tc * 9 / 5 + 32
    r = rh
    h = (-42.379 + 2.04901523 * t + 10.14333127 * r - .22475541 * t * r - 6.83783e-3 * t * t
         - 5.481717e-2 * r * r + 1.22874e-3 * t * t * r + 8.5282e-4 * t * r * r - 1.99e-6 * t * t * r * r)
    return (h - 32) * 5 / 9

LEVELS = [(None, "An toàn", "#0D9488"), (27, "Thận trọng", "#CA8A04"), (32, "Rất thận trọng", "#EA580C"),
          (41, "Nguy hiểm", "#DC2626"), (54, "Cực kỳ nguy hiểm", "#9F1239")]

def color(v):
    c = LEVELS[0][2]
    for start, _, col in LEVELS[1:]:
        if v >= start:
            c = col
    return c

temps = [30, 32, 34, 36]
rhs = [50, 60, 70, 80]
fig = plt.figure(figsize=(5.6, 3.3), dpi=220)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 5.6); ax.set_ylim(0, 3.3); ax.axis("off")
x0, y0, cw, ch, hw = 1.25, 2.55, 1.05, 0.46, 1.25
ax.text(0.05, 3.05, "Chỉ số nóng bức (°C) theo công thức Rothfusz", fontsize=11, fontweight="bold", color="#1B2638",
        va="center")
ax.text(0.05 + hw / 2 - 0.05, y0 + ch / 2 - 0.02, "Nhiệt độ", fontsize=9, color="#5F6B7A", ha="center", va="center")
for j, rh in enumerate(rhs):
    ax.text(x0 + j * cw + cw / 2, y0 + ch / 2 - 0.02, f"Độ ẩm {rh}%", fontsize=9, color="#5F6B7A", ha="center",
            va="center")
for i, t in enumerate(temps):
    y = y0 - (i + 1) * ch
    ax.text(0.05 + hw / 2 - 0.05, y + ch / 2, f"{t} °C", fontsize=10.5, fontweight="bold", color="#1B2638",
            ha="center", va="center")
    for j, rh in enumerate(rhs):
        v = hi(t, rh)
        ax.add_patch(Rectangle((x0 + j * cw + 0.03, y + 0.03), cw - 0.06, ch - 0.06, color=color(v), lw=0))
        ax.text(x0 + j * cw + cw / 2, y + ch / 2, f"{v:.1f}".replace(".", ","), fontsize=11, fontweight="bold",
                color="white", ha="center", va="center")
ly = 0.5
lx = 0.05
for start, name, col in LEVELS:
    ax.add_patch(Rectangle((lx, ly - 0.07), 0.16, 0.14, color=col, lw=0))
    ax.text(lx + 0.21, ly, name, fontsize=8, color="#1B2638", va="center")
    lx += 0.21 + len(name) * 0.062 + 0.16
fig.savefig(sys.argv[1], dpi=220, facecolor="white")
print("saved", sys.argv[1])
