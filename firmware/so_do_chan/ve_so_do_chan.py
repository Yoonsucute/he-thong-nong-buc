"""Ve so do chan tong the HeatWatch (nen toi, day phat sang, anh linh kien that).

Chay:  python firmware/so_do_chan/ve_so_do_chan.py
Ket qua: firmware/so_do_chan/so_do_chan_tong_the.svg (anh nhung san base64).
Anh linh kien lay trong firmware/so_do_chan/hinh_linh_kien/*.png (da tach nen).
Chan GPIO phai khop voi firmware/heatwatch_a7680/heatwatch_a7680.ino.
"""
import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMG_DIR = HERE / "hinh_linh_kien"
OUT = HERE / "so_do_chan_tong_the.svg"

W, H = 1600, 1640
NET = {"12V": "#c92a2a", "5V": "#e03131", "3V3": "#e8890c", "GND": "#3d4656"}
C = {
    "uv": "#c77dff", "ao": "#4dabf7", "do": "#22d3ee", "tx": "#51cf66", "rx": "#a9e34b",
    "vo": "#ff922b", "led": "#ffd43b", "scl": "#f06595", "sda": "#748ffc",
    "tx2": "#38d9a9", "rx2": "#ff8787", "pwr": "#ff6b6b",
}

out = []
add = out.append


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, s, cls, anchor="start", extra=""):
    add(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}" {extra}>{esc(s)}</text>')


def chip(x, y, net, w=44):
    """Nhan nguon, mep trai tai x, tam doc tai y."""
    add(f'<rect x="{x}" y="{y - 9}" width="{w}" height="18" rx="5" fill="{NET[net]}" stroke="#ffffff22"/>')
    text(x + w / 2, y + 4, net, "chip", "middle")


def photo(name, x, y, w, h):
    data = base64.b64encode((IMG_DIR / f"{name}.png").read_bytes()).decode()
    cx, cy = x + w / 2, y + h / 2
    add(f'<ellipse cx="{cx}" cy="{cy}" rx="{w * 0.62}" ry="{h * 0.58}" fill="url(#spot)"/>')
    add(f'<image href="data:image/png;base64,{data}" x="{x}" y="{y}" width="{w}" height="{h}" '
        f'preserveAspectRatio="xMidYMid meet" filter="url(#shadow)"/>')


def card(x, y, w, h, accent):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="url(#cardg)" stroke="#2a3a55" stroke-width="1.4"/>')
    add(f'<rect x="{x + 14}" y="{y}" width="{w - 28}" height="3" rx="1.5" fill="{accent}"/>')


def wire(d, color, dashed=False):
    dash = ' stroke-dasharray="8 6"' if dashed else ""
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="7" stroke-opacity="0.22" '
        f'stroke-linecap="round" stroke-linejoin="round" filter="url(#blur)"{dash}/>')
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linecap="round" '
        f'stroke-linejoin="round"{dash}/>')


def dot(x, y, color, r=4.5):
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" stroke="#0b111c" stroke-width="1.5"/>')


def pin_row(x, y, name, net, cx=None):
    text(x, y + 4, name, "pin")
    chip(cx if cx is not None else x + 44, y, net)


def wlabel(x, y, s, color, anchor="middle"):
    text(x, y, s, "wl", anchor, f'fill="{color}"')


# ---------------------------------------------------------------- khung
add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
    'font-family="Segoe UI, Arial, sans-serif">')
