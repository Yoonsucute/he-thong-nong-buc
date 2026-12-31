# -*- coding: utf-8 -*-
"""Vẽ các sơ đồ UML cho Chương 3: use case, hoạt động, tuần tự và sơ đồ cơ sở dữ liệu.

Nội dung lấy theo mã nguồn: backend/app.py, accounts.py, notify_links.py, alerts_notifier.py,
rain_routes.py, voice_assistant.py và các bảng MySQL trong schema.sql / accounts.py / support.py.

Chạy: python ve_hinh_chuong3.py <thư mục ra>
"""
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = "Times New Roman"

# Đen trắng như sơ đồ trong mẫu của trường: nét đen, nền trắng, không tô màu
BLUE = ORANGE = GREEN = GREY = RED = "black"
BLUE_BG = ORANGE_BG = GREEN_BG = GREY_BG = "white"


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off")
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", pad_inches=0.05, facecolor="white")
    plt.close(fig)
    print("saved", OUT / name)


def arrow(ax, p1, p2, color=GREY, style="-|>", dashed=False, lw=1.5, ms=15):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=ms, lw=lw, color=color,
                                 linestyle=(0, (5, 3)) if dashed else "-", shrinkA=0, shrinkB=0))


# ================================================================ USE CASE
def actor(ax, x, y, name, s=1.0, fs=15):
    """Hình người: (x, y) là hông; trả về điểm nối đường liên kết."""
    k = dict(color="black", lw=1.6)
    ax.add_patch(Circle((x, y + 0.62 * s), 0.14 * s, fill=False, ec="black", lw=1.6))
    ax.plot([x, x], [y + 0.48 * s, y + 0.12 * s], **k)
    ax.plot([x - 0.24 * s, x + 0.24 * s], [y + 0.36 * s] * 2, **k)
    ax.plot([x, x - 0.2 * s], [y + 0.12 * s, y - 0.16 * s], **k)
    ax.plot([x, x + 0.2 * s], [y + 0.12 * s, y - 0.16 * s], **k)
    ax.text(x, y - 0.24 * s, name, ha="center", va="top", fontsize=fs, linespacing=1.1, weight="bold", zorder=8,
            bbox=dict(boxstyle="square,pad=0.04", facecolor="white", edgecolor="none"))
    return (x, y + 0.3 * s)


class UC:
    def __init__(self, ax, x, y, text, w=3.1, h=0.66, fs=14, ec=BLUE, fc=BLUE_BG):
        self.x, self.y, self.w, self.h = x, y, w, h
        ax.add_patch(Ellipse((x, y), w, h, ec=ec, fc=fc, lw=1.4))
        ax.text(x, y, text, ha="center", va="center", fontsize=fs, linespacing=1.05)

    def edge(self, px, py):
        t = math.atan2((py - self.y) / (self.h / 2), (px - self.x) / (self.w / 2))
        return (self.x + self.w / 2 * math.cos(t), self.y + self.h / 2 * math.sin(t))


def assoc(ax, pt, uc):
    # nối vào mép trái/phải của hình elip để đường không cắt qua các use case khác
    ex, ey = (uc.x - uc.w / 2, uc.y) if pt[0] < uc.x else (uc.x + uc.w / 2, uc.y)
    sx = pt[0] + (0.24 if pt[0] < uc.x else -0.24)   # xuất phát từ tay hình người, phía use case
    arrow(ax, (sx, pt[1] + 0.06), (ex, ey), color="black", style="-|>", lw=1.1, ms=13)


def rel(ax, a, b, kind, fs=12, off=(0, 0.08)):
    """Quan hệ «include»/«extend»: mũi tên nét đứt từ a tới b."""
    p1 = a.edge(b.x, b.y); p2 = b.edge(a.x, a.y)
    arrow(ax, p1, p2, color="black", style="->", dashed=True, lw=1.2, ms=13)
    ax.text((p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1], f"«{kind}»", ha="center", va="bottom",
            fontsize=fs, style="italic", color="black")


def system_box(ax, x, y, w, h, title, fs=15):
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec="black", lw=1.4))
    ax.text(x + w / 2, y + h - 0.12, title, ha="center", va="top", fontsize=fs, weight="bold")


# ---------------------------------------------------------------- 3.1 Use case tổng quát
fig, ax = canvas(12.4, 8.4)
system_box(ax, 2.3, 0.15, 7.8, 8.1, "Hệ thống HeatWatch")
guest = actor(ax, 0.75, 6.0, "Khách\n(website)")
user = actor(ax, 0.75, 2.6, "Người dùng\n(ứng dụng)")
admin = actor(ax, 11.65, 5.3, "Quản trị viên")
station = actor(ax, 11.65, 0.8, "Trạm đo IoT")
L, R = 4.3, 8.1
u_view = UC(ax, L, 7.2, "Xem chỉ số nóng bức\nvà dự báo 5 giờ")
u_map = UC(ax, L, 6.25, "Xem bản đồ trạm đo")
u_alert = UC(ax, L, 5.3, "Xem cảnh báo")
u_reg = UC(ax, L, 4.35, "Đăng ký, đăng nhập")
u_route = UC(ax, L, 3.4, "Tìm đường tránh nóng")
u_ai = UC(ax, L, 2.45, "Hỏi trợ lý giọng nói")
u_tg = UC(ax, L, 1.5, "Kết nối nhận cảnh báo\nTelegram")
u_acc = UC(ax, L, 0.6, "Quản lý tài khoản")
a_login = UC(ax, R, 7.2, "Đăng nhập trang quản trị")
a_dev = UC(ax, R, 6.25, "Quản lý thiết bị")
a_his = UC(ax, R, 5.3, "Xem lịch sử, xuất CSV")
a_model = UC(ax, R, 4.35, "Theo dõi dự báo\nvà mô hình AI")
a_user = UC(ax, R, 3.4, "Quản lý người dùng")
a_sup = UC(ax, R, 2.45, "Xử lý yêu cầu hỗ trợ")
s_send = UC(ax, R, 1.0, "Gửi bản tin đo\nqua MQTT", ec=GREEN, fc=GREEN_BG)
for u in (u_view, u_map, u_alert):
    assoc(ax, guest, u)
