"""Dựng công thức toán (matplotlib mathtext) thành PNG nền trong suốt cho slide.

Chạy: python bao_ve_do_an/cong_cu/ve_cong_thuc.py  -> bao_ve_do_an/cong_thuc/*.png + kich_thuoc.json
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cong_thuc")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"mathtext.fontset": "cm", "font.family": "serif"})
NAVY = "#0D2545"

F = {
    "f_doi_don_vi": r"$T_F = 1{,}8\,T_C + 32 \qquad\qquad HI_C = \dfrac{HI_F - 32}{1{,}8}$",
    "f_steadman": r"$HI_S = 0{,}5\,\left[\,T + 61 + 1{,}2\,(T - 68) + 0{,}094\,RH\,\right]$",
    "f_rothfusz_1": r"$HI_R = -42{,}379 + 2{,}04901523\,T + 10{,}14333127\,RH - 0{,}22475541\,T\,RH$",
    "f_rothfusz_2": r"$\qquad - 6{,}83783\!\cdot\!10^{-3}\,T^2 - 5{,}481717\!\cdot\!10^{-2}\,RH^2 + 1{,}22874\!\cdot\!10^{-3}\,T^2 RH$",
    "f_rothfusz_3": r"$\qquad + 8{,}5282\!\cdot\!10^{-4}\,T\,RH^2 - 1{,}99\!\cdot\!10^{-6}\,T^2 RH^2$",
    "f_minmax": r"$x' = \dfrac{x - x_{\min}}{x_{\max} - x_{\min}} \in [0,\,1]$",
    "f_mse": r"$\mathcal{L}_{MSE} = \dfrac{1}{N}\sum_{i=1}^{N}\left(y_i - \hat{y}_i\right)^2$",
    "f_mae": r"$\mathrm{MAE} = \dfrac{1}{n}\sum_{i=1}^{n}\left|\,y_i - \hat{y}_i\,\right|$",
    "f_rmse": r"$\mathrm{RMSE} = \sqrt{\dfrac{1}{n}\sum_{i=1}^{n}\left(y_i - \hat{y}_i\right)^2}$",
    "f_r2": r"$R^2 = 1 - \dfrac{\sum_{i}\left(y_i - \hat{y}_i\right)^2}{\sum_{i}\left(y_i - \bar{y}\right)^2}$",
    "f_nguong": r"$P_{\varepsilon} = \dfrac{\#\{\,i : |y_i - \hat{y}_i| \leq \varepsilon\,\}}{n} \times 100\%$",
    "f_forget": r"$f_t = \sigma\left(W_f\,[h_{t-1},\,x_t] + b_f\right)$",
    "f_input": r"$i_t = \sigma\left(W_i\,[h_{t-1},\,x_t] + b_i\right),\quad \tilde{C}_t = \tanh\left(W_C\,[h_{t-1},\,x_t] + b_C\right)$",
    "f_cell": r"$C_t = f_t \odot C_{t-1} + i_t \odot \tilde{C}_t$",
    "f_output": r"$o_t = \sigma\left(W_o\,[h_{t-1},\,x_t] + b_o\right),\quad h_t = o_t \odot \tanh(C_t)$",
    "f_diem_tuyen": r"$S = 0{,}60\,\dfrac{E}{E_{\max}} + 0{,}25\,\dfrac{t}{t_{\max}} + 0{,}15\,\dfrac{d}{d_{\max}}$",
}

sizes = {}
for name, tex in F.items():
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, tex, fontsize=30, color=NAVY)
    path = os.path.join(OUT, name + ".png")
    fig.savefig(path, dpi=300, transparent=True, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    from PIL import Image

    w, h = Image.open(path).size
    sizes[name] = {"w": w, "h": h}
    print(name, w, h)
json.dump(sizes, open(os.path.join(OUT, "kich_thuoc.json"), "w"), indent=1)