add(f"""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a101b"/><stop offset="1" stop-color="#141d2d"/></linearGradient>
<radialGradient id="halo" cx="0.5" cy="0.35" r="0.6"><stop offset="0" stop-color="#1f3354" stop-opacity="0.55"/><stop offset="1" stop-color="#1f3354" stop-opacity="0"/></radialGradient>
<radialGradient id="spot"><stop offset="0" stop-color="#9fc3ff" stop-opacity="0.20"/><stop offset="1" stop-color="#9fc3ff" stop-opacity="0"/></radialGradient>
<linearGradient id="cardg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#162236"/><stop offset="1" stop-color="#101928"/></linearGradient>
<linearGradient id="titleg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#e9f2ff"/><stop offset="1" stop-color="#7cc4ff"/></linearGradient>
<pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="#22314a"/></pattern>
<filter id="blur" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><feGaussianBlur stdDeviation="3.2"/></filter>
<filter id="shadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#000" flood-opacity="0.55"/></filter>
<filter id="tglow" x="-5%" y="-30%" width="110%" height="160%"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#8ea4c2"/></marker>
</defs>
<style>
.h1{{font-size:40px;font-weight:700;letter-spacing:2px}}
.h2{{font-size:17px;fill:#8ea4c2;letter-spacing:.5px}}
.ct{{font-size:15px;font-weight:700;fill:#eef4ff}}
.cs{{font-size:11.5px;fill:#8ea4c2}}
.pin{{font-size:12px;font-weight:600;fill:#cfe0ff}}
.pinr{{font-size:12px;font-weight:700;fill:#ffffff}}
.chip{{font-size:11px;font-weight:700;fill:#fff}}
.wl{{font-size:11px;font-weight:700}}
.ep{{font-size:11.5px;fill:#55627a}}
.eu{{font-size:11.5px;font-weight:700;fill:#ffffff}}
.note{{font-size:13px;fill:#b8c7dd}}
.nh{{font-size:17px;font-weight:700;fill:#e9f2ff;letter-spacing:1px}}
.bt{{font-size:13px;font-weight:700;fill:#eef4ff}}
.bs{{font-size:11px;fill:#8ea4c2}}
.leg{{font-size:12px;fill:#8ea4c2}}
</style>""")
add(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
add(f'<rect width="{W}" height="{H}" fill="url(#dots)"/>')
add(f'<rect width="{W}" height="{H}" fill="url(#halo)"/>')

# Duong mach trang tri hai ben tieu de
for i, yy in enumerate((40, 58, 76)):
    add(f'<path d="M0 {yy} H{150 + i * 30} l18 18 H{260 + i * 20}" fill="none" stroke="#1f6fd1" stroke-opacity="{0.5 - i * 0.12}" stroke-width="2"/>')
    add(f'<path d="M{W} {yy} H{W - 150 - i * 30} l-18 18 H{W - 260 - i * 20}" fill="none" stroke="#e8890c" stroke-opacity="{0.5 - i * 0.12}" stroke-width="2"/>')

text(W / 2, 74, "HỆ THỐNG CẢNH BÁO NÓNG BỨC HEATWATCH", "h1", "middle", 'fill="url(#titleg)" filter="url(#tglow)"')
text(W / 2, 108, "Sơ đồ đấu nối phần cứng · ESP32 + A7680C 4G + ATGM336H GPS + SHT31 + OLED + UV + mưa + bụi mịn", "h2", "middle")

# Chu giai
lx = 1080
chip(lx, 146, "12V"); chip(lx + 52, 146, "5V"); chip(lx + 104, 146, "3V3"); chip(lx + 156, 146, "GND")
text(lx + 210, 150, "nối vào nguồn cùng tên", "leg")
dot(lx + 6, 172, "#8ea4c2", 4); text(lx + 16, 176, "điểm nối", "leg")
add(f'<path d="M{lx + 80} 172 H{lx + 92} A6 6 0 0 1 {lx + 104} 172 H{lx + 116}" fill="none" stroke="#8ea4c2" stroke-width="2"/>')
text(lx + 122, 176, "chéo qua, không nối", "leg")
add(f'<path d="M{lx + 250} 172 H{lx + 286}" stroke="#8ea4c2" stroke-width="2" stroke-dasharray="6 4"/>')
text(lx + 292, 176, "tùy chọn", "leg")

# ---------------------------------------------------------------- ESP32
EX0, EX1, EY0, PITCH = 690, 910, 460, 36
card(670, 170, 260, 840, "#4dabf7")
text(800, 198, "ESP32 DevKit V1 · 30 chân", "ct", "middle")
photo("esp32", 738, 210, 124, 232)
add(f'<rect x="{EX0}" y="450" width="{EX1 - EX0}" height="535" rx="9" fill="#0c1422" stroke="#22314a"/>')
LEFT = [("EN", 0), ("GPIO36 (VP)", 0), ("GPIO39 (VN)", C["uv"]), ("GPIO34", C["ao"]), ("GPIO35", 0),
        ("GPIO32", C["tx"]), ("GPIO33", C["rx"]), ("GPIO25", C["do"]), ("GPIO26", 0), ("GPIO27", C["vo"]),
        ("GPIO14", C["led"]), ("GPIO12", 0), ("GPIO13", 0), ("GND", NET["GND"]), ("VIN (5V)", NET["5V"])]
RIGHT = [("GPIO23", 0), ("GPIO22 · SCL", C["scl"]), ("TX0 (1)", 0), ("RX0 (3)", 0), ("GPIO21 · SDA", C["sda"]),
         ("GPIO19", 0), ("GPIO18", 0), ("GPIO5", 0), ("GPIO17 · TX2", C["tx2"]), ("GPIO16 · RX2", C["rx2"]),
         ("GPIO4", 0), ("GPIO2", 0), ("GPIO15", 0), ("GND", NET["GND"]), ("3V3", NET["3V3"])]


def py(i):
    return EY0 + PITCH * i


for i, (name, col) in enumerate(LEFT):
    add(f'<circle cx="{EX0}" cy="{py(i)}" r="{6 if col else 5}" fill="{col or "#2b3850"}" stroke="#0b111c" stroke-width="1.5"/>')
    text(EX0 + 14, py(i) + 4, name, "eu" if col else "ep")
for i, (name, col) in enumerate(RIGHT):
    add(f'<circle cx="{EX1}" cy="{py(i)}" r="{6 if col else 5}" fill="{col or "#2b3850"}" stroke="#0b111c" stroke-width="1.5"/>')
    text(EX1 - 14, py(i) + 4, name, "eu" if col else "ep", "end")
text(800, 1032, "USB-C · CP2102 · ESP-WROOM-32", "cs", "middle")
# nguon ESP32
wire(f"M{EX0 - 6} {py(13)} H674", NET["GND"]); chip(630, py(13), "GND")
wire(f"M{EX0 - 6} {py(14)} H674", NET["5V"]); chip(630, py(14), "5V")
wire(f"M{EX1 + 6} {py(13)} H926", NET["GND"]); chip(926, py(13), "GND")
wire(f"M{EX1 + 6} {py(14)} H926", NET["3V3"]); chip(926, py(14), "3V3")
text(978, py(14) + 4, "ra 3,3V", "cs")

# ---------------------------------------------------------------- Cam bien mua
card(30, 300, 260, 420, C["ao"])
text(46, 326, "Cảm biến mưa", "ct"); text(46, 344, "Tấm FC-37 + mô-đun LM393", "cs")
photo("mua_fc37", 45, 356, 230, 154)
text(280, py(3) + 4, "AO", "pinr", "end"); text(280, py(7) + 4, "DO", "pinr", "end")
pin_row(46, 604, "VCC", "3V3", 92); pin_row(46, 632, "GND", "GND", 92)
text(46, 662, "DO = LOW khi có mưa", "cs")
text(46, 680, "Biến trở xanh chỉnh ngưỡng DO", "cs")
text(46, 698, "Tấm cảm ứng: 2 chân, không phân cực", "cs")
wire(f"M290 {py(3)} H{EX0 - 6}", C["ao"]); wlabel(630, py(3) - 6, "AO → GPIO34", C["ao"])
wire(f"M290 {py(7)} H{EX0 - 6}", C["do"]); wlabel(630, py(7) - 6, "DO → GPIO25", C["do"])
dot(290, py(3), C["ao"]); dot(290, py(7), C["do"])

# ---------------------------------------------------------------- UV
card(330, 330, 270, 222, C["uv"])
text(346, 356, "GUVA-S12SD", "ct"); text(346, 374, "Cảm biến tia UV · ra analog", "cs")
photo("guva_s12sd", 342, 386, 126, 112)
pin_row(484, 420, "VCC", "3V3", 522); pin_row(484, 448, "GND", "GND", 522)
text(590, py(2) + 4, "OUT", "pinr", "end")
wire(f"M600 {py(2)} H{EX0 - 6}", C["uv"]); wlabel(645, py(2) - 6, "OUT → 39", C["uv"])
dot(600, py(2), C["uv"])

# ---------------------------------------------------------------- GPS
card(330, 588, 270, 110, C["tx"])
photo("atgm336h", 340, 598, 96, 90)
text(446, 612, "ATGM336H", "ct"); text(446, 628, "GPS · 9600 baud", "cs")
pin_row(446, 656, "VCC", "3V3", 482); pin_row(446, 682, "GND", "GND", 482)
text(590, py(5) + 4, "TX", "pinr", "end"); text(590, py(6) + 4, "RX", "pinr", "end")
wire(f"M600 {py(5)} H{EX0 - 6}", C["tx"]); wlabel(645, py(5) - 6, "TX → 32", C["tx"])
wire(f"M600 {py(6)} H{EX0 - 6}", C["rx"], dashed=True); wlabel(645, py(6) - 6, "RX ← 33", C["rx"])
dot(600, py(5), C["tx"]); dot(600, py(6), C["rx"])

# ---------------------------------------------------------------- Bui Sharp
card(120, 730, 350, 300, C["vo"])
text(136, 756, "Sharp GP2Y1010AU0F", "ct"); text(136, 774, "Bụi mịn PM2.5 · nguồn 5V", "cs")
photo("gp2y1010", 130, 790, 150, 132)
text(460, py(9) + 4, "5 · Vo", "pinr", "end"); text(460, py(10) + 4, "3 · LED", "pinr", "end")
pin_row(300, 858, "6 · Vcc", "5V", 408)
pin_row(300, 886, "4 · S-GND", "GND", 408)
pin_row(300, 914, "2 · LED-GND", "GND", 408)
# mach V-LED: 150 ohm len 5V, tu 220uF xuong GND
text(136, 958, "1 · V-LED", "pin")
wire("M204 954 H242", C["pwr"]); wire("M282 954 H322", C["pwr"])
add('<rect x="242" y="947" width="40" height="14" rx="2" fill="#0c1422" stroke="#cfe0ff" stroke-width="1.4"/>')
text(262, 941, "150 Ω", "wl", "middle", 'fill="#cfe0ff"')
chip(322, 954, "5V")
dot(222, 954, C["pwr"])
wire("M222 954 V976", C["pwr"])
add('<path d="M206 976 H238 M206 984 H238" stroke="#cfe0ff" stroke-width="3"/>')
text(198, 974, "+", "wl", "start", 'fill="#cfe0ff"')
wire("M222 984 V995", NET["GND"]); chip(200, 1004, "GND")
text(250, 986, "220 µF", "wl", "start", 'fill="#cfe0ff"')
text(250, 1008, "tụ đặt sát cảm biến", "cs")
# Vo qua cau chia ap 0,6 (R1 10k, R2 15k)
wire("M470 784 H500", C["vo"]); wire(f"M540 784 H{EX0 - 6}", C["vo"])
add('<rect x="500" y="777" width="40" height="14" rx="2" fill="#0c1422" stroke="#cfe0ff" stroke-width="1.4"/>')
text(520, 771, "R1 10k", "wl", "middle", 'fill="#cfe0ff"')
dot(590, 784, C["vo"])
wire("M590 784 V828", C["vo"]); wire("M590 864 V876", C["vo"])
add('<rect x="583" y="828" width="14" height="36" rx="2" fill="#0c1422" stroke="#cfe0ff" stroke-width="1.4"/>')
text(604, 851, "R2 15k", "wl", "start", 'fill="#cfe0ff"')
chip(568, 885, "GND")
wlabel(648, 778, "Vo×0,6 → 27", C["vo"])
wire(f"M470 820 H584 A6 6 0 0 1 596 820 H{EX0 - 6}", C["led"])
wlabel(648, 814, "LED ← 14", C["led"])
text(480, 838, "LOW = bật LED", "wl", "start", f'fill="{C["led"]}"')
dot(470, 784, C["vo"]); dot(470, 820, C["led"])

# ---------------------------------------------------------------- I2C
wire(f"M{EX1 + 6} {py(1)} H990 V640 H1030", C["scl"])
wire("M990 520 H1030", C["scl"]); dot(990, 520, C["scl"])
wlabel(950, py(1) - 6, "SCL", C["scl"])
wire("M1030 556 H996 A6 6 0 0 0 984 556 H965 V680 H1030", C["sda"])
wire(f"M{EX1 + 6} {py(4)} H965", C["sda"]); dot(965, py(4), C["sda"])
wlabel(938, py(4) - 6, "SDA", C["sda"])

card(1030, 420, 300, 170, "#9b59b6")
text(1090, 446, "SHT31", "ct"); text(1090, 464, "Nhiệt độ · độ ẩm · I²C 0x44", "cs")
text(1042, 524, "SCL", "pinr"); text(1042, 560, "SDA", "pinr")
pin_row(1090, 496, "VIN", "3V3", 1130); pin_row(1090, 524, "GND", "GND", 1130); pin_row(1090, 552, "ADR", "GND", 1130)
photo("sht31", 1212, 470, 100, 114)
dot(1030, 520, C["scl"]); dot(1030, 556, C["sda"])

card(1030, 605, 300, 120, "#4dabf7")
text(1090, 630, "OLED SSD1306 0,96\"", "ct"); text(1090, 648, "I²C 0x3C · 128×64", "cs")
text(1042, 644, "SCL", "pinr"); text(1042, 684, "SDA", "pinr")
pin_row(1090, 676, "VCC", "3V3", 1130); pin_row(1090, 704, "GND", "GND", 1130)
photo("oled", 1218, 614, 102, 102)
dot(1030, 640, C["scl"]); dot(1030, 680, C["sda"])

# ---------------------------------------------------------------- A7680C
wire(f"M{EX1 + 6} {py(8)} H1030", C["tx2"]); wlabel(975, py(8) - 6, "TX2 → RXD", C["tx2"])
wire(f"M{EX1 + 6} {py(9)} H1030", C["rx2"]); wlabel(975, py(9) - 6, "RX2 ← TXD", C["rx2"])
card(1030, 735, 300, 200, "#38d9a9")
text(1042, 752, "RXD", "pinr"); text(1042, 788, "TXD", "pinr")
text(1090, 760, "A7680C · 4G LTE", "ct"); text(1090, 778, "UART 115200 · mức 3,3V", "cs")
pin_row(1090, 828, "VIN", "12V", 1124); text(1172, 832, "5–12V", "cs")
pin_row(1090, 856, "GND", "GND", 1124)
text(1090, 894, "Lắp SIM + anten LTE", "cs"); text(1090, 911, "trước khi cấp điện", "cs")
photo("a7680c", 1206, 790, 116, 110)
dot(1030, py(8), C["tx2"]); dot(1030, py(9), C["rx2"])

# ---------------------------------------------------------------- Nguon
add('<rect x="30" y="1090" width="1540" height="210" rx="16" fill="#0f1826" stroke="#24344d"/>')
text(52, 1120, "NGUỒN ĐIỆN", "nh")
card(50, 1138, 250, 140, NET["12V"])
photo("adapter_12v", 58, 1152, 112, 106)
text(178, 1200, "Adapter 12V 5A", "bt"); text(178, 1218, "60W · giắc 5,5 mm", "bs")
add('<path d="M300 1208 H333" stroke="#8ea4c2" stroke-width="2.4" marker-end="url(#arr)"/>')
card(338, 1138, 230, 140, NET["12V"])
photo("jack_dc", 346, 1150, 80, 110)
text(436, 1192, "Jack DC cái", "bt"); text(436, 1210, "5,5 mm, cọc vít", "bs"); text(436, 1227, "(+) 12V · (−) GND", "bs")
wire("M568 1208 H610", C["pwr"]); dot(610, 1208, C["pwr"]); wlabel(589, 1200, "12V", C["pwr"])
wire("M610 1208 V1165 H646", C["pwr"]); wire("M610 1208 V1247 H646", C["pwr"])
add('<path d="M640 1165 H650 M640 1247 H650" stroke="#ff6b6b" stroke-width="2.4" marker-end="url(#arr)"/>')


def pbox(x, y, w, h, lines, dashed=False, fill="#131d2e", stroke="#2f4262"):
    da = ' stroke-dasharray="7 5"' if dashed else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.6"{da}/>')
    cy = y + 22
    for i, s in enumerate(lines):
        text(x + w / 2, cy + i * 17, s, "bt" if i == 0 else "bs", "middle")


pbox(655, 1140, 250, 52, ["A7680C · VIN 5–12V", "dòng đỉnh ~2A khi phát sóng"])
pbox(655, 1212, 250, 70, ["Mạch hạ áp 12V → 5V", "cần mua thêm: LM2596 / MP1584", "chỉnh ra 5,0V trước khi nối"],
     dashed=True, fill="#2a1f0c", stroke="#e8890c")
add('<path d="M905 1247 H945" stroke="#e03131" stroke-width="2.4" marker-end="url(#arr)"/>')
wlabel(925, 1240, "5V", "#ff8787")
pbox(950, 1212, 270, 70, ["5V: ESP32 VIN", "Sharp Vcc (chân 6)", "Sharp V-LED (chân 1) qua 150 Ω"])
add('<path d="M1220 1247 H1259" stroke="#e8890c" stroke-width="2.4" marker-end="url(#arr)"/>')
wlabel(1240, 1240, "ổn áp", "#ffc078")
pbox(1264, 1212, 290, 70, ["3V3 (chân 3V3 của ESP32)", "SHT31 · OLED · GUVA-S12SD", "LM393 (mưa) · ATGM336H (GPS)"])
pbox(950, 1140, 604, 52, ["GND chung", "(−) adapter · GND A7680C · GND ESP32 · GND mọi cảm biến nối về một điểm"],
     fill="#1a2130", stroke="#4a5568")

# ---------------------------------------------------------------- Luu y
text(30, 1342, "LƯU Ý KHI NỐI", "nh")
NOTES = [
    "1. Không nối 12V vào VIN của ESP32 (VIN chỉ nhận 5V). Chưa có mạch hạ áp thì cắm ESP32 bằng cáp USB-C 5V; khi đó chân VIN ra ~5V cho cảm biến bụi,",
    "    adapter 12V chỉ cấp cho A7680C, vẫn phải nối GND chung.",
    "2. A7680C: dây nguồn ngắn, tiết diện lớn; gắn anten LTE và SIM trước khi cấp điện. UART của bo đã đổi mức 3,3V nên nối thẳng ESP32 (TX↔RX chéo nhau).",
    "3. Mô-đun mưa cấp 3V3 để chân AO không vượt 3,3V vào GPIO34. Tấm cảm ứng nối vào 2 chân riêng của mô-đun, không phân cực.",
    "4. Vo của cảm biến bụi có thể vượt 3,3V khi nhiều bụi: giữ cầu chia R1 10k / R2 15k (hệ số 0,6 = DUST_DIVIDER_RATIO). Tụ 220 µF đặt sát cảm biến, chân (−) về GND.",
    "5. GPIO34 và GPIO39 chỉ là chân vào. GPIO27 thuộc ADC2, dùng được vì firmware không bật WiFi. Đổi chân thì sửa cả firmware và firmware/README.md.",
    "6. I²C dùng chung SDA GPIO21 / SCL GPIO22. SHT31 ở 0x44 (ADR nối GND), OLED ở 0x3C. Bo SHT31 và OLED thường đã có điện trở kéo lên.",
    "7. GPS: anten gốm hướng lên trời, không bị nắp kim loại che. Firmware chỉ đọc GPS nên dây RX (GPIO33) có thể để trống; chân PPS không dùng.",
    "8. Cảm biến UV: cửa sổ trên nắp phải cho tia UV đi qua (kính thường, nhựa đục chặn UV). Ngoài nắng trưa chân OUT khoảng 0,5–1V.",
    "9. Thứ tự chân trên bo thật có thể khác ảnh; luôn nối theo tên in trên bo (VCC, GND, SDA, SCL, TX, RX…).",
]
for i, s in enumerate(NOTES):
    text(30, 1372 + i * 23, s, "note")
text(30, H - 18, "Ảnh linh kiện: ảnh sản phẩm của tomsonelectronics.com, joom.com, aliexpress.com, quartzcomponents.com, dfrobot.com, "
     "amazon.com, lkcg.vn, tinkersphere.com (đã tách nền); ảnh cảm biến mưa và adapter lấy từ trang cửa hàng nơi nhóm mua.", "cs")

add("</svg>")
OUT.write_text("\n".join(out), encoding="utf-8")
print(f"Da ghi {OUT} ({OUT.stat().st_size // 1024} KB)")