for u in (u_view, u_map, u_alert, u_reg, u_route, u_ai, u_tg, u_acc):
    assoc(ax, user, u)
for u in (a_login, a_dev, a_his, a_model, a_user, a_sup):
    assoc(ax, admin, u)
assoc(ax, station, s_send)
save(fig, "h3_uc_tong_quat.png")

# ---------------------------------------------------------------- 3.2 Use case người dùng ứng dụng
fig, ax = canvas(11.8, 7.6)
system_box(ax, 2.0, 0.1, 9.7, 7.4, "Ứng dụng HeatWatch (Android, Web)")
user = actor(ax, 0.75, 3.7, "Người dùng")
L, R = 4.2, 9.25
u_reg = UC(ax, L, 6.7, "Đăng ký tài khoản")
u_log = UC(ax, L, 5.85, "Đăng nhập")
u_view = UC(ax, L, 5.0, "Xem thời tiết và\ndự báo 5 giờ")
u_map = UC(ax, L, 4.15, "Xem bản đồ trạm đo")
u_route = UC(ax, L, 3.3, "Tìm đường tránh nóng")
u_ai = UC(ax, L, 2.45, "Hỏi trợ lý giọng nói")
u_tg = UC(ax, L, 1.6, "Kết nối Telegram")
u_acc = UC(ax, L, 0.75, "Quản lý tài khoản")
x_mail = UC(ax, R, 6.7, "Xác minh email", ec=ORANGE, fc=ORANGE_BG)
x_forgot = UC(ax, R, 5.85, "Quên mật khẩu", ec=ORANGE, fc=ORANGE_BG)
x_alert = UC(ax, R, 4.8, "Xem cảnh báo, nhận\nthông báo trên máy", w=3.4, ec=ORANGE, fc=ORANGE_BG)
x_nav = UC(ax, R, 3.3, "Dẫn đường theo GPS", ec=ORANGE, fc=ORANGE_BG)
x_pw = UC(ax, R, 1.6, "Đổi mật khẩu", ec=ORANGE, fc=ORANGE_BG)
x_del = UC(ax, R, 0.75, "Xóa tài khoản, đăng xuất", w=3.4, ec=ORANGE, fc=ORANGE_BG)
for u in (u_reg, u_log, u_view, u_map, u_route, u_ai, u_tg, u_acc):
    assoc(ax, user, u)
rel(ax, u_reg, x_mail, "include")
rel(ax, x_forgot, u_log, "extend")
rel(ax, x_alert, u_view, "extend", off=(0, 0.02))
rel(ax, x_nav, u_route, "extend")
rel(ax, x_pw, u_acc, "extend", off=(0.1, 0.12))
rel(ax, x_del, u_acc, "extend", off=(0, -0.32))
save(fig, "h3_uc_nguoi_dung.png")

# ---------------------------------------------------------------- 3.3 Use case quản trị viên
fig, ax = canvas(11.8, 7.6)
system_box(ax, 2.0, 0.1, 9.7, 7.4, "Trang quản trị HeatWatch (/admin)")
admin = actor(ax, 0.75, 3.7, "Quản trị viên")
L, R = 4.2, 9.25
a_log = UC(ax, L, 6.7, "Đăng nhập")
a_dev = UC(ax, L, 5.85, "Quản lý thiết bị")
a_his = UC(ax, L, 5.0, "Xem lịch sử, xuất CSV")
a_model = UC(ax, L, 4.15, "Theo dõi dự báo\nvà mô hình AI")
a_user = UC(ax, L, 3.3, "Quản lý người dùng")
a_bot = UC(ax, L, 2.45, "Cài đặt bot Telegram")
a_sup = UC(ax, L, 1.6, "Xử lý yêu cầu hỗ trợ")
a_alert = UC(ax, L, 0.75, "Xem cảnh báo")
x_add = UC(ax, R, 6.7, "Thêm trạm đo", ec=ORANGE, fc=ORANGE_BG)
x_edit = UC(ax, R, 5.85, "Sửa tên, tọa độ, bật/tắt", w=3.4, ec=ORANGE, fc=ORANGE_BG)
x_stop = UC(ax, R, 5.0, "Tạm ngưng trạm", ec=ORANGE, fc=ORANGE_BG)
x_lock = UC(ax, R, 3.75, "Khóa / mở khóa tài khoản", w=3.4, ec=ORANGE, fc=ORANGE_BG)
x_pw = UC(ax, R, 2.85, "Đặt mật khẩu tạm", ec=ORANGE, fc=ORANGE_BG)
x_reply = UC(ax, R, 1.6, "Trả lời, đổi trạng thái", ec=ORANGE, fc=ORANGE_BG)
for u in (a_log, a_dev, a_his, a_model, a_user, a_bot, a_sup, a_alert):
    assoc(ax, admin, u)
rel(ax, x_add, a_dev, "extend")
rel(ax, x_edit, a_dev, "extend", off=(0, 0.04))
rel(ax, x_stop, a_dev, "extend", off=(0, -0.3))
rel(ax, x_lock, a_user, "extend")
rel(ax, x_pw, a_user, "extend", off=(0, -0.3))
rel(ax, x_reply, a_sup, "extend")
save(fig, "h3_uc_quan_tri.png")

