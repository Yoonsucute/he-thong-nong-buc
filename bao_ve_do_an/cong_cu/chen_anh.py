"""Chèn ảnh minh chứng vào file thuyết trình HeatWatch (giữ nguyên bố cục và nội dung cũ).

python -I chen_anh.py <goc.pptx> <ra.pptx> <thư mục dự án>
"""
import copy
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

SRC, OUT, ROOT = sys.argv[1], sys.argv[2], Path(sys.argv[3])
HERE = Path(__file__).resolve().parent
ANH = ROOT / "bao_ve_do_an" / "anh"
TMP = HERE / "anh_nho"
TMP.mkdir(exist_ok=True)

prs = Presentation(SRC)
slides = list(prs.slides)
S = {i + 1: s for i, s in enumerate(slides)}   # số slide gốc -> slide


def small(path, max_side=1700):
    """Thu nhỏ ảnh lớn để file thuyết trình không quá nặng."""
    path = Path(path)
    out = TMP / path.name
    im = Image.open(path)
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    im.convert("RGB").save(out, optimize=True)
    return str(out)


def picture(slide, path, x, y, w=None, h=None, border=True):
    pic = slide.shapes.add_picture(small(path), Inches(x), Inches(y),
                                   Inches(w) if w else None, Inches(h) if h else None)
    if border:
        pic.line.color.rgb = RGBColor(0xD5, 0xDB, 0xE3)
        pic.line.width = Pt(0.75)
    return pic


def text(slide, s, x, y, w, h, size=12, color="5F6B7A", bold=False, align=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, 0)
    lines = s if isinstance(s, list) else [s]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if align:
            p.alignment = align
        if i:
            p.space_before = Pt(10)
        r = p.add_run()
        r.text = line
        f = r.font
        f.size, f.bold, f.name = Pt(size), bold, "Arial"
        f.color.rgb = RGBColor.from_string(color)
    return tb


def new_slide_like(src, label, title, after):
    """Slide mới cùng bố cục nền với `src`, chép dòng nhãn, tiêu đề và số trang; đặt ngay sau slide `after`."""
    slide = prs.slides.add_slide(src.slide_layout)
    for ph in list(slide.placeholders):
        ph._element.getparent().remove(ph._element)
    tree = slide.shapes._spTree
    kept = list(src.shapes)
    for sh in kept[:2]:                       # nhãn mục và tiêu đề
        tree.append(copy.deepcopy(sh._element))
    for sh in kept:
        if sh.is_placeholder and sh.placeholder_format.type is not None and "SLIDE_NUMBER" in str(
                sh.placeholder_format.type):
            tree.append(copy.deepcopy(sh._element))
    shapes = list(slide.shapes)
    shapes[0].text_frame.paragraphs[0].runs[0].text = label
    shapes[1].text_frame.paragraphs[0].runs[0].text = title
    ids = prs.slides._sldIdLst
    el = ids[-1]
    ids.remove(el)
    pos = list(ids).index(next(i for i in ids if prs.part.related_part(i.rId) is after.part))
    ids.insert(pos + 1, el)
    return slide


def set_run(slide, old, new):
    for sh in slide.shapes:
        frames = []
        if sh.has_text_frame:
            frames.append(sh.text_frame)
        if sh.has_table:
            frames += [c.text_frame for row in sh.table.rows for c in row.cells]
        for tf in frames:
            for p in tf.paragraphs:
                for r in p.runs:
                    if old in r.text:
                        r.text = r.text.replace(old, new)
                        return True
    raise SystemExit(f"không tìm thấy: {old}")


# --- Slide 2: bảng chỉ số nóng bức tính bằng công thức Rothfusz ----------------------------------
s2 = S[2]
quote = next(sh for sh in s2.shapes if sh.has_text_frame and sh.text_frame.text.startswith("Cần một hệ thống"))
quote.top, quote.height = Inches(2.0), Inches(1.4)
pic = picture(s2, HERE / "bang_hi.png", 7.0, 3.55, w=5.6)
text(s2, "Cùng 34 °C nhưng độ ẩm 60% đã vượt 41 °C (Nguy hiểm). Tính theo công thức của NWS (Rothfusz, 1990).",
     7.0, 3.55 + pic.height / 914400 + 0.1, 5.6, 0.5, size=11)

