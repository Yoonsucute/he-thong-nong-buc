"""Kiểm thử tự động bộ video demo HeatWatch (vai QA).

Chạy từ thư mục gốc he_thong_nong_buc:
    python bao_ve_do_an/cong_cu/kiem_tra_video_demo.py [--vong N] [--khong-ghi] [--bo-qua-vosk]

Kiểm: cú pháp SRT, khớp phụ đề–lời đọc–kịch bản–script nguồn, thời lượng băng giọng đọc,
13 cảnh × 11 nghiệp vụ, âm thanh từng câu (bắt đầu/kết thúc/câm/chạm trần/tiếng thừa),
nhận diện giọng bằng Vosk (mô hình tiếng Việt cục bộ), đồng bộ tài liệu.
Ghi kết quả vào KET_QUA_KIEM_TRA_VIDEO.md giữa hai dòng <!-- QA:BAT_DAU --> và <!-- QA:KET_THUC -->.
Thoát mã 0 khi và chỉ khi mọi mục PASS.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import importlib.util
import json
import re
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
VD = ROOT / "bao_ve_do_an" / "video_demo"
SRT = VD / "Video_Demo_HeatWatch.srt"
LOI_DOC = VD / "LOI_DOC_THUYET_MINH.txt"
KICH_BAN = VD / "KICH_BAN_VIDEO_DEMO.md"
M4A = VD / "Loi_doc_thuyet_minh.m4a"
KET_QUA = VD / "KET_QUA_KIEM_TRA_VIDEO.md"
TIEN_DO = ROOT / "TIEN_DO_DU_AN.md"
SCRIPT = ROOT / "bao_ve_do_an" / "cong_cu" / "tao_kich_ban_video_demo.py"
VOSK_ZIP = ROOT / "assets" / "models" / "vosk-model-small-vn-0.4.zip"
VOSK_DIR = ROOT / "build" / "vosk_model"

TEN_NOP = "<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4"
SO_CANH = 13
UCS = {
    "UC-01": "Đăng ký", "UC-02": "Đăng nhập", "UC-03": "Quên mật khẩu",
    "UC-04": "Xem thời tiết và dự báo 5 giờ", "UC-05": "Tìm đường tránh nóng",
    "UC-06": "Hỏi trợ lý giọng nói", "UC-07": "Kết nối Telegram", "UC-08": "Gửi dữ liệu đo",
    "UC-09": "Gửi cảnh báo nóng bức", "UC-10": "Quản lý thiết bị", "UC-11": "Quản lý người dùng",
}
VIET_TAT = ["D22CNTT03", "ESP32_01", "ESP32", "LSTM", "MQTT"]

# Ngưỡng (mọi thay đổi phải ghi lý do ở đây)
MAX_LINE = 45            # ký tự/dòng phụ đề
MAX_LINES = 2            # dòng/cue
MIN_CUE = 1.0            # giây
MAX_CPS = 20.0           # ký tự/giây
DUR_MIN, DUR_MAX = 4 * 60 + 45, 5 * 60 + 15
LECH_TONG = 1.0          # giây, tổng thời lượng ghi trong tài liệu so với thực tế
TOL_ON = 0.3             # tiếng bắt đầu trong ±0,3 s quanh mốc start
TOL_OFF = 0.3            # tiếng kết thúc trước end + 0,3 s
MAX_CAM = 1.0            # đoạn câm dài nhất cho phép giữa một câu
MAX_NGOAI = 0.5          # tiếng nằm ngoài mọi cue (một đoạn liền)
NGUONG_DB = -45.0        # dBFS khung 20 ms coi là có tiếng (trùng ngưỡng cắt lặng của script tạo)
KHUNG = 0.02
# NHAN-01 (người điều phối duyệt sau vòng 1, 20/12/2026). Ngưỡng cũ: mỗi câu ≥ 0,70.
# Ngưỡng mới: mỗi câu ≥ 0,50 VÀ trung bình ≥ 0,65 VÀ NHAN-03 PASS.
# Lý do: vosk-model-small-vn nhầm có hệ thống cả từ tiếng Việt thường trên băng TTS sạch (vd. “tiếp theo là trang
# quản trị” → “tiếp theo lại càng quảng trị”, “trạm” → “trạng/chẳng”, “đo” → “đầu”); vòng 1: trung bình 0,69,
# 28/60 câu ≥ 0,70 dù NHAN-03 xác nhận mọi câu đúng tiếng của chính nó.
# Lần 2 (người điều phối duyệt sau vòng 3): bỏ ngưỡng tuyệt đối 0,50/câu, thay bằng tiêu chí tương đối:
# mỗi câu: điểm đúng câu ≥ điểm ghép sai cao nhất của chính câu đó (băng câu i so với chữ câu j ≠ i) + 0,10;
# và trung bình điểm đúng câu ≥ 0,65. Lý do: cùng một câu dao động ±0,1 giữa các vòng (vị trí khung AAC đổi khi câu
# dời mốc): cue 36 “Em chọn tuyến…” 0,48 → ≥ 0,50 → 0,41, cue 6 “trang oép công khai…” 0,52 → ≥ 0,50 → 0,45; viết lại
# 4 câu FAIL thì lỗi chuyển sang 4 câu khác. Không dùng 0,30 vì điểm ghép sai vòng 3 lên tới 0,368 (TB 0,046, P99 0,227).
NGUONG_NHAN_CU = 0.70    # lần 1 (trước vòng 2)
NGUONG_NHAN_CU2 = 0.50   # lần 2 (vòng 2–3)
CACH_BIET = 0.10         # điểm đúng câu phải hơn điểm ghép sai cao nhất của câu đó ít nhất chừng này
NGUONG_NHAN = NGUONG_NHAN_CU2   # chỉ để đánh dấu tham khảo trong bảng, không quyết định PASS/FAIL
NGUONG_NHAN_TB = 0.65    # điểm trung bình toàn băng
# Từ cần người nghe tay (NHAN-02 chuyển thành hạng mục thủ công): khóa trong bảng phiên âm đầu KICH_BAN.
NGHE_TAY = ["D22CNTT03", "ESP32_01", "ESP32", "LSTM", "MQTT", "Start", "web", "Telegram", "Gemini"]
# Từ viết tắt đọc theo chữ cái tiếng Anh: mô hình Vosk nhỏ (vocab tiếng Việt) không có các âm "ét", "pi",
# "em", "ti"... nên thường nhận thành âm gần đúng. Vì vậy chỉ yêu cầu ≥ 50 % âm tiết then chốt xuất hiện.
NGUONG_VIET_TAT = 0.50

BAT_DAU, KET_THUC = "<!-- QA:BAT_DAU -->", "<!-- QA:KET_THUC -->"
TS_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})$")


# ---------------------------------------------------------------- tiện ích
def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def gon(s: str) -> str:
    return re.sub(r"\s+", " ", nfc(s)).strip()


def ts2s(t: str) -> float:
    m = TS_RE.match(t.strip())
    if not m:
        raise ValueError(t)
    h, mi, s, ms = map(int, m.groups())
    return h * 3600 + mi * 60 + s + ms / 1000


def fmt(sec: float) -> str:
    sec = max(0.0, sec)
    return f"{int(sec // 60)}:{sec % 60:06.3f}"


def mmss(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


class KetQua:
    def __init__(self):
        self.muc: list[tuple[str, str, bool, list[str]]] = []
        self.canh_bao: list[str] = []

    def them(self, ma: str, mo_ta: str, loi: list[str]):
        self.muc.append((ma, mo_ta, not loi, loi))


def doc_text(p: Path) -> str:
    return nfc(p.read_text(encoding="utf-8-sig"))


# ---------------------------------------------------------------- 1. SRT
def kiem_srt(kq: KetQua):
    loi_parse, cues = [], []
    try:
        raw = SRT.read_bytes()
        txt = raw.decode("utf-8-sig")
    except Exception as e:  # noqa: BLE001
        kq.them("SRT-01", "Đọc SRT UTF-8 (chấp nhận BOM)", [f"không đọc được: {e}"])
        return []
    lines = nfc(txt).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    # bỏ dòng trắng cuối file
    while lines and lines[-1] == "":
        lines.pop()
    i, blocks = 0, []
    while i < len(lines):
        if lines[i].strip() == "":
            # dòng trắng: chỉ được phép đúng 1 dòng giữa hai cue
            j = i
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            if j - i > 1:
                loi_parse.append(f"dòng {i + 1}: {j - i} dòng trắng liền nhau giữa hai cue")
            i = j
            continue
        b = [(i + 1, lines[i])]
        i += 1
        while i < len(lines) and lines[i].strip() != "":
            b.append((i + 1, lines[i]))
            i += 1
        blocks.append(b)
    kq.them("SRT-01", "Đọc SRT UTF-8 (chấp nhận BOM), tách khối", loi_parse)

    l_so, l_tg, l_se, l_tt, l_trong, l_dong, l_dai, l_ngan, l_cps = ([] for _ in range(9))
    for k, b in enumerate(blocks, 1):
        ln_so, so = b[0]
        if not so.strip().isdigit():
            l_so.append(f"khối {k} (dòng {ln_so}): dòng số thứ tự là “{so[:40]}”"
                        + (" — có thể dòng trắng thừa giữa cue" if k > 1 else ""))
            continue
        n = int(so.strip())
        if n != k:
            l_so.append(f"khối {k}: số {n}, cần {k}")
        if len(b) < 2:
            l_tg.append(f"cue {n}: thiếu dòng thời gian")
            continue
        ln_t, tline = b[1]
        m = re.match(r"^(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})$", tline)
        if not m:
            l_tg.append(f"cue {n} (dòng {ln_t}): “{tline}” sai định dạng HH:MM:SS,mmm --> HH:MM:SS,mmm")
            continue
        a, e = ts2s(m.group(1)), ts2s(m.group(2))
        if not a < e:
            l_se.append(f"cue {n}: start {m.group(1)} ≥ end {m.group(2)}")
        text_lines = [t for _, t in b[2:]]
        if not text_lines or all(not t.strip() for t in text_lines):
            l_trong.append(f"cue {n}: không có chữ")
        for ln, t in b[2:]:
            if t != t.strip():
                l_trong.append(f"cue {n} dòng {ln}: có khoảng trắng đầu/cuối dòng")
        if len(text_lines) > MAX_LINES:
            l_dong.append(f"cue {n}: {len(text_lines)} dòng (tối đa {MAX_LINES})")
        for t in text_lines:
            if len(t) > MAX_LINE:
                l_dai.append(f"cue {n}: {len(t)} ký tự > {MAX_LINE} — “{t[:50]}…”")
        joined = gon(" ".join(text_lines))
        d = e - a
        if d < MIN_CUE:
            l_ngan.append(f"cue {n}: {d:.3f} s < {MIN_CUE} s")
        if d > 0 and len(joined) / d > MAX_CPS:
            l_cps.append(f"cue {n}: {len(joined)} ký tự / {d:.2f} s = {len(joined) / d:.1f} ký tự/s > {MAX_CPS}")
        cues.append({"n": n, "start": a, "end": e, "text": joined, "lines": text_lines})

    l_thu_tu = []
    for p, q in zip(cues, cues[1:]):
        if q["start"] < p["end"]:
            l_thu_tu.append(f"cue {q['n']} bắt đầu {fmt(q['start'])} trước khi cue {p['n']} kết thúc {fmt(p['end'])}")
        if q["start"] < p["start"]:
            l_thu_tu.append(f"cue {q['n']} không tăng dần")
    kq.them("SRT-02", "Đánh số liên tục từ 1", l_so)
    kq.them("SRT-03", "Định dạng mốc HH:MM:SS,mmm --> HH:MM:SS,mmm", l_tg)
    kq.them("SRT-04", "start < end", l_se)
    kq.them("SRT-05", "Tăng dần, không chồng lấn", l_thu_tu)
    kq.them("SRT-06", "Không cue trống, không dòng trắng thừa/khoảng trắng thừa", l_trong)
    kq.them("SRT-07", f"Tối đa {MAX_LINES} dòng/cue", l_dong)
    kq.them("SRT-08", f"Mỗi dòng ≤ {MAX_LINE} ký tự", l_dai)
    kq.them("SRT-09", f"Mỗi cue ≥ {MIN_CUE} s", l_ngan)
    kq.them("SRT-10", f"Tốc độ đọc ≤ {MAX_CPS:.0f} ký tự/giây", l_cps)
    l_ngat = []
    for c in cues:
        loi, cb = kiem_ngat_dong(c)
        l_ngat += loi
        kq.canh_bao += cb
    kq.them("SRT-11", "Ngắt dòng không tách cụm từ/thuật ngữ, số–đơn vị; dòng 1 không kết thúc bằng hư từ; không dòng 1 từ",
            l_ngat)
    return cues


# ---------------------------------------------------------------- ngắt dòng
# Danh sách riêng của QA (không lấy từ script tạo để kiểm độc lập): cụm từ/thuật ngữ không được tách hai dòng.
CUM_KHONG_TACH = [
    "chỉ số nóng bức", "Thủ Dầu Một", "Lê Đức Tiến", "Phú Hòa", "cơ sở dữ liệu", "ứng dụng di động",
    "trang quản trị", "quản trị viên", "trang web", "mô hình LSTM", "giao thức MQTT", "bot Telegram",
    "trạm đo", "số đo", "máy chủ", "cảm biến", "nhiệt độ", "độ ẩm", "dự báo", "mật khẩu", "mật khẩu tạm",
    "Kết nối Telegram", "Đã kết nối", "Tắt cảnh báo", "Xem chi tiết", "Trạm 01", "Quản lý thiết bị",
    "Yêu cầu hỗ trợ", "Xin chào trợ lý", "trợ lý", "tab Bản đồ", "Bản đồ", "đăng nhập", "đăng ký", "tài khoản",
    "người dùng", "tìm đường", "tránh nóng", "nắng nóng", "giờ khởi hành", "điểm đến", "xe máy", "thời tiết",
    "Thời tiết", "Hiện tại", "cảnh báo", "mức nóng bức", "nóng bức", "lời khuyên", "sức khỏe", "phơi nhiễm",
    "quãng đường", "thời gian", "bán kính", "ki lô mét", "Lịch sử", "tệp CSV", "đợt nóng", "hệ thống",
    "trình diễn", "sản phẩm", "đồ án", "thầy cô", "liên kết", "xác minh", "Nominatim", "Valhalla",
]
CUM_SO_DON_VI = re.compile(r"\d+(?:[.,/]\d+)*\s*(?:°C|%|giờ|giây|phút|ngày|km|tháng)\b|(?:Trạm|lớp|ngày|tháng|năm)\s+\d+", re.I)
HU_TU_CUOI = {"và", "của", "các", "những", "với", "bằng", "theo", "qua", "trong", "từ", "đến", "tới", "cho", "là",
              "mà", "khi", "để", "tại", "vào", "rồi", "hoặc", "hay", "nếu", "thì", "đã", "đang", "sẽ", "được",
              "bị", "một", "mỗi", "nhờ", "rằng", "như", "cũng", "vẫn", "ở", "lúc", "gồm", "kèm", "trên", "dưới"}


def kiem_ngat_dong(c) -> tuple[list[str], list[str]]:
    """Trả (lỗi, cảnh báo) cho chỗ ngắt dòng của một cue hai dòng."""
    if len(c["lines"]) != 2:
        return [], []
    l1, l2 = c["lines"]
    joined, cut = l1 + " " + l2, len(l1)
    loi, cb = [], []
    w1, w2 = l1.split(), l2.split()
    if len(w1) == 1 or len(w2) == 1:
        loi.append(f"cue {c['n']}: dòng chỉ có 1 từ")
    if re.match(r"^[,.;:!?)]", l2):
        loi.append(f"cue {c['n']}: dòng 2 bắt đầu bằng dấu câu")
    cuoi = re.sub(r"\W+$", "", w1[-1].lower()) if w1 else ""
    # “tới/sau/trước” sau danh từ thời gian là tính từ (“năm giờ tới”), không phải giới từ treo — sửa sau vòng 3
    thoi_gian = len(w1) >= 2 and cuoi in {"tới", "sau", "trước"} and w1[-2].lower() in {"giờ", "phút", "ngày", "tuần", "tháng", "năm"}
    if w1 and not re.search(r"[,.;:!?]$", w1[-1]) and cuoi in HU_TU_CUOI and not thoi_gian:
        loi.append(f"cue {c['n']}: dòng 1 kết thúc bằng hư từ “{w1[-1]}” — “…{l1[-20:]} | {l2[:20]}…”")
    for cum in CUM_KHONG_TACH:
        for m in re.finditer(r"(?<!\w)" + re.escape(cum) + r"(?!\w)", joined, re.I):
            if m.start() < cut < m.end():
                loi.append(f"cue {c['n']}: tách cụm “{m.group(0)}” — “…{l1[-20:]} | {l2[:20]}…”")
    for m in CUM_SO_DON_VI.finditer(joined):
        if m.start() < cut < m.end():
            loi.append(f"cue {c['n']}: tách số và đơn vị “{m.group(0)}”")
    # cảnh báo (không tính FAIL): số đếm cuối dòng 1 tách khỏi danh từ nó đếm (“hơn 43.000 | số đo”, “năm | mức”)
    so_dem = {"một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười", "mươi", "trăm", "nghìn", "các", "những"}
    if w1 and not re.search(r"[,.;:!?]$", w1[-1]) and (re.fullmatch(r"\d+(?:[.,]\d+)*", w1[-1]) or w1[-1].lower() in so_dem) \
            and w2 and re.match(r"\w", w2[0]) and not CUM_SO_DON_VI.match(w1[-1] + " " + w2[0]):
        cb.append(f"cue {c['n']}: số đếm cuối dòng 1 tách khỏi danh từ — “…{l1[-20:]} | {l2[:20]}…”")
    # cảnh báo (không tính FAIL): ngắt giữa một liệt kê ngắn “a, b, c, | d”
    seg1 = [x.strip() for x in l1.split(",")]
    if l1.rstrip().endswith(",") and len(seg1) >= 3 and all(1 <= len(x.split()) <= 3 for x in seg1[-3:-1]):
        cb.append(f"cue {c['n']}: ngắt giữa một liệt kê — “…{l1[-25:]} | {l2[:20]}…”")
    return sorted(set(loi)), cb


# ---------------------------------------------------------------- nguồn: SCENES, LOI_DOC, KICH_BAN
def nap_scenes():
    spec = importlib.util.spec_from_file_location("tao_kich_ban_video_demo_qa", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # có guard __main__, không chạy main()
    out = []
    for si, sc in enumerate(mod.SCENES, 1):
        for c in sc["cues"]:
            if hasattr(mod, "cue_text") and hasattr(mod, "cue_speak"):
                # chữ đọc hiệu lực = đúng hàm script dùng để tạo giọng (speak viết tay + thay PHONETIC)
                text, speak = mod.cue_text(c), mod.cue_speak(c)
            elif isinstance(c, str):
                text, speak = c, None
            else:
                text = c.get("text") or c.get("show") or c.get("hien")
                speak = c.get("speak") or c.get("say") or c.get("doc")
            text = gon(text)
            speak = gon(speak) if speak else None
            out.append({"scene": si, "text": text, "speak": speak if speak and speak != text else None})
    return mod.SCENES, out


def doc_loi_doc():
    cues, total = [], None
    t = doc_text(LOI_DOC)
    m = re.search(r"Tổng thời lượng[^0-9]*(\d+):(\d{2})", t)
    if m:
        total = int(m.group(1)) * 60 + int(m.group(2))
    re_cue = re.compile(r"^\s*(\d+)\.\s*\((\d{2}:\d{2}:\d{2},\d{3})\s*→\s*(\d{2}:\d{2}:\d{2},\d{3})\)\s*(.*)$")
    re_doc = re.compile(r"^\s*(?:[-–—→↳*]\s*)?\(?\s*đọc là\s*:\s*(.*?)\)?\s*$", re.I)
    for line in t.splitlines():
        m = re_cue.match(line)
        if m:
            cues.append({"n": int(m.group(1)), "start": ts2s(m.group(2)), "end": ts2s(m.group(3)),
                         "text": gon(m.group(4)), "speak": None})
            continue
        m = re_doc.match(line)
        if m and cues:
            cues[-1]["speak"] = gon(m.group(1).strip().strip("“”\""))
    return cues, total


def doc_kich_ban():
    t = doc_text(KICH_BAN)
    total = None
    m = re.search(r"Tổng thời lượng[^0-9]*(\d+):(\d{2})", t)
    if m:
        total = int(m.group(1)) * 60 + int(m.group(2))
    parts = re.split(r"(?m)^## Cảnh (\d+)\.", t)
    dau = parts[0]
    scenes = []
    for k in range(1, len(parts), 2):
        so, body = int(parts[k]), parts[k + 1]
        title = body.splitlines()[0].strip()
        mn = re.search(r"\*\*Nghiệp vụ:\*\*\s*(.*)", body)
        ucs = sorted(set(re.findall(r"UC-\d{2}", mn.group(1)))) if mn else []
        rows = []
        for line in body.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
            if len(cells) >= 3 and cells[0].isdigit():
                mt = re.match(r"^((?:\d{2}:)?\d{2}:\d{2},\d{3})\s*→\s*((?:\d{2}:)?\d{2}:\d{2},\d{3})$", cells[1])
                if mt:
                    def full(x):
                        return x if x.count(":") == 2 else "00:" + x
                    rows.append({"n": int(cells[0]), "start": ts2s(full(mt.group(1))), "end": ts2s(full(mt.group(2))),
                                 "text": gon(re.sub(r"<br\s*/?>", " ", cells[2]).replace("\\|", "|")),
                                 "lines": re.split(r"<br\s*/?>", cells[2]),
                                 "speak": (gon(cells[3]) if len(cells) > 3 and cells[3] and "như phụ đề" not in cells[3]
                                           else None)})
        scenes.append({"so": so, "title": title, "nghiep_vu": mn.group(1).strip() if mn else None,
                       "ucs": ucs, "rows": rows, "body": body})
    # bảng phiên âm ở phần đầu
    phien_am = {}
    for line in dau.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`*") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] and not set(cells[0]) <= set("-: ") and "phụ đề" not in cells[0].lower():
            phien_am[cells[0].replace("\\_", "_")] = cells[1].strip("“”\"")
    return t, dau, scenes, total, phien_am


def so_khop_cue(ten_a, a, ten_b, b, so_gio=True, tol=0.0015):
    loi = []
    if len(a) != len(b):
        loi.append(f"số câu: {ten_a} {len(a)}, {ten_b} {len(b)}")
    for x, y in zip(a, b):
        if x["n"] != y["n"]:
            loi.append(f"thứ tự: {ten_a} câu {x['n']} ↔ {ten_b} câu {y['n']}")
            continue
        if so_gio and (abs(x["start"] - y["start"]) > tol or abs(x["end"] - y["end"]) > tol):
            loi.append(f"câu {x['n']}: mốc {ten_a} {fmt(x['start'])}–{fmt(x['end'])} ≠ {ten_b} {fmt(y['start'])}–{fmt(y['end'])}")
        if x["text"] != y["text"]:
            loi.append(f"câu {x['n']}: chữ khác — {ten_a} “{x['text'][:60]}” / {ten_b} “{y['text'][:60]}”")
    return loi


# ---------------------------------------------------------------- âm thanh
def ffmpeg_exe():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def giai_ma(rate: int | None) -> tuple[np.ndarray, int]:
    cmd = [ffmpeg_exe(), "-v", "error", "-i", str(M4A), "-ac", "1"]
    if rate:
        cmd += ["-ar", str(rate)]
    cmd += ["-f", "s16le", "-acodec", "pcm_s16le", "-"]
    if rate is None:
        probe = subprocess.run([ffmpeg_exe(), "-i", str(M4A)], capture_output=True)
        m = re.search(rb"(\d+) Hz", probe.stderr)
        rate = int(m.group(1)) if m else 24000
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype="<i2"), rate


def khung_co_tieng(x: np.ndarray, sr: int) -> np.ndarray:
    n = int(KHUNG * sr)
    k = len(x) // n
    f = x[: k * n].astype(np.float64).reshape(k, n) / 32768.0
    rms = np.sqrt((f ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms) > NGUONG_DB


def doan_lien(mask: np.ndarray, gia_tri=True):
    """Danh sách (bắt đầu, kết thúc) theo giây của các đoạn liền có mask == gia_tri."""
    out, start = [], None
    for i, v in enumerate(mask):
        if v == gia_tri and start is None:
            start = i
        elif v != gia_tri and start is not None:
            out.append((start * KHUNG, i * KHUNG))
            start = None
    if start is not None:
        out.append((start * KHUNG, len(mask) * KHUNG))
    return out


def kiem_am_thanh(kq: KetQua, cues, pcm16k):
    voiced = khung_co_tieng(pcm16k, 16000)
    nf = len(voiced)

    def idx(t):
        return min(nf, max(0, int(round(t / KHUNG))))

    l_on, l_off, l_cam, l_ngoai = [], [], [], []
    do_cue = []
    for i, c in enumerate(cues):
        a, e = c["start"], c["end"]
        nxt = cues[i + 1]["start"] if i + 1 < len(cues) else nf * KHUNG
        w0, w1 = idx(a - TOL_ON), idx(max(e, nxt - TOL_ON))
        seg = np.nonzero(voiced[w0:w1])[0]
        if len(seg) == 0:
            l_on.append(f"cue {c['n']}: không có tiếng trong {fmt(a - TOL_ON)}–{fmt(max(e, nxt - TOL_ON))}")
            do_cue.append(None)
            continue
        on = (w0 + seg[0]) * KHUNG
        off = (w0 + seg[-1] + 1) * KHUNG
        if abs(on - a) > TOL_ON:
            l_on.append(f"cue {c['n']}: tiếng bắt đầu {fmt(on)}, mốc {fmt(a)}, lệch {on - a:+.2f} s (cho phép ±{TOL_ON})")
        if off > e + TOL_OFF:
            l_off.append(f"cue {c['n']}: tiếng kết thúc {fmt(off)} > end {fmt(e)} + {TOL_OFF} s (thừa {off - e:.2f} s)")
        cam = [(s0, s1) for s0, s1 in doan_lien(voiced[idx(on):idx(off)], False)]
        dai = max((s1 - s0 for s0, s1 in cam), default=0.0)
        if dai > MAX_CAM:
            s0, s1 = max(cam, key=lambda p: p[1] - p[0])
            l_cam.append(f"cue {c['n']}: câm {dai:.2f} s ở {fmt(on + s0)}–{fmt(on + s1)} (> {MAX_CAM} s)")
        do_cue.append((on, off, dai))
    # tiếng ngoài mọi cue
    ngoai = voiced.copy()
    for c in cues:
        ngoai[idx(c["start"] - TOL_ON): idx(c["end"] + TOL_OFF)] = False
    tong_ngoai = 0.0
    for s0, s1 in doan_lien(ngoai, True):
        tong_ngoai += s1 - s0
        if s1 - s0 > MAX_NGOAI:
            l_ngoai.append(f"có tiếng ngoài mọi cue {fmt(s0)}–{fmt(s1)} ({s1 - s0:.2f} s > {MAX_NGOAI} s)")
    kq.them("AM-01", f"Tiếng bắt đầu trong ±{TOL_ON} s quanh mốc start mỗi cue", l_on)
    kq.them("AM-02", f"Tiếng kết thúc trước end + {TOL_OFF} s", l_off)
    kq.them("AM-03", f"Không câm > {MAX_CAM} s giữa một cue (cắt/mất tiếng)", l_cam)
    kq.them("AM-05", f"Không có tiếng ngoài mọi cue > {MAX_NGOAI} s", l_ngoai)
    return do_cue, tong_ngoai


# ---------------------------------------------------------------- chuẩn hóa tiếng Việt cho nhận diện
CHU_SO = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
TONES = {"\u0300", "\u0301", "\u0303", "\u0309", "\u0323"}
TUONG_DUONG = {"tư": "bốn", "mốt": "một", "lăm": "năm", "nhăm": "năm", "lẻ": "linh", "ngàn": "nghìn"}


def hang_chuc(n: int) -> list[str]:
    if n < 10:
        return [CHU_SO[n]]
    c, d = divmod(n, 10)
    out = ["mười"] if c == 1 else [CHU_SO[c], "mươi"]
    if d == 1:
        out.append("một" if c == 1 else "mốt")
    elif d == 5:
        out.append("lăm")
    elif d:
        out.append(CHU_SO[d])
    return out


def so_thanh_chu(n: int) -> list[str]:
    if n < 100:
        return hang_chuc(n)
    if n < 1000:
        t, r = divmod(n, 100)
        out = [CHU_SO[t], "trăm"]
        if r == 0:
            return out
        return out + (["linh", CHU_SO[r]] if r < 10 else hang_chuc(r))
    if n < 1_000_000:
        t, r = divmod(n, 1000)
        out = so_thanh_chu(t) + ["nghìn"]
        if r == 0:
            return out
        if r < 100:
            out += ["không", "trăm"] + (["linh", CHU_SO[r]] if r < 10 else hang_chuc(r))
            return out
        return out + so_thanh_chu(r)
    return [CHU_SO[int(ch)] for ch in str(n)]


def canon(syl: str) -> str:
    """Dạng chuẩn của âm tiết: thanh điệu tách ra cuối (để “hoà” = “hòa”), gộp cách đọc số tương đương."""
    syl = nfc(syl)
    syl = TUONG_DUONG.get(syl, syl)
    d = unicodedata.normalize("NFD", syl)
    tone = [ch for ch in d if ch in TONES]
    base = nfc("".join(ch for ch in d if ch not in TONES))
    return base + (tone[0] if tone else "")


def am_tiet_tho(text: str) -> list[str]:
    """Âm tiết dạng chữ thường (NFC), số viết bằng chữ; “03” đọc từng chữ số."""
    t = nfc(text).lower().replace("_", " ")
    out = []
    for tok in re.findall(r"\w+", t):
        for run in re.findall(r"\d+|[^\d\W]+", tok):
            if run.isdigit():
                words = [CHU_SO[int(ch)] for ch in run] if (run.startswith("0") and len(run) > 1) or len(run) > 6 \
                    else so_thanh_chu(int(run))
                out += words
            else:
                out.append(run)
    return out


def am_tiet(text: str) -> list[str]:
    return [canon(w) for w in am_tiet_tho(text)]


def tu_ngoai_tu_dien(model_dir: Path, words: set[str]) -> set[str]:
    """Hỏi chính mô hình Vosk từ nào không có trong từ điển (cảnh báo khi nạp ngữ pháp), chạy ở tiến trình con
    để đọc được log C++ trên stderr."""
    code = ("import sys, json, vosk\nvosk.SetLogLevel(0)\nm = vosk.Model(sys.argv[1])\n"
            "w = json.loads(sys.stdin.read())\nvosk.KaldiRecognizer(m, 16000, json.dumps(w, ensure_ascii=False))\n")
    p = subprocess.run([sys.executable, "-c", code, str(model_dir)], input=json.dumps(sorted(words), ensure_ascii=False),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {nfc(m) for m in re.findall(r"missing in vocabulary: '([^']*)'", p.stderr)}


def tien_xu_ly(seg: np.ndarray) -> np.ndarray:
    """Đệm 0,5 s hai đầu và thêm nhiễu rất nhỏ (±16/32768 ≈ −66 dBFS, hạt giống cố định).
    Lý do: băng TTS có lặng tuyệt đối (mẫu 0) và câu bắt đầu đột ngột, làm Vosk hay nghe sai âm tiết đầu
    (thử nghiệm vòng 1: “Hệ thống gồm” → “kẻ khốn cùng” khi không đệm). Không đổi biên độ tiếng nói."""
    rng = np.random.default_rng(0)
    pad = np.zeros(8000, dtype=np.int32)
    x = np.concatenate([pad, seg.astype(np.int32), pad])
    x = x + rng.integers(-16, 17, len(x))
    return np.clip(x, -32768, 32767).astype(np.int16)


def diem(ref: list[str], hyp: list[str]) -> float:
    if not ref and not hyp:
        return 1.0
    return difflib.SequenceMatcher(None, ref, hyp, autojunk=False).ratio()


def ti_le_co_mat(key: list[str], hyp: list[str]) -> tuple[int, int]:
    pool = list(hyp)
    hit = 0
    for k in key:
        if k in pool:
            pool.remove(k)
            hit += 1
    return hit, len(key)


def nap_vosk():
    import vosk
    vosk.SetLogLevel(-1)
    model_dir = VOSK_DIR / "vosk-model-small-vn-0.4"
    if not (model_dir / "am" / "final.mdl").exists():
        VOSK_DIR.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(VOSK_ZIP) as z:
            z.extractall(VOSK_DIR)
    return vosk, vosk.Model(str(model_dir)), model_dir


def nhan_dien(vosk, model, pcm: np.ndarray) -> str:
    rec = vosk.KaldiRecognizer(model, 16000)
    b = pcm.astype("<i2").tobytes()
    parts = []
    for k in range(0, len(b), 8000):
        if rec.AcceptWaveform(b[k:k + 8000]):
            parts.append(json.loads(rec.Result()).get("text", ""))
    parts.append(json.loads(rec.FinalResult()).get("text", ""))
    return " ".join(p for p in parts if p).strip()


# ---------------------------------------------------------------- tài liệu
def muc(text: str, tieu_de_re: str, cap: str) -> str:
    m = re.search(tieu_de_re, text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(rf"(?m)^{cap} ", rest)
    return text[m.start(): m.end() + (n.start() if n else len(rest))]


def kiem_so_lieu(ten: str, doan: str, so_canh: int, so_cau: int, tong: float) -> list[str]:
    loi = []
    if not doan:
        return [f"{ten}: không tìm thấy mục cần kiểm"]
    phang = gon(doan.replace("**", ""))
    if not re.search(rf"\b{so_canh} cảnh\b", phang):
        loi.append(f"{ten}: không nêu “{so_canh} cảnh”")
    for m in re.finditer(r"\b(\d+) cảnh\b", phang):
        if int(m.group(1)) >= 10 and int(m.group(1)) != so_canh:
            loi.append(f"{ten}: ghi “{m.group(0)}” ≠ thực tế {so_canh}")
    if not re.search(rf"\b{so_cau} câu\b", phang):
        loi.append(f"{ten}: không nêu “{so_cau} câu (phụ đề)”")
    for m in re.finditer(r"\b(\d+) câu(?: phụ đề)?\b", phang):
        if int(m.group(1)) >= 10 and int(m.group(1)) != so_cau:
            loi.append(f"{ten}: ghi “{m.group(0)}” ≠ thực tế {so_cau}")
    tgs = [int(a) * 60 + int(b) for a, b in re.findall(r"\b(\d{1,2}):(\d{2})\b", phang)]
    if not any(abs(x - tong) <= LECH_TONG for x in tgs):
        loi.append(f"{ten}: không nêu tổng thời lượng {mmss(tong)} (±{LECH_TONG:.0f} s); các mốc thấy: "
                   + (", ".join(mmss(x) for x in tgs) or "không có"))
    return loi


# ---------------------------------------------------------------- báo cáo
def esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def ghi_ket_qua(vong, kq: KetQua, bang_uc, bang_vt, bang_nhan, tom_tat, nghe_tay):
    text = KET_QUA.read_text(encoding="utf-8") if KET_QUA.exists() else ""
    cu = ""
    if BAT_DAU in text and KET_THUC in text:
        cu = text[text.index(BAT_DAU): text.index(KET_THUC)]
    lich_su = {}
    for m in re.finditer(r"(?m)^- Vòng (\d+) – (.*)$", cu):
        lich_su[int(m.group(1))] = m.group(2)
    so_pass = sum(1 for x in kq.muc if x[2])
    lich_su[vong] = f"{so_pass}/{len(kq.muc)} PASS ({dt.datetime.now():%d/%m/%Y %H:%M})"

    L = [BAT_DAU, "## 4. Kiểm thử tự động bộ video mới", "",
         f"Chạy `python bao_ve_do_an/cong_cu/kiem_tra_video_demo.py --vong {vong}` lúc "
         f"{dt.datetime.now():%d/%m/%Y %H:%M}. **Vòng {vong}: {so_pass}/{len(kq.muc)} mục PASS"
         + (" — ĐẠT.**" if so_pass == len(kq.muc) else " — CHƯA ĐẠT.**"), "",
         tom_tat, "", "Lịch sử các vòng:", ""]
    L += [f"- Vòng {k} – {v}" for k, v in sorted(lich_su.items())]
    L += ["", "| Mã | Mục kiểm | Kết quả | Chi tiết lỗi |", "|---|---|---|---|"]
    for ma, mo_ta, ok, loi in kq.muc:
        chi_tiet = "" if ok else "; ".join(esc(x) for x in loi[:8]) + (f"; … (+{len(loi) - 8})" if len(loi) > 8 else "")
        L.append(f"| {ma} | {esc(mo_ta)} | {'PASS' if ok else '**FAIL**'} | {chi_tiet} |")
    if kq.canh_bao:
        L += ["", "Cảnh báo (không tính FAIL, nên xem lại):", ""] + [f"- {esc(x)}" for x in kq.canh_bao]
    L += ["", "### Tick chéo nghiệp vụ × cảnh (theo dòng Nghiệp vụ trong kịch bản)", ""] + bang_uc
    L += ["", "### Thay đổi tiêu chí nhận diện (duyệt sau vòng 1)", "",
          f"- **NHAN-01** — ngưỡng cũ: mỗi câu ≥ {NGUONG_NHAN_CU:.2f}. Ngưỡng mới: mỗi câu ≥ {NGUONG_NHAN:.2f} **và** trung bình "
          f"≥ {NGUONG_NHAN_TB:.2f} **và** NHAN-03 PASS. Lý do: mô hình Vosk small-vn nhầm có hệ thống cả từ tiếng Việt thường trên băng "
          "TTS sạch, nên ngưỡng 0,70/câu đo giới hạn của mô hình chứ không đo chất lượng băng. Bằng chứng vòng 1: "
          "“tiếp theo là trang quản trị” → “tiếp theo lại càng quảng trị” (0,50); “Khi trời quá nóng” → “cty chạy quá nóng”; "
          "“trạm” → “trạng/chẳng”, “đo” → “đầu” lặp lại ở nhiều câu; trung bình 0,69, chỉ 28/60 câu ≥ 0,70, trong khi NHAN-03 "
          "xác nhận cả 60 câu đều khớp chữ của chính nó hơn mọi câu khác (không lệch, không mất tiếng).",
          "- **NHAN-02** (phát âm từ viết tắt) — bỏ khỏi PASS/FAIL, chuyển thành hạng mục nghe tay ở cuối mục này. Lý do: các âm "
          "đọc chữ cái tiếng Anh (ét, pê, kiu, oép, xờ, giem…) không có trong từ điển mô hình (đã hỏi trực tiếp mô hình), nên Vosk "
          "không thể xác nhận đúng/sai. Bảng dưới chỉ để tham khảo.", "",
          "### Thay đổi tiêu chí nhận diện lần 2 (duyệt sau vòng 3)", "",
          f"- **NHAN-01** — ngưỡng cũ: mỗi câu ≥ {NGUONG_NHAN_CU2:.2f}. Tiêu chí mới (tương đối, bỏ ngưỡng tuyệt đối cố định): "
          f"với mỗi câu, điểm đúng câu ≥ điểm ghép sai cao nhất của chính câu đó + {CACH_BIET:.2f} (ghép sai = băng câu i chấm với "
          f"chữ câu j ≠ i); và trung bình điểm đúng câu ≥ {NGUONG_NHAN_TB:.2f}.",
          "- Lý do: cùng một câu dao động khoảng ±0,1 giữa các vòng vì vị trí khung AAC đổi khi câu dời mốc giờ "
          "(cue 36 “Em chọn tuyến và bấm bắt đầu…”, chữ không đổi: 0,48 ở vòng 1 → ≥ 0,50 ở vòng 2 → 0,41 ở vòng 3; cue 6 "
          "“trang oép công khai…”: 0,52 → ≥ 0,50 → 0,45). Viết lại 4 câu FAIL ở vòng 2 (cũ 4, 6, 30, 41) thì vòng 3 lại có "
          "4 câu khác FAIL (6, 7, 33, 36): lỗi chuyển chỗ, ngưỡng 0,50 nằm trong vùng nhiễu của mô hình.",
          "- Vì sao không dùng ngưỡng tuyệt đối 0,30: phân bố điểm ghép sai đo trên băng vòng 3 (63 × 62 = 3906 cặp):",
          "",
          "  | Chỉ số | Điểm ghép sai |",
          "  |---|---|",
          "  | Trung bình | 0,046 |",
          "  | Trung vị | 0,000 |",
          "  | Phân vị 99 | 0,227 |",
          "  | Cao nhất | 0,368 (băng câu 19 so với chữ câu 9, hai câu cùng nói “máy chủ… số đo… mô hình LSTM”) |",
          "",
          "  Một câu ghép sai có thể đạt 0,368 nên ngưỡng 0,30 không phân biệt được đúng/sai câu; ngưỡng tương đối so mỗi câu "
          "với mức nền của chính nó.",
          f"- Câu mất tiếng hoặc hỏng hẳn vẫn FAIL: khi đó bản nhận diện rỗng hoặc vô nghĩa, điểm đúng câu ≈ điểm ghép sai, "
          f"không vượt được mức ghép sai cao nhất + {CACH_BIET:.2f}. Câu bị lệch sang câu khác cũng FAIL vì điểm ghép sai cao hơn "
          "điểm đúng.",
          "- NHAN-03 giữ nguyên để so lịch sử các vòng; từ vòng 4 điều kiện của nó trùng với điều kiện mỗi câu của NHAN-01.", ""]
    L += ["", "### Nhận diện các từ viết tắt (tham khảo, Vosk vosk-model-small-vn-0.4, chạy cục bộ)", "",
          "Phiên âm đọc từ bảng “Cách đọc từ viết tắt” đầu kịch bản. Cột “có mặt” đếm âm tiết then chốt (có trong từ điển "
          "mô hình) xuất hiện trong bản nhận diện của câu.", ""] + bang_vt
    L += ["", "### Điểm nhận diện từng câu", "",
          f"Điểm = SequenceMatcher theo âm tiết giữa chữ đọc (chữ thường, bỏ dấu câu, số viết thành chữ, thanh điệu chuẩn hóa vị trí) "
          f"và bản nhận diện. Đạt khi cách biệt (điểm − ghép sai cao nhất) ≥ {CACH_BIET:.2f} và trung bình điểm ≥ {NGUONG_NHAN_TB:.2f}. Cột “Điểm” bỏ các âm tiết không có trong từ điển của mô hình Vosk "
          "(hỏi trực tiếp mô hình; vd. Flutter, web, ét): những từ này không bao giờ xuất hiện trong kết quả nhận diện nên "
          "chỉ đo giới hạn của mô hình, không đo chất lượng băng. Điểm thô (tính cả các từ đó) ghi để tham khảo. "
          "Mỗi đoạn được đệm 0,5 s và thêm nhiễu ≈ −66 dBFS trước khi nhận diện (xem `tien_xu_ly`).",
          ""] + bang_nhan
    L += ["", "### Hạng mục người dùng tự làm (không tính PASS/FAIL)", "",
          "- Điền số thứ tự (STT) trong danh sách lớp vào tên file `" + TEN_NOP + "`.",
          "- Quay màn hình thật: trạm ESP32_01, điện thoại (app b11), Telegram, Chrome trang web và /admin; ghép với băng giọng đọc và SRT.",
          "- Cắm điện trạm ESP32_01 (đang rút điện) để quay màn hình OLED đổi số và nhận tin Telegram thật.",
          "- Quyết định có xóa dữ liệu nạp thử trong MySQL hay không (`python tool/seed_demo_12h.py --rollback`).",
          "- Nghe tay băng `Loi_doc_thuyet_minh.m4a` ở các câu dưới, xác nhận giọng đọc đúng phiên âm và nghe tự nhiên "
          "(thay cho NHAN-02):", ""]
    L += [f"  - {esc(x)}" for x in nghe_tay] or ["  - (không tìm thấy câu nào)"]
    L += [KET_THUC]
    khoi = "\n".join(L)
    if BAT_DAU in text and KET_THUC in text:
        text = text[: text.index(BAT_DAU)] + khoi + text[text.index(KET_THUC) + len(KET_THUC):]
    else:
        text = text.rstrip("\n") + "\n\n" + khoi + "\n"
    KET_QUA.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vong", type=int, default=None)
    ap.add_argument("--khong-ghi", action="store_true", help="không ghi vào KET_QUA")
    ap.add_argument("--bo-qua-vosk", action="store_true", help="bỏ qua nhận diện giọng (NHAN-01/03 FAIL)")
    args = ap.parse_args()

    kq = KetQua()
    theo_doi = [SRT, LOI_DOC, KICH_BAN, M4A, SCRIPT]
    mtime0 = {f: f.stat().st_mtime_ns if f.exists() else None for f in theo_doi}
    srt = kiem_srt(kq)

    # 2. Khớp
    try:
        scenes_raw, sc_cues = nap_scenes()
    except Exception as e:  # noqa: BLE001
        scenes_raw, sc_cues = [], []
        kq.them("KHOP-00", "Nạp SCENES từ script nguồn", [f"lỗi import: {e}"])
    ld, ld_total = doc_loi_doc()
    kb_text, kb_dau, kb_scenes, kb_total, phien_am = doc_kich_ban()
    kb_rows = [r for s in kb_scenes for r in s["rows"]]
    kq.them("KHOP-01", "SRT ↔ LOI_DOC: số câu, thứ tự, mốc giờ, chữ", so_khop_cue("SRT", srt, "LOI_DOC", ld))
    l_k2 = so_khop_cue("SRT", srt, "KICH_BAN", kb_rows)
    for x, y in zip(srt, kb_rows):
        if x["n"] == y["n"] and x["text"] == y["text"] and [gon(t) for t in x["lines"]] != [gon(t) for t in y["lines"]]:
            l_k2.append(f"câu {x['n']}: ngắt dòng khác — SRT {x['lines']} / KICH_BAN {y['lines']}")
    kq.them("KHOP-02", "SRT ↔ bảng câu trong KICH_BAN: số câu, thứ tự, mốc giờ, chữ, ngắt dòng", l_k2)
    sc_as_cue = [{"n": k, "start": 0, "end": 0, "text": c["text"]} for k, c in enumerate(sc_cues, 1)]
    kq.them("KHOP-03", "SRT ↔ SCENES trong tao_kich_ban_video_demo.py: số câu, chữ",
            so_khop_cue("SRT", srt, "SCENES", sc_as_cue, so_gio=False))
    l4 = []
    for k, (x, y) in enumerate(zip(ld, sc_cues), 1):
        if (x.get("speak") or None) != y["speak"]:
            l4.append(f"câu {k}: LOI_DOC đọc là “{x.get('speak')}” ≠ SCENES (cue_speak) “{y['speak']}”")
    for x, r in zip(ld, kb_rows):
        if (x.get("speak") or None) != r.get("speak"):
            l4.append(f"câu {x['n']}: LOI_DOC đọc là “{x.get('speak')}” ≠ cột Đọc là của KICH_BAN “{r.get('speak')}”")
    # cảnh của từng câu trong KICH_BAN phải trùng cảnh trong SCENES
    kb_scene_of = {r["n"]: s["so"] for s in kb_scenes for r in s["rows"]}
    for k, y in enumerate(sc_cues, 1):
        if kb_scene_of.get(k) not in (None, y["scene"]):
            l4.append(f"câu {k}: KICH_BAN đặt ở cảnh {kb_scene_of.get(k)}, SCENES ở cảnh {y['scene']}")
    kq.them("KHOP-04", "Chữ đọc (speak/“đọc là”) LOI_DOC ↔ SCENES; câu nằm đúng cảnh", l4)

    # 3. Thời lượng
    l_tg1, l_tg2, l_tg3 = [], [], []
    try:
        pcm_goc, sr_goc = giai_ma(None)
        pcm16 = giai_ma(16000)[0]
        dur = len(pcm_goc) / sr_goc
    except Exception as e:  # noqa: BLE001
        pcm_goc, sr_goc, pcm16, dur = None, 0, None, 0.0
        l_tg1.append(f"không giải mã được m4a: {e}")
    if pcm_goc is not None:
        if not DUR_MIN <= dur <= DUR_MAX:
            l_tg1.append(f"m4a dài {mmss(dur)} ({dur:.2f} s), cần {mmss(DUR_MIN)}–{mmss(DUR_MAX)}")
        if srt and srt[-1]["end"] > dur + 0.001:
            l_tg2.append(f"cue cuối {srt[-1]['n']} kết thúc {fmt(srt[-1]['end'])} > hết băng {fmt(dur)}")
        for ten, v in (("KICH_BAN", kb_total), ("LOI_DOC", ld_total)):
            if v is None:
                l_tg3.append(f"{ten}: không ghi “Tổng thời lượng m:ss”")
            elif abs(v - dur) > LECH_TONG:
                l_tg3.append(f"{ten}: ghi {mmss(v)}, thực tế {dur:.2f} s (lệch {v - dur:+.2f} s > {LECH_TONG:.0f} s)")
    kq.them("TG-01", f"Băng m4a (giải mã thật) dài {mmss(DUR_MIN)}–{mmss(DUR_MAX)}", l_tg1)
    kq.them("TG-02", "Cue cuối kết thúc ≤ hết băng", l_tg2)
    kq.them("TG-03", f"Tổng thời lượng ghi trong KICH_BAN/LOI_DOC lệch thực tế ≤ {LECH_TONG:.0f} s", l_tg3)

    # 4. Cảnh & nghiệp vụ
    l_c = []
    if len(kb_scenes) != SO_CANH:
        l_c.append(f"KICH_BAN có {len(kb_scenes)} cảnh, cần {SO_CANH}")
    if [s["so"] for s in kb_scenes] != list(range(1, len(kb_scenes) + 1)):
        l_c.append("số cảnh trong KICH_BAN không liên tục: " + ", ".join(str(s["so"]) for s in kb_scenes))
    if scenes_raw and len(scenes_raw) != SO_CANH:
        l_c.append(f"SCENES có {len(scenes_raw)} cảnh, cần {SO_CANH}")
    for s in kb_scenes:
        if s["nghiep_vu"] is None:
            l_c.append(f"cảnh {s['so']}: thiếu dòng “- **Nghiệp vụ:**”")
        if not s["rows"]:
            l_c.append(f"cảnh {s['so']}: không có bảng câu")
    kq.them("CANH-01", f"Đúng {SO_CANH} cảnh, mỗi cảnh có dòng Nghiệp vụ và bảng câu", l_c)
    l_uc = [f"{uc} {ten}: không có trong dòng Nghiệp vụ của cảnh nào"
            for uc, ten in UCS.items() if not any(uc in s["ucs"] for s in kb_scenes)]
    kq.them("CANH-02", "Đủ 11 nghiệp vụ UC-01…UC-11", l_uc)
    bang_uc = ["| Nghiệp vụ | " + " | ".join(f"C{s['so']}" for s in kb_scenes) + " | Đạt |",
               "|---|" + "---|" * (len(kb_scenes) + 1)]
    for uc, ten in UCS.items():
        o = ["✓" if uc in s["ucs"] else "" for s in kb_scenes]
        bang_uc.append(f"| {uc} {ten} | " + " | ".join(o) + f" | {'✅' if '✓' in o else '❌'} |")

    # 5. Âm thanh
    do_cue = []
    if pcm16 is not None and srt:
        do_cue, tong_ngoai = kiem_am_thanh(kq, srt, pcm16)
        dinh = int(np.abs(pcm_goc.astype(np.int32)).max())
        so_tran = int(np.count_nonzero((pcm_goc >= 32767) | (pcm_goc <= -32768)))
        kq.them("AM-04", "Không mẫu nào chạm trần 16-bit (|mẫu| ≥ 32767)",
                [f"{so_tran} mẫu chạm trần (đỉnh {dinh})"] if so_tran else [])
    else:
        for ma in ("AM-01", "AM-02", "AM-03", "AM-04", "AM-05"):
            kq.them(ma, "Âm thanh", ["không có băng hoặc SRT để kiểm"])
        dinh = 0

    # 6. Vosk
    bang_nhan = ["| # | Điểm (bỏ từ ngoài từ điển) | Điểm thô | Âm tiết ngoài từ điển Vosk | Chữ đọc (chuẩn hóa) | Vosk nghe được |",
                 "|---|---|---|---|---|---|"]
    bang_vt = ["| Câu | Từ | Phiên âm | Âm tiết then chốt có mặt / có trong từ điển | Ngoài từ điển | Bản nhận diện đoạn đó | Đạt |",
               "|---|---|---|---|---|---|---|"]
    l_n1, l_n2, l_n3 = [], [], []
    refs_iv, hyps = [], []
    if args.bo_qua_vosk or pcm16 is None:
        l_n1.append("bỏ qua nhận diện (--bo-qua-vosk hoặc không có băng)")
        l_n2.append("bỏ qua nhận diện")
        l_n3.append("bỏ qua nhận diện")
    else:
        try:
            vosk, model, model_dir = nap_vosk()
        except Exception as e:  # noqa: BLE001
            vosk = model = None
            l_n1.append(f"không nạp được Vosk: {e}")
            l_n2.append("không nạp được Vosk")
        if model is not None:
            if not phien_am:
                l_n2.append("KICH_BAN chưa có bảng phiên âm từ viết tắt ở phần đầu (trước “## Cảnh 1”)")
            # chữ đọc: “đọc là” trong LOI_DOC (cùng lần tạo với băng) > speak trong SCENES (khớp theo chữ hiển thị) > chữ hiển thị
            ld_speak = {x["n"]: x["speak"] for x in ld if x.get("speak")}
            sc_speak = {x["text"]: x["speak"] for x in sc_cues if x["speak"]}
            speaks = [ld_speak.get(c["n"]) or sc_speak.get(c["text"]) or c["text"] for c in srt]
            tat_ca = set()
            for sp in speaks + list(phien_am.values()):
                tat_ca |= set(am_tiet_tho(sp))
            oov = tu_ngoai_tu_dien(model_dir, tat_ca)
            for i, c in enumerate(srt):
                prev_end = srt[i - 1]["end"] if i else 0.0
                nxt = srt[i + 1]["start"] if i + 1 < len(srt) else len(pcm16) / 16000
                a = max(c["start"] - 0.25, prev_end)
                b = min(c["end"] + 0.25, nxt)
                hyp_text = nhan_dien(vosk, model, tien_xu_ly(pcm16[int(a * 16000): int(b * 16000)]))
                speak = speaks[i]
                tho = am_tiet_tho(speak)
                ref_all = [canon(w) for w in tho]
                ref_iv = [canon(w) for w in tho if w not in oov]
                ngoai = [w for w in tho if w in oov]
                hyp = am_tiet(hyp_text)
                d_tho, d = diem(ref_all, hyp), diem(ref_iv, hyp)
                refs_iv.append(ref_iv)
                hyps.append(hyp)
                c["vosk"], c["diem"] = hyp_text, d
                c["speak_dung"], c["diem_tho"], c["ngoai_tu_dien"] = speak, d_tho, ngoai
                bang_nhan.append(f"| {c['n']} | {d:.2f} | {d_tho:.2f} | {esc(' '.join(ngoai))} | "
                                 f"{esc(' '.join(tho))} | {esc(hyp_text)} |")
                # từ viết tắt
                for vt in VIET_TAT:
                    if vt not in c["text"] or (vt == "ESP32" and "ESP32_01" in c["text"]):
                        continue
                    pa = phien_am.get(vt) or (phien_am.get("ESP32") if vt == "ESP32_01" else None)
                    if not pa:
                        l_n2.append(f"cue {c['n']}: chưa có phiên âm cho {vt} trong bảng đầu KICH_BAN")
                        bang_vt.append(f"| {c['n']} | {vt} | (chưa có) | – | – | {esc(hyp_text)} | ❌ |")
                        continue
                    key_tho = am_tiet_tho(pa)
                    key_iv = [canon(w) for w in key_tho if w not in oov]
                    key_oov = [w for w in key_tho if w in oov]
                    hit, tot = ti_le_co_mat(key_iv, hyp)
                    ok = tot > 0 and hit / tot >= NGUONG_VIET_TAT
                    # chữ đọc của câu phải chứa đúng phiên âm (nếu không thì phiên âm không được dùng)
                    dung_pa = " ".join(canon(w) for w in key_tho) in " ".join(ref_all)
                    if tot == 0:
                        l_n2.append(f"cue {c['n']} {vt}: mọi âm tiết phiên âm “{pa}” đều ngoài từ điển Vosk — không xác minh được")
                    elif not ok:
                        l_n2.append(f"cue {c['n']} {vt}: {hit}/{tot} âm tiết then chốt (< {NGUONG_VIET_TAT:.0%}) — nghe “{hyp_text[:60]}”")
                    if not dung_pa:
                        l_n2.append(f"cue {c['n']} {vt}: chữ đọc của câu không chứa phiên âm “{pa}”")
                    bang_vt.append(f"| {c['n']} | {vt} | {esc(pa)} | {hit}/{tot}{'' if dung_pa else ' (câu không dùng phiên âm)'} | "
                                   f"{esc(' '.join(key_oov))} | {esc(hyp_text)} | {'✅' if ok and dung_pa else '❌'} |")
    # NHAN-03: kiểm phân biệt — băng của câu i phải giống chữ câu i hơn mọi câu khác (phát hiện lệch câu,
    # mất/đổi tiếng) mà không phụ thuộc độ chính xác tuyệt đối của mô hình nhỏ.
    ghep_sai = []   # điểm băng câu i so với chữ câu j ≠ i: mức nền của điểm khi ghép sai
    if hyps:
        for i, h in enumerate(hyps):
            ds = [diem(r, h) for r in refs_iv]
            ghep_sai += [(d, srt[i]["n"], srt[k]["n"]) for k, d in enumerate(ds) if k != i]
            ke_j = max((k for k in range(len(ds)) if k != i), key=lambda k: ds[k])
            srt[i]["ghep_sai_max"], srt[i]["ghep_sai_cau"] = ds[ke_j], srt[ke_j]["n"]
            srt[i]["cach_biet"] = ds[i] - ds[ke_j]
            j = max(range(len(ds)), key=lambda k: ds[k])
            ke = max(d for k, d in enumerate(ds) if k != i)
            if j != i:
                l_n3.append(f"cue {srt[i]['n']}: băng giống chữ câu {srt[j]['n']} ({ds[j]:.2f}) hơn chữ của chính nó ({ds[i]:.2f})")
            elif ds[i] - ke < 0.10:
                l_n3.append(f"cue {srt[i]['n']}: cách biệt với câu gần nhất chỉ {ds[i] - ke:.2f} (< 0.10)")
    elif not l_n3:
        l_n3.append("không có kết quả nhận diện")
    ds_nhan = [c["diem"] for c in srt if "diem" in c]
    if ds_nhan:
        tb = float(np.mean(ds_nhan))
        if tb < NGUONG_NHAN_TB:
            l_n1.append(f"điểm trung bình {tb:.2f} < {NGUONG_NHAN_TB}")
        for c in srt:
            if "cach_biet" in c and c["cach_biet"] < CACH_BIET:
                l_n1.append(f"cue {c['n']}: điểm đúng {c['diem']:.2f} − ghép sai cao nhất {c['ghep_sai_max']:.2f} (chữ câu "
                            f"{c['ghep_sai_cau']}) = {c['cach_biet']:.2f} < {CACH_BIET:.2f} — nghe “{c.get('vosk', '')[:60]}”")
    kq.them("NHAN-01", f"Vosk: mỗi câu điểm đúng ≥ điểm ghép sai cao nhất + {CACH_BIET:.2f}; trung bình ≥ {NGUONG_NHAN_TB:.2f} "
                       f"(thay ngưỡng tuyệt đối {NGUONG_NHAN_CU:.2f} → {NGUONG_NHAN_CU2:.2f} → tương đối)", l_n1)
    kq.them("NHAN-03", "Vosk: băng mỗi câu khớp chữ của chính câu đó hơn mọi câu khác (cách biệt ≥ 0,10) — "
                       "trùng điều kiện mỗi câu của NHAN-01 từ vòng 4, giữ để so lịch sử", l_n3)
    # cột cách biệt cho bảng điểm từng câu
    if any("cach_biet" in c for c in srt):
        bang_nhan[0] = bang_nhan[0].replace("| Điểm thô |", "| Ghép sai cao nhất (câu) | Cách biệt | Điểm thô |")
        bang_nhan[1] = "|---" * (bang_nhan[0].count("|") - 1) + "|"
        moi = bang_nhan[:2]
        for c, row in zip([c for c in srt if "diem" in c], bang_nhan[2:]):
            cells = row.split(" | ", 2)
            dat = c["cach_biet"] >= CACH_BIET
            moi.append(f"{cells[0]} | {cells[1]} | {c['ghep_sai_max']:.2f} ({c['ghep_sai_cau']}) | "
                       f"{c['cach_biet']:+.2f}{'' if dat else ' ❌'} | {cells[2]}")
        bang_nhan[:] = moi
    # NHAN-02 không tính PASS/FAIL nữa: ghi nhận xét tham khảo, danh sách nghe tay ở mục 8
    kq.canh_bao += [f"[tham khảo NHAN-02] {x}" for x in l_n2 if not x.startswith("bỏ qua")]

    # danh sách câu cần nghe tay: từ trong NGHE_TAY có phiên âm trong bảng đầu KICH_BAN
    nghe_tay = []
    for c in srt:
        tu = []
        for key in NGHE_TAY:
            if key == "ESP32" and "ESP32_01" in c["text"]:
                continue
            if re.search(r"(?<!\w)" + re.escape(key) + r"(?!\w)", c["text"], re.I):
                tu.append(f"{key} → “{phien_am.get(key, '(chưa có trong bảng phiên âm)')}”")
        if tu:
            nghe_tay.append(f"cue {c['n']} ({fmt(c['start'])}): " + "; ".join(tu))

    # 7. Tài liệu
    td = doc_text(TIEN_DO) if TIEN_DO.exists() else ""
    kqt = doc_text(KET_QUA) if KET_QUA.exists() else ""
    kqt_ngoai_qa = kqt
    if BAT_DAU in kqt and KET_THUC in kqt:
        kqt_ngoai_qa = kqt[: kqt.index(BAT_DAU)] + kqt[kqt.index(KET_THUC) + len(KET_THUC):]
    l_t1 = [f"{ten}: thiếu chuỗi tên nộp `{TEN_NOP}`" for ten, t in (("TIEN_DO_DU_AN.md", td), ("KET_QUA (ngoài mục QA)", kqt_ngoai_qa))
            if nfc(TEN_NOP) not in t]
    kq.them("TL-01", "TIEN_DO và KET_QUA có đúng tên nộp `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4`", l_t1)
    sec3 = muc(kqt_ngoai_qa, r"^## 3\.", "##")
    grp = muc(td, r"^### Video demo", "###")
    tong_tt = dur if pcm_goc is not None else (srt[-1]["end"] if srt else 0)
    kq.them("TL-02", "Mục 3 KET_QUA nêu đúng số cảnh, số câu phụ đề, tổng thời lượng",
            kiem_so_lieu("KET_QUA §3", sec3, len(kb_scenes), len(srt), tong_tt))
    kq.them("TL-03", "Nhóm Video demo trong TIEN_DO nêu đúng số cảnh, số câu phụ đề, tổng thời lượng",
            kiem_so_lieu("TIEN_DO", grp, len(kb_scenes), len(srt), tong_tt))
    l_t4 = []
    names = re.findall(r"`([^`]+\.(?:md|srt|txt|m4a|mp4|py|json|png|html))`", sec3)
    if not names:
        l_t4.append("mục 3 KET_QUA không liệt kê file nào")
    for nm in names:
        if "<" in nm:
            continue
        if not any((base / nm).exists() for base in (VD, ROOT, ROOT / "bao_ve_do_an")):
            l_t4.append(f"`{nm}` không tồn tại")
    kq.them("TL-04", "Mọi file liệt kê ở mục 3 KET_QUA tồn tại", l_t4)
    kb_phang = kb_text.replace("**", "")
    re_loa = re.compile(r"(tắt (tiếng )?loa|tắt tiếng|không (bật|phát) (loa|thuyết minh|băng)|mute)", re.I)
    sc_tro_ly = next((s for s in kb_scenes if "UC-06" in s["ucs"]), None)
    co_loa = any(re_loa.search(line) and ("trợ lý" in line.lower() or (sc_tro_ly and line in sc_tro_ly["body"].replace("**", "")))
                 for line in kb_phang.splitlines())
    kq.them("TL-05", "KICH_BAN ghi chú tắt loa/không phát thuyết minh khi quay cảnh trợ lý",
            [] if co_loa else ["không thấy câu tắt loa/không phát thuyết minh gắn với cảnh trợ lý"])
    sc_cb = next((s for s in kb_scenes if "UC-09" in s["ucs"]), None)
    co_41 = re.search(r"ALERT_HEAT_INDEX\s*=\s*41\b", kb_phang.replace("`", ""))
    l_t6 = []
    if not co_41:
        l_t6.append("KICH_BAN không có chuỗi `ALERT_HEAT_INDEX=41` (nhắc đặt lại ngưỡng sau khi quay)")
    elif sc_cb and not re.search(r"ALERT_HEAT_INDEX\s*=\s*41\b", sc_cb["body"].replace("`", "").replace("**", "")):
        l_t6.append(f"có `ALERT_HEAT_INDEX=41` nhưng không nằm trong cảnh cảnh báo (cảnh {sc_cb['so']})")
    kq.them("TL-06", "KICH_BAN nhắc đặt lại `ALERT_HEAT_INDEX=41` sau cảnh cảnh báo", l_t6)

    doi = [f.name for f in theo_doi if (f.stat().st_mtime_ns if f.exists() else None) != mtime0[f]]
    kq.them("TT-00", "Bộ file đầu ra không bị sửa trong lúc kiểm (kết quả nhất quán)",
            [f"{', '.join(doi)} đổi trong lúc chạy — chạy lại vòng này"] if doi else [])

    # thứ tự hiển thị theo nhóm
    nhom = ["TT", "SRT", "KHOP", "TG", "CANH", "AM", "NHAN", "TL"]
    kq.muc.sort(key=lambda x: (nhom.index(x[0].split("-")[0]), x[0]))

    # vòng
    vong = args.vong
    if vong is None:
        cu = re.findall(r"(?m)^- Vòng (\d+) – ", kqt)
        vong = max(map(int, cu), default=0) + 1

    so_pass = sum(1 for x in kq.muc if x[2])
    print(f"\nKIỂM THỬ VIDEO DEMO — vòng {vong}\n")
    print(f"{'Mã':<8} {'KQ':<5} Mục")
    for ma, mo_ta, ok, loi in kq.muc:
        print(f"{ma:<8} {'PASS' if ok else 'FAIL':<5} {mo_ta}")
        for x in loi[:12]:
            print(f"{'':14}- {x}")
        if len(loi) > 12:
            print(f"{'':14}… còn {len(loi) - 12} lỗi")
    print("\nTick chéo nghiệp vụ:")
    print("\n".join(bang_uc))
    if len(bang_vt) > 2:
        print("\nTừ viết tắt:")
        print("\n".join(bang_vt))
    print("\nCần nghe tay (thay NHAN-02):")
    for x in nghe_tay:
        print("  - " + x)
    if kq.canh_bao:
        print("\nCảnh báo (không tính FAIL):")
        for x in kq.canh_bao:
            print("  - " + x)
    print(f"\nTổng: {so_pass}/{len(kq.muc)} PASS — {'ĐẠT' if so_pass == len(kq.muc) else 'CHƯA ĐẠT'}")

    ds_all = [c["diem"] for c in srt if "diem" in c]
    thong_ke = (f" Điểm Vosk: trung bình {np.mean(ds_all):.2f}, thấp nhất {min(ds_all):.2f}, "
                f"{sum(d >= NGUONG_NHAN_CU2 for d in ds_all)}/{len(ds_all)} câu ≥ {NGUONG_NHAN_CU2:.2f}, "
                f"{sum(d >= NGUONG_NHAN_CU for d in ds_all)}/{len(ds_all)} câu ≥ {NGUONG_NHAN_CU:.2f} (các ngưỡng cũ, tham khảo).") if ds_all else ""
    cb = [c for c in srt if "cach_biet" in c]
    if cb:
        nho = min(cb, key=lambda c: c["cach_biet"])
        thong_ke += (f" Cách biệt (điểm đúng − ghép sai cao nhất): nhỏ nhất {nho['cach_biet']:+.2f} ở câu {nho['n']} "
                     f"(đúng {nho['diem']:.2f}, ghép sai cao nhất {nho['ghep_sai_max']:.2f} với chữ câu {nho['ghep_sai_cau']}); "
                     f"{sum(c['cach_biet'] >= CACH_BIET for c in cb)}/{len(cb)} câu ≥ {CACH_BIET:.2f}.")
    if ghep_sai:
        gs = np.array([x[0] for x in ghep_sai])
        cao = max(ghep_sai)
        thong_ke += (f" Điểm ghép sai (băng câu i so với chữ câu j ≠ i, {len(gs)} cặp): trung bình {gs.mean():.3f}, "
                     f"trung vị {np.median(gs):.3f}, phân vị 99 {np.percentile(gs, 99):.3f}, cao nhất {cao[0]:.3f} "
                     f"(băng câu {cao[1]} so chữ câu {cao[2]}); số cặp ≥ 0,30: {int((gs >= 0.30).sum())}, ≥ 0,50: {int((gs >= 0.50).sum())}.")
    tom_tat = (f"Đo thực tế: băng m4a {mmss(tong_tt)} ({tong_tt:.2f} s, giải mã ffmpeg, {sr_goc} Hz), "
               f"{len(kb_scenes)} cảnh, {len(srt)} câu phụ đề, đỉnh mẫu {dinh}/32767." + thong_ke)
    print(tom_tat)
    if not args.khong_ghi:
        ghi_ket_qua(vong, kq, bang_uc, bang_vt, bang_nhan, tom_tat, nghe_tay)
        print(f"Đã ghi kết quả vào {KET_QUA}")
    return 0 if so_pass == len(kq.muc) else 1


if __name__ == "__main__":
    sys.exit(main())