# ---------------------------------------------------------------- 3.4 Use case trạm đo và tác vụ tự động
fig, ax = canvas(11.4, 4.6)
system_box(ax, 2.0, 0.1, 7.4, 4.4, "Máy chủ HeatWatch")
station = actor(ax, 0.75, 2.2, "Trạm đo IoT")
tg = actor(ax, 10.55, 2.2, "Telegram\n(Bot API)")
s_send = UC(ax, 3.65, 3.55, "Gửi bản tin đo\nqua MQTT", ec=GREEN, fc=GREEN_BG)
s_save = UC(ax, 3.65, 2.2, "Lưu số đo, cập nhật\nvị trí trạm")
s_new = UC(ax, 3.65, 0.85, "Tự đăng ký trạm mới", ec=ORANGE, fc=ORANGE_BG)
s_alert = UC(ax, 7.8, 2.2, "Gửi cảnh báo\nnóng bức", w=2.9)
assoc(ax, station, s_send)
rel(ax, s_send, s_save, "include", off=(0.45, -0.1))
rel(ax, s_new, s_save, "extend", off=(0.42, -0.1))
rel(ax, s_save, s_alert, "include", off=(0, 0.04))
tx, ty = tg
arrow(ax, s_alert.edge(tx, ty), (tx, ty), color="black", style="-|>", lw=1.1, ms=13)
save(fig, "h3_uc_tram_do.png")


# ================================================================ HOẠT ĐỘNG
class Act:
    def __init__(self, ax, fs=14):
        self.ax, self.fs = ax, fs

    def start(self, x, y):
        self.ax.add_patch(Circle((x, y), 0.15, color="black"))
        return (x, y)

    def end(self, x, y):
        self.ax.add_patch(Circle((x, y), 0.17, fill=False, ec="black", lw=1.6))
        self.ax.add_patch(Circle((x, y), 0.1, color="black"))
        return (x, y, 0.34, 0.34)

    def act(self, x, y, text, w=3.6, h=0.58, ec=BLUE, fc=BLUE_BG):
        self.ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.18",
                                         ec=ec, fc=fc, lw=1.4))
        self.ax.text(x, y, text, ha="center", va="center", fontsize=self.fs, linespacing=1.05)
        return (x, y, w, h)

    def dec(self, x, y, text, w=3.4, h=0.9):
        pts = [(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)]
        self.ax.add_patch(Polygon(pts, closed=True, ec=ORANGE, fc=ORANGE_BG, lw=1.4))
        self.ax.text(x, y, text, ha="center", va="center", fontsize=self.fs - 0.5, linespacing=1.0)
        return (x, y, w, h)

    def line(self, pts, label=None, lpos=0, ldx=0.08, ldy=0.03):
        xs_, ys_ = zip(*pts)
        self.ax.plot(xs_, ys_, color=GREY, lw=1.4)
        if label:
            p = pts[lpos]
            self.ax.text(p[0] + ldx, p[1] + ldy, label, fontsize=self.fs - 1.5, style="italic", ha="left",
                         va="bottom", color="black")

    def flow(self, pts, label=None, lpos=0, ldx=0.08, ldy=0.05, ha="left"):
        for a, b in zip(pts[:-2], pts[1:-1]):
            self.ax.plot([a[0], b[0]], [a[1], b[1]], color=GREY, lw=1.4)
        arrow(self.ax, pts[-2], pts[-1], lw=1.4, ms=14)
        if label:
            p = pts[lpos]
            self.ax.text(p[0] + ldx, p[1] + ldy, label, fontsize=self.fs - 1.5, style="italic", ha=ha, va="bottom",
                         color="black")


def top(n): return (n[0], n[1] + n[3] / 2)
def bot(n): return (n[0], n[1] - n[3] / 2)
def lft(n): return (n[0] - n[2] / 2, n[1])
def rgt(n): return (n[0] + n[2] / 2, n[1])


# ---------------------------------------------------------------- 3.x Hoạt động đăng nhập
fig, ax = canvas(11.2, 10.4)
A = Act(ax)
X, XL, XR, RAIL = 5.2, 1.45, 9.0, 10.65
s = A.start(X, 10.15)
n1 = A.act(X, 9.4, "Mở ứng dụng HeatWatch")
n2 = A.act(X, 8.5, "Nhập email và mật khẩu")
n3 = A.act(X, 7.55, "Máy chủ kiểm tra số lần\nđăng nhập sai", h=0.75)
d1 = A.dec(X, 6.4, "Sai quá 10 lần\ntrong 15 phút?")
n4 = A.act(X, 5.25, "Đối chiếu với bảng\nuser_accounts", h=0.75)
d2 = A.dec(X, 4.1, "Email và mật khẩu\nđúng?")
d3 = A.dec(X, 2.85, "Tài khoản\nbị khóa?")
n5 = A.act(X, 1.7, "Tạo phiên (token 30 ngày),\nlưu vào bộ nhớ an toàn", w=3.9, h=0.75)
nm = A.act(X, 0.75, "Vào màn hình chính")
e = A.end(X, -0.1)
b1 = A.act(XR, 6.4, "Báo thử lại\nsau 15 phút", w=2.6, h=0.75, ec=RED, fc="white")
b2 = A.act(XL, 4.1, "Báo email hoặc\nmật khẩu không đúng", w=2.6, h=0.75, ec=RED, fc="white")
b3 = A.act(XR, 2.85, "Báo tài khoản đã bị\nkhóa, liên hệ admin", w=2.6, h=0.75, ec=RED, fc="white")
A.flow([s, top(n1)]); A.flow([bot(n1), top(n2)]); A.flow([bot(n2), top(n3)]); A.flow([bot(n3), top(d1)])
A.flow([bot(d1), top(n4)], "Không", lpos=0, ldy=-0.32)
A.flow([rgt(d1), lft(b1)], "Có", lpos=0, ldy=0.03)
A.flow([bot(n4), top(d2)])
A.flow([bot(d2), top(d3)], "Đúng", lpos=0, ldy=-0.32)
A.flow([lft(d2), rgt(b2)], "Sai", lpos=0, ldx=-0.4, ldy=0.03)
A.flow([top(b2), (XL, 8.5), lft(n2)], "nhập lại", lpos=1, ldx=0.1, ldy=-0.32)
A.flow([rgt(d3), lft(b3)], "Có", lpos=0, ldy=0.03)
A.flow([bot(d3), top(n5)], "Không", lpos=0, ldy=-0.32)
A.flow([bot(n5), top(nm)]); A.flow([bot(nm), top(e)])
A.line([rgt(b1), (RAIL, 6.4), (RAIL, 2.85)])
A.line([rgt(b3), (RAIL, 2.85)])
A.flow([(RAIL, 2.85), (RAIL, -0.1), (X + 0.17, -0.1)])
ax.set_ylim(-0.35, 10.4)
save(fig, "h3_hd_dang_nhap.png")