# --- Slide 6: bảng luồng dữ liệu thu hẹp, bên phải là dữ liệu thật trong trang quản trị ---------
s6 = S[6]
tbl = next(sh for sh in s6.shapes if sh.has_table)
widths = [0.9, 1.4, 5.0]
tbl.width = Inches(sum(widths))
for col, w in zip(tbl.table.columns, widths):
    col.width = Inches(w)
note = next(sh for sh in s6.shapes if sh.has_text_frame and sh.text_frame.text.startswith("Song song"))
note.top, note.width, note.height = Inches(5.75), Inches(7.3), Inches(1.0)
picture(s6, ANH / "chuong4" / "h4_admin_lich_su.png", 8.35, 1.95, w=4.25)
text(s6, "Trang quản trị › Lịch sử: chuỗi số đo thật của Trạm 01 lưu trong MySQL, xuất được CSV (chụp ngày "
         "16/12/2026).", 8.35, 4.72, 4.25, 0.9, size=11, color="C9D1DC")

# --- Slide mới sau slide 8: dự báo so với thực tế -----------------------------------------------
a = new_slide_like(S[8], "07 · DỰ BÁO THEO TỪNG GIỜ", "Dự báo bám sát số đo thực tế", after=S[8])
pic = picture(a, ROOT / "bao_ve_do_an" / "bieu_do" / "c7_du_bao_vs_thuc_te_nho.png", 1.65, 1.85, w=10.0)
text(a, "Đường đen: chỉ số nóng bức thực tế; đường cam: LSTM dự báo trước 1 giờ; nét đứt: lấy giá trị giờ cuối. "
        "213 giờ kiểm thử của bộ dữ liệu mô phỏng khu vực Phú Hòa.",
     1.65, 1.85 + pic.height / 914400 + 0.12, 10.0, 0.6, size=12)

# --- Slide mới sau slide 11: trợ lý trả lời bằng số đo thật -------------------------------------
b = new_slide_like(S[11], "10 · TRỢ LÝ GIỌNG NÓI", "Trợ lý trả lời bằng số đo thật", after=S[11])
picture(b, ANH / "chuong4" / "h4_tro_ly.png", 0.75, 1.8, h=5.0)
text(b, ["Màn hình trái: trợ lý vừa mở, chào người dùng và chờ câu hỏi.",
         "Màn hình phải: hỏi “Ở đây bây giờ nóng không?”, trợ lý đọc số đo của Trạm 01: chỉ số nóng bức 41,3 °C, "
         "mức Nguy hiểm, kèm lời khuyên uống nước và tránh ra nắng.",
         "Câu trả lời lấy từ số đo của trạm gần nhất, trợ lý không tự đưa ra số liệu.",
         "Chụp trên hệ thống thật ngày 16/12/2026, Trạm 01 đang gửi số đo."],
     6.2, 2.1, 6.4, 4.5, size=16, color="1B2638")

# --- Slide mới sau slide 12: giao diện app và trang quản trị ------------------------------------
c = new_slide_like(S[12], "11 · ỨNG DỤNG FLUTTER", "Giao diện ứng dụng trên hệ thống thật", after=S[12])
for i, (f, cap) in enumerate([
        ("h4_thoi_tiet_canh_bao.png", "Thời tiết tại Trạm 01 (34,3 °C) và nhật ký cảnh báo của trạm thật"),
        ("h4_ket_qua_tim_duong.png", "Tìm đường tới Chợ Thủ Dầu Một: chọn địa chỉ, so sánh 2 tuyến xe máy")]):
    x = 1.95 + i * 4.95
    picture(c, ANH / "chuong4" / f, x, 1.8, h=4.6)
    text(c, cap, x, 6.5, 4.4, 0.5, size=12)