# ---------------------------------------------------------------- 3.x Hoạt động nhận dữ liệu và cảnh báo
fig, ax = canvas(10.2, 10.6)
A = Act(ax)
X, XR, RAIL = 3.7, 7.9, 9.75
s = A.start(X, 10.35)
n1 = A.act(X, 9.6, "Trạm đọc SHT31, GPS, mưa, bụi\n(mỗi 2 giây), hiện OLED", w=4.0, h=0.75)
n2 = A.act(X, 8.65, "Gửi bản tin JSON qua MQTT\n(mỗi 10 giây)", w=4.0, h=0.75)
n3 = A.act(X, 7.75, "Máy chủ nhận bản tin")
d1 = A.dec(X, 6.7, "Dữ liệu hợp lệ và\ntrạm đang bật?", w=3.6)
d2 = A.dec(X, 5.45, "Trạm đã có trong\nbảng devices?", w=3.6)
n4 = A.act(X, 4.3, "Cập nhật vị trí, lưu số đo\nvào sensor_logs", w=4.0, h=0.75)
d3 = A.dec(X, 3.1, "Trạm thật và\nHI ≥ 41 °C?")
d4 = A.dec(X, 1.85, "Đã gửi cùng mức\ntrong 30 phút?", w=3.6)
n5 = A.act(X, 0.65, "Gửi cảnh báo Telegram tới\ncác tài khoản đã kết nối", w=4.0, h=0.75)
e = A.end(X, -0.25)
b1 = A.act(XR, 6.7, "Bỏ qua bản tin,\nghi nhật ký", w=2.6, h=0.75, ec=RED, fc="white")
b2 = A.act(XR, 5.45, "Tự đăng ký\ntrạm mới", w=2.6, h=0.75, ec=ORANGE, fc=ORANGE_BG)
A.flow([s, top(n1)]); A.flow([bot(n1), top(n2)]); A.flow([bot(n2), top(n3)])
A.flow([bot(n3), top(d1)])
A.flow([rgt(d1), lft(b1)], "Không", lpos=0, ldy=0.03)
A.flow([bot(d1), top(d2)], "Có", lpos=0, ldy=-0.32)
A.flow([rgt(d2), lft(b2)], "Chưa", lpos=0, ldy=0.03)
A.flow([bot(d2), top(n4)], "Có", lpos=0, ldy=-0.32)
A.flow([bot(b2), (XR, 4.3), rgt(n4)])
A.flow([bot(n4), top(d3)])
A.flow([bot(d3), top(d4)], "Có", lpos=0, ldy=-0.32)
A.flow([bot(d4), top(n5)], "Chưa", lpos=0, ldy=-0.32)
A.flow([bot(n5), top(e)])
A.line([rgt(b1), (RAIL, 6.7), (RAIL, 3.1)])
A.line([rgt(d3), (RAIL, 3.1)], "Không", lpos=0)
A.line([rgt(d4), (RAIL, 1.85)], "Rồi", lpos=0)
A.flow([(RAIL, 3.1), (RAIL, -0.25), (X + 0.17, -0.25)])
ax.set_ylim(-0.5, 10.6)
save(fig, "h3_hd_canh_bao.png")

# ---------------------------------------------------------------- 3.x Hoạt động tìm đường tránh nóng
fig, ax = canvas(9.6, 9.0)
A = Act(ax)
X = 3.7
s = A.start(X, 8.75)
n1 = A.act(X, 8.0, "Nhập điểm đến (gõ hoặc nói)", w=4.0)
n2 = A.act(X, 7.1, "Tìm tọa độ điểm đến\n(Nominatim)", w=4.0, h=0.75)
d1 = A.dec(X, 5.95, "Tìm thấy\nđịa điểm?")
n3 = A.act(X, 4.85, "Lấy tối đa 3 tuyến đường\ntừ Valhalla", w=4.0, h=0.75)
n4 = A.act(X, 3.8, "Gán chỉ số nóng bức dọc tuyến\n(trạm thật trước, số đo hoặc LSTM)", w=4.4, h=0.75)
n5 = A.act(X, 2.75, "Xếp hạng tuyến theo mức nóng bức,\nkèm thông báo mưa của trạm thật", w=4.4, h=0.75)
n6 = A.act(X, 1.7, "Hiển thị các tuyến trên bản đồ", w=4.0)
n7 = A.act(X, 0.85, "Chọn tuyến, bắt đầu dẫn đường", w=4.0, h=0.55)
e = A.end(X, 0.1)
b1 = A.act(8.0, 5.95, "Báo không tìm thấy,\nđề nghị nhập lại", w=2.8, h=0.75, ec=RED, fc="white")
A.flow([s, top(n1)]); A.flow([bot(n1), top(n2)]); A.flow([bot(n2), top(d1)])
A.flow([bot(d1), top(n3)], "Có", lpos=0, ldy=-0.32)
A.flow([rgt(d1), lft(b1)], "Không", lpos=0, ldy=0.03)
A.flow([top(b1), (8.0, 8.0), rgt(n1)])
A.flow([bot(n3), top(n4)]); A.flow([bot(n4), top(n5)]); A.flow([bot(n5), top(n6)]); A.flow([bot(n6), top(n7)])
A.flow([bot(n7), top(e)])
ax.set_ylim(-0.15, 9.0)
save(fig, "h3_hd_tim_duong.png")

# ---------------------------------------------------------------- 3.x Hoạt động kết nối Telegram
fig, ax = canvas(9.6, 8.6)
A = Act(ax)
X = 3.7
s = A.start(X, 8.35)
n1 = A.act(X, 7.6, "Bấm Kết nối Telegram\ntrong Cài đặt", w=4.0, h=0.75)
n2 = A.act(X, 6.6, "Máy chủ tạo mã liên kết\n(hiệu lực 10 phút)", w=4.0, h=0.75)
n3 = A.act(X, 5.6, "Ứng dụng mở bot HeatWatch\ntrên Telegram", w=4.0, h=0.75)
n4 = A.act(X, 4.6, "Bấm Start, bot nhận\nlệnh /start kèm mã", w=4.0, h=0.75)
d1 = A.dec(X, 3.5, "Mã còn hiệu lực?")
n5 = A.act(X, 2.4, "Lưu liên kết vào\nuser_notify_links", w=4.0, h=0.75)
n6 = A.act(X, 1.4, "Bot báo liên kết thành công;\nứng dụng hiện Đã kết nối", w=4.0, h=0.75)
e = A.end(X, 0.5)
b1 = A.act(8.0, 3.5, "Bot báo mã hết hạn,\nbấm kết nối lại", w=2.8, h=0.75, ec=RED, fc="white")
A.flow([s, top(n1)]); A.flow([bot(n1), top(n2)]); A.flow([bot(n2), top(n3)]); A.flow([bot(n3), top(n4)])
A.flow([bot(n4), top(d1)])
A.flow([bot(d1), top(n5)], "Có", lpos=0, ldy=-0.32)
A.flow([rgt(d1), lft(b1)], "Không", lpos=0, ldy=0.03)
A.flow([top(b1), (8.0, 7.6), rgt(n1)])
A.flow([bot(n5), top(n6)]); A.flow([bot(n6), top(e)])
save(fig, "h3_hd_telegram.png")