d = new_slide_like(S[12], "11 · ỨNG DỤNG FLUTTER", "Trang quản trị /admin", after=c)
for i, (f, cap) in enumerate([
        ("h4_admin_tong_quan.png", "Tổng quan: bản đồ trạm đo và số đo mới nhất của từng trạm"),
        ("h4_admin_du_bao.png", "Dự báo & đánh giá AI: MAE 1,90 °C, RMSE 2,52 °C, R² 0,61 theo từng mốc giờ")]):
    x = 0.75 + i * 6.0
    picture(d, ANH / "chuong4" / f, x, 1.95, w=5.85)
    text(d, cap, x, 1.95 + 5.85 / 1.6 + 0.12, 5.85, 0.5, size=12)


# --- Slide 13 gốc (cảnh báo nhiều tầng): mỗi tầng một ảnh thật bên dưới thẻ ---------------------
def crop(path, box, name):
    out = TMP / name
    Image.open(path).convert("RGB").crop(box).save(out, optimize=True)
    return out


s13 = S[13]
for sh in s13.shapes:                     # thu ngắn 3 thẻ, kéo dòng thang 5 mức lên
    if sh.shape_type == 1 and abs(sh.height - Inches(2.4)) < 2000:
        sh.height = Inches(1.75)
    elif sh.has_text_frame and abs(sh.top - Inches(3.0)) < 2000:
        sh.height = Inches(0.6)
    elif sh.has_text_frame and sh.text_frame.text.startswith("Thang 5"):
        sh.top = Inches(3.95)
for i, img in enumerate([
        ANH / "chuong4" / "h4_vo_hop.png",
        crop(ANH / "chuong4" / "h4_thoi_tiet_canh_bao.png", (1000, 1150, 1900, 1530), "c_canh_bao.png"),
        crop(ANH / "chuong4" / "h4_cai_dat_telegram.png", (1020, 980, 1880, 1370), "c_telegram.png")]):
    w, h = Image.open(img).size
    box_w, box_h = 3.8, 1.9
    pic_w = min(box_w, box_h * w / h)
    pic = picture(s13, img, 0.75 + i * 4.0 + (box_w - pic_w) / 2, 4.85 + (box_h - pic_w * h / w) / 2, w=pic_w)
for i, cap in enumerate(["Vỏ trạm in 3D, mặt trước gắn OLED", "Nhật ký cảnh báo thật của Trạm 01",
                         "Tài khoản đã liên kết bot Telegram"]):
    text(s13, cap, 0.75 + i * 4.0, 6.85, 3.8, 0.3, size=11, color="1B2638", align=2)

# --- Sửa số liệu cũ ------------------------------------------------------------------------------
set_run(S[14], "45/45 đạt", "421/421 đạt")
set_run(S[14], "Tài khoản và xác thực", "18 bộ kiểm thử Python")
set_run(S[14], "270/270 đạt", "284 đạt")
set_run(S[3], "theo NOAA", "dựa trên NOAA")
set_run(S[13], "Thang 5 mức theo NOAA", "Thang 5 mức dựa trên NOAA")

prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))

# python-pptx ghi ảnh .jpg của bản gốc thành Override "image/jpg"; thêm khai báo Default chuẩn "image/jpeg".
import shutil, zipfile
tmp = OUT + ".tmp"
with zipfile.ZipFile(OUT) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "[Content_Types].xml":
            s = data.decode("utf-8").replace('ContentType="image/jpg"', 'ContentType="image/jpeg"')
            if 'Extension="jpg"' not in s:
                s = s.replace('<Default Extension="png"', '<Default Extension="jpg" ContentType="image/jpeg"/><Default Extension="png"', 1)
            data = s.encode("utf-8")
        zout.writestr(item, data)
shutil.move(tmp, OUT)
print("content types ok")