# ================================================================ TUẦN TỰ
def sequence(name, parts, steps, width=10.0, row=0.52, fs=13.5, title=None):
    """parts: [(nhãn, loại)] loại = actor | obj | db | ext.
    steps: ('m', i, j, chữ) gọi; ('r', i, j, chữ) trả về; ('s', i, chữ) tự gọi;
           ('alt', chữ) mở khung; ('else', chữ); ('endalt',)."""
    n = len(parts)
    rows = sum(2 if st[0] == "s" else (1.15 if st[0] in ("alt", "else") else (0.35 if st[0] == "endalt" else 1))
               for st in steps)
    head = 1.25
    H = head + rows * row + 0.45
    fig, ax = canvas(width, H)
    margin = 0.85
    xs = [margin + i * (width - 2 * margin) / (n - 1) for i in range(n)]
    ytop = H - 0.1
    for (label, kind), x in zip(parts, xs):
        if kind == "actor":
            actor(ax, x, ytop - 0.95, "", s=0.75)
            ax.text(x, ytop - 1.12, label, ha="center", va="top", fontsize=fs, linespacing=1.05)
        elif kind == "db":
            w, h = 1.35, 0.72
            y0 = ytop - 1.05
            ax.add_patch(Rectangle((x - w / 2, y0), w, h - 0.12, ec=GREEN, fc=GREEN_BG, lw=1.3))
            ax.add_patch(Ellipse((x, y0 + h - 0.12), w, 0.24, ec=GREEN, fc=GREEN_BG, lw=1.3))
            ax.add_patch(Ellipse((x, y0), w, 0.24, ec=GREEN, fc=GREEN_BG, lw=1.3, zorder=0))
            ax.text(x, y0 + 0.27, label, ha="center", va="center", fontsize=fs, linespacing=1.0)
        else:
            ec, fc = (ORANGE, ORANGE_BG) if kind == "ext" else (BLUE, BLUE_BG)
            w = 1.6
            ax.add_patch(FancyBboxPatch((x - w / 2, ytop - 0.95), w, 0.72, boxstyle="round,pad=0,rounding_size=0.08",
                                        ec=ec, fc=fc, lw=1.3))
            ax.text(x, ytop - 0.59, label, ha="center", va="center", fontsize=fs, linespacing=1.0)
    ylife_top = ytop - head - 0.05
    for x in xs:
        ax.plot([x, x], [ylife_top, 0.25], color="black", lw=1, linestyle=(0, (4, 3)))
    y = ylife_top - 0.15
    used = {}
    frames = []
    for st in steps:
        kind = st[0]
        if kind in ("m", "r"):
            _, i, j, text = st
            y -= row
            arrow(ax, (xs[i] + (0.06 if j > i else -0.06), y), (xs[j] + (-0.06 if j > i else 0.06), y),
                  color="black", style="-|>" if kind == "m" else "->", dashed=kind == "r", lw=1.2, ms=12)
            ax.text((xs[i] + xs[j]) / 2, y + 0.05, text, ha="center", va="bottom", fontsize=fs - 1,
                    linespacing=1.0, zorder=6,
                    bbox=dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none"))
            for k in (i, j):
                lo, hi = used.get(k, (y, y))
                used[k] = (min(lo, y), max(hi, y))
        elif kind == "s":
            _, i, text = st
            y -= row
            x = xs[i]
            ax.plot([x + 0.06, x + 0.5, x + 0.5], [y, y, y - row * 0.8], color="black", lw=1.2)
            arrow(ax, (x + 0.5, y - row * 0.8), (x + 0.06, y - row * 0.8), color="black", lw=1.2, ms=12)
            ax.text(x + 0.58, y - row * 0.4, text, ha="left", va="center", fontsize=fs - 1, linespacing=1.0,
                    zorder=6, bbox=dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none"))
            lo, hi = used.get(i, (y, y))
            used[i] = (min(lo, y - row * 0.8), max(hi, y))
            y -= row
        elif kind == "alt":
            y -= row * 0.55
            frames.append([y, st[1], []])
            y -= row * 0.6
        elif kind == "else":
            y -= row * 0.55
            frames[-1][2].append((y, st[1]))
            y -= row * 0.6
        elif kind == "endalt":
            y -= row * 0.35
            y0, guard, elses = frames.pop()
            x0, x1 = xs[0] - 0.55, xs[-1] + 0.55
            ax.add_patch(Rectangle((x0, y), x1 - x0, y0 - y, fill=False, ec="black", lw=1.1))
            ax.add_patch(Polygon([(x0, y0), (x0 + 0.55, y0), (x0 + 0.55, y0 - 0.18), (x0 + 0.45, y0 - 0.28),
                                  (x0, y0 - 0.28)], closed=True, ec="black", fc="white", lw=1.1))
            ax.text(x0 + 0.08, y0 - 0.14, "alt", fontsize=fs - 1.5, weight="bold", va="center")
            ax.text(x0 + 0.65, y0 - 0.14, f"[{guard}]", fontsize=fs - 1.5, va="center", style="italic", zorder=7,
                        bbox=dict(boxstyle="square,pad=0.05", facecolor="white", edgecolor="none"))
            for ye, g in elses:
                ax.plot([x0, x1], [ye, ye], color="black", lw=1, linestyle=(0, (5, 3)))
                ax.text(x0 + 0.08, ye - 0.14, f"[{g}]", fontsize=fs - 1.5, va="center", style="italic", zorder=7,
                        bbox=dict(boxstyle="square,pad=0.05", facecolor="white", edgecolor="none"))
    for k, (lo, hi) in used.items():
        if parts[k][1] == "actor":
            continue
        ax.add_patch(Rectangle((xs[k] - 0.06, lo - 0.08), 0.12, hi - lo + 0.16, ec="black", fc="white", lw=1,
                               zorder=3))
    ax.set_ylim(min(y, 0.25) - 0.1, H)
    save(fig, name)


sequence("h3_tt_dang_ky.png",
         [("Người dùng", "actor"), ("Ứng dụng\nFlutter", "obj"), ("Máy chủ\nFlask", "obj"), ("MySQL", "db"),
          ("Gmail\nSMTP", "ext")],
         [("m", 0, 1, "Nhập họ tên, email, mật khẩu, đồng ý điều khoản"),
          ("s", 1, "Kiểm tra định dạng\nngay khi nhập"),
          ("m", 1, 2, "POST /api/account/register"),
          ("s", 2, "Kiểm tra giới hạn 5 lần/giờ,\nmật khẩu ≥ 8 ký tự và khớp"),
          ("m", 2, 3, "Tìm email trong user_accounts"),
          ("r", 3, 2, "Kết quả"),
          ("alt", "email đã được đăng ký"),
          ("r", 2, 1, "409: Email này đã được đăng ký"),
          ("r", 1, 0, "Hiện lỗi, gợi ý đăng nhập"),
          ("else", "email mới"),
          ("m", 2, 3, "Thêm tài khoản (mật khẩu đã băm, role = user)"),
          ("r", 3, 2, "Mã tài khoản"),
          ("m", 2, 4, "Gửi email chứa liên kết xác minh (24 giờ)"),
          ("r", 2, 1, "201: Đăng ký thành công"),
          ("r", 1, 0, "Chuyển sang màn hình Đăng nhập"),
          ("endalt",),
          ("m", 0, 2, "Bấm liên kết xác minh trong email"),
          ("m", 2, 3, "Cập nhật email_verified = TRUE"),
          ("r", 2, 0, "Trang báo email đã được xác minh")])

sequence("h3_tt_du_lieu.png",
         [("Trạm đo\nESP32", "obj"), ("MQTT\nBroker", "ext"), ("Máy chủ\nFlask", "obj"), ("MySQL", "db"),
          ("Telegram\nBot API", "ext")],
         [("m", 0, 1, "publish iot/heatindex/tien01/data (JSON)"),
          ("m", 1, 2, "Chuyển bản tin cho bên đã subscribe"),
          ("s", 2, "Kiểm tra mã trạm,\nnhiệt độ, độ ẩm hợp lệ"),
          ("m", 2, 3, "SELECT trạm trong devices"),
          ("r", 3, 2, "Thông tin trạm (hoặc chưa có)"),
          ("alt", "trạm chưa có"),
          ("m", 2, 3, "INSERT devices (tự đăng ký trạm mới)"),
          ("endalt",),
          ("m", 2, 3, "INSERT sensor_logs, cập nhật vị trí"),
          ("s", 2, "Tính chỉ số nóng bức,\nxếp mức theo thang 5 mức"),
          ("alt", "trạm thật, HI ≥ 41 °C, quá 30 phút từ lần gửi trước"),
          ("m", 2, 3, "Lấy các chat đã liên kết (user_notify_links)"),
          ("r", 3, 2, "Danh sách chat_id"),
          ("m", 2, 4, "sendMessage: cảnh báo + nút Xem chi tiết, Tắt 2 giờ"),
          ("r", 4, 2, "Đã gửi"),
          ("endalt",)])

sequence("h3_tt_du_bao.png",
         [("Người dùng", "actor"), ("Ứng dụng\nFlutter", "obj"), ("Máy chủ\nFlask", "obj"), ("MySQL", "db"),
          ("Mô hình\nLSTM", "obj")],
         [("m", 0, 1, "Mở tab Thời tiết, chọn trạm"),
          ("m", 1, 2, "GET /api/sensor/forecast?device_id=…"),
          ("m", 2, 3, "Lấy số đo các giờ gần nhất của trạm"),
          ("r", 3, 2, "Các bản ghi sensor_logs"),
          ("s", 2, "Tính trung bình theo giờ,\nkiểm tra đủ 12 giờ liên tiếp"),
          ("alt", "không đủ 12 giờ liên tiếp"),
          ("r", 2, 1, "422: Cần đủ 12 giờ dữ liệu liên tiếp"),
          ("r", 1, 0, "Báo chưa đủ dữ liệu để dự báo"),
          ("else", "đủ dữ liệu"),
          ("m", 2, 4, "Chuẩn hóa Min-Max, dự đoán (12 × 1)"),
          ("r", 4, 2, "5 giá trị +1 giờ … +5 giờ"),
          ("s", 2, "Đổi về °C, gắn mức\nnóng bức cho từng giờ"),
          ("r", 2, 1, "JSON: 5 mốc dự báo, nguồn, nhãn mô phỏng"),
          ("r", 1, 0, "Hiển thị biểu đồ dự báo 5 giờ"),
          ("endalt",)])

sequence("h3_tt_tim_duong.png",
         [("Người dùng", "actor"), ("Ứng dụng\nFlutter", "obj"), ("Máy chủ\nFlask", "obj"), ("Nominatim", "ext"),
          ("Valhalla", "ext"), ("MySQL", "db")],
         [("m", 0, 1, "Nhập điểm đến"),
          ("m", 1, 2, "GET /api/rain-route/geocode?q=…"),
          ("m", 2, 3, "Tìm địa điểm"),
          ("r", 3, 2, "Tọa độ"),
          ("r", 2, 1, "Danh sách địa điểm"),
          ("m", 1, 2, "GET /api/rain-route (điểm đi, điểm đến)"),
          ("m", 2, 4, "Yêu cầu tối đa 3 tuyến xe máy"),
          ("r", 4, 2, "Các tuyến và hướng dẫn rẽ"),
          ("m", 2, 5, "Số đo, dự báo của trạm gần tuyến"),
          ("r", 5, 2, "Chỉ số nóng bức, trạng thái mưa"),
          ("s", 2, "Xếp hạng tuyến theo nóng bức,\nghi thông báo mưa của trạm thật"),
          ("r", 2, 1, "Tuyến đã xếp hạng + lời giải thích"),
          ("r", 1, 0, "Vẽ tuyến trên bản đồ, dẫn đường")],
         width=10.6)

sequence("h3_tt_tro_ly.png",
         [("Người dùng", "actor"), ("Ứng dụng\nFlutter", "obj"), ("Máy chủ\nFlask", "obj"), ("Gemini\nAPI", "ext"),
          ("MySQL", "db")],
         [("m", 0, 1, "Bấm micro và nói câu hỏi"),
          ("s", 1, "Chuyển giọng nói thành chữ\n(Vosk / Gemini Live)"),
          ("m", 1, 2, "POST /api/assistant (câu nói, vị trí, phiên)"),
          ("s", 2, "Kiểm tra giới hạn\n20 câu/phút"),
          ("m", 2, 4, "Lấy số đo trạm gần nhất"),
          ("r", 4, 2, "Nhiệt độ, độ ẩm, HI, mưa"),
          ("alt", "Gemini sẵn sàng"),
          ("m", 2, 3, "Câu hỏi + số liệu + câu mẫu + lịch sử phiên"),
          ("r", 3, 2, "Ý định và câu trả lời đề xuất"),
          ("else", "hết hạn mức hoặc mất mạng"),
          ("s", 2, "Dùng bộ hiểu lệnh\ntiếng Việt có sẵn"),
          ("endalt",),
          ("s", 2, "Kiểm tra theo quy tắc\nnghiệp vụ, không bịa số"),
          ("r", 2, 1, "Thao tác + câu trả lời"),
          ("r", 1, 0, "Hiện chữ và đọc câu trả lời (TTS)")])

sequence("h3_tt_telegram.png",
         [("Người dùng", "actor"), ("Ứng dụng\nFlutter", "obj"), ("Máy chủ\nFlask", "obj"), ("Telegram\nBot API", "ext"),
          ("MySQL", "db")],
         [("m", 0, 1, "Bấm Kết nối Telegram"),
          ("m", 1, 2, "POST /api/notify/link (token đăng nhập)"),
          ("s", 2, "Tạo mã liên kết\nngẫu nhiên, 10 phút"),
          ("r", 2, 1, "Đường liên kết t.me/<bot>?start=<mã>"),
          ("m", 1, 3, "Mở Telegram theo đường liên kết"),
          ("m", 0, 3, "Bấm Start"),
          ("m", 2, 3, "getUpdates (hỏi tin nhắn mới)"),
          ("r", 3, 2, "/start <mã>, chat_id"),
          ("alt", "mã còn hiệu lực"),
          ("m", 2, 4, "INSERT user_notify_links"),
          ("m", 2, 3, "sendMessage: Liên kết thành công"),
          ("else", "mã hết hạn"),
          ("m", 2, 3, "sendMessage: mã hết hạn, kết nối lại"),
          ("endalt",),
          ("m", 1, 2, "GET /api/notify/link/<mã> (kiểm tra định kỳ)"),
          ("r", 2, 1, "status = linked"),
          ("r", 1, 0, "Hiện Đã kết nối Telegram")])


# ================================================================ SƠ ĐỒ CƠ SỞ DỮ LIỆU
TABLES = {
    "devices": [("PK", "device_id", "VARCHAR(100)"), ("", "name", "VARCHAR(150)"), ("", "latitude", "DOUBLE"),
                ("", "longitude", "DOUBLE"), ("", "location_source", "VARCHAR(16)"),
                ("", "location_updated_at", "DATETIME"), ("", "enabled", "BOOLEAN"),
                ("", "location_pending", "BOOLEAN"), ("", "gps_valid", "BOOLEAN"), ("", "satellites", "TINYINT"),
                ("", "gps_reported_at", "DATETIME"), ("", "created_at", "DATETIME"), ("", "updated_at", "DATETIME")],
    "device_diagnostics": [("PK", "device_id", "VARCHAR(100)"), ("", "payload", "TEXT"),
                           ("", "updated_at", "DATETIME")],
    "sensor_logs": [("PK", "id", "BIGINT"), ("FK", "device_id", "VARCHAR(100)"), ("", "temperature", "DOUBLE"),
                    ("", "humidity", "DOUBLE"), ("", "heat_index", "DOUBLE"), ("", "latitude", "DOUBLE"),
                    ("", "longitude", "DOUBLE"), ("", "location_source", "VARCHAR(16)"),
                    ("", "location_updated_at", "DATETIME"), ("", "gps_valid", "BOOLEAN"),
                    ("", "satellites", "TINYINT"), ("", "rain_detected", "BOOLEAN"), ("", "dust_ug_m3", "DOUBLE"),
                    ("", "created_at", "DATETIME")],
    "user_accounts": [("PK", "id", "INT"), ("", "uid", "VARCHAR(36)"), ("", "full_name", "VARCHAR(120)"),
                      ("", "email", "VARCHAR(191)"), ("", "phone", "VARCHAR(15)"), ("", "role", "VARCHAR(16)"),
                      ("", "email_verified", "BOOLEAN"), ("", "password_hash", "VARCHAR(255)"),
                      ("", "must_change_password", "BOOLEAN"), ("", "locked", "BOOLEAN"),
                      ("", "created_at", "DATETIME"), ("", "updated_at", "DATETIME")],
    "user_sessions": [("PK", "token_hash", "CHAR(64)"), ("FK", "user_id", "INT"), ("", "created_at", "DATETIME"),
                      ("", "expires_at", "DATETIME")],
    "user_notify_links": [("PK", "id", "INT"), ("FK", "user_id", "INT"), ("", "channel", "VARCHAR(16)"),
                          ("", "chat_id", "VARCHAR(64)"), ("", "name", "VARCHAR(80)"),
                          ("", "linked_at", "DATETIME")],
    "support_requests": [("PK", "id", "BIGINT"), ("FK", "user_id", "BIGINT"), ("", "phone_masked", "VARCHAR(32)"),
                         ("", "telegram_chat_id", "VARCHAR(64)"), ("", "category", "VARCHAR(64)"),
                         ("", "description", "TEXT"), ("", "status", "VARCHAR(32)"), ("", "admin_reply", "TEXT"),
                         ("", "created_at", "DATETIME"), ("", "updated_at", "DATETIME")],
}


def erd():
    rh, w, gap = 0.3, 3.75, 0.38
    colx = [0.45, 4.85]
    stacks = [["devices", "device_diagnostics", "sensor_logs"],
              ["user_accounts", "user_sessions", "user_notify_links", "support_requests"]]
    total = max(sum(rh * (len(TABLES[t]) + 1) for t in st) + gap * (len(st) - 1) for st in stacks)
    fig, ax = canvas(9.1, total + 0.1)
    pos = {}

    def tbl(name, x, ytop, ec, fc):
        cols = TABLES[name]
        h = rh * (len(cols) + 1)
        ax.add_patch(Rectangle((x, ytop - h), w, h, ec=ec, fc="white", lw=1.4))
        ax.add_patch(Rectangle((x, ytop - rh), w, rh, ec=ec, fc=fc, lw=1.4))
        ax.text(x + w / 2, ytop - rh / 2, name, ha="center", va="center", fontsize=14.5, weight="bold", color=ec)
        rows = {}
        for i, (key, col, typ) in enumerate(cols):
            yy = ytop - rh * (i + 1.5)
            if key:
                ax.text(x + 0.07, yy, key, ha="left", va="center", fontsize=11, weight="bold",
                        color=RED if key == "PK" else ORANGE)
            ax.text(x + 0.45, yy, col, ha="left", va="center", fontsize=12 if len(col) >= 20 else 13,
                    weight="bold" if key == "PK" else "normal")
            ax.text(x + w - 0.07, yy, typ, ha="right", va="center", fontsize=11.5, color="black")
            rows[col] = yy
        pos[name] = (x, ytop, h, rows)

    for x, st, (ec, fc) in zip(colx, stacks, [(GREEN, GREEN_BG), (BLUE, BLUE_BG)]):
        y = total
        for t in st:
            tbl(t, x, y, ec, fc)
            y -= rh * (len(TABLES[t]) + 1) + gap

    def link(a, acol, b, bcol, side, rail, la="1", lb="n"):
        xa, _, _, ra = pos[a]; xb, _, _, rb = pos[b]
        ex = (lambda x: x + w) if side == "r" else (lambda x: x)
        pa, pb = (ex(xa), ra[acol]), (ex(xb), rb[bcol])
        ax.plot([pa[0], rail, rail, pb[0]], [pa[1], pa[1], pb[1], pb[1]], color="black", lw=1.2)
        dx = 0.1 if side == "r" else -0.1
        ax.text(pa[0] + dx, pa[1] + 0.04, la, fontsize=12, ha="center", va="bottom", weight="bold")
        ax.text(pb[0] + dx, pb[1] + 0.04, lb, fontsize=12, ha="center", va="bottom", weight="bold")

    L0 = colx[0]
    link("devices", "device_id", "device_diagnostics", "device_id", "l", L0 - 0.2, "1", "1")
    link("devices", "device_id", "sensor_logs", "device_id", "l", L0 - 0.38, "1", "n")
    R1 = colx[1] + w
    link("user_accounts", "id", "user_sessions", "user_id", "r", R1 + 0.12)
    link("user_accounts", "id", "user_notify_links", "user_id", "r", R1 + 0.26)
    link("user_accounts", "id", "support_requests", "user_id", "r", R1 + 0.4)
    ax.set_xlim(0, 9.1)
    save(fig, "h3_csdl.png")


erd()
