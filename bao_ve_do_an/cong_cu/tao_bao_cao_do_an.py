# -*- coding: utf-8 -*-
"""Dựng báo cáo tốt nghiệp HeatWatch theo mẫu của Trường ĐH Thủ Dầu Một (bìa -> hết Chương 2)."""
import re
import sys
from pathlib import Path
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, Twips, RGBColor

OUT, LOGO = sys.argv[1], sys.argv[2]
FONT = "Times New Roman"
TEXT_W = 8787          # 21 cm - 3,5 cm - 2 cm (twips)
LINE = 288             # giãn dòng 1,2 lines (form đồ án tốt nghiệp)
SIZE = 13              # cỡ chữ nội dung
TBL_SIZE = 12          # cỡ chữ trong bảng và chú thích hình/bảng

doc = Document()

# ---------------------------------------------------------------- styles
def set_font(style_or_run_rpr, size=None, bold=None, italic=None):
    pass

def style_font(st, size=14, bold=False, italic=False):
    st.font.name = FONT
    st.font.size = Pt(size)
    st.font.bold = bold
    st.font.italic = italic
    st.font.color.rgb = RGBColor(0, 0, 0)
    rpr = st.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(a)) is not None:
            del rf.attrib[qn(a)]

def para_fmt(pf, before=0, after=73, line=LINE, first=None, left=None, align=None, keep=False):
    pf.space_before = Twips(before)
    pf.space_after = Twips(after)
    pf.line_spacing = line / 240
    if first is not None: pf.first_line_indent = Twips(first)
    if left is not None: pf.left_indent = Twips(left)
    if align is not None: pf.alignment = align
    if keep:
        pf.keep_with_next = True
        pf.keep_together = True

styles = doc.styles
normal = styles["Normal"]
style_font(normal, SIZE)
para_fmt(normal.paragraph_format, before=60, after=90, first=567, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
normal.paragraph_format.widow_control = True
# ngôn ngữ tiếng Việt cho chính tả
lang = OxmlElement("w:lang"); lang.set(qn("w:val"), "vi-VN"); normal.element.get_or_add_rPr().append(lang)

def heading_style(name, outline, left, after, align, size=SIZE, before=0, line=LINE):
    st = styles[name]
    style_font(st, size, bold=True)
    para_fmt(st.paragraph_format, before=before, after=after, line=line, first=0, left=left, align=align, keep=True)
    ppr = st.element.get_or_add_pPr()
    ol = ppr.find(qn("w:outlineLvl"))
    if ol is None:
        ol = OxmlElement("w:outlineLvl"); ppr.append(ol)
    ol.set(qn("w:val"), str(outline))
    return st

H1 = heading_style("Heading 1", 0, 0, 240, WD_ALIGN_PARAGRAPH.CENTER, size=14, before=120, line=288)  # CHƯƠNG / LỜI CAM ĐOAN
H2 = heading_style("Heading 2", 1, 0, 120, WD_ALIGN_PARAGRAPH.LEFT, before=200)   # 1.1. CHỮ IN HOA
H3 = heading_style("Heading 3", 2, 0, 80, WD_ALIGN_PARAGRAPH.LEFT, before=160)    # 1.1.1. ...

def toc_style(name, left):
    st = styles.add_style(name, 1) if name not in [s.name for s in styles] else styles[name]
    st.base_style = normal
    style_font(st, 13, bold=(name == "toc 1"))
    para_fmt(st.paragraph_format, after=80, line=LINE, first=0, left=left, align=WD_ALIGN_PARAGRAPH.LEFT)
    tabs = st.paragraph_format.tab_stops
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    tabs.add_tab_stop(Twips(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    return st

for nm, lf in (("toc 1", 0), ("toc 2", 284), ("toc 3", 567)):
    toc_style(nm, lf)
tof = toc_style("table of figures", 0)
tof.font.bold = False

cap = styles.add_style("Chu thich bang", 1)   # chú thích bảng (trên bảng): "Bảng 1.1: ..." đậm, cỡ 12
cap.base_style = normal
style_font(cap, TBL_SIZE)
para_fmt(cap.paragraph_format, before=140, after=70, line=LINE, first=0, left=0, align=WD_ALIGN_PARAGRAPH.LEFT, keep=True)

cap_h = styles.add_style("Chu thich hinh", 1)  # chú thích hình (dưới hình): "Hình 1.1: ..." đậm, cỡ 12, căn giữa
cap_h.base_style = normal
style_font(cap_h, TBL_SIZE)
para_fmt(cap_h.paragraph_format, before=70, after=140, line=LINE, first=0, align=WD_ALIGN_PARAGRAPH.CENTER)

# ---------------------------------------------------------------- numbering (gạch đầu dòng "-" và "−")
numbering = doc.part.numbering_part.element
def add_bullet(abs_id, char, left, hanging):
    a = OxmlElement("w:abstractNum"); a.set(qn("w:abstractNumId"), str(abs_id))
    mlt = OxmlElement("w:multiLevelType"); mlt.set(qn("w:val"), "singleLevel"); a.append(mlt)
    lvl = OxmlElement("w:lvl"); lvl.set(qn("w:ilvl"), "0")
    for tag, val in (("w:start", "1"), ("w:numFmt", "bullet"), ("w:lvlText", char), ("w:lvlJc", "left")):
        e = OxmlElement(tag); e.set(qn("w:val"), val); lvl.append(e)
    ppr = OxmlElement("w:pPr"); ind = OxmlElement("w:ind")
    ind.set(qn("w:left"), str(left)); ind.set(qn("w:hanging"), str(hanging)); ppr.append(ind); lvl.append(ppr)
    rpr = OxmlElement("w:rPr"); rf = OxmlElement("w:rFonts")
    for at in ("w:ascii", "w:hAnsi", "w:cs"): rf.set(qn(at), FONT)
    rpr.append(rf); lvl.append(rpr)
    a.append(lvl)
    first_num = numbering.find(qn("w:num"))
    if first_num is not None: first_num.addprevious(a)
    else: numbering.append(a)
    n = OxmlElement("w:num"); n.set(qn("w:numId"), str(abs_id + 100))
    ai = OxmlElement("w:abstractNumId"); ai.set(qn("w:val"), str(abs_id)); n.append(ai)
    numbering.append(n)
    return abs_id + 100

DASH = add_bullet(90, "–", 567, 283)    # gạch đầu dòng "–" như form đồ án
MINUS = add_bullet(91, "–", 567, 283)

# ---------------------------------------------------------------- helpers
def run(p, text, bold=None, italic=None, size=None):
    r = p.add_run(text)
    if bold is not None: r.bold = bold
    if italic is not None: r.italic = italic
    if size is not None: r.font.size = Pt(size)
    return r

def P(text="", style=None, align=None, first=None, left=None, after=None, before=None, bold=None,
      italic=None, size=None, line=None, keep=False, raw=False):
    p = doc.add_paragraph(style=style)
    pf = p.paragraph_format
    if align is not None: pf.alignment = align
    if first is not None: pf.first_line_indent = Twips(first)
    if left is not None: pf.left_indent = Twips(left)
    if after is not None: pf.space_after = Twips(after)
    if before is not None: pf.space_before = Twips(before)
    if line is not None: pf.line_spacing = line / 240
    if keep: pf.keep_with_next = True
    if text:
        # hỗ trợ **đậm** đơn giản
        parts = [text] if raw else text.split("**")
        for i, part in enumerate(parts):
            if part:
                run(p, part, bold=True if i % 2 else bold, italic=italic, size=size)
    return p

def body(text, **kw):
    return P(text, **kw)

def item(text, num=DASH, after=45, before=45):
    # như form: phần mở đầu trước dấu ":" (nếu ngắn) in đậm
    k = text.find(": ")
    if "**" not in text and 0 < k <= 70:
        text = "**" + text[:k + 1] + "**" + text[k + 1:]
    p = P(text, after=after, before=before)
    p.paragraph_format.left_indent = Twips(567)
    p.paragraph_format.first_line_indent = Twips(-283)
    ppr = p._p.get_or_add_pPr()
    numpr = OxmlElement("w:numPr")
    il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "0"); numpr.append(il)
    ni = OxmlElement("w:numId"); ni.set(qn("w:val"), str(num)); numpr.append(ni)
    ppr.insert(1 if ppr.find(qn("w:pStyle")) is not None else 0, numpr)
    return p

def label(text):
    """Dòng tiêu đề nhỏ kiểu 'Về mặt chức năng:' của mẫu (đoạn văn thường)."""
    return P(text, keep=True)

def sub(text):
    """Dòng liệt kê như mẫu: đoạn văn thường, thụt dòng đầu."""
    return P(text)

def indented(text):
    """Dòng thụt cả đoạn 1 cm (tên đề tài ở mục 1.1)."""
    return P(text, first=0, left=566)

def dash_line(text):
    """Dòng '- Thu thập số liệu...' của mục 1.4: thụt dòng đầu như đoạn văn."""
    return P("– " + text, keep=True)

def page_break():
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0)
    p.add_run().add_break(WD_BREAK.PAGE)

def H(text, level=1, new_page=None):
    """Tiêu đề như form: cấp 1 luôn sang trang mới; cấp 2 viết IN HOA (giữ 'IoT')."""
    if level == 2:
        text = text.upper().replace("IOT", "IoT")
    p = doc.add_paragraph(text, style={1: "Heading 1", 2: "Heading 2", 3: "Heading 3"}[level])
    if new_page if new_page is not None else level == 1:
        p.paragraph_format.page_break_before = True
    return p

def H_no_toc(text, new_page=True):
    """Tiêu đề giống Heading 1 nhưng không có outlineLvl để không tự xuất hiện trong Mục lục."""
    p = P(text, bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=0, before=120, after=240, line=288,
          keep=True)
    if new_page:
        p.paragraph_format.page_break_before = True
    return p

def field(p, instr, placeholder="", bold=None, italic=None):
    def rpr(r):
        # Word lấy định dạng ký tự đầu của mã trường cho kết quả khi cập nhật, nên gắn đậm/nghiêng vào cả mã trường
        if bold or italic:
            pr = OxmlElement("w:rPr")
            if bold: pr.append(OxmlElement("w:b"))
            if italic: pr.append(OxmlElement("w:i"))
            r.append(pr)
    def fc(t):
        r = OxmlElement("w:r"); rpr(r); f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), t)
        r.append(f); p._p.append(r)
    fc("begin")
    r = OxmlElement("w:r"); rpr(r); it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "; r.append(it); p._p.append(r)
    fc("separate")
    if placeholder:
        rr = run(p, placeholder, bold=bold, italic=italic)
    fc("end")

def cell_text(cell, text, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, size=14, italic=False):
    cell.text = ""
    p = cell.paragraphs[0]
    pf = p.paragraph_format
    pf.first_line_indent = Twips(0); pf.left_indent = Twips(0)
    pf.space_after = Twips(24); pf.space_before = Twips(24); pf.line_spacing = 1.05
    pf.alignment = align
    run(p, text, bold=bold, size=size, italic=italic)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), fill)
    tcpr.append(sh)

def table(headers, rows, widths, header_fill=None, center_cols=(), header_center=False, row_h=None, size=TBL_SIZE):
    size = min(size, TBL_SIZE)   # chữ trong bảng cỡ 12 như form
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = doc.styles["Table Grid"]
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblpr = t._tbl.tblPr
    tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(sum(widths))); tw.set(qn("w:type"), "dxa")
    old = tblpr.find(qn("w:tblW"))
    if old is not None: tblpr.remove(old)
    tblpr.append(tw)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblpr.append(lay)
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(w))
    for r_i, values in enumerate([headers] + rows):
        row = t.rows[r_i]
        if row_h:
            row.height = Twips(row_h)
        for c_i, v in enumerate(values):
            c = row.cells[c_i]
            c.width = Twips(widths[c_i])
            if r_i == 0:
                cell_text(c, v, bold=True, size=size,
                          align=WD_ALIGN_PARAGRAPH.CENTER if (header_center or c_i in center_cols) else WD_ALIGN_PARAGRAPH.LEFT)
                if header_fill: shade(c, header_fill)
            else:
                cell_text(c, v, size=size,
                          align=WD_ALIGN_PARAGRAPH.CENTER if c_i in center_cols else WD_ALIGN_PARAGRAPH.LEFT)
    for row in t.rows:
        row._tr.get_or_add_trPr().insert(0, OxmlElement("w:cantSplit"))
    for c in t.rows[0].cells:
        for par in c.paragraphs:
            par.paragraph_format.keep_with_next = True
    order_tblpr(t)
    return t

def keep_table(t, max_rows=7):
    """Không tách bảng ngắn (tối đa max_rows hàng) sang hai trang; bảng dài hơn được phép sang trang."""
    for r_i, row in enumerate(t.rows):
        trpr = row._tr.get_or_add_trPr()
        if trpr.find(qn("w:cantSplit")) is None:
            trpr.insert(0, OxmlElement("w:cantSplit"))
        if r_i < len(t.rows) - 1 and len(t.rows) <= max_rows:
            for c in row.cells:
                for par in c.paragraphs:
                    par.paragraph_format.keep_with_next = True
    return t

def table_caption(num_in_chapter, chapter, text, restart=False):
    p = doc.add_paragraph(style="Chu thich bang")
    run(p, f"Bảng {chapter}.", bold=True)
    field(p, "SEQ Bảng \\* ARABIC" + (" \\r 1" if restart else ""), str(num_in_chapter), bold=True)
    run(p, ": ", bold=True)
    run(p, text, bold=True)
    return p

ROOT = Path(__file__).resolve().parents[2]
ANH = ROOT / "bao_ve_do_an" / "anh"

FIG_NO = {}

def figure(path, width_cm, chapter, text, restart=False, max_h=None):
    """Hình căn giữa, chú thích dưới hình; max_h (cm) giới hạn chiều cao, giữ nguyên tỷ lệ ảnh."""
    width_cm = min(width_cm, 15.5)  # không rộng hơn vùng chữ (21 − 3,5 − 2 = 15,5 cm)
    if max_h:
        from PIL import Image
        with Image.open(str(path)) as im:
            ratio = im.size[1] / im.size[0]
        width_cm = min(width_cm, max_h / ratio)
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER; pf.first_line_indent = Twips(0)
    pf.space_before = Twips(120); pf.space_after = Twips(40); pf.line_spacing = 1.0; pf.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    c = doc.add_paragraph(style="Chu thich hinh")
    run(c, f"Hình {chapter}.", bold=True)
    FIG_NO[chapter] = 1 if restart else FIG_NO.get(chapter, 0) + 1
    field(c, "SEQ Hình \\* ARABIC" + (" \\r 1" if restart else ""), str(FIG_NO[chapter]), bold=True)
    run(c, ": ", bold=True)
    run(c, text, bold=True)
    return c

def after_table():
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Twips(0)
    p.paragraph_format.space_after = Twips(0)
    p.paragraph_format.line_spacing = 0.6
    return p

# ---------------------------------------------------------------- sections
def sect_setup(section, top=1134, bottom=1134, left=1984, right=1134, footer=709, header=709):
    section.page_width = Twips(11906); section.page_height = Twips(16838)
    section.top_margin = Twips(top); section.bottom_margin = Twips(bottom)
    section.left_margin = Twips(left); section.right_margin = Twips(right)
    section.footer_distance = Twips(footer); section.header_distance = Twips(header)

def sect_elem(section, tag):
    sp = section._sectPr
    order = ["w:footnotePr", "w:endnotePr", "w:type", "w:pgSz", "w:pgMar", "w:paperSrc", "w:pgBorders",
             "w:lnNumType", "w:pgNumType", "w:cols", "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg",
             "w:textDirection", "w:bidi", "w:rtlGutter", "w:docGrid"]
    e = sp.find(qn(tag))
    if e is None:
        e = OxmlElement(tag)
        idx = order.index(tag)
        after = None
        for child in sp:
            name = child.tag.split("}")[1]
            key = "w:" + name
            if key in order and order.index(key) < idx:
                after = child
        if after is None:
            # chèn sau các reference header/footer
            refs = [c for c in sp if c.tag in (qn("w:headerReference"), qn("w:footerReference"))]
            if refs: refs[-1].addnext(e)
            else: sp.insert(0, e)
        else:
            after.addnext(e)
    return e

def page_border(section):
    pb = sect_elem(section, "w:pgBorders")
    pb.set(qn("w:offsetFrom"), "text")
    for side in ("top", "left", "bottom", "right"):   # khung đôi màu đen như form
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "double"); b.set(qn("w:sz"), "12")
        b.set(qn("w:space"), "24")
        b.set(qn("w:color"), "000000")
        pb.append(b)

def page_numbers(section, fmt=None, start=None):
    pn = sect_elem(section, "w:pgNumType")
    if fmt: pn.set(qn("w:fmt"), fmt)
    if start is not None: pn.set(qn("w:start"), str(start))

def footer_number(section):
    section.footer.is_linked_to_previous = False
    f = section.footer
    p = f.paragraphs[0] if f.paragraphs else f.add_paragraph()
    p.text = ""
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Twips(0)
    p.paragraph_format.space_after = Twips(0)
    field(p, "PAGE", "1")

def empty_footer(section):
    section.footer.is_linked_to_previous = False
    for p in section.footer.paragraphs:
        p.text = ""

# ================================================================ BÌA
TITLE = "XÂY DỰNG HỆ THỐNG DỰ BÁO CHỈ SỐ NÓNG BỨC BẰNG PHƯƠNG PHÁP HỌC SÂU KẾT HỢP IoT"
INFO = [("Sinh viên thực hiện:", "Lê Đức Tiến"), ("Mã số sinh viên:", "2224802010896"), ("Lớp:", "D22CNTT03"),
        ("Khóa:", "2022 – 2027"), ("Ngành:", "Công nghệ thông tin"), ("Giảng viên hướng dẫn:", "ThS. Trần Nhật Nam")]

def cover():
    """Bìa như form đồ án: ĐỒ ÁN TỐT NGHIỆP, tên đề tài căn giữa, thông tin sinh viên dạng bảng hai cột."""
    c = dict(first=0, after=0)
    P("TRƯỜNG ĐẠI HỌC THỦ DẦU MỘT", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16, before=120, line=276,
      first=0, after=80)
    P("VIỆN CÔNG NGHỆ SỐ", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16, line=276, first=0, after=80)
    P("***********", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14, raw=True, line=276, first=0, after=400)
    p = P(align=WD_ALIGN_PARAGRAPH.CENTER, before=120, line=240, first=0, after=520)
    p.add_run().add_picture(LOGO, width=Cm(5.5))
    P("ĐỒ ÁN TỐT NGHIỆP", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=20, before=160, line=276, first=0,
      after=520)
    P("ĐỀ TÀI:", align=WD_ALIGN_PARAGRAPH.LEFT, bold=True, size=14, before=80, line=276, first=0, after=200)
    P(TITLE, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14, line=324, first=0, after=960)
    t = doc.add_table(rows=len(INFO), cols=2); no_borders(t); t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_widths(t, [2900, 3800])
    for (k, v), row in zip(INFO, t.rows):
        for cell, txt in zip(row.cells, (k, v)):
            fp(cell, txt, bold=True, size=13, first_par=True, before=60, after=60, line=1.0)
    P("Thành phố Hồ Chí Minh, tháng 12 năm 2026", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=13,
      before=2240, line=240, **c)

# ================================================================ TRANG CHÈN BẢN SCAN
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER

STUDENT, MSSV, CLASS = "Lê Đức Tiến", "2224802010896", "D22CNTT03"
TOPIC = "Xây dựng hệ thống dự báo chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT"
GVHD = "Trần Nhật Nam"

TBLPR_ORDER = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
               "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook",
               "tblCaption", "tblDescription"]

def order_tblpr(t):
    """Sắp các thẻ trong tblPr đúng thứ tự chuẩn (sai thứ tự thì Word bỏ qua độ rộng)."""
    tblpr = t._tbl.tblPr
    kids = list(tblpr)
    for k in kids: tblpr.remove(k)
    kids.sort(key=lambda e: TBLPR_ORDER.index(e.tag.split("}")[1]) if e.tag.split("}")[1] in TBLPR_ORDER else 99)
    for k in kids: tblpr.append(k)

def set_widths(t, widths):
    """Đặt cứng độ rộng bảng/cột (Word bỏ qua cell.width nếu thiếu tblW và gridCol)."""
    tblpr = t._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        e = tblpr.find(qn(tag))
        if e is not None: tblpr.remove(e)
    tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(sum(widths))); tw.set(qn("w:type"), "dxa"); tblpr.append(tw)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblpr.append(lay)
    for gc, w_ in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(w_))
    for row in t.rows:
        for c, w_ in zip(row.cells, widths):
            c.width = Twips(w_)
    order_tblpr(t)

def no_borders(t):
    tblpr = t._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "nil"); b.append(e)
    tblpr.append(b)

def fp(cell_or_doc, text="", bold=None, italic=None, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, before=0, after=40,
       left=0, underline=False, first_par=False, line=1.15):
    p = cell_or_doc.paragraphs[0] if first_par else cell_or_doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Twips(0); pf.left_indent = Twips(left)
    pf.space_before = Twips(before); pf.space_after = Twips(after); pf.line_spacing = line
    pf.alignment = align
    if text:
        r = run(p, text, bold=bold, italic=italic, size=size)
        r.underline = underline
    return p

def dots(p, size=13):
    """Kéo dòng chấm tới lề phải."""
    p.paragraph_format.tab_stops.add_tab_stop(Twips(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    run(p, "\t", size=size)
    return p

def form_header(code):
    # ô mã biểu mẫu: đoạn văn có khung nét đứt, nằm góc phải (không dùng bảng để Word không gộp với bảng dưới)
    p = fp(doc, code, italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, left=TEXT_W - 2100, after=60)
    pbdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "dashed"); e.set(qn("w:sz"), "6")
        e.set(qn("w:space"), "1"); e.set(qn("w:color"), "000000"); pbdr.append(e)
    ppr = p._p.get_or_add_pPr()
    anchor = ppr.find(qn("w:spacing"))
    (anchor.addprevious(pbdr) if anchor is not None else ppr.append(pbdr))
    # khối quốc hiệu (căn vừa 1 dòng mỗi bên, không rớt chữ NAM hay THÔNG TIN)
    t = doc.add_table(rows=1, cols=2); no_borders(t); t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_widths(t, [4150, TEXT_W - 4150])
    l, r = t.rows[0].cells
    fp(l, "TRƯỜNG ĐẠI HỌC THỦ DẦU MỘT", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, first_par=True, after=0)
    fp(l, "VIỆN CÔNG NGHỆ SỐ", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    fp(l, "CHƯƠNG TRÌNH: CÔNG NGHỆ THÔNG TIN", bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER, after=0,
       underline=True)
    fp(r, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, first_par=True,
       after=0)
    fp(r, "Độc lập - Tự do - Hạnh phúc", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, underline=True)

def checkbox(label):
    p = fp(doc, "", size=13, left=0, after=0)
    run(p, label, size=13)
    p.paragraph_format.tab_stops.add_tab_stop(Twips(3600))
    run(p, "\t\u2610", size=15)
    return p

cover()

# bìa trong (giống bìa ngoài, không đánh số trang)
doc.add_section(WD_SECTION.NEW_PAGE)
cover()

doc.add_section(WD_SECTION.NEW_PAGE)

# ---------------- Quyết định giao đề tài: văn bản của Trường, phải dùng bản scan thật
P("QUYẾT ĐỊNH GIAO ĐỀ TÀI BÁO CÁO TỐT NGHIỆP", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, bold=True,
  before=3000, after=200)
p = P("[ Dán bản scan Quyết định giao đề tài của Trường và trang danh sách có tên sinh viên vào đây. "
      "Đây là văn bản do Trường ban hành (có số quyết định, chữ ký, con dấu) nên phải dùng bản scan thật. ]",
      align=WD_ALIGN_PARAGRAPH.CENTER, first=0, italic=True, left=567)
p.paragraph_format.right_indent = Twips(567)
for r_ in p.runs: r_.font.color.rgb = RGBColor(0x80, 0x80, 0x80)

# ---------------- PHIẾU NHẬN XÉT (BCTN - 04 - 2022)
page_break()
form_header("BCTN - 04 - 2022")
fp(doc, "Thành phố Hồ Chí Minh, ngày ...... tháng ...... năm 2026", italic=True, align=WD_ALIGN_PARAGRAPH.RIGHT,
   before=120, after=120)
fp(doc, "PHIẾU NHẬN XÉT", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
fp(doc, "(Dành cho giảng viên hướng dẫn)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=80)
fp(doc, "I. Thông tin chung", bold=True)
p = fp(doc, f"1. Họ và tên sinh viên: {STUDENT}")
p.paragraph_format.tab_stops.add_tab_stop(Twips(5000))
run(p, f"\tMSSV: {MSSV}", size=13)
p = fp(doc, f"    Lớp: {CLASS}")
fp(doc, f"2. Tên đề tài: {TOPIC}")
fp(doc, "II. Nội dung nhận xét", bold=True, before=60)
CRIT = [("Tiêu chí 1: ", "Hình thức", ""),
        ("Tiêu chí 2: ", "Nội dung ", "(Tổng quan tình hình NC; PP nghiên cứu; kết quả nghiên cứu...)"),
        ("Tiêu chí 3: ", "Tính ứng dụng và triển vọng của đề tài", ""),
        ("Tiêu chí 4: ", "Đánh giá về thái độ và ý thức làm việc của sinh viên", "")]
for a, b_, c_ in CRIT:
    p = fp(doc, a, italic=True, before=60)
    run(p, b_, size=13)
    if c_: run(p, c_, italic=True, size=13)
    dots(p)
    for _ in range(2 if a.startswith("Tiêu chí 2") else 1):
        dots(fp(doc))
fp(doc, "III. Kết luận", bold=True, before=120)
dots(fp(doc, "- Đáp ứng / không đáp ứng chuẩn đầu ra CTĐT: "))
dots(fp(doc))
checkbox("- Đồng ý cho bảo vệ")
checkbox("- Không đồng ý cho bảo vệ")
fp(doc, "NGƯỜI NHẬN XÉT", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, left=4800, before=0, after=0)
fp(doc, "(Ký và ghi rõ họ tên)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, left=4800, after=1000)
fp(doc, GVHD, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, left=4800)

# ---------------- PHIẾU THEO DÕI TIẾN ĐỘ (BCTN - 03 - 2022)
page_break()
form_header("BCTN - 03 - 2022")
fp(doc, "PHIẾU THEO DÕI TIẾN ĐỘ", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, before=40, after=0)
fp(doc, "THỰC HIỆN BÁO CÁO TỐT NGHIỆP", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, after=40)
p = fp(doc, f"1. Họ tên sinh viên: {STUDENT}", size=12, after=15, line=1.05)
p.paragraph_format.tab_stops.add_tab_stop(Twips(5000))
run(p, f"\tMSSV: {MSSV}", size=12)
p = fp(doc, f"    Lớp: {CLASS}", size=12, after=15, line=1.05)
p.paragraph_format.tab_stops.add_tab_stop(Twips(5000))
run(p, "\tĐiện thoại: ..............................", size=12)
dots(fp(doc, "    Email: ", size=12, after=15, line=1.05), size=12)
fp(doc, f"2. Tên đề tài: {TOPIC}", size=12, after=50, line=1.05)

WEEKS = [
    ("1", "Phân tích yêu cầu, xác định tác nhân và chức năng hệ thống; viết phần Mở đầu và Chương 1 Khảo sát bài toán "
          "và hướng giải quyết; thiết kế sơ đồ khối trạm đo."),
    ("2", "Lắp ráp và lập trình trạm đo ESP32 (SHT31, GPS, cảm biến mưa, bụi, OLED, 4G A7680C); gửi dữ liệu qua "
          "MQTT; xây dựng máy chủ Flask và cơ sở dữ liệu MySQL."),
    ("3", "Thu thập dữ liệu, huấn luyện và tinh chỉnh mô hình LSTM dự báo chỉ số nóng bức 5 giờ tới; đánh giá "
          "MAE, RMSE, R² so với phương pháp Persistence và cùng giờ hôm trước."),
    ("4", "Xây dựng website công khai, trang quản trị và ứng dụng Flutter; cảnh báo Telegram; viết Chương 2 "
          "Công nghệ sử dụng và kiến trúc hệ thống, Chương 3 Phân tích và thiết kế hệ thống."),
    ("5", "Tích hợp tìm đường tránh nóng (Valhalla) và trợ lý giọng nói; kiểm thử, sửa lỗi; viết Chương 4 Mô hình "
          "dự báo chỉ số nóng bức bằng LSTM, Chương 5 Triển khai hệ thống và kết quả thực nghiệm, Kết luận và kiến nghị."),
    ("6", "Hoàn thiện báo cáo theo góp ý của giảng viên hướng dẫn (nội dung, hình, bảng, định dạng); chuẩn bị slide "
          "và kịch bản demo; đóng gói mã nguồn, bản build và nộp sản phẩm."),
]
W = [820, 1450, 5117, 1400]
t = doc.add_table(rows=1, cols=4); t.style = doc.styles["Table Grid"]; t.alignment = WD_TABLE_ALIGNMENT.CENTER
set_widths(t, W)
def _compact_cell(c, txt, bold=False, italic=False, size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT, first=True):
    p = c.paragraphs[0] if first else c.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Twips(0); pf.space_before = Twips(12); pf.space_after = Twips(12); pf.line_spacing = 1.0
    if first:
        for r_ in list(p.runs): r_._r.getparent().remove(r_._r)
    run(p, txt, bold=bold, italic=italic, size=size)
    return p
for i, h_ in enumerate(["Tuần thứ", "Ngày", "Kế hoạch thực hiện", "Nhận xét của CBHD\n(Ký tên)"]):
    c = t.rows[0].cells[i]; c.width = Twips(W[i])
    lines = h_.split("\n")
    _compact_cell(c, lines[0], bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=11, first=True)
    for extra in lines[1:]:
        _compact_cell(c, extra, italic=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, first=False)
def week_row(n, plan):
    cells = t.add_row().cells
    _compact_cell(cells[0], n, align=WD_ALIGN_PARAGRAPH.CENTER, size=10.5)
    _compact_cell(cells[1], "..../..../2026 -", align=WD_ALIGN_PARAGRAPH.CENTER, size=10.5)
    _compact_cell(cells[1], "..../..../2026", align=WD_ALIGN_PARAGRAPH.CENTER, size=10.5, first=False)
    _compact_cell(cells[2], plan, size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT)
    _compact_cell(cells[3], "", size=10.5)
    for i, c in enumerate(cells): c.width = Twips(W[i])
for n, plan in WEEKS[:3]:
    week_row(n, plan)
mid = t.add_row().cells
m = mid[0].merge(mid[3])
_compact_cell(m, "Kiểm tra ngày: ..../..../2026   |   Đánh giá mức độ công việc hoàn thành:", size=10.5, first=True)
p = _compact_cell(m, "Được tiếp tục: \u2610", size=10.5, first=False)
p.paragraph_format.tab_stops.add_tab_stop(Twips(4200))
run(p, "\tKhông tiếp tục: \u2610", size=10.5)
for n, plan in WEEKS[3:]:
    week_row(n, plan)
for r_idx, row in enumerate(t.rows):
    trpr = row._tr.get_or_add_trPr()
    trpr.insert(0, OxmlElement("w:cantSplit"))

t = doc.add_table(rows=1, cols=2); no_borders(t); t.alignment = WD_TABLE_ALIGNMENT.CENTER
set_widths(t, [3700, TEXT_W - 3700])
l, r = t.rows[0].cells
fp(l, "Ý kiến của giảng viên hướng dẫn", bold=True, size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, first_par=True,
   before=50, after=0, line=1.05)
fp(l, "(Ký và ghi rõ họ tên)", italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, after=420, line=1.05)
fp(l, GVHD, bold=True, size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, line=1.05)
fp(r, "Thành phố Hồ Chí Minh, ngày .... tháng .... năm 2026", italic=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER,
   first_par=True, before=50, after=0, line=1.05)
fp(r, "Sinh viên thực hiện", bold=True, size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, line=1.05)
fp(r, "(Ký và ghi rõ họ tên)", italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, after=420, line=1.05)
fp(r, STUDENT, bold=True, size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, line=1.05)

# ================================================================ LỜI CAM ĐOAN
H("LỜI CAM ĐOAN")
body("Tôi, Lê Đức Tiến, sinh viên lớp D22CNTT03, ngành Công nghệ thông tin, Viện Công nghệ số, "
     "Trường Đại học Thủ Dầu Một, xin cam đoan rằng đồ án tốt nghiệp với đề tài “Xây dựng hệ thống dự báo "
     "chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT” là kết quả nghiên cứu và phát triển độc lập của tôi, "
     "dưới sự hướng dẫn tận tình của ThS. Trần Nhật Nam.")
body("Toàn bộ nội dung, dữ liệu, mã nguồn và kết quả nghiên cứu trình bày trong đồ án này đều là trung thực và "
     "chưa từng được công bố hoặc sử dụng để phục vụ cho bất kỳ mục đích nào khác. Những số liệu được tạo bằng "
     "mô phỏng đều được ghi rõ là dữ liệu mô phỏng. Trong quá trình thực hiện, tôi đã tuân thủ nghiêm túc các quy "
     "định về đạo đức học thuật, trích dẫn đầy đủ và chính xác tất cả các nguồn tài liệu tham khảo.")
body("Tôi xin hoàn toàn chịu trách nhiệm về tính chính xác, tính độc lập và tính trung thực của đồ án này. Nếu "
     "phát hiện bất kỳ hành vi vi phạm đạo đức học thuật nào, tôi xin sẵn sàng đối mặt với các hình thức kỷ luật "
     "theo quy định của nhà trường.")
P("Thành phố Hồ Chí Minh, ngày ..... tháng 12 năm 2026", align=WD_ALIGN_PARAGRAPH.RIGHT, first=0, after=60, before=360,
  italic=True)
P("Người thực hiện", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=4253, bold=True, before=0, after=0)
P("(Ký tên và ghi rõ họ tên)", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=4253, italic=True, before=0)
P("", first=0); P("", first=0)
P("Lê Đức Tiến", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=4253, bold=True)

# ================================================================ LỜI CẢM ƠN
H("LỜI CẢM ƠN")
body("Kính thưa ThS. Trần Nhật Nam và quý thầy cô Viện Công nghệ số,")
body("Trước hết, em xin bày tỏ lòng biết ơn sâu sắc và chân thành đến ThS. Trần Nhật Nam – giảng viên hướng dẫn "
     "đồ án tốt nghiệp, người đã tận tình chỉ bảo, định hướng bài toán thực tiễn và đồng hành cùng em trong suốt "
     "quá trình thực hiện đồ án, từ khâu thiết kế trạm đo, xây dựng máy chủ và mô hình dự báo đến hoàn thiện ứng "
     "dụng. Nhờ sự quan tâm và hỗ trợ quý báu của thầy, em có cơ hội nghiên cứu và hoàn thành đề tài một cách tốt nhất.")
body("Bên cạnh đó, em xin chân thành cảm ơn quý thầy cô Viện Công nghệ số, quý thầy cô bộ môn cùng toàn thể giảng "
     "viên Trường Đại học Thủ Dầu Một đã tạo điều kiện thuận lợi, truyền đạt những kiến thức quý báu về hệ thống "
     "nhúng, mạng truyền thông, cơ sở dữ liệu, kỹ thuật phần mềm và học máy, luôn hỗ trợ em trong suốt quá trình học tập.")
body("Em cũng xin gửi lời cảm ơn đến gia đình, bạn bè và các cá nhân đã luôn bên cạnh động viên, chia sẻ và giúp "
     "đỡ em vượt qua những khó khăn trong quá trình học tập và thực hiện đề tài.")
body("Do thời gian và nguồn dữ liệu quan trắc thực tế còn hạn chế, báo cáo khó tránh khỏi những thiếu sót. Em rất "
     "mong nhận được ý kiến đóng góp của quý thầy cô để đề tài ngày càng hoàn thiện hơn.")
body("Một lần nữa, em xin chân thành cảm ơn thầy và toàn thể quý thầy cô trong Viện. Kính chúc thầy và quý thầy cô "
     "luôn mạnh khỏe, hạnh phúc và thành công trong sự nghiệp.", after=600)

# ================================================================ TÓM TẮT
H("TÓM TẮT")
body("Đề tài “Xây dựng hệ thống dự báo chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT” hướng tới mục tiêu "
     "giám sát điều kiện nóng bức tại chỗ, dự báo chỉ số nóng bức (Heat Index) trong 5 giờ tới và cảnh báo kịp thời "
     "cho người dân. Sản phẩm của đề tài là hệ thống HeatWatch, kết nối khép kín từ trạm đo đến ứng dụng của người dùng.")
body("Trạm đo sử dụng vi điều khiển ESP32 kết hợp cảm biến nhiệt độ – độ ẩm SHT31, định vị GPS, cảm biến mưa, cảm "
     "biến bụi và màn hình OLED, gửi số đo mỗi 10 giây qua mạng 4G LTE bằng giao thức MQTT. Máy chủ Flask lưu dữ liệu "
     "vào MySQL, tính chỉ số nóng bức, phân loại theo thang 5 mức dựa trên NOAA/NWS và chạy mô hình mạng nơ-ron LSTM dự "
     "báo 5 giờ tới từ chuỗi 12 giờ gần nhất. Trên tập kiểm tra gồm 1.065 điểm dự báo của bộ dữ liệu mô phỏng khu "
     "vực Phú Hòa, mô hình LSTM sau tinh chỉnh đạt MAE = 1,90 °C, RMSE = 2,52 °C và R² = 0,61. Kết quả này tốt hơn rõ "
     "rệt so với mô hình chưa tinh chỉnh (MAE = 2,69 °C) và phương pháp Persistence (MAE = 2,82 °C). So với cách lấy "
     "giá trị cùng giờ hôm trước, LSTM có MAE thấp hơn ở hai mốc đầu (+1 và +2 giờ) và cao hơn từ mốc +3 đến +5 giờ, "
     "nhưng đạt RMSE (2,52 °C so với 2,69 °C) và R² (0,61 so với 0,56) tốt hơn trên toàn bộ 5 mốc.")
body("Người dùng tương tác qua website công khai, trang quản trị và ứng dụng Flutter (Android, Web) với các chức "
     "năng: xem số đo và dự báo trên bản đồ, nhận cảnh báo qua Telegram và thông báo trên điện thoại, tìm đường "
     "tránh nóng và hỏi đáp bằng trợ lý giọng nói tiếng Việt.")
body("Ngoài phần Mở đầu và Kết luận, báo cáo được trình bày thành 5 chương chính:", first=0, left=562)
for t in ("Chương 1: Khảo sát bài toán và hướng giải quyết", "Chương 2: Công nghệ sử dụng và kiến trúc hệ thống",
          "Chương 3: Phân tích và thiết kế hệ thống", "Chương 4: Mô hình dự báo chỉ số nóng bức bằng LSTM",
          "Chương 5: Triển khai hệ thống và kết quả thực nghiệm"):
    P(t, first=0, left=562, before=30, after=30, align=WD_ALIGN_PARAGRAPH.LEFT)
P("**Từ khóa:** IoT, ESP32, MQTT, Chỉ số nóng bức (Heat Index), LSTM, Dự báo chuỗi thời gian, Tìm đường tránh nóng, "
  "Flutter.", first=0)

# ================================================================ MỤC LỤC
H_no_toc("MỤC LỤC")
p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Twips(0)
field(p, 'TOC \\o "1-3" \\h \\z \\u', "Nhấn chuột phải, chọn Update Field để cập nhật mục lục.")

# ================================================================ DANH MỤC THUẬT NGỮ VIẾT TẮT
H("DANH MỤC THUẬT NGỮ VIẾT TẮT")
ABBR = [
    ("ADC", "Bộ chuyển đổi tương tự – số"),
    ("AI", "Trí tuệ nhân tạo"),
    ("API", "Giao diện lập trình ứng dụng"),
    ("APK", "Tệp cài đặt ứng dụng Android"),
    ("APN", "Tên điểm truy cập mạng di động"),
    ("AR(1)", "Quá trình tự hồi quy bậc một"),
    ("AT", "Tập lệnh điều khiển mô-đun truyền thông"),
    ("CSRF", "Tấn công giả mạo yêu cầu liên trang"),
    ("CSV", "Tệp dữ liệu dạng bảng phân tách bằng dấu phẩy"),
    ("DC", "Dòng điện một chiều"),
    ("ERA5-Land", "Bộ dữ liệu tái phân tích khí hậu mặt đất thế hệ 5"),
    ("FK", "Khóa ngoại"),
    ("FPC", "Mạch in mềm"),
    ("GPIO", "Chân vào/ra đa năng của vi điều khiển"),
    ("GPS", "Hệ thống định vị toàn cầu"),
    ("GPU", "Bộ xử lý đồ họa"),
    ("GRU", "Mạng hồi quy có cổng"),
    ("HI", "Chỉ số nóng bức"),
    ("HTTP", "Giao thức truyền siêu văn bản"),
    ("HTTPS", "Giao thức truyền siêu văn bản có mã hóa"),
    ("I²C", "Chuẩn giao tiếp nối tiếp hai dây"),
    ("IDE", "Môi trường phát triển tích hợp"),
    ("IoT", "Internet vạn vật"),
    ("JSON", "Định dạng dữ liệu văn bản dạng khóa – giá trị"),
    ("LBS", "Định vị dựa trên trạm phát sóng di động"),
    ("LSTM", "Mạng bộ nhớ dài – ngắn hạn"),
    ("LTE", "Mạng di động thế hệ thứ tư (4G)"),
    ("MAE", "Sai số tuyệt đối trung bình"),
    ("MQTT", "Giao thức truyền tin cho thiết bị IoT"),
    ("MSE", "Sai số bình phương trung bình"),
    ("NOAA", "Cơ quan Khí quyển và Đại dương Quốc gia Hoa Kỳ"),
    ("NWS", "Cơ quan Thời tiết Quốc gia Hoa Kỳ"),
    ("OLED", "Màn hình điốt phát quang hữu cơ"),
    ("OSM", "Bản đồ mở OpenStreetMap"),
    ("PK", "Khóa chính"),
    ("R²", "Hệ số xác định"),
    ("ReLU", "Hàm kích hoạt tuyến tính chỉnh lưu"),
    ("REST", "Kiểu kiến trúc giao diện web dựa trên HTTP"),
    ("RH", "Độ ẩm tương đối"),
    ("RMSE", "Căn bậc hai sai số bình phương trung bình"),
    ("SDK", "Bộ công cụ phát triển phần mềm"),
    ("SHA-256", "Hàm băm mật mã an toàn 256 bit"),
    ("SIM", "Mô-đun nhận dạng thuê bao di động"),
    ("SMTP", "Giao thức gửi thư điện tử"),
    ("SPI", "Chuẩn giao tiếp ngoại vi nối tiếp"),
    ("TLS", "Giao thức bảo mật tầng truyền tải"),
    ("UART", "Bộ truyền nhận nối tiếp không đồng bộ"),
    ("UC", "Ca sử dụng"),
    ("UML", "Ngôn ngữ mô hình hóa thống nhất"),
    ("UUID", "Mã định danh duy nhất toàn cục"),
]
ABBR.sort(key=lambda x: x[0].upper())
table(["STT", "Viết tắt", "Giải nghĩa đầy đủ (tiếng Việt)"],
      [[str(i + 1), a, b] for i, (a, b) in enumerate(ABBR)],
      [900, 1800, TEXT_W - 2700], header_fill="DEEAF6", center_cols=(0, 1), header_center=True, row_h=460)

# ================================================================ DANH MỤC BẢNG / HÌNH
H("DANH MỤC BẢNG BIỂU")
p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Twips(0)
field(p, 'TOC \\h \\z \\c "Bảng"', "Nhấn chuột phải, chọn Update Field để cập nhật danh mục bảng.")
H("DANH MỤC HÌNH ẢNH")
p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Twips(0)
field(p, 'TOC \\h \\z \\c "Hình"', "Nhấn chuột phải, chọn Update Field để cập nhật danh mục hình.")

# ================================================================ MỞ ĐẦU
doc.add_section(WD_SECTION.NEW_PAGE)

def md(text):
    """Đề mục nhỏ của phần Mở đầu (in đậm, không đưa vào mục lục) như form đồ án."""
    return P(text, bold=True, first=0, before=85, after=35, keep=True, align=WD_ALIGN_PARAGRAPH.LEFT)

def note(text, center=False):
    """Dòng ghi nguồn dưới bảng/hình: cỡ 10, nghiêng."""
    return P(text, italic=True, size=10, first=0, before=20, after=120, line=264,
             align=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT)

def eq(formula, num, before=30, after=30, keep=False, size=11.5):
    """Công thức căn giữa, số hiệu (x.y) căn lề phải chuẩn tab-stop."""
    p = P("", align=WD_ALIGN_PARAGRAPH.LEFT, first=0, before=before, after=after, keep=keep)
    p.paragraph_format.tab_stops.add_tab_stop(Twips(TEXT_W // 2), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Twips(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
    run(p, f"\t{formula}\t({num})", size=size)
    return p

H("MỞ ĐẦU", new_page=False)
md("1. Lý do chọn đề tài và tính cấp thiết")
body("Thời tiết nắng nóng kéo dài kết hợp độ ẩm không khí cao là tình trạng thường gặp tại các đô thị phía Nam, đặc "
     "biệt ở những khu vực đông dân cư và tập trung nhiều khu công nghiệp như phường Thủ Dầu Một, Thành phố Hồ Chí Minh "
     "(trước ngày 01/07/2025 thuộc tỉnh Bình Dương). Khi độ ẩm cao, mồ hôi khó bay hơi nên cơ thể khó tự làm mát, làm "
     "tăng nguy cơ say nắng, kiệt sức do nóng và mất nước, nhất là đối với người đi xe máy, người lao động ngoài trời, "
     "học sinh và sinh viên phải di chuyển vào buổi trưa [1]. Vì vậy, điều người dân cần không chỉ là nhiệt độ không "
     "khí mà là mức nóng cơ thể thực sự cảm nhận tại nơi mình sắp đi qua và trong vài giờ tới.")
body("Trong khi đó, các ứng dụng thời tiết phổ biến thường cung cấp một giá trị đại diện cho cả quận hoặc cả thành phố "
     "và ít gắn với mức nguy cơ cụ thể. Các ứng dụng bản đồ dẫn đường chủ yếu tối ưu theo quãng đường hoặc thời gian "
     "mà chưa xét đến mức nóng bức dọc tuyến. Mặt khác, vi điều khiển ESP32, cảm biến môi trường và mô-đun 4G ngày càng "
     "phổ biến và dễ tiếp cận, còn mạng nơ-ron LSTM [2] đã chứng tỏ hiệu quả trong bài toán dự báo chuỗi thời gian ngắn hạn. Từ "
     "thực tiễn đó, đề tài “Xây dựng hệ thống dự báo chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT” được thực "
     "hiện nhằm xây dựng hệ thống HeatWatch khép kín từ trạm đo tại chỗ đến người dùng cuối: đo, dự báo, cảnh báo và "
     "hỗ trợ người dân chọn tuyến đường di chuyển an toàn hơn.")

md("2. Mục tiêu đề tài")
body("Đồ án hướng đến bốn mục tiêu gắn liền với sản phẩm hoàn chỉnh:")
item("Đo và truyền số liệu vi khí hậu tại chỗ: Thiết kế trạm đo dùng ESP32 với cảm biến nhiệt độ – độ ẩm SHT31, "
     "định vị GPS ATGM336H, cảm biến mưa, cảm biến bụi GP2Y1010AU0F và màn hình OLED; gửi số đo mỗi 10 giây qua mạng 4G "
     "LTE (mô-đun SIMCom A7680C) bằng giao thức MQTT.")
item("Tính, phân loại và dự báo chỉ số nóng bức: Xây dựng máy chủ Flask lưu dữ liệu vào MySQL, tính chỉ số nóng bức, "
     "phân loại theo thang 5 mức dựa trên NOAA/NWS và dự báo 5 giờ tới bằng mô hình LSTM từ chuỗi 12 giờ gần nhất.")
item("Cảnh báo và hỗ trợ người dùng ra quyết định: Xây dựng website công khai, trang quản trị và ứng dụng Flutter "
     "(Android, Web); gửi cảnh báo qua Telegram khi chỉ số nóng bức vượt ngưỡng Nguy hiểm; tìm đường tránh nóng dựa "
     "trên số đo của các trạm và thử nghiệm trợ lý giọng nói tiếng Việt.")
item("Bảo đảm tính trung thực của dữ liệu: Trạm mô phỏng luôn được gắn nhãn riêng và không dùng để cảnh báo; trợ lý "
     "chỉ trả lời dựa trên số đo của hệ thống; kết quả đánh giá mô hình ghi rõ loại dữ liệu đã dùng.", after=120)

md("3. Đối tượng, phạm vi và phương pháp nghiên cứu")
body("Đối tượng nghiên cứu là quy trình thu thập, truyền, xử lý dữ liệu vi khí hậu và cảnh báo nóng bức theo thời "
     "gian thực trong hệ thống IoT; phương pháp tính chỉ số nóng bức; mô hình LSTM dự báo chuỗi thời gian ngắn hạn kết "
     "hợp kỹ thuật học chuyển giao (Transfer Learning). Người dùng của hệ thống gồm người dân, người tham gia giao "
     "thông, người lao động ngoài trời và quản trị viên quản lý trạm đo.")
body("Về phạm vi, hệ thống được thử nghiệm tại khu vực Phú Hòa cũ, phường Thủ Dầu Một với một trạm đo phần cứng thực "
     "tế (ESP32_01) và tám trạm mô phỏng (ESP32_11 đến ESP32_18) phục vụ thử nghiệm bản đồ và chức năng tìm đường. "
     "Đề tài không đi sâu vào dự báo thời tiết dài hạn, đo chất lượng không khí theo chuẩn hay triển khai mạng lưới trạm "
     "trên diện rộng. Trong giai đoạn thử nghiệm, hệ thống dùng broker MQTT công cộng và máy chủ chạy trên máy tính cá "
     "nhân; phiên bản iOS chưa được xây dựng.")
body("Về phương pháp, đề tài kết hợp khảo sát nghiệp vụ (thang chỉ số nóng bức của NOAA/NWS, công thức hồi quy "
     "Rothfusz [3]), phân tích và thiết kế hướng đối tượng bằng UML, lập trình và triển khai từng lớp của hệ thống, "
     "thực nghiệm mô hình học sâu và kiểm thử. Mô hình được tiền huấn luyện trên dữ liệu khí tượng lịch sử theo giờ "
     "do giảng viên hướng dẫn cung cấp rồi tinh chỉnh trên bộ dữ liệu khu vực Phú Hòa; bộ dữ liệu này được tạo từ Open-Meteo kết hợp "
     "dao động mô phỏng nên được ghi rõ là dữ liệu mô phỏng trong toàn bộ báo cáo.")

md("4. Ý nghĩa khoa học và thực tiễn")
body("Về mặt khoa học, đồ án trình bày trọn vẹn một quy trình dự báo chuỗi thời gian: tạo mẫu bằng cửa sổ trượt chỉ "
     "trên các đoạn giờ liên tục, chuẩn hóa dữ liệu, tiền huấn luyện trên tập lớn rồi tinh chỉnh trên tập nhỏ của khu "
     "vực, sau đó so sánh với mô hình chưa tinh chỉnh, phương pháp giữ nguyên giá trị cuối (Persistence) và phương pháp "
     "lấy giá trị cùng giờ hôm trước bằng MAE, RMSE và R² ở từng mốc dự báo. Đồ án cũng nêu rõ giới hạn khi kết quả "
     "đánh giá mô hình mới thực hiện trên dữ liệu mô phỏng. Về mặt thực tiễn, HeatWatch cho thấy một trạm đo giá thành thấp có thể kết nối khép kín với máy chủ, "
     "ứng dụng và kênh Telegram để người dân biết trước mức nóng bức, nhận cảnh báo kịp thời và chọn đường đi ít nóng "
     "hơn; kiến trúc này có thể mở rộng thêm trạm đo mà không phải thay đổi ứng dụng.")

md("5. Bố cục báo cáo")
body("Ngoài phần Mở đầu, Kết luận và kiến nghị cùng Tài liệu tham khảo, nội dung báo cáo gồm năm chương. Chương 1 "
     "khảo sát bài toán nóng bức, các hạn chế của công cụ hiện có và hướng giải quyết của đề tài. Chương 2 giới thiệu "
     "kiến trúc bốn lớp và các công nghệ được lựa chọn. Chương 3 phân tích, thiết kế hệ thống bằng UML và thiết kế cơ sở "
     "dữ liệu. Chương 4 trình bày dữ liệu, mô hình LSTM, quá trình huấn luyện và kết quả đánh giá. Chương 5 trình bày "
     "quá trình triển khai, giao diện thực tế, kết quả kiểm thử và mức độ hoàn thành các mục tiêu.")

# ================================================================ CHƯƠNG 1
H("CHƯƠNG 1. KHẢO SÁT BÀI TOÁN VÀ HƯỚNG GIẢI QUYẾT")
body("Để xây dựng một hệ thống cảnh báo nóng bức hữu ích, bước đầu tiên không phải là chọn ngay công nghệ mà là hiểu "
     "rõ người dân đang thiếu thông tin gì và các công cụ hiện có còn hạn chế ở đâu. Chương này trình bày cách đo mức "
     "nóng cơ thể cảm nhận bằng chỉ số nóng bức, các hạn chế của công cụ hiện có, đối chiếu với giải pháp của đề tài và "
     "hướng giải quyết làm cơ sở cho các chương thiết kế tiếp theo.")

H("1.1. Thực trạng nắng nóng và nhu cầu cảnh báo tại chỗ", 2)
H("1.1.1. Chỉ số nóng bức và thang cảnh báo 5 mức", 3)
body("Riêng nhiệt độ không khí chưa phản ánh đúng mức nóng mà con người cảm nhận. Chỉ số nóng bức (Heat "
     "Index) được Cơ quan Thời tiết Quốc gia Hoa Kỳ (NWS) thuộc NOAA dùng để ước tính mức nóng cơ thể cảm nhận từ nhiệt "
     "độ và độ ẩm tương đối. NWS chia chỉ số này thành bốn mức: Thận trọng (80–90 °F, khoảng 27–32 °C), Rất thận trọng "
     "(90–103 °F, khoảng 32–39 °C), Nguy hiểm (103–124 °F, khoảng 39–51 °C) và Cực kỳ nguy hiểm (từ 125 °F, khoảng "
     "52 °C trở lên) [4]. Hệ thống tính chỉ số bằng công thức đơn giản của NWS và chuyển sang phương trình hồi quy "
     "Rothfusz [3] khi giá trị ước lượng từ 80 °F trở lên (với T là nhiệt độ tính bằng °F và R là độ ẩm tương đối %):")
eq("HI = −42,379 + 2,04901523·T + 10,14333127·R − 0,22475541·T·R − 6,83783×10⁻³·T²", "1.1",
   before=50, after=10, keep=True, size=11)
P("− 5,481717×10⁻²·R² + 1,22874×10⁻³·T²·R + 8,5282×10⁻⁴·T·R² − 1,99×10⁻⁶·T²·R²",
  align=WD_ALIGN_PARAGRAPH.CENTER, first=0, before=0, after=50, size=11)
body("Sau đó giá trị HI (°F) được đổi sang °C bằng công thức (HI − 32) × 5 / 9; các hiệu chỉnh bổ sung của NWS cho "
     "trường hợp độ ẩm rất thấp hoặc rất cao chưa được áp dụng.")
body("Hệ thống dùng thang 5 mức: dưới 27 °C là An toàn; từ 27 °C đến dưới 32 °C là Thận trọng; từ 32 °C đến dưới "
     "41 °C là Rất thận trọng; từ 41 °C đến dưới 54 °C là Nguy hiểm và từ 54 °C trở lên là Cực kỳ nguy hiểm. Hai mốc "
     "41 °C và 54 °C tương ứng 105 °F và 130 °F của bảng phân loại đi kèm phương trình Rothfusz [3], cao hơn mốc hiện "
     "hành của NWS (103 °F và 125 °F) khoảng 2 °C; như vậy hệ thống cảnh báo mức Nguy hiểm muộn hơn một chút so với "
     "khuyến nghị hiện nay. Bảng 1.1 cho thấy với "
     "cùng một nhiệt độ, độ ẩm càng cao thì chỉ số nóng bức càng tăng mạnh; chẳng hạn ở 34 °C và độ ẩm 60%, chỉ số "
     "nóng bức đã vượt 41 °C, tức mức Nguy hiểm theo thang của hệ thống.")
table_caption(1, 1, "Chỉ số nóng bức (°C) theo nhiệt độ và độ ẩm tương đối", restart=True)
t11 = keep_table(table(["Nhiệt độ", "RH 50%", "RH 60%", "RH 70%", "RH 80%", "Mức cao nhất"],
      [["30 °C", "31,0", "32,8", "35,0", "37,7", "Rất thận trọng"],
       ["32 °C", "34,4", "37,1", "40,4", "44,4", "Nguy hiểm"],
       ["34 °C", "38,4", "42,2", "46,8", "52,2", "Nguy hiểm"],
       ["36 °C", "43,1", "48,1", "54,2", "61,2", "Cực kỳ nguy hiểm"]],
      [1300, 1200, 1200, 1200, 1200, TEXT_W - 6100], center_cols=(0, 1, 2, 3, 4, 5), header_center=True))
for c in t11.rows[-1].cells:
    for par in c.paragraphs:
        par.paragraph_format.keep_with_next = True
note("(Nguồn: Tính bằng hàm calculate_heat_index của máy chủ HeatWatch theo công thức NWS/Rothfusz [4], [3])")

H("1.1.2. Những hạn chế của các công cụ hiện có", 3)
body("Qua quan sát cách các ứng dụng thời tiết và ứng dụng bản đồ phổ biến cung cấp thông tin cho người đi đường và "
     "người lao động ngoài trời, đề tài xác định năm vấn đề cần giải quyết:")
item("Số liệu mang tính đại diện theo vùng: Ứng dụng thời tiết thường cung cấp một giá trị cho cả quận hoặc cả thành "
     "phố, chưa phản ánh điều kiện tại từng tuyến đường, nút giao thông hay khu công nghiệp.")
item("Thông tin chưa gắn với mức nguy cơ: Nhiệt độ và độ ẩm thường hiển thị riêng rẽ, người dùng phải tự suy ra mức "
     "nóng cơ thể cảm nhận và tự quyết định có nên ra ngoài hay không.")
item("Dẫn đường chưa xét mức nóng bức: Các ứng dụng bản đồ chọn tuyến theo quãng đường ngắn nhất hoặc thời gian nhanh "
     "nhất, chưa so sánh các tuyến theo mức nóng bức dọc đường đi.")
item("Cảnh báo phụ thuộc vào việc người dùng tự kiểm tra: Nếu không có kênh gửi tin chủ động, người dân chỉ biết mức "
     "nóng khi tự mở ứng dụng, dễ bỏ lỡ những thời điểm nguy hiểm.")
item("Thiếu dữ liệu đo tại chỗ để dự báo: Một trạm đo mới lắp chưa có chuỗi số liệu dài, nên mô hình dự báo không thể "
     "chỉ học từ dữ liệu của riêng trạm đó.")

H("1.1.3. Tổng quan tình hình nghiên cứu liên quan", 3)
body("Hướng kết hợp mạng cảm biến IoT với mô hình học sâu chuỗi thời gian để giám sát và dự báo vi khí hậu đang được "
     "nhiều công trình quan tâm. Zhu và cộng sự [5] triển khai hệ thống cảm biến IoT kết hợp mạng LSTM để dự báo trạng "
     "thái ổn định của các biến môi trường trong không gian theo thời gian thực, cho thấy cấu trúc LSTM nắm bắt tốt quy "
     "luật biến thiên ngắn hạn từ dữ liệu cảm biến tuần tự. Ở quy mô khí tượng ngoài trời, Nauman và cộng sự [6] kết hợp "
     "nút đo IoT với mô hình tổ hợp LSTM để dự báo bốc thoát hơi nước dựa trên chuỗi nhiệt độ và độ ẩm tại vùng khí hậu "
     "nắng nóng, khẳng định tính khả thi của việc kết nối trực tiếp dữ liệu quan trắc tại chỗ với mạng hồi quy.")
body("Tuy vậy, phần lớn các nghiên cứu theo hướng này dừng ở mức mô hình hóa chuỗi thời gian ngoại tuyến hoặc mới hiển "
     "thị biểu đồ giám sát trên bảng điều khiển web, ít gắn kết thành sản phẩm hoàn chỉnh hướng tới người đi đường "
     "(cảnh báo chủ động theo mức nguy cơ, tìm đường tránh nóng theo tuyến xe máy và hỏi đáp bằng giọng nói tiếng Việt). "
     "Khoảng trống đó là động lực để đề tài xây dựng hệ thống HeatWatch khép kín từ phần cứng đến ứng dụng người dùng.")

H("1.2. Đối chiếu giải pháp và hướng tiếp cận của đề tài", 2)
H("1.2.1. So sánh HeatWatch với các nhóm giải pháp hiện có", 3)
body("Bảng 1.2 so sánh hướng tiếp cận của đề tài (hệ thống HeatWatch) với hai nhóm công cụ người dùng đang sử dụng: ứng "
     "dụng thời tiết phổ thông và các hệ thống quan trắc IoT cơ bản.")
table_caption(2, 1, "So sánh hệ thống HeatWatch với các giải pháp hiện có")
keep_table(table(["Tiêu chí", "Ứng dụng thời tiết phổ thông", "Hệ thống quan trắc IoT cơ bản", "HeatWatch"],
      [["Nguồn dữ liệu", "Trạm khí tượng, mô hình dự báo theo vùng", "Cảm biến tại chỗ, thường dùng Wi-Fi",
        "Trạm ESP32 tại chỗ, truyền 4G, có GPS"],
       ["Mức nguy cơ", "Hiển thị nhiệt độ, độ ẩm riêng rẽ", "Ngưỡng tự đặt", "Chỉ số nóng bức 5 mức dựa trên NOAA/NWS"],
       ["Dự báo ngắn hạn", "Dự báo chung theo vùng", "Thường không có", "LSTM dự báo 5 giờ tới"],
       ["Tìm đường tránh nóng", "Không có", "Không có", "So sánh tuyến đường theo mức nóng bức"],
       ["Kênh tương tác", "Ứng dụng di động", "Trang theo dõi trên web",
        "Website, ứng dụng Flutter, Telegram, trợ lý giọng nói"]],
      [1900, 2250, 2250, TEXT_W - 6400], center_cols=(), header_center=True))
after_table()

H("1.2.2. Hướng giải quyết của đề tài", 3)
body("Từ năm vấn đề ở mục 1.1.2, HeatWatch được xây dựng theo hướng đo tại chỗ, dự báo ngắn hạn và đưa thông tin tới "
     "người dùng qua nhiều kênh. Bảng 1.3 đối chiếu từng vấn đề với giải pháp tương ứng; chi tiết thiết kế và cài đặt "
     "được trình bày ở các chương sau.")
table_caption(3, 1, "Vấn đề cần giải quyết và giải pháp tương ứng của HeatWatch")
keep_table(table(["Vấn đề", "Giải pháp của HeatWatch", "Trình bày tại"],
      [["Số liệu đại diện theo vùng", "Trạm ESP32 đo tại chỗ, gửi số đo kèm tọa độ GPS mỗi 10 giây qua 4G", "Chương 2"],
       ["Chưa gắn với mức nguy cơ", "Tính chỉ số nóng bức, phân 5 mức và tô màu trạm trên bản đồ", "Mục 1.1.1, Chương 5"],
       ["Dẫn đường chưa xét nóng bức", "Lấy nhiều tuyến xe máy từ Valhalla, đánh giá chỉ số nóng bức dọc tuyến; chỉ "
        "xếp hạng khi đủ số liệu", "Chương 3, Chương 5"],
       ["Cảnh báo phụ thuộc người dùng", "Bot Telegram gửi cảnh báo khi chỉ số nóng bức từ 41 °C, chống gửi trùng; "
        "thông báo trên điện thoại", "Chương 2, Chương 3"],
       ["Thiếu dữ liệu đo tại chỗ", "Tiền huấn luyện LSTM trên dữ liệu khí tượng theo giờ do giảng viên hướng dẫn cung "
        "cấp rồi tinh chỉnh trên dữ liệu khu vực (học chuyển giao)", "Chương 4"]],
      [2400, 4500, TEXT_W - 6900], center_cols=(2,), header_center=True))
after_table()
body("Với hướng tiếp cận này, phần đo và cảnh báo hoạt động ngay từ khi trạm gửi số đo đầu tiên, còn phần dự báo chỉ "
     "chạy khi trạm có đủ 12 giờ số đo liên tục; hệ thống không tự bù số liệu khi thiếu dữ liệu.")

# ================================================================ CHƯƠNG 2
H("CHƯƠNG 2. CÔNG NGHỆ SỬ DỤNG VÀ KIẾN TRÚC HỆ THỐNG")
body("Từ hướng giải quyết đã xác định ở Chương 1, thách thức tiếp theo là tổ chức hệ thống sao cho trạm đo, máy chủ, "
     "mô hình dự báo và các ứng dụng hoạt động độc lập nhưng phối hợp chặt chẽ. Chương này trình bày kiến trúc tổng "
     "thể bốn lớp của HeatWatch và các công nghệ được lựa chọn cho từng lớp.")

H("2.1. Kiến trúc tổng thể hệ thống HeatWatch", 2)
body("Hệ thống được tổ chức thành bốn lớp tách biệt (Hình 2.1). Lớp thiết bị đo gồm trạm thật ESP32_01 và các trạm mô "
     "phỏng; lớp truyền thông dùng giao thức MQTT; lớp máy chủ và trí tuệ nhân tạo gồm máy chủ Flask, cơ sở dữ liệu "
     "MySQL, mô hình LSTM và các dịch vụ bên ngoài; lớp ứng dụng gồm website công khai, ứng dụng Flutter, trang quản "
     "trị và bot Telegram.")
figure(ANH / "chuong2" / "h2_kien_truc.png", 15.0, 2, "Sơ đồ kiến trúc bốn lớp của hệ thống HeatWatch", restart=True)
body("Luồng dữ liệu chính diễn ra như sau: trạm đo xuất bản bản tin JSON lên broker MQTT mỗi 10 giây; máy chủ Flask "
     "đăng ký chủ đề tương ứng, kiểm tra từng bản tin, lưu số đo, tính chỉ số nóng bức và gửi cảnh báo khi vượt ngưỡng. "
     "Các ứng dụng không truy cập trực tiếp cơ sở dữ liệu mà lấy số đo, dự báo và tuyến đường qua REST API của máy chủ. "
     "Nhờ tách lớp, có thể thêm trạm đo hoặc thay broker mà không phải sửa ứng dụng. Bảng 2.1 tổng hợp các công nghệ "
     "cốt lõi theo từng lớp.")
table_caption(1, 2, "Tổng hợp các công nghệ cốt lõi của HeatWatch", restart=True)
keep_table(table(["Lớp / Thành phần", "Công nghệ", "Vai trò trong hệ thống"],
      [["Thiết bị đo", "ESP32, SHT31, GPS ATGM336H, cảm biến mưa, cảm biến bụi, OLED; Arduino (C++)",
        "Đọc cảm biến, hiển thị tại trạm, gửi số đo"],
       ["Truyền thông", "Mô-đun 4G SIMCom A7680C, giao thức MQTT", "Truyền bản tin từ trạm về máy chủ"],
       ["Máy chủ và AI", "Python, Flask, MySQL, TensorFlow/Keras (LSTM)",
        "REST API, lưu trữ, tính chỉ số nóng bức, dự báo 5 giờ"],
       ["Dịch vụ tích hợp (thuộc lớp Máy chủ và AI)", "OpenStreetMap, Nominatim, Valhalla, Gemini API, Telegram Bot API",
        "Tìm địa điểm, tìm đường, hiểu câu nói, gửi cảnh báo"],
       ["Ứng dụng", "Flutter (Android, Web), HTML/JavaScript cho website và trang quản trị",
        "Giao diện cho người dùng và quản trị viên"]],
      [2100, 3600, TEXT_W - 5700], header_center=True))
after_table()

H("2.2. Phần cứng trạm đo và truyền thông IoT", 2)
H("2.2.1. Vi điều khiển ESP32 và chương trình trạm đo", 3)
body("ESP32 là vi điều khiển của hãng Espressif, tích hợp bộ xử lý lõi kép, Wi-Fi, Bluetooth, bộ chuyển đổi tương tự – "
     "số (ADC) và nhiều cổng giao tiếp như I²C, UART, SPI [7]. Trong đề tài, bo mạch ESP32 DevKit là bộ xử lý trung tâm "
     "của trạm đo: đọc cảm biến mỗi 2 giây, tính chỉ số nóng bức để hiển thị trên màn hình OLED và điều khiển mô-đun "
     "4G gửi dữ liệu về máy chủ mỗi 10 giây. Nhờ có nhiều cổng UART phần cứng, ESP32 giao tiếp đồng thời với mô-đun "
     "4G (UART2) và mô-đun GPS (UART1) mà không phải chia sẻ đường truyền.")
body("Chương trình cho ESP32 (firmware) được viết bằng C++ trên Arduino IDE với gói hỗ trợ “ESP32 by Espressif "
     "Systems” và các thư viện Adafruit SHT31, Adafruit GFX, Adafruit SSD1306 và TinyGPSPlus. Việc kết nối MQTT dùng "
     "bộ lệnh AT có sẵn của mô-đun A7680C nên firmware không cần thêm thư viện MQTT hay thư viện mạng di động.")

H("2.2.2. Cảm biến và linh kiện của trạm đo", 3)
body("Trạm đo được lắp ghép từ các mô-đun phổ biến, giá thành thấp và dễ thay thế. Bảng 2.2 tóm tắt chức năng và "
     "cách kết nối của từng linh kiện với ESP32; Hình 2.2 là ảnh các linh kiện chính.")
table_caption(2, 2, "Các linh kiện của trạm đo HeatWatch")
keep_table(table(["Linh kiện", "Chức năng trong trạm đo", "Kết nối với ESP32"], [
    ["ESP32 DevKit", "Xử lý trung tâm, đọc cảm biến, điều khiển truyền dữ liệu", "–"],
    ["SHT31", "Đo nhiệt độ và độ ẩm tương đối, đầu vào để tính chỉ số nóng bức", "I²C (GPIO21, GPIO22)"],
    ["GPS ATGM336H", "Xác định tọa độ của trạm đo", "UART1, 9600 baud"],
    ["SIMCom A7680C", "Kết nối mạng 4G LTE, gửi bản tin MQTT về máy chủ", "UART2, 115200 baud"],
    ["Cảm biến mưa LM393", "Phát hiện mưa qua ngõ ra số và ngõ ra tương tự", "GPIO25, GPIO34 (ADC)"],
    ["Sharp GP2Y1010AU0F", "Ước lượng nồng độ bụi (chưa hiệu chuẩn, chỉ để tham khảo)", "GPIO14, GPIO27 (ADC)"],
    ["OLED SSD1306", "Hiển thị số đo và trạng thái kết nối tại trạm", "I²C (địa chỉ 0x3C)"],
], [2300, 3987, 2500], center_cols=(), header_center=True))
after_table()
figure(ANH / "chuong2" / "h2_linh_kien.png", 14.5, 2, "Các linh kiện chính của trạm đo")
body("Cảm biến SHT31 của hãng Sensirion là cảm biến kỹ thuật số đo đồng thời nhiệt độ và độ ẩm, có độ chính xác danh định "
     "±0,2 °C và ±2% RH (giá trị điển hình) theo nhà sản xuất [8], phù hợp để tính chỉ số nóng bức. Mô-đun GPS cho biết "
     "vị trí trạm để hiển thị trên bản đồ và dùng trong chức năng tìm đường. Cảm biến mưa giúp hệ thống nhận biết khu "
     "vực đang mưa; cảm biến bụi hiện chưa được hiệu chuẩn với máy đo chuẩn nên số đo bụi chỉ được hiển thị để tham "
     "khảo và không dùng để cảnh báo.")

H("2.2.3. Mô-đun 4G SIMCom A7680C và giao thức MQTT", 3)
body("A7680C là mô-đun mạng di động 4G LTE Cat 1 của hãng SIMCom, giao tiếp với vi điều khiển bằng tập lệnh AT qua "
     "cổng UART. Dùng mạng di động thay cho Wi-Fi giúp trạm đo có thể đặt ở những nơi không có Wi-Fi như ven "
     "đường, ngã tư hay khu vực ngoài trời; trạm chỉ cần nguồn điện và thẻ SIM có dữ liệu di động.")
body("MQTT là giao thức truyền tin theo mô hình xuất bản/đăng ký (publish/subscribe), gói tin nhỏ, phù hợp với "
     "đường truyền không ổn định của thiết bị IoT [9]. Trạm đo đóng vai trò bên xuất bản (publisher), gửi bản tin dạng "
     "JSON lên chủ đề (topic) iot/heatindex/tien01/data của máy chủ MQTT công cộng broker.emqx.io, cổng 1883, mỗi 10 giây. Máy "
     "chủ Flask dùng thư viện paho-mqtt đăng ký chủ đề này để nhận bản tin và lưu vào cơ sở dữ liệu (Hình 2.3). Ở "
     "giai đoạn thử nghiệm, việc dùng broker công cộng không mật khẩu tiềm ẩn rủi ro giả mạo bản tin nếu có bên thứ ba "
     "gửi dữ liệu vào cùng chủ đề; vì vậy firmware và máy chủ đã hỗ trợ cấu hình broker riêng có tài khoản, riêng máy "
     "chủ hỗ trợ thêm kết nối mã hóa TLS để áp dụng khi triển khai thực tế.")
figure(ANH / "chuong2" / "h2_mqtt.png", 15.0, 2, "Mô hình truyền dữ liệu MQTT của hệ thống")

H("2.3. Máy chủ, cơ sở dữ liệu và thư viện học sâu", 2)
H("2.3.1. Ngôn ngữ Python và framework Flask", 3)
body("Python là ngôn ngữ lập trình bậc cao có cú pháp gọn và hệ sinh thái thư viện lớn cho xử lý dữ liệu và học máy. "
     "Flask là framework web nhỏ gọn của Python [10], cho phép xây dựng giao diện lập trình REST API và trang web với ít "
     "cấu hình. Trong đề tài, máy chủ Flask là trung tâm của hệ thống: nhận dữ liệu MQTT và lưu vào cơ sở dữ liệu; "
     "cung cấp REST API cho ứng dụng Flutter và website; chạy mô hình dự báo; tính tuyến đường tránh nóng; phục vụ "
     "trợ lý giọng nói; gửi cảnh báo Telegram; quản lý tài khoản người dùng và trang quản trị. Bảng 2.3 liệt kê các "
     "thư viện Python chính của máy chủ.")
table_caption(3, 2, "Các thư viện Python chính của máy chủ")
keep_table(table(["Thư viện", "Công dụng trong hệ thống"], [
    ["Flask, Flask-Cors", "Xây dựng REST API, website công khai và trang quản trị"],
    ["paho-mqtt", "Nhận bản tin MQTT từ các trạm đo"],
    ["PyMySQL", "Kết nối và truy vấn cơ sở dữ liệu MySQL"],
    ["TensorFlow (Keras)", "Huấn luyện và chạy mô hình LSTM dự báo chỉ số nóng bức"],
    ["NumPy, pandas, scikit-learn, joblib", "Xử lý dữ liệu, chuẩn hóa Min-Max và lưu bộ chuẩn hóa"],
    ["flask-sock, websockets, webrtcvad-wheels", "Nhận âm thanh qua WebSocket, phát hiện đoạn có tiếng nói và chuyển "
                                           "tiếp tới dịch vụ nhận dạng giọng nói"],
    ["edge-tts, piper-tts", "Đọc câu trả lời của trợ lý thành giọng nói tiếng Việt"],
], [3300, 5487], header_center=True), max_rows=8)
after_table()

H("2.3.2. Hệ quản trị cơ sở dữ liệu MySQL", 3)
body("MySQL là hệ quản trị cơ sở dữ liệu quan hệ mã nguồn mở, phổ biến và ổn định, hỗ trợ tốt việc truy vấn dữ liệu "
     "theo khoảng thời gian. Hệ thống dùng MySQL 8.4 [11] (chạy trong bộ công cụ Laragon trên máy phát triển) với cơ sở "
     "dữ liệu iot_db, gồm các bảng: sensor_logs lưu số đo theo thời gian của từng trạm; devices lưu danh mục trạm và "
     "tọa độ; device_diagnostics lưu tình trạng linh kiện; user_accounts và user_sessions lưu tài khoản và phiên đăng "
     "nhập; user_notify_links lưu liên kết nhận cảnh báo qua Telegram; support_requests lưu yêu cầu hỗ trợ "
     "của người dùng. Thiết kế chi tiết các bảng được trình bày ở Chương 3.")

H("2.3.3. Thư viện TensorFlow/Keras và mạng LSTM", 3)
body("TensorFlow là thư viện học máy mã nguồn mở; Keras là giao diện bậc cao chạy trên TensorFlow, cung cấp sẵn các "
     "lớp mạng như LSTM để định nghĩa và huấn luyện mạng nơ-ron ngắn gọn [12]. LSTM (Long Short-Term Memory) [2] là một biến thể của mạng nơ-ron "
     "hồi quy, dùng cổng quên, cổng vào và cổng ra để quyết định thông tin nào được giữ lại qua các bước thời gian. Nhờ "
     "đó, LSTM học được quy luật trong chuỗi số liệu theo giờ, chẳng hạn chỉ số nóng bức thường tăng dần từ sáng, đạt "
     "đỉnh vào đầu giờ chiều rồi giảm về đêm. Dữ liệu, kiến trúc và kết quả của mô hình được trình bày ở Chương 4.")

H("2.4. Ứng dụng người dùng và các dịch vụ tích hợp", 2)
H("2.4.1. Framework Flutter", 3)
body("Flutter là bộ công cụ phát triển giao diện mã nguồn mở của Google, dùng ngôn ngữ Dart và cho phép một mã nguồn "
     "chạy trên nhiều nền tảng [13]. Đề tài dùng Flutter để xây dựng ứng dụng Android (tệp APK) và ứng dụng Web từ cùng "
     "một mã nguồn; cả hai trao đổi dữ liệu với máy chủ Flask qua REST API (Hình 2.4).")
figure(ANH / "chuong2" / "h2_flutter.png", 15.0, 2, "Một mã nguồn Flutter cho hai nền tảng Android và Web")
body("Các gói (package) chính gồm: flutter_map và latlong2 để hiển thị bản đồ; http để gọi REST API; workmanager và "
     "flutter_local_notifications để kiểm tra ngầm và hiện thông báo cảnh báo trên điện thoại; speech_to_text, "
     "vosk_flutter_fixed và record để thu và nhận dạng giọng nói; flutter_tts và audioplayers để đọc câu trả lời; "
     "flutter_secure_storage để lưu phiên đăng nhập an toàn trên thiết bị.")

H("2.4.2. OpenStreetMap, Nominatim và bộ định tuyến Valhalla", 3)
body("OpenStreetMap (OSM) là dữ liệu bản đồ mở của thế giới do cộng đồng xây dựng [14]. Hệ thống dùng Nominatim – dịch "
     "vụ tìm kiếm địa điểm trên dữ liệu OSM – để chuyển tên địa điểm người dùng nhập thành tọa độ [15], và Valhalla – bộ "
     "định tuyến mã nguồn mở chạy trên dữ liệu OSM – để tính các phương án đường đi thực tế [16]. Máy chủ lấy nhiều "
     "phương án tuyến từ Valhalla, đối chiếu với số đo của các trạm gần tuyến để ưu tiên tuyến ít nóng hơn, đồng thời "
     "trả về hướng dẫn rẽ bằng tiếng Việt. Nền bản đồ trên ứng dụng và website dùng ảnh vệ tinh Esri World Imagery "
     "(Hình 2.5).")
figure(ANH / "web_tim_duong_ban_do_cat.png", 13.0, 2,
       "Tuyến đường tránh nóng do Valhalla tính, hiển thị trên ảnh vệ tinh cùng các trạm đo")

H("2.4.3. Google Gemini API và công nghệ giọng nói", 3)
body("Gemini là họ mô hình ngôn ngữ lớn của Google, được truy cập qua Gemini API [17]. Trong hệ thống, Gemini (mặc định "
     "mô hình gemini-3.5-flash-lite, gói miễn phí) giúp trợ lý hiểu câu nói tự do của người dùng như hỏi thời tiết, "
     "hỏi mức nóng tại một địa điểm hay yêu cầu tìm đường. Mô hình chỉ đề xuất ý định; bộ quy tắc nghiệp vụ trên "
     "máy chủ kiểm tra lại trước khi thực hiện. Khi hết hạn mức hoặc mất mạng, trợ lý tự chuyển sang bộ hiểu lệnh "
     "tiếng Việt có sẵn. Trợ lý không gửi email, mật khẩu hay dữ liệu tài khoản lên Gemini.")
body("Để chuyển giọng nói thành chữ, ứng dụng Android dùng Vosk [18] chạy ngoại tuyến ngay trên điện thoại hoặc bộ nhận "
     "dạng giọng nói của thiết bị; khi cần, máy chủ chuyển tiếp âm thanh tới dịch vụ Gemini Live để nhận dạng. Để "
     "đọc câu trả lời, ứng dụng dùng flutter_tts với giọng của thiết bị; trên trình duyệt không có giọng tiếng Việt, "
     "máy chủ tạo giọng đọc bằng edge-tts hoặc Piper (Hình 2.6).")
figure(ANH / "chuong2" / "h2_tro_ly.png", 15.5, 2, "Luồng xử lý của trợ lý giọng nói")

H("2.4.4. Telegram Bot API", 3)
body("Telegram Bot API cho phép chương trình gửi và nhận tin nhắn với người dùng Telegram thông qua một bot [19]. Người "
     "dùng đăng nhập ứng dụng, bấm Kết nối Telegram; ứng dụng mở bot HeatWatch bằng đường liên kết chứa mã một lần "
     "(hiệu lực 10 phút), người dùng bấm Start để hoàn tất liên kết. Khi chỉ số nóng bức tại trạm đạt ngưỡng Nguy hiểm "
     "(mặc định từ 41 °C), máy chủ gửi tin nhắn cảnh báo kèm lời khuyên sức khỏe và hai nút “Xem chi tiết trong app”, "
     "“Tắt cảnh báo 2 giờ”. Cùng một mức chỉ được gửi lại cho một người sau ít nhất 30 phút để tránh làm phiền; "
     "khi trạm trở lại dưới ngưỡng, bot sẽ báo đã hết nguy hiểm. Người dùng gửi lệnh /stop cho bot để ngừng nhận cảnh báo. Khác với Telegram, "
     "thông báo trên điện thoại do ứng dụng tự kiểm tra trạm gần người dùng và nhắc từ mức Rất thận trọng, nhằm báo "
     "sớm cho chính người đang ở gần trạm.")

# ================================================================ CHƯƠNG 3
def spec_cell_para(cell, text, first, numbered, size=TBL_SIZE):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Twips(30 if first else 0); pf.space_after = Twips(30); pf.line_spacing = 1.1
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if numbered:
        pf.left_indent = Twips(340); pf.first_line_indent = Twips(-340)
    else:
        pf.left_indent = Twips(0); pf.first_line_indent = Twips(0)
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    run(p, text, size=size)
    return p

def spec_table(code, title, rows, label_w=2150, size=TBL_SIZE):
    """Bảng đặc tả use case như mẫu: dòng đầu gộp 'UC-xx: tên' in đậm; cột trái là mục, cột phải là nội dung.
    Nội dung kiểu list được đánh số 1., 2., ...; kiểu tuple là các dòng thường."""
    t = table([f"{code}: {title}", ""], [[k, ""] for k, _ in rows], [label_w, TEXT_W - label_w], size=size)
    a, b = t.rows[0].cells
    m = a.merge(b)
    for p in m.paragraphs[1:]:
        if not p.text.strip():
            p._p.getparent().remove(p._p)
    for r_i, (_, v) in enumerate(rows, start=1):
        lab, c = t.rows[r_i].cells
        lab.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        if isinstance(v, list):
            for i, line in enumerate(v):
                spec_cell_para(c, f"{i + 1}.\t{line}", i == 0, True, size)
        else:
            parts = v if isinstance(v, tuple) else (v,)
            for i, line in enumerate(parts):
                spec_cell_para(c, line, i == 0, False, size)
    return t

TBL3 = [1]

def spec(code, title, caption, rows):
    rows = [r for r in rows if r[0] != "Luồng sự kiện phụ"]  # chỉ trình bày luồng sự kiện chính
    TBL3[0] += 1
    table_caption(TBL3[0], 3, caption)
    keep_table(spec_table(code, title, rows), max_rows=7)
    after_table()

def H4(text):
    return H(text, 3)

def bullet(text):
    return item(text, num=MINUS)

def bullet_l(text):
    p = bullet(text); p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p

def db_table(name, meaning, cols):
    TBL3[0] += 1
    table_caption(TBL3[0], 3, f"Cấu trúc bảng {name} ({meaning})")
    table(["Tên cột", "Kiểu dữ liệu", "Mô tả"], [list(c) for c in cols], [2700, 2000, TEXT_W - 4700],
          header_center=True, size=13)
    after_table()

H("CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")
body("Với kiến trúc và công nghệ đã chọn ở Chương 2, bước tiếp theo là xác định chính xác hệ thống phải làm gì và "
     "các thành phần trao đổi dữ liệu với nhau như thế nào. Chương này trình bày quá trình phân tích và thiết kế chi "
     "tiết của hệ thống HeatWatch, bao gồm việc xác định "
     "các yêu cầu chức năng và phi chức năng, xây dựng sơ đồ use case, đặc tả use case, sơ đồ hoạt động, sơ đồ tuần "
     "tự và thiết kế cơ sở dữ liệu. Các luồng xử lý, giới hạn và thông báo lỗi được mô tả đúng theo mã nguồn của "
     "máy chủ Flask, ứng dụng Flutter và firmware trạm đo.")

H("3.1. Phân tích yêu cầu", 2)
H4("3.1.1. Yêu cầu chức năng thiết yếu")
body("Hệ thống có bốn tác nhân: khách xem website công khai, người dùng ứng dụng, quản trị viên và trạm đo IoT. "
     "Bảng 3.1 tóm tắt chức năng chính của từng vai trò.")
table_caption(1, 3, "Phân quyền của các vai trò", restart=True)
table(["Vai trò", "Chức năng chính"],
      [["Khách (website công khai)", "Xem chỉ số nóng bức hiện tại, bản đồ trạm đo, lịch sử, dự báo 5 giờ và danh "
        "sách cảnh báo; không cần đăng nhập"],
       ["Người dùng (ứng dụng Android, Web)", "Đăng ký, đăng nhập bằng email hoặc Google; xem thời tiết, dự báo, bản đồ; tìm "
        "đường tránh nóng và dẫn đường; hỏi trợ lý giọng nói; kết nối Telegram; gửi yêu cầu hỗ trợ; quản lý tài khoản"],
       ["Quản trị viên", "Đăng nhập trang quản trị; quản lý thiết bị, người dùng, bot Telegram và yêu cầu hỗ trợ; "
        "xem lịch sử, xuất CSV; theo dõi mô hình dự báo"],
       ["Trạm đo IoT", "Đo nhiệt độ, độ ẩm, vị trí, mưa, bụi và gửi bản tin qua MQTT mỗi 10 giây"]],
      [2700, TEXT_W - 2700], header_center=True, size=13)
after_table()
label("Nhóm chức năng dành cho người dùng ứng dụng:")
bullet("Đăng ký tài khoản bằng họ tên, email và mật khẩu; xác minh email qua liên kết gửi về hộp thư.")
bullet("Đăng nhập bằng email hoặc tài khoản Google, đăng xuất; lấy lại mật khẩu bằng liên kết đặt lại gửi về email.")
bullet("Xem thời tiết tại trạm gần nhất trong bán kính 3 km: nhiệt độ, độ ẩm, chỉ số nóng bức, mức cảnh báo, mưa "
       "tại trạm; xem dự báo chỉ số nóng bức 5 giờ tới.")
bullet("Xem bản đồ các trạm đo trên nền ảnh vệ tinh, chọn trạm để xem chi tiết và lịch sử.")
bullet("Xem cảnh báo theo đợt và nhận thông báo trên điện thoại khi trạm gần ở mức Rất thận trọng trở lên.")
bullet("Tìm đường tránh nóng: nhập điểm đến, so sánh tối đa 3 tuyến theo mức nóng bức và dẫn đường theo GPS.")
bullet("Hỏi trợ lý giọng nói tiếng Việt về thời tiết, mức nóng bức, nơi nóng nhất và tìm đường.")
bullet("Kết nối tài khoản với bot Telegram để nhận cảnh báo; gửi yêu cầu hỗ trợ; đổi mật khẩu, xóa tài khoản.")
label("Nhóm chức năng dành cho quản trị viên:")
bullet("Đăng nhập trang quản trị bằng tài khoản quản trị riêng; tạm khóa 15 phút khi đăng nhập sai nhiều lần.")
bullet("Quản lý thiết bị: thêm trạm, sửa tên và tọa độ, bật/tắt, tạm ngưng trạm (lịch sử được giữ nguyên).")
bullet("Xem lịch sử số đo theo khoảng thời gian và xuất tệp CSV.")
bullet("Theo dõi dự báo và các chỉ số đánh giá mô hình (MAE, RMSE, R²) theo từng mốc giờ.")
bullet("Quản lý người dùng: xem danh sách, khóa hoặc mở khóa tài khoản, đặt mật khẩu tạm.")
bullet("Cài đặt bot Telegram (ảnh đại diện) và xử lý yêu cầu hỗ trợ của người dùng.")
label("Nhóm chức năng của trạm đo IoT và tác vụ tự động trên máy chủ:")
bullet("Trạm đọc cảm biến mỗi 2 giây, hiển thị lên màn hình OLED và gửi bản tin JSON qua MQTT mỗi 10 giây.")
bullet("Máy chủ kiểm tra bản tin, tự đăng ký trạm mới, lưu số đo và cập nhật vị trí trạm.")
bullet("Máy chủ gửi cảnh báo Telegram khi trạm thật có chỉ số nóng bức từ 41 °C; cùng một mức chỉ gửi lại cho một "
       "người sau ít nhất 30 phút.")
bullet("Trạm mô phỏng luôn được gắn nhãn “Trạm mô phỏng” và không dùng để gửi cảnh báo.")

H4("3.1.2. Yêu cầu phi chức năng")
item("Tính chính xác và trung thực của dữ liệu: Chỉ số nóng bức tính theo công thức của NOAA/NWS; thang 5 mức được "
     "khai báo chuẩn tại máy chủ (tệp heat_levels.py) dùng trực tiếp cho máy chủ, website và trợ lý, đồng thời được "
     "đồng bộ cùng bộ ngưỡng trên ứng dụng Flutter và firmware thông qua kiểm thử tự động. Dữ liệu trạm mô "
     "phỏng luôn được gắn nhãn; trợ lý không tự đưa ra số liệu khi không có trạm đo gần.")
item("Bảo mật: Mật khẩu chỉ lưu dạng băm; token phiên lưu dạng băm SHA-256 và hết hạn sau 30 ngày; hệ thống giới hạn "
     "số lần đăng nhập sai, số lần đăng ký và số lần yêu cầu đặt lại mật khẩu. Trang quản trị dùng phiên riêng kèm mã "
     "chống giả mạo yêu cầu (CSRF). Thông tin tài khoản không được gửi lên Gemini.")
item("Tính thời gian thực: Trạm gửi số đo mỗi 10 giây; website nhận cảnh báo mới qua luồng sự kiện từ máy chủ mà "
     "không cần tải lại trang; tin cảnh báo Telegram được gửi ngay sau khi bản tin vượt ngưỡng được lưu.")
item("Khả năng chịu lỗi: Khi Gemini hết hạn mức hoặc mất mạng, trợ lý tự chuyển sang bộ hiểu lệnh tiếng Việt có sẵn; "
     "khi không đủ 12 giờ dữ liệu liên tiếp, hệ thống báo rõ chưa đủ dữ liệu thay vì tự bù số liệu.")
item("Trải nghiệm người dùng và tính đa nền tảng: Một mã nguồn Flutter chạy trên Android và trình duyệt; giao diện "
     "tiếng Việt và tiếng Anh, chế độ sáng và tối; màu sắc theo 5 mức nóng bức giúp người dùng nhận biết nhanh.")

H("3.2. Thiết kế use case", 2)
H4("3.2.1. Sơ đồ use case tổng quát")
body("Hình 3.1 thể hiện các tác nhân và nhóm chức năng chính của hệ thống. Khách và người dùng cùng xem chỉ số nóng "
     "bức, bản đồ và cảnh báo; người dùng ứng dụng có thêm các chức năng cần tài khoản; quản trị viên làm việc trên "
     "trang quản trị; trạm đo IoT là tác nhân hệ thống gửi số đo lên máy chủ.")
figure(ANH / "chuong3" / "h3_uc_tong_quat.png", 15.5, 3, "Use case tổng quát hệ thống HeatWatch", restart=True)
H4("3.2.2. Sơ đồ use case người dùng ứng dụng")
body("Hình 3.2 chi tiết hóa các nhóm chức năng dành cho người dùng ứng dụng di động và ứng dụng web, từ xác thực tài "
     "khoản, xem thời tiết – dự báo đến tìm đường tránh nóng, hỏi trợ lý giọng nói và liên kết Telegram.", keep=True)
figure(ANH / "chuong3" / "h3_uc_nguoi_dung.png", 15.5, 3, "Use case người dùng ứng dụng")
H4("3.2.3. Sơ đồ use case quản trị viên")
body("Hình 3.3 thể hiện các chức năng quản trị hệ thống trên cổng /admin, bao gồm quản lý thiết bị, theo dõi lịch sử – "
     "mô hình dự báo, quản lý tài khoản người dùng, cài đặt bot Telegram và xử lý yêu cầu hỗ trợ.", keep=True)
figure(ANH / "chuong3" / "h3_uc_quan_tri.png", 15.5, 3, "Use case quản trị viên")
H4("3.2.4. Sơ đồ use case trạm đo IoT")
body("Hình 3.4 mô tả các tác vụ tự động giữa trạm đo IoT và máy chủ: đọc cảm biến định kỳ, xuất bản bản tin MQTT, "
     "tự đăng ký trạm mới, lưu số đo và kích hoạt cảnh báo Telegram khi vượt ngưỡng.", keep=True)
figure(ANH / "chuong3" / "h3_uc_tram_do.png", 15.5, 3, "Use case trạm đo IoT và tác vụ tự động")

H("3.3. Đặc tả use case", 2)
body("Các bảng từ Bảng 3.2 đến Bảng 3.12 dưới đây đặc tả chi tiết 11 ca sử dụng cốt lõi của hệ thống HeatWatch, bao "
     "gồm mô tả, tác nhân, luồng sự kiện chính, tiền điều kiện và hậu điều kiện đúng theo mã nguồn cài đặt.")
H4("3.3.1. Đặc tả use case đăng ký tài khoản")
spec("UC-01", "Đăng ký tài khoản", "Đặc tả use case đăng ký tài khoản", [
    ("Mô tả", "Cho phép người dùng tạo tài khoản bằng email để sử dụng ứng dụng HeatWatch."),
    ("Tác nhân", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng mở màn hình Đăng ký, nhập họ tên, email, mật khẩu, nhập lại mật khẩu và đánh dấu đồng ý điều "
        "khoản.",
        "Ứng dụng kiểm tra định dạng ngay khi nhập và hiện dấu tích xanh khi hợp lệ.",
        "Người dùng bấm Đăng ký; ứng dụng gửi yêu cầu tới máy chủ.",
        "Máy chủ kiểm tra dữ liệu, lưu tài khoản vào bảng user_accounts với mật khẩu đã băm và vai trò user.",
        "Máy chủ gửi email chứa liên kết xác minh (hiệu lực 24 giờ).",
        "Ứng dụng báo đăng ký thành công và chuyển sang màn hình Đăng nhập."]),
    ("Luồng sự kiện phụ", (
        "Email đã được đăng ký: báo “Email này đã được đăng ký. Hãy đăng nhập.”",
        "Mật khẩu dưới 8 ký tự, nhập lại không khớp hoặc chưa đồng ý điều khoản: báo lỗi tại ô tương ứng.",
        "Đăng ký quá 5 lần trong một giờ từ cùng địa chỉ IP: báo thử lại sau 1 giờ.")),
    ("Tiền điều kiện", "Thiết bị có kết nối mạng; email chưa được đăng ký."),
    ("Hậu điều kiện", "Tài khoản mới được tạo; email ở trạng thái chưa xác minh cho tới khi người dùng bấm liên "
                      "kết.")])

H4("3.3.2. Đặc tả use case đăng nhập")
spec("UC-02", "Đăng nhập", "Đặc tả use case đăng nhập", [
    ("Mô tả", "Xác thực người dùng để vào ứng dụng."),
    ("Tác nhân", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng nhập email và mật khẩu, bấm Đăng nhập.",
        "Máy chủ kiểm tra số lần đăng nhập sai theo email và theo địa chỉ IP.",
        "Máy chủ đối chiếu email và mật khẩu với bảng user_accounts.",
        "Thông tin đúng: máy chủ tạo token phiên hiệu lực 30 ngày, lưu bản băm vào bảng user_sessions.",
        "Ứng dụng lưu phiên vào bộ nhớ an toàn của thiết bị và chuyển tới màn hình chính."]),
    ("Luồng sự kiện phụ", (
        "Sai email hoặc mật khẩu: báo “Email hoặc mật khẩu không đúng.”",
        "Sai quá 10 lần trong 15 phút: báo “Đăng nhập sai quá nhiều lần. Thử lại sau 15 phút.”",
        "Tài khoản bị khóa: báo “Tài khoản đã bị khóa. Liên hệ quản trị viên.”",
        "Tài khoản đang dùng mật khẩu tạm do quản trị viên đặt: bắt buộc đổi mật khẩu trước khi dùng tiếp.",
        "Người dùng bấm “Đăng nhập bằng Google”: ứng dụng lấy mã xác thực của Google, máy chủ xác minh mã với "
        "Google; email đã xác minh thì đăng nhập, chưa có tài khoản thì máy chủ tự tạo tài khoản mới.")),
    ("Tiền điều kiện", "Người dùng đã có tài khoản."),
    ("Hậu điều kiện", "Người dùng ở trạng thái đã đăng nhập; phiên được giữ khi tắt ứng dụng, đến khi đăng xuất "
                      "hoặc hết hạn.")])

H4("3.3.3. Đặc tả use case quên mật khẩu")
spec("UC-03", "Quên mật khẩu", "Đặc tả use case quên mật khẩu", [
    ("Mô tả", "Cho phép người dùng đặt lại mật khẩu khi quên."),
    ("Tác nhân", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Tại màn hình Đăng nhập, người dùng bấm “Quên mật khẩu?” và nhập email.",
        "Máy chủ gửi email chứa liên kết đặt lại mật khẩu (hiệu lực 15 phút).",
        "Người dùng mở liên kết và nhập mật khẩu mới.",
        "Máy chủ cập nhật mật khẩu và hủy mọi phiên đăng nhập cũ của tài khoản."]),
    ("Luồng sự kiện phụ", (
        "Email chưa đăng ký: máy chủ vẫn trả cùng một thông báo để không lộ email nào đã có tài khoản.",
        "Yêu cầu liên kết quá 3 lần trong 15 phút: báo thử lại sau 15 phút.",
        "Liên kết hết hạn: người dùng yêu cầu liên kết mới.")),
    ("Tiền điều kiện", "Tài khoản tồn tại và không bị khóa."),
    ("Hậu điều kiện", "Mật khẩu mới có hiệu lực; người dùng đăng nhập lại bằng mật khẩu mới.")])

H4("3.3.4. Đặc tả use case xem thời tiết và dự báo")
spec("UC-04", "Xem thời tiết và dự báo 5 giờ", "Đặc tả use case xem thời tiết và dự báo", [
    ("Mô tả", "Xem số đo hiện tại và dự báo chỉ số nóng bức 5 giờ tới tại trạm gần người dùng."),
    ("Tác nhân", "Người dùng, khách"),
    ("Luồng sự kiện chính", [
        "Người dùng mở tab Thời tiết trên ứng dụng hoặc trang chủ website.",
        "Ứng dụng lấy vị trí, chọn trạm gần nhất trong bán kính 3 km, ưu tiên trạm thật.",
        "Hiển thị nhiệt độ, độ ẩm, chỉ số nóng bức, mức cảnh báo theo màu và trạng thái mưa tại trạm.",
        "Ứng dụng gọi API dự báo; máy chủ lấy 12 giờ gần nhất, chạy mô hình LSTM và trả về 5 mốc.",
        "Ứng dụng hiển thị biểu đồ dự báo từ +1 giờ đến +5 giờ."]),
    ("Luồng sự kiện phụ", (
        "Không có trạm trong 3 km: báo “Chưa có trạm đo gần”.",
        "Không đủ 12 giờ dữ liệu liên tiếp: báo chưa đủ dữ liệu để dự báo.",
        "Trạm mô phỏng: số liệu và dự báo được gắn nhãn “Trạm mô phỏng”.")),
    ("Tiền điều kiện", "Có ít nhất một trạm đang gửi dữ liệu."),
    ("Hậu điều kiện", "Không thay đổi dữ liệu trong hệ thống.")])

H4("3.3.5. Đặc tả use case tìm đường tránh nóng")
spec("UC-05", "Tìm đường tránh nóng", "Đặc tả use case tìm đường tránh nóng", [
    ("Mô tả", "Gợi ý tuyến đường ít nóng hơn tới điểm đến và dẫn đường theo GPS."),
    ("Tác nhân", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng mở tab Bản đồ, nhập điểm đến (hoặc nói với trợ lý) và chọn giờ khởi hành: đi ngay hoặc trong "
        "5 giờ tới.",
        "Máy chủ tìm tọa độ điểm đến qua Nominatim; người dùng chọn đúng địa điểm.",
        "Máy chủ yêu cầu Valhalla trả tối đa 3 tuyến đường xe máy.",
        "Máy chủ chia mỗi tuyến thành các đoạn dài không quá 2 km hoặc 5 phút đi, gán chỉ số nóng bức tại thời "
        "điểm đi qua từng đoạn từ trạm gần tuyến trong bán kính 2 km (hẹp hơn bán kính 3 km của màn hình xem thời tiết "
        "để số đo sát với hành lang tuyến đường hơn; ưu tiên trạm thật, dùng số đo hiện tại hoặc dự báo LSTM).",
        "Máy chủ chấm điểm mỗi tuyến S = 0,60·E/Eₘₐₓ + 0,25·t/tₘₐₓ + 0,15·d/dₘₐₓ (trọng số chọn theo kinh nghiệm; "
        "khi mọi tuyến đều có E = 0 thì thành phần phơi nhiễm đặt bằng 0), trong đó E là mức phơi nhiễm "
        "nóng (mỗi phút đi tính 0 khi dưới 32 °C, tăng tuyến tính đến 1 và bão hòa tại mức từ 41 °C trở lên), t là thời "
        "gian đi, d là quãng đường; tuyến có S nhỏ nhất được đề xuất.",
        "Khi trạm thật trong 2 km quanh tuyến đang ghi nhận mưa, máy chủ kèm thông báo; cảm biến mưa chỉ dùng để "
        "báo, không tham gia chấm điểm.",
        "Ứng dụng vẽ các tuyến; người dùng chọn tuyến và bắt đầu dẫn đường theo GPS."]),
    ("Luồng sự kiện phụ", (
        "Không tìm thấy địa điểm: đề nghị người dùng nhập lại.",
        "Tuyến không đủ số liệu (yêu cầu 100% thời gian đi của các tuyến so sánh đều có số đo hoặc dự báo trong bán "
        "kính 2 km): ghi “chưa xếp hạng” kèm tỷ lệ thời gian có số liệu, hiển thị tuyến ngắn nhất và tô màu xám các "
        "đoạn thiếu số liệu.")),
    ("Tiền điều kiện", "Có vị trí hiện tại của người dùng hoặc điểm xuất phát."),
    ("Hậu điều kiện", "Tuyến được chọn hiển thị trên bản đồ, dẫn đường bắt đầu.")])

H4("3.3.6. Đặc tả use case hỏi trợ lý giọng nói")
spec("UC-06", "Hỏi trợ lý giọng nói", "Đặc tả use case hỏi trợ lý giọng nói", [
    ("Mô tả", "Người dùng hỏi bằng giọng nói về thời tiết, mức nóng bức hoặc yêu cầu tìm đường."),
    ("Tác nhân", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng nói câu gọi “Xin chào trợ lý” khi ứng dụng đang mở (hoặc bấm biểu tượng trợ lý) rồi nói câu hỏi.",
        "Ứng dụng chuyển giọng nói thành chữ.",
        "Ứng dụng gửi câu hỏi kèm vị trí và mã phiên trò chuyện tới máy chủ.",
        "Máy chủ ghép số đo của trạm gần nhất, gửi Gemini cùng câu mẫu và lịch sử phiên.",
        "Máy chủ kiểm tra ý định theo quy tắc nghiệp vụ và trả về thao tác cùng câu trả lời.",
        "Ứng dụng hiện chữ, đọc câu trả lời và thực hiện thao tác (mở bản đồ, tìm đường…)." ]),
    ("Luồng sự kiện phụ", (
        "Gemini hết hạn mức hoặc mất mạng: dùng bộ hiểu lệnh tiếng Việt có sẵn.",
        "Câu hỏi thiếu thông tin (ví dụ thiếu giờ đi): trợ lý hỏi lại.",
        "Không có trạm gần nơi được hỏi: trả lời “Chưa có trạm đo gần <nơi>”.",
        "Vượt 20 câu mỗi phút: báo người dùng chờ một lát.",
        "Người dùng im lặng khoảng 6 giây: trợ lý tự đóng.")),
    ("Tiền điều kiện", "Người dùng cho phép ứng dụng dùng micro."),
    ("Hậu điều kiện", "Máy chủ giữ 10 lượt hỏi đáp gần nhất của phiên trong 30 phút.")])

H4("3.3.7. Đặc tả use case kết nối Telegram")
spec("UC-07", "Kết nối nhận cảnh báo Telegram", "Đặc tả use case kết nối Telegram", [
    ("Mô tả", "Liên kết tài khoản HeatWatch với bot Telegram để nhận cảnh báo nóng bức."),
    ("Tác nhân", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng vào Cài đặt, bấm Kết nối Telegram.",
        "Máy chủ tạo mã liên kết ngẫu nhiên (hiệu lực 10 phút) và trả về đường liên kết tới bot.",
        "Ứng dụng mở Telegram; người dùng bấm Start.",
        "Bot nhận lệnh /start kèm mã; máy chủ kiểm tra mã và lưu liên kết vào bảng user_notify_links.",
        "Bot gửi tin “Liên kết thành công!”; ứng dụng hiện Đã kết nối."]),
    ("Luồng sự kiện phụ", (
        "Mã hết hạn: bot báo, người dùng bấm kết nối lại.",
        "Máy chủ chưa cài bot: báo “Máy chủ chưa cài bot Telegram.”",
        "Người dùng gửi /stop cho bot: hủy liên kết, ngừng nhận cảnh báo.")),
    ("Tiền điều kiện", "Người dùng đã đăng nhập và có ứng dụng Telegram."),
    ("Hậu điều kiện", "Tài khoản nhận cảnh báo nóng bức qua Telegram.")])

H4("3.3.8. Đặc tả use case gửi dữ liệu đo")
spec("UC-08", "Gửi dữ liệu đo", "Đặc tả use case gửi dữ liệu đo", [
    ("Mô tả", "Trạm đo gửi số đo lên máy chủ để lưu trữ và hiển thị."),
    ("Tác nhân", "Trạm đo IoT"),
    ("Luồng sự kiện chính", [
        "Trạm đọc SHT31, GPS, cảm biến mưa và bụi mỗi 2 giây; tính và hiển thị chỉ số nóng bức trên OLED.",
        "Mỗi 10 giây, trạm gửi bản tin JSON qua mạng 4G lên chủ đề MQTT.",
        "Máy chủ nhận bản tin, kiểm tra mã trạm, nhiệt độ (−80 đến 100 °C) và độ ẩm (0 đến 100%).",
        "Trạm chưa có trong bảng devices: máy chủ tự thêm trạm mới.",
        "Máy chủ cập nhật vị trí trạm (ưu tiên GPS) và lưu số đo vào bảng sensor_logs."]),
    ("Luồng sự kiện phụ", (
        "Dữ liệu không hợp lệ: bỏ qua bản tin và ghi nhật ký.",
        "Trạm đã bị quản trị viên tạm ngưng: bỏ qua bản tin.",
        "GPS chưa bắt được vệ tinh: giữ vị trí đã lưu trước đó.")),
    ("Tiền điều kiện", "Trạm có nguồn điện và thẻ SIM có dữ liệu di động."),
    ("Hậu điều kiện", "Số đo mới hiển thị trên website và ứng dụng.")])

H4("3.3.9. Đặc tả use case gửi cảnh báo nóng bức")
spec("UC-09", "Gửi cảnh báo nóng bức", "Đặc tả use case gửi cảnh báo nóng bức", [
    ("Mô tả", "Máy chủ tự động gửi cảnh báo Telegram khi chỉ số nóng bức tại trạm vượt ngưỡng Nguy hiểm."),
    ("Tác nhân", "Máy chủ (tự động), Telegram Bot API"),
    ("Luồng sự kiện chính", [
        "Sau khi lưu bản tin, máy chủ xếp mức nóng bức theo thang 5 mức của hệ thống.",
        "Trạm thật có chỉ số nóng bức từ 41 °C: máy chủ lấy danh sách cuộc trò chuyện Telegram đã liên kết.",
        "Với mỗi cuộc trò chuyện, kiểm tra chế độ tạm tắt và lần gửi cùng mức trong 30 phút gần nhất.",
        "Gửi tin cảnh báo gồm tên trạm, khu vực (tọa độ), giờ đo, mức nóng bức, lời khuyên và hai "
        "nút “Xem chi tiết trong app”, “Tắt cảnh báo 2 giờ”.",
        "Khi trạm trở lại dưới ngưỡng, gửi tin báo đã hết nguy hiểm."]),
    ("Luồng sự kiện phụ", (
        "Người dùng bấm Tắt cảnh báo 2 giờ: ngừng gửi cảnh báo cho người đó trong 2 giờ.",
        "Người dùng đã chặn bot (Telegram trả lỗi 403): máy chủ tự xóa liên kết.")),
    ("Tiền điều kiện", "Có tài khoản đã kết nối Telegram; máy chủ đã cài bot."),
    ("Hậu điều kiện", "Người dùng nhận được cảnh báo trên Telegram.")])

H4("3.3.10. Đặc tả use case quản lý thiết bị")
spec("UC-10", "Quản lý thiết bị", "Đặc tả use case quản lý thiết bị", [
    ("Mô tả", "Quản trị viên thêm, sửa, bật/tắt và tạm ngưng trạm đo."),
    ("Tác nhân", "Quản trị viên"),
    ("Luồng sự kiện chính", [
        "Quản trị viên đăng nhập trang /admin, mở mục Quản lý thiết bị.",
        "Hệ thống hiển thị danh sách trạm: tọa độ, chỉ số nóng bức, trạng thái, số đo gần nhất.",
        "Thêm trạm: nhập mã trạm, tên và tọa độ.",
        "Sửa trạm: đổi tên, tọa độ hoặc bật/tắt trạm.",
        "Tạm ngưng trạm: máy chủ đặt enabled = FALSE, lịch sử số đo được giữ nguyên."]),
    ("Luồng sự kiện phụ", (
        "Mã trạm đã tồn tại: báo “Mã thiết bị đã tồn tại.”",
        "Sửa mã trạm: không cho phép, báo “Không thể thay đổi mã thiết bị.”",
        "Phiên quản trị hết hạn hoặc thiếu mã CSRF: từ chối yêu cầu.")),
    ("Tiền điều kiện", "Quản trị viên đã đăng nhập."),
    ("Hậu điều kiện", "Bảng devices được cập nhật; trạm tạm ngưng không nhận bản tin mới.")])

H4("3.3.11. Đặc tả use case quản lý người dùng")
spec("UC-11", "Quản lý người dùng", "Đặc tả use case quản lý người dùng", [
    ("Mô tả", "Quản trị viên xem, khóa/mở khóa tài khoản và đặt mật khẩu tạm cho người dùng."),
    ("Tác nhân", "Quản trị viên"),
    ("Luồng sự kiện chính", [
        "Quản trị viên mở mục Người dùng trên trang quản trị.",
        "Hệ thống hiển thị danh sách tài khoản, ngày tạo, kết nối Telegram và trạng thái.",
        "Khóa tài khoản: máy chủ đặt locked = TRUE và hủy mọi phiên đăng nhập của tài khoản.",
        "Đặt mật khẩu tạm: máy chủ tạo mật khẩu tạm; lần đăng nhập sau người dùng bắt buộc đổi mật khẩu."]),
    ("Luồng sự kiện phụ", ("Không tìm thấy tài khoản: báo “Không tìm thấy người dùng.”",)),
    ("Tiền điều kiện", "Quản trị viên đã đăng nhập."),
    ("Hậu điều kiện", "Bảng user_accounts được cập nhật.")])

H("3.4. Sơ đồ hoạt động", 2)
body("Các sơ đồ hoạt động từ Hình 3.5 đến Hình 3.8 dưới đây mô tả bốn luồng xử lý chính của hệ thống, gồm các bước tuần "
     "tự và các điểm rẽ nhánh theo điều kiện kiểm tra.")
H4("3.4.1. Sơ đồ hoạt động đăng nhập")
figure(ANH / "chuong3" / "h3_hd_dang_nhap.png", 14.0, 3, "Sơ đồ hoạt động đăng nhập", max_h=11.2)
body("Như thể hiện ở Hình 3.5, trước khi đối chiếu mật khẩu, máy chủ kiểm tra số lần đăng nhập sai; quá 10 lần trong "
     "15 phút thì yêu cầu thử lại sau. Sau khi email và mật khẩu đúng, máy chủ còn kiểm tra trạng thái khóa tài khoản "
     "rồi mới tạo phiên đăng nhập có hiệu lực 30 ngày.")
H4("3.4.2. Sơ đồ hoạt động thu thập dữ liệu và cảnh báo")
figure(ANH / "chuong3" / "h3_hd_canh_bao.png", 14.0, 3, "Sơ đồ hoạt động thu thập dữ liệu và gửi cảnh báo", max_h=11.2)
body("Theo Hình 3.6, bản tin không hợp lệ hoặc của trạm đang tạm ngưng bị bỏ qua và ghi nhật ký; trạm chưa có trong "
     "bảng devices được tự đăng ký. Cảnh báo Telegram chỉ gửi cho trạm thật có chỉ số nóng bức từ 41 °C và chưa gửi "
     "cùng mức trong 30 phút trước đó.")
H4("3.4.3. Sơ đồ hoạt động tìm đường tránh nóng")
figure(ANH / "chuong3" / "h3_hd_tim_duong.png", 13.5, 3, "Sơ đồ hoạt động tìm đường tránh nóng", max_h=11.2)
body("Trong Hình 3.7, điểm đến được đổi thành tọa độ qua Nominatim, sau đó Valhalla trả về tối đa 3 tuyến. Chỉ số nóng "
     "bức dọc tuyến lấy từ trạm thật trước, thiếu thì dùng trạm mô phỏng; mỗi điểm dùng số đo hiện tại hoặc dự báo LSTM "
     "tùy giờ khởi hành.")
H4("3.4.4. Sơ đồ hoạt động kết nối Telegram")
figure(ANH / "chuong3" / "h3_hd_telegram.png", 13.5, 3, "Sơ đồ hoạt động kết nối Telegram", max_h=11.2)
body("Hình 3.8 minh họa luồng liên kết Telegram: mã liên kết do máy chủ tạo chỉ có hiệu lực 10 phút; nếu người dùng "
     "bấm Start khi mã đã hết hạn, bot yêu cầu kết nối lại từ ứng dụng thay vì tự liên kết.")

H("3.5. Sơ đồ tuần tự", 2)
body("Các sơ đồ tuần tự từ Hình 3.9 đến Hình 3.14 thể hiện thứ tự trao đổi thông điệp giữa người dùng, ứng dụng, máy "
     "chủ Flask, cơ sở dữ liệu và các dịch vụ bên ngoài trong từng chức năng.")
H4("3.5.1. Sơ đồ tuần tự đăng ký và xác minh email")
figure(ANH / "chuong3" / "h3_tt_dang_ky.png", 15.0, 3, "Sơ đồ tuần tự đăng ký và xác minh email", max_h=16.5)
body("Theo Hình 3.9, ứng dụng kiểm tra định dạng ngay khi nhập; máy chủ kiểm tra lại giới hạn 5 lần đăng ký mỗi giờ và "
     "độ dài mật khẩu. Email đã tồn tại thì trả mã HTTP 409; email mới thì lưu tài khoản với mật khẩu đã băm và gửi qua "
     "Gmail SMTP liên kết xác minh có hiệu lực 24 giờ.")
H4("3.5.2. Sơ đồ tuần tự gửi dữ liệu và cảnh báo")
figure(ANH / "chuong3" / "h3_tt_du_lieu.png", 15.0, 3, "Sơ đồ tuần tự gửi dữ liệu và cảnh báo", max_h=16.5)
body("Như minh họa ở Hình 3.10, trạm không gửi trực tiếp tới máy chủ mà xuất bản bản tin lên broker MQTT; máy chủ đăng "
     "ký nhận chủ đề tương ứng nên trạm và máy chủ không cần biết địa chỉ của nhau. Lời gọi tới Telegram Bot API chỉ xảy "
     "ra trong nhánh cảnh báo.")
H4("3.5.3. Sơ đồ tuần tự xem dự báo")
figure(ANH / "chuong3" / "h3_tt_du_bao.png", 15.0, 3, "Sơ đồ tuần tự xem dự báo chỉ số nóng bức", max_h=16.5)
body("Trong Hình 3.11, máy chủ gom số đo theo giờ và chỉ gọi mô hình LSTM khi có đủ 12 giờ liên tiếp; nếu thiếu, ứng "
     "dụng nhận mã HTTP 422 và báo chưa đủ dữ liệu. Kết quả trả về gồm 5 mốc dự báo kèm nguồn dữ liệu và nhãn mô phỏng.")
H4("3.5.4. Sơ đồ tuần tự tìm đường tránh nóng")
figure(ANH / "chuong3" / "h3_tt_tim_duong.png", 15.5, 3, "Sơ đồ tuần tự tìm đường tránh nóng", max_h=16.5)
body("Hình 3.12 cho thấy ứng dụng gọi hai lần: lần đầu để tìm địa điểm qua Nominatim, lần sau để lấy và xếp hạng tuyến. "
     "Máy chủ kết hợp tuyến của Valhalla với số đo và dự báo của các trạm trong cơ sở dữ liệu trước khi trả kết quả kèm "
     "lời giải thích.")
H4("3.5.5. Sơ đồ tuần tự hỏi trợ lý giọng nói")
figure(ANH / "chuong3" / "h3_tt_tro_ly.png", 15.0, 3, "Sơ đồ tuần tự hỏi trợ lý giọng nói", max_h=16.5)
body("Theo Hình 3.13, máy chủ lấy số đo trạm gần nhất trước khi gọi Gemini để câu trả lời dựa trên dữ liệu thật. Khi "
     "Gemini hết hạn mức hoặc mất mạng, bộ hiểu lệnh tiếng Việt có sẵn thay thế; ở cả hai nhánh, câu trả lời đều được "
     "kiểm tra theo quy tắc nghiệp vụ trước khi gửi về ứng dụng.")
H4("3.5.6. Sơ đồ tuần tự kết nối Telegram")
figure(ANH / "chuong3" / "h3_tt_telegram.png", 15.0, 3, "Sơ đồ tuần tự kết nối Telegram", max_h=16.5)
body("Như thể hiện ở Hình 3.14, máy chủ lấy tin nhắn mới từ Telegram Bot API (getUpdates); khi gặp lệnh /start kèm mã "
     "còn hiệu lực, máy chủ lưu liên kết vào cơ sở dữ liệu. Trong lúc đó, ứng dụng kiểm tra định kỳ với máy chủ để hiện "
     "trạng thái “Đã kết nối” mà người dùng không phải nhập mã thủ công.")

H("3.6. Thiết kế cơ sở dữ liệu", 2)
H4("3.6.1. Sơ đồ cơ sở dữ liệu")
body("Cơ sở dữ liệu iot_db gồm 7 bảng chia thành hai nhóm (Hình 3.15). Nhóm trạm đo gồm devices, sensor_logs và "
     "device_diagnostics; nhóm người dùng gồm user_accounts, user_sessions, user_notify_links và support_requests. "
     "Khóa ngoại của user_sessions và user_notify_links được khai báo trong MySQL kèm ràng buộc ON DELETE CASCADE: "
     "xóa tài khoản thì phiên đăng nhập và liên kết Telegram cũng bị xóa theo. Cột device_id của sensor_logs và "
     "user_id của support_requests là liên kết logic, không khai báo khóa ngoại, để trạm mới tự đăng ký được và yêu "
     "cầu hỗ trợ vẫn được giữ lại khi tài khoản bị xóa. Để tối ưu truy vấn chuỗi thời gian và quản lý phiên, máy chủ "
     "tạo chỉ mục tổ hợp idx_sensor_device_time (device_id, created_at, id) trên sensor_logs và chỉ mục "
     "idx_user_sessions_user (user_id) trên user_sessions. Các trạng thái ngắn hạn như tạm tắt cảnh báo 2 giờ và mốc "
     "chống gửi trùng 30 phút được lưu trong bộ nhớ máy chủ (tệp notify_links.py và alerts_notifier.py), còn danh sách "
     "các đợt nóng bức được hàm alert_episodes tổng hợp trực tiếp từ bảng sensor_logs nên không cần bảng riêng.")
figure(ANH / "chuong3" / "h3_csdl.png", 15.0, 3, "Sơ đồ cơ sở dữ liệu")
H4("3.6.2. Chi tiết các bảng")
body("Bảng 3.13 tóm tắt quan hệ giữa các thực thể chính; các bảng từ Bảng 3.14 đến Bảng 3.20 mô tả chi tiết cấu trúc "
     "từng bảng trong cơ sở dữ liệu iot_db (các cột khóa chính và khóa ngoại kiểu số nguyên được khai báo UNSIGNED trong MySQL).", keep=True)
TBL3[0] += 1
table_caption(TBL3[0], 3, "Quan hệ giữa các bảng trong cơ sở dữ liệu")
keep_table(table(["Quan hệ", "Ý nghĩa"],
      [["devices – sensor_logs", "Một trạm có nhiều bản ghi số đo theo thời gian"],
       ["devices – device_diagnostics", "Mỗi trạm có một bản ghi tình trạng linh kiện mới nhất"],
       ["user_accounts – user_sessions", "Một tài khoản có nhiều phiên đăng nhập trên các thiết bị"],
       ["user_accounts – user_notify_links", "Một tài khoản có liên kết nhận cảnh báo, mỗi kênh một liên kết"],
       ["user_accounts – support_requests", "Một tài khoản có thể gửi nhiều yêu cầu hỗ trợ"]],
      [3600, TEXT_W - 3600], header_center=True, size=13))
after_table()
db_table("devices", "Trạm đo", [
    ("device_id", "VARCHAR(100)", "Mã trạm (PK), ví dụ ESP32_01"),
    ("name", "VARCHAR(150)", "Tên hiển thị của trạm"),
    ("latitude", "DOUBLE", "Vĩ độ hiện tại"),
    ("longitude", "DOUBLE", "Kinh độ hiện tại"),
    ("location_source", "VARCHAR(16)", "Nguồn vị trí: GPS, LBS, nhập tay…"),
    ("location_updated_at", "DATETIME", "Thời điểm xác định vị trí"),
    ("enabled", "BOOLEAN", "Trạm đang hoạt động hay đã tạm ngưng"),
    ("location_pending", "BOOLEAN", "Trạm đang chờ định vị"),
    ("gps_valid", "BOOLEAN", "GPS có tọa độ hợp lệ"),
    ("satellites", "TINYINT", "Số vệ tinh GPS bắt được"),
    ("gps_reported_at", "DATETIME", "Lần cuối trạm báo trạng thái GPS"),
    ("created_at", "DATETIME", "Thời gian tạo"),
    ("updated_at", "DATETIME", "Thời gian cập nhật")])
db_table("sensor_logs", "Số đo của trạm", [
    ("id", "BIGINT", "Mã bản ghi (PK), tự tăng"),
    ("device_id", "VARCHAR(100)", "Mã trạm gửi số đo"),
    ("temperature", "DOUBLE", "Nhiệt độ (°C)"),
    ("humidity", "DOUBLE", "Độ ẩm tương đối (%)"),
    ("heat_index", "DOUBLE", "Chỉ số nóng bức (°C)"),
    ("latitude", "DOUBLE", "Vĩ độ khi đo"),
    ("longitude", "DOUBLE", "Kinh độ khi đo"),
    ("location_source", "VARCHAR(16)", "Nguồn vị trí của bản ghi"),
    ("location_updated_at", "DATETIME", "Thời điểm xác định vị trí"),
    ("gps_valid", "BOOLEAN", "GPS có tọa độ hợp lệ"),
    ("satellites", "TINYINT", "Số vệ tinh GPS"),
    ("rain_detected", "BOOLEAN", "Cảm biến ghi nhận có mưa"),
    ("dust_ug_m3", "DOUBLE", "Bụi ước tính (µg/m³), chưa hiệu chuẩn"),
    ("created_at", "DATETIME", "Thời gian máy chủ nhận số đo")])
db_table("device_diagnostics", "Tình trạng linh kiện", [
    ("device_id", "VARCHAR(100)", "Mã trạm (PK)"),
    ("payload", "TEXT", "Tình trạng các linh kiện dạng JSON"),
    ("updated_at", "DATETIME", "Thời gian cập nhật")])
db_table("user_accounts", "Tài khoản người dùng", [
    ("id", "INT", "Mã tài khoản (PK), tự tăng"),
    ("uid", "VARCHAR(36)", "Mã định danh dạng UUID"),
    ("full_name", "VARCHAR(120)", "Họ và tên"),
    ("email", "VARCHAR(191)", "Email đăng nhập, không trùng"),
    ("phone", "VARCHAR(15)", "Số điện thoại (tài khoản cũ), không trùng"),
    ("role", "VARCHAR(16)", "Vai trò, mặc định user"),
    ("email_verified", "BOOLEAN", "Email đã được xác minh"),
    ("password_hash", "VARCHAR(255)", "Mật khẩu đã băm"),
    ("must_change_password", "BOOLEAN", "Bắt buộc đổi mật khẩu sau khi được đặt mật khẩu tạm"),
    ("locked", "BOOLEAN", "Tài khoản bị khóa"),
    ("created_at", "DATETIME", "Thời gian tạo"),
    ("updated_at", "DATETIME", "Thời gian cập nhật")])
db_table("user_sessions", "Phiên đăng nhập", [
    ("token_hash", "CHAR(64)", "Mã băm SHA-256 của token phiên (PK)"),
    ("user_id", "INT", "Mã tài khoản (FK đến user_accounts)"),
    ("created_at", "DATETIME", "Thời gian tạo phiên"),
    ("expires_at", "DATETIME", "Thời điểm hết hạn (sau 30 ngày)")])
db_table("user_notify_links", "Liên kết nhận cảnh báo", [
    ("id", "INT", "Mã liên kết (PK), tự tăng"),
    ("user_id", "INT", "Mã tài khoản (FK đến user_accounts)"),
    ("channel", "VARCHAR(16)", "Kênh nhận cảnh báo (telegram)"),
    ("chat_id", "VARCHAR(64)", "Mã cuộc trò chuyện Telegram"),
    ("name", "VARCHAR(80)", "Tên hiển thị trên Telegram"),
    ("linked_at", "DATETIME", "Thời gian liên kết")])
db_table("support_requests", "Yêu cầu hỗ trợ", [
    ("id", "BIGINT", "Mã yêu cầu (PK), tự tăng"),
    ("user_id", "BIGINT", "Mã tài khoản gửi yêu cầu (liên kết logic với user_accounts.id)"),
    ("phone_masked", "VARCHAR(32)", "Số điện thoại đã che một phần (giữ lại cho tài khoản cũ)"),
    ("telegram_chat_id", "VARCHAR(64)", "Mã cuộc trò chuyện Telegram để phản hồi"),
    ("category", "VARCHAR(64)", "Loại yêu cầu"),
    ("description", "TEXT", "Nội dung yêu cầu"),
    ("status", "VARCHAR(32)", "Trạng thái, mặc định “Mới”"),
    ("admin_reply", "TEXT", "Phản hồi của quản trị viên"),
    ("created_at", "DATETIME", "Thời gian gửi"),
    ("updated_at", "DATETIME", "Thời gian cập nhật")])

# ================================================================ CHƯƠNG 4 (MÔ HÌNH LSTM)
BD = ROOT / "bao_ve_do_an" / "bieu_do"

H("CHƯƠNG 4. MÔ HÌNH DỰ BÁO CHỈ SỐ NÓNG BỨC BẰNG LSTM")
body("Trạm đo chỉ cho biết mức nóng bức ở thời điểm hiện tại, trong khi người dân cần biết trước vài giờ để sắp xếp "
     "việc đi lại. Khó khăn lớn nhất là một trạm mới lắp chưa có chuỗi số liệu đủ dài để tự huấn luyện mô hình dự báo. "
     "Chương này trình bày cách đề tài giải quyết vấn đề đó: phát biểu bài toán, chuẩn bị hai bộ dữ liệu, tiền xử lý, "
     "kiến trúc mạng LSTM, quy trình tiền huấn luyện – tinh chỉnh, kết quả đánh giá và cách tích hợp mô hình vào máy "
     "chủ. Mọi số liệu trong chương được lấy từ tệp kết quả huấn luyện và đánh giá của hệ thống.")

H("4.1. Bài toán dự báo và dữ liệu sử dụng", 2)
H("4.1.1. Phát biểu bài toán", 3)
body("Gọi h(t) là chỉ số nóng bức trung bình của giờ t tại một trạm đo. Bài toán đặt ra là từ chuỗi 12 giá trị gần "
     "nhất h(t−11), …, h(t), dự báo đồng thời 5 giá trị h(t+1), …, h(t+5). Mô hình xuất cả 5 giá trị trong một lần "
     "chạy (dự báo nhiều bước trực tiếp) thay vì dự báo từng giờ rồi dùng lại kết quả làm đầu vào, nhờ đó sai số của "
     "giờ trước không bị cộng dồn sang giờ sau. Độ dài cửa sổ 12 giờ và mốc 5 giờ được chọn theo thiết kế ban đầu: "
     "cửa sổ đủ ngắn để trạm mới sớm có dự báo, còn 5 giờ phù hợp với việc sắp xếp đi lại trong buổi. Các độ dài cửa "
     "sổ khác chưa được thử nghiệm; mục 4.5.3 cho thấy hệ quả của lựa chọn này ở các mốc xa.")
H("4.1.2. Hai bộ dữ liệu huấn luyện", 3)
body("Do trạm thật chưa có chuỗi số đo dài ngày, đề tài áp dụng học chuyển giao (Transfer Learning): mô hình được tiền "
     "huấn luyện trên bộ dữ liệu lớn để học quy luật chung của chỉ số nóng bức theo giờ, sau đó tinh chỉnh (Fine-tune) "
     "trên bộ dữ liệu nhỏ của khu vực Phú Hòa. Bảng 4.1 tóm tắt hai bộ dữ liệu.")
table_caption(1, 4, "Hai bộ dữ liệu dùng để huấn luyện mô hình LSTM", restart=True)
t41 = keep_table(table(["Đặc điểm", "Bộ tiền huấn luyện", "Bộ tinh chỉnh khu vực Phú Hòa"],
      [["Nguồn", "Dữ liệu khí tượng theo giờ do giảng viên hướng dẫn cung cấp (tệp CSV)",
        "Tệp phu_hoa_tdm_45d.csv: dữ liệu Open-Meteo Forecast API [20] cộng dao động mô phỏng"],
       ["Loại dữ liệu", "Dữ liệu khí tượng lịch sử", "Dữ liệu mô phỏng, không phải số đo thật của trạm"],
       ["Thời gian", "Chưa ghi nhận (tệp gốc không lưu trong kho mã nguồn)", "16/10/2026 – 30/11/2026 (45 ngày)"],
       ["Số giờ hợp lệ", "279.660", "1.080"],
       ["Số mẫu huấn luyện / kiểm tra", "220.867 / 55.217", "851 / 213"],
       ["Vai trò", "Học quy luật biến thiên ngắn hạn của chuỗi chỉ số nóng bức theo giờ",
        "Thích nghi với phân phối dữ liệu khu vực (mô phỏng)"]],
      [2300, 3000, TEXT_W - 5300], header_center=True))
for c in t41.rows[-1].cells:
    for par in c.paragraphs:
        par.paragraph_format.keep_with_next = True
note("(Nguồn: Tệp evaluation_metrics.json và evaluation_metrics_pretrained.json của hệ thống)")
body("Bộ tinh chỉnh được sinh bằng tệp fetch_local_sensor_csv.py từ dữ liệu thời tiết theo giờ qua Open-Meteo "
     "Forecast API (tham số past_days=45) [20] của khu vực: nhiệt độ được cộng sai lệch nền 0,4 °C, độ ẩm trừ 1,5 điểm "
     "phần trăm, sau đó cộng dao động tự hồi quy bậc một AR(1) với hệ số 0,65 và độ lệch chuẩn 0,35 °C (nhiệt độ), "
     "1,8% (độ ẩm). Các bản ghi mang mã ESP32_01 chỉ để khớp với định dạng dữ liệu của máy chủ. Vì vậy, "
     "mọi kết quả đánh giá ở mục 4.5 là kết quả trên dữ liệu mô phỏng. Với bộ tiền huấn luyện, kho mã nguồn chỉ lưu "
     "số liệu thống kê của lần huấn luyện, không lưu tệp gốc, nên khoảng thời gian của bộ dữ liệu này chưa được xác "
     "minh lại. Vì vậy, bước tinh chỉnh ở đây chứng tỏ quy trình học chuyển giao hoạt động trên một phân phối dữ "
     "liệu mới, chưa chứng minh mô hình đã thích nghi với số đo thật của trạm.")

H("4.2. Tiền xử lý dữ liệu", 2)
body("Dữ liệu thô từ trạm có tần suất 10 giây/bản tin và có thể bị gián đoạn khi mất sóng. Trước khi đưa vào mô hình, "
     "dữ liệu được xử lý qua các bước sau (hàm clean_and_resample_hourly và build_contiguous_windows):")
item("Làm sạch: Loại bản ghi có nhiệt độ ngoài khoảng −20 °C đến 80 °C hoặc độ ẩm ngoài khoảng 0–100% (chặt hơn dải "
     "lọc −80 đến 100 °C ở tầng thu thập MQTT nhằm loại các giá trị ngoại lai rõ rệt do lỗi cảm biến trước khi gom dữ "
     "liệu huấn luyện); tính lại chỉ số nóng bức theo công thức NWS/Rothfusz cho bản ghi chưa có giá trị này.")
item("Gom theo giờ: Lấy trung bình các bản ghi trong cùng một giờ; mỗi khoảng gián đoạn nằm giữa chuỗi được nội suy "
     "tuyến tính tối đa 2 giờ đầu, nếu kéo dài hơn 2 giờ thì phần còn lại được giữ nguyên không điền (giới hạn của "
     "cách làm này là có thể tạo 2 điểm nội suy kém tin cậy ở đầu khoảng gián đoạn dài).")
item("Tạo mẫu bằng cửa sổ trượt: Mỗi mẫu gồm 17 giờ liên tiếp (12 giờ đầu vào, 5 giờ đầu ra); cửa sổ chỉ được "
     "tạo trên các đoạn liên tục, không bắc qua khoảng trống. Với 1.080 giờ của bộ tinh chỉnh, cách làm này tạo ra "
     "1.064 mẫu.")
item("Chia tập theo thời gian: 80% mẫu đầu dùng để huấn luyện, 20% mẫu cuối dùng để kiểm tra, không xáo trộn, để "
     "mô hình luôn được kiểm tra trên giai đoạn sau giai đoạn đã học. Trong tập huấn luyện, 15% cuối được dùng làm "
     "tập kiểm định (validation) cho cơ chế dừng sớm.")
item("Chuẩn hóa Min-Max: Đưa giá trị về khoảng [0, 1] theo công thức (4.1); bộ chuẩn hóa chỉ được xây dựng từ tập "
     "huấn luyện của bước tiền huấn luyện và được giữ nguyên khi tinh chỉnh để hai giai đoạn dùng chung một thang giá trị.", after=40)
eq("x' = (x − xₘᵢₙ) / (xₘₐₓ − xₘᵢₙ)", "4.1", before=20, after=60)
body("Do cửa sổ trượt chồng lên nhau, 16 mẫu kiểm tra đầu tiên (7,5% tập kiểm tra) dùng chung một phần dữ liệu với "
     "các mẫu huấn luyện cuối cùng. Để kiểm tra ảnh hưởng của phần chồng lấn, mô hình được đánh giá lại trên 197 mẫu "
     "còn lại: MAE = 1,84 °C, RMSE = 2,45 °C, R² = 0,63, không kém hơn kết quả trên toàn bộ 213 mẫu (mục 4.5.2). Như vậy phần "
     "chồng lấn không làm sai lệch kết quả đánh giá theo hướng lạc quan hơn thực tế.")

H("4.3. Kiến trúc mô hình LSTM", 2)
body("Mô hình được xây dựng bằng Keras theo kiểu tuần tự (Hình 4.1). Đầu vào là ma trận 12 × 1 (12 giờ, một đặc trưng "
     "là chỉ số nóng bức). Lớp LSTM thứ nhất có 64 đơn vị và trả về toàn bộ chuỗi trạng thái để lớp LSTM thứ hai (32 "
     "đơn vị) tiếp tục tổng hợp thành một vectơ đặc trưng. Sau mỗi lớp LSTM là lớp Dropout tỷ lệ 0,2 nhằm giảm quá "
     "khớp. Lớp Dense 16 đơn vị với hàm kích hoạt ReLU kết hợp các đặc trưng, và lớp Dense cuối cùng xuất 5 giá trị "
     "tương ứng 5 giờ dự báo. Toàn bộ mô hình có 29.925 tham số, đủ nhỏ để chạy nhanh trên máy chủ không có GPU. Số "
     "đơn vị và tỷ lệ Dropout được chọn theo kinh nghiệm, chưa khảo sát độ nhạy; kết quả trong chương là của một lần "
     "huấn luyện.")
figure(ANH / "chuong2" / "h2_lstm.png", 15.5, 4, "Kiến trúc mô hình LSTM dự báo chỉ số nóng bức", restart=True)
body("Bảng 4.2 tổng hợp các tham số chính của hai giai đoạn huấn luyện.", keep=True)
table_caption(2, 4, "Tham số huấn luyện của mô hình LSTM")
keep_table(table(["Tham số", "Tiền huấn luyện", "Tinh chỉnh"],
      [["Hàm mất mát", "Sai số bình phương trung bình (MSE)", "MSE"],
       ["Bộ tối ưu", "Adam (tốc độ học mặc định)", "Adam, tốc độ học 3×10⁻⁴"],
       ["Trọng số ban đầu", "Khởi tạo ngẫu nhiên", "Trọng số của mô hình tiền huấn luyện"],
       ["Dừng sớm (EarlyStopping)", "Theo val_loss, patience = 6", "Theo val_loss, patience = 5"],
       ["Số epoch tối đa / batch", "Không lưu trong tệp kết quả", "40 / mặc định 16 (tệp kết quả không ghi lại)"],
       ["Tập kiểm định", "15% cuối tập huấn luyện", "15% cuối tập huấn luyện"]],
      [2600, 3100, TEXT_W - 5700], header_center=True))
after_table()

H("4.4. Quy trình huấn luyện và cập nhật mô hình", 2)
body("Quá trình huấn luyện được thực hiện bằng tệp train_model.py theo hai bước. Ở bước tiền huấn luyện, mô hình học "
     "trên 220.867 mẫu và đạt MAE = 1,01 °C, RMSE = 1,40 °C, R² = 0,77 trên 55.217 mẫu kiểm tra của chính bộ dữ liệu này. "
     "Bản mô hình này được lưu riêng (heat_index_lstm_pretrained.keras) để mọi lần tinh chỉnh sau đều bắt đầu từ cùng "
     "một điểm. Ở bước tinh chỉnh, mô hình nạp lại trọng số đã học và tiếp tục huấn luyện trên 851 mẫu của khu vực "
     "Phú Hòa với tốc độ học nhỏ hơn để không làm mất các đặc trưng đã học; cơ chế dừng sớm khôi phục bộ trọng số có "
     "giá trị mất mát kiểm định (val_loss) thấp nhất.")
body("Để mô hình theo kịp sự thay đổi theo mùa, tệp auto_finetune.py có thể chạy định kỳ: khi lần huấn luyện gần nhất "
     "đã quá 30 ngày, chương trình tinh chỉnh lại từ bản tiền huấn luyện bằng dữ liệu mới nhất và chỉ thay mô hình "
     "đang dùng khi mô hình mới có RMSE thấp hơn trên cùng tập kiểm tra. Nhờ vậy, một lần huấn luyện kém không làm "
     "giảm chất lượng dự báo đang phục vụ người dùng. Hạn chế của cách làm này là tập kiểm tra cũng được dùng để chọn "
     "mô hình; theo nhật ký auto_finetune.log, đến ngày 13/12/2026 công cụ mới kiểm tra chu kỳ và chưa tinh chỉnh lại "
     "lần nào.")

H("4.5. Kết quả đánh giá mô hình", 2)
H("4.5.1. Chỉ số đánh giá và phương pháp so sánh", 3)
body("Mô hình được đánh giá trên 213 mẫu kiểm tra của bộ dữ liệu Phú Hòa (21/11 – 30/11/2026); mỗi mẫu có 5 mốc "
     "dự báo nên có N = 1.065 điểm dự báo. Ba chỉ số đánh giá (với yᵢ là giá trị đích, ŷᵢ là giá trị dự báo và ȳ là "
     "giá trị trung bình của tập kiểm tra) gồm:")
eq("MAE = (1/N) · Σ|yᵢ − ŷᵢ|", "4.2", before=30, after=20, keep=True)
eq("RMSE = √[(1/N) · Σ(yᵢ − ŷᵢ)²]", "4.3", before=20, after=20, keep=True)
eq("R² = 1 − Σ(yᵢ − ŷᵢ)² / Σ(yᵢ − ȳ)²", "4.4", before=20, after=60, keep=False)
body("Trong đó MAE đo sai số tuyệt đối trung bình (°C), RMSE phạt nặng các sai số lớn (°C), còn R² bằng 1 là dự báo "
     "hoàn hảo, bằng 0 là ngang giá trị trung bình và âm là kém hơn giá trị trung bình. Ngoài ra, báo cáo tính tỷ lệ "
     "điểm dự báo có sai số không quá 2 °C để người đọc dễ hình dung.")
body("LSTM sau tinh chỉnh được so sánh với ba mốc tham chiếu trên cùng tập kiểm tra: LSTM chưa tinh chỉnh (chỉ tiền "
     "huấn luyện); phương pháp Persistence giữ nguyên giá trị giờ cuối cho cả 5 giờ tới; và phương pháp “cùng giờ hôm "
     "trước” lấy giá trị của đúng giờ đó ngày hôm trước. Hai phương pháp sau không cần huấn luyện: Persistence là mốc "
     "tối thiểu, còn “cùng giờ hôm trước” khai thác chu kỳ ngày – đêm vốn rất rõ của chỉ số nóng bức. Kết quả của "
     "phương pháp này được tính bằng chương trình danh_gia_bo_sung.py trên đúng tập kiểm tra và lưu trong tệp "
     "ket_qua_bo_sung.json.")
H("4.5.2. So sánh bốn phương pháp", 3)
table_caption(3, 4, "So sánh bốn phương pháp dự báo trên 1.065 điểm dự báo của tập kiểm tra (mô phỏng)")
keep_table(table(["Phương pháp", "MAE (°C)", "RMSE (°C)", "R²", "Tỷ lệ sai số ≤ 2 °C"],
      [["LSTM tinh chỉnh", "1,90", "2,52", "0,61", "64,0%"],
       ["LSTM chưa tinh chỉnh", "2,69", "3,54", "0,24", "47,5%"],
       ["Persistence (giữ nguyên giá trị giờ cuối)", "2,82", "3,86", "0,09", "52,1%"],
       ["Cùng giờ hôm trước", "1,90", "2,69", "0,56", "64,0%"]],
      [3300, 1300, 1300, 1100, TEXT_W - 7000], header_center=True, center_cols=(1, 2, 3, 4)))
note("(Nguồn: Tệp ket_qua_danh_gia.json và ket_qua_bo_sung.json của hệ thống)")
figure(BD / "b4_so_sanh_phuong_phap.png", 13.0, 4, "So sánh sai số và hệ số R² của bốn phương pháp dự báo")
body("Bảng 4.3 và Hình 4.2 cho thấy LSTM tinh chỉnh tốt hơn rõ rệt so với LSTM chưa tinh chỉnh và Persistence: MAE "
     "giảm từ 2,69 °C xuống 1,90 °C (khoảng 29%) so với LSTM chưa tinh chỉnh và R² tăng từ 0,24 lên 0,61. Mức R² = 0,24 "
     "trước tinh chỉnh phản ánh sự sai khác phân phối (domain shift) giữa bộ tiền huấn luyện và khí hậu khu vực Phú Hòa, "
     "cho thấy bước tinh chỉnh là cần thiết. LSTM chưa tinh chỉnh tuy có MAE thấp hơn Persistence nhưng tỷ lệ sai số "
     "≤ 2 °C lại thấp hơn (47,5% so với 52,1%), vì Persistence chính xác ở mốc +1 giờ (Bảng 4.4). Tuy nhiên, phương pháp "
     "“cùng giờ hôm trước” đạt MAE ngang LSTM tinh chỉnh (1,90 °C); LSTM chỉ hơn ở RMSE (2,52 °C so với 2,69 °C) và "
     "R² (0,61 so với 0,56). Nói cách khác, trên bộ dữ liệu này, chu kỳ ngày – đêm đã giải thích được phần lớn biến động "
     "của chỉ số nóng bức.")
H("4.5.3. Sai số theo từng mốc dự báo", 3)
table_caption(4, 4, "Kết quả theo từng mốc dự báo của LSTM tinh chỉnh và hai phương pháp tham chiếu")
keep_table(table(["Mốc dự báo", "+1 giờ", "+2 giờ", "+3 giờ", "+4 giờ", "+5 giờ"],
      [["MAE (°C)", "1,22", "1,72", "2,05", "2,17", "2,37"],
       ["RMSE (°C)", "1,64", "2,26", "2,65", "2,82", "2,99"],
       ["R²", "0,83", "0,69", "0,57", "0,52", "0,46"],
       ["Tỷ lệ sai số ≤ 2 °C", "82,2%", "67,1%", "58,2%", "59,2%", "53,5%"],
       ["MAE của Persistence (°C)", "1,31", "2,17", "2,91", "3,56", "4,15"],
       ["MAE của cùng giờ hôm trước (°C)", "1,91", "1,90", "1,89", "1,89", "1,89"]],
      [2700, 1200, 1200, 1200, 1200, TEXT_W - 7500], header_center=True, center_cols=(1, 2, 3, 4, 5)))
note("(Nguồn: Tệp ket_qua_danh_gia.json và ket_qua_bo_sung.json của hệ thống)")
figure(BD / "b4_mae_theo_moc.png", 13.0, 4, "MAE theo từng mốc dự báo của LSTM và các phương pháp tham chiếu")
body("Sai số của LSTM tăng dần khi dự báo xa hơn (Bảng 4.4, Hình 4.3): ở mốc +1 giờ, MAE = 1,22 °C và 82,2% điểm "
     "dự báo có sai số ≤ 2 °C; đến mốc +5 giờ, MAE tăng lên 2,37 °C và R² còn 0,46. So với Persistence, LSTM tốt hơn ở "
     "mọi mốc và khoảng cách tăng dần (ở mốc +5 giờ Persistence có MAE = 4,15 °C, R² = −0,64). So với “cùng giờ hôm "
     "trước”, xét theo MAE thì LSTM chỉ tốt hơn ở hai mốc đầu (+1 giờ: 1,22 °C so với 1,91 °C, giảm khoảng 36%; +2 giờ: "
     "1,72 °C so với 1,90 °C) và có MAE cao hơn từ mốc +3 giờ trở đi (+3 giờ: 2,05 °C so với 1,89 °C; +4 giờ: 2,17 °C "
     "so với 1,89 °C; +5 giờ: 2,37 °C so với 1,89 °C), dù ở mốc +3 giờ LSTM vẫn nhỉnh hơn rất nhẹ về RMSE (2,65 °C so "
     "với 2,68 °C) và R² (0,57 so với 0,56, theo tệp ket_qua_bo_sung.json). Dù vậy, lợi thế rõ rệt của LSTM ở khung "
     "ngắn hạn +1 đến +2 giờ (khi thời tiết thay đổi khác ngày hôm trước) cùng RMSE thấp hơn trên toàn bộ 5 mốc giúp "
     "giảm các dự báo sai lệch lớn cho quyết định ra đường sắp tới. Nguyên nhân kém hơn ở các mốc xa là cửa sổ 12 giờ "
     "không chứa giá trị cùng giờ của ngày hôm trước và mô hình không có đặc trưng giờ trong ngày. Kết quả này gợi ý "
     "hướng cải tiến: kéo dài cửa sổ lên 24 giờ, thêm đặc trưng giờ trong ngày hoặc kết hợp LSTM cho các mốc gần "
     "(+1, +2 giờ) với giá trị cùng giờ hôm trước cho các mốc xa.")
H("4.5.4. Dự báo so với giá trị đích của tập kiểm tra (mô phỏng)", 3)
figure(BD / "b4_du_bao_vs_thuc_te.png", 13.2, 4, "Dự báo +1 giờ của LSTM tinh chỉnh và Persistence so với giá trị đích tập kiểm tra (mô phỏng)")
body("Hình 4.4 so sánh dự báo mốc +1 giờ với giá trị đích của tập kiểm tra (mô phỏng) trong 213 giờ. Đường dự báo của LSTM "
     "bám theo chu kỳ ngày – đêm của chỉ số nóng bức, trong khi Persistence luôn trễ đúng một giờ so với giá trị đích. LSTM "
     "vẫn có những đoạn lệch rõ khi chỉ số thay đổi đột ngột (ví dụ 14 giờ ngày 28/11 lệch 7,8 °C và lúc 7 giờ sáng "
     "các ngày 22–24/11 lệch khoảng 4,1–5,1 °C), do mô hình chỉ có một đầu vào là chỉ số nóng bức và không biết trước "
     "các yếu tố như mây hay mưa.")

H("4.5.5. Thử nghiệm bổ sung với dữ liệu ERA5-Land và trạm thật", 3)
body("Để kiểm tra lựa chọn mô hình, đề tài huấn luyện thêm một phiên bản thử nghiệm (gọi là v2) với cùng kiến trúc "
     "trên 43.183 giờ dữ liệu tái phân tích ERA5-Land [21] của khu vực Phú Hòa (01/01/2022 – 05/12/2026), lấy qua "
     "Open-Meteo Historical Weather API [20] và chia theo thời gian thành 70% huấn luyện, 15% kiểm định, 15% kiểm tra. Trên tập kiểm tra ERA5-Land "
     "năm 2026, phiên bản v2 đạt MAE = 1,49 °C và R² = 0,78, tốt hơn Persistence (MAE = 2,60 °C, R² = 0,30). Tuy nhiên, trên "
     "tập kiểm tra Phú Hòa ở Bảng 4.5, mô hình đang chạy lại tốt hơn; ngược lại, trên tập kiểm tra ERA5-Land, mô hình "
     "đang chạy (MAE = 1,65 °C, R² = 0,71) kém hơn v2. Mỗi mô hình tốt hơn trên dữ liệu gần với dữ liệu nó đã học, nên "
     "hai kết quả này chưa đủ căn cứ để khẳng định mô hình nào tốt hơn trên số đo thật. Hệ thống tạm giữ mô hình đang "
     "chạy; phiên bản v2 được lưu riêng để so sánh lại khi có dữ liệu trạm thật.")
table_caption(5, 4, "So sánh mô hình đang chạy với phiên bản thử nghiệm v2 trên tập kiểm tra mô phỏng khu vực Phú Hòa")
keep_table(table(["Mô hình", "MAE (°C)", "RMSE (°C)", "R²"],
      [["Mô hình đang chạy (tiền huấn luyện + tinh chỉnh)", "1,90", "2,52", "0,61"],
       ["v2 ERA5-Land, chưa tinh chỉnh", "2,44", "3,28", "0,35"],
       ["v2 ERA5-Land, đã tinh chỉnh", "2,22", "2,70", "0,56"]],
      [4500, 1400, 1400, TEXT_W - 7300], header_center=True, center_cols=(1, 2, 3)))
note("(Nguồn: Tệp evaluation_metrics_v2.json, chạy ngày 10/12/2026)")
body("Cũng trong lần thử nghiệm này, số đo thật của trạm ESP32_01 được kiểm tra: trạm ghi được dữ liệu trong 40 giờ "
     "nhưng chuỗi liên tục dài nhất chỉ 6 giờ, chưa đủ 17 giờ để đánh giá dự báo 5 giờ. Trên 33 giờ trùng thời điểm "
     "với ERA5-Land, nhiệt độ trạm đo cao hơn trung bình 2,81 °C, độ ẩm thấp hơn 15,3 điểm phần trăm và chỉ số nóng "
     "bức cao hơn 5,37 °C so với dữ liệu tái phân tích. Chênh lệch “nóng hơn và khô hơn” cùng chiều như vậy có thể do "
     "sai khác quy mô không gian (một điểm đo đô thị cục bộ so với giá trị trung bình ô lưới ~9 km × 9 km của ERA5-Land) "
     "và vi khí hậu tại chỗ, nhưng cũng có thể do cảm biến bị làm nóng bởi bức xạ mặt trời hoặc nhiệt từ mô-đun 4G và "
     "mạch nguồn trong hộp (vỏ hộp hiện chỉ có khoang cách nhiệt và khe gió, chưa có tấm chắn bức xạ). Khi chưa đối "
     "chiếu với máy đo chuẩn, chưa thể tách hai nguyên nhân này; nếu cảm biến đo cao hơn thực tế thì cảnh báo "
     "Nguy hiểm cũng có thể bị kích hoạt sớm.")

H("4.6. Tích hợp mô hình vào máy chủ và giới hạn", 2)
body("Ở lần dự báo đầu tiên, mô-đun ml_service nạp tệp mô hình heat_index_lstm.keras và bộ chuẩn hóa scaler.pkl rồi "
     "giữ trong bộ nhớ. Mỗi khi website hoặc ứng dụng gọi API /api/sensor/forecast, máy chủ lấy trung bình theo giờ của 12 giờ gần nhất "
     "của trạm từ bảng sensor_logs, kiểm tra các điều kiện rồi mới chạy mô hình:")
item("Đủ dữ liệu liên tục: Phải có đủ 12 giờ liên tiếp; nếu thiếu, API trả thông báo “Cần 12 giờ liên tiếp để dự "
     "báo” thay vì tự bù số liệu. Chức năng nội suy mặc định tắt, chỉ chạy khi máy chủ được cấu hình hoặc lời gọi API "
     "yêu cầu rõ (tham số allow_imputation=1), và kết quả khi đó được đánh dấu có dữ liệu nội suy.")
item("Dữ liệu còn mới: Nếu bản tin gần nhất đã quá 2 giờ, máy chủ chờ trạm cập nhật thay vì dự báo trên dữ liệu cũ.")
item("Kết quả trả về: Gồm 5 giá trị dự báo làm tròn đến 0,1 °C, mức cảnh báo theo giá trị dự báo cao nhất, lời khuyên "
     "sức khỏe và cờ cho biết trạm có phải trạm mô phỏng hay không.", after=60)
body("Mô hình hiện còn các giới hạn sau: kết quả đánh giá mới được đo trên dữ liệu mô phỏng; đầu vào chỉ có một biến "
     "là chỉ số nóng bức và không có đặc trưng giờ trong ngày, nên xét theo MAE thì từ mốc +3 đến +5 giờ chưa tốt hơn "
     "cách lấy giá trị cùng giờ hôm trước. Đánh giá trên chuỗi đo thật của trạm ESP32_01 là bước cần làm tiếp theo khi "
     "trạm chạy liên tục đủ lâu.")


# ================================================================ CHƯƠNG 5 (TRIỂN KHAI)
C4 = ANH / "chuong4"
H("CHƯƠNG 5. TRIỂN KHAI HỆ THỐNG VÀ KẾT QUẢ THỰC NGHIỆM")
body("Sau khi đã có thiết kế ở Chương 3 và mô hình dự báo ở Chương 4, chương này trình bày cách các thành phần được "
     "triển khai thành một hệ thống chạy thật: quy trình phát triển và cấu hình, trạm đo, giao diện website, ứng dụng "
     "và trang quản trị, kết quả kiểm thử và đánh giá mức độ hoàn thành mục tiêu. Các hình giao diện được chụp ngày "
     "16/12/2026 khi trạm đo thật Trạm 01 (ESP32_01) đang gửi số đo và 8 trạm mô phỏng chạy cùng máy chủ.")

H("5.1. Triển khai hệ thống", 2)
H("5.1.1. Quy trình phát triển và triển khai công nghệ", 3)
body("Đề tài được thực hiện theo quy trình gồm:")
bullet("Lập kế hoạch tính năng từ mục tiêu đề tài và theo dõi tiến độ trong tệp kế hoạch của dự án.")
bullet("Phát triển lần lượt từng phần: firmware trạm đo → máy chủ Flask và cơ sở dữ liệu → website → ứng dụng "
       "Flutter → mô hình dự báo LSTM và trợ lý AI.")
bullet("Sau mỗi thay đổi chạy kiểm thử tự động (Python unittest cho máy chủ, flutter test và flutter analyze cho ứng "
       "dụng), sau đó kiểm tra lại trên trình duyệt; một số chức năng được thử thêm trên điện thoại Android.")
bullet("Quản lý mã nguồn bằng Git: nhánh main giữ bản ổn định, mỗi nhóm tính năng làm trên một nhánh riêng (ví dụ "
       "nhánh tro-ly-giong-noi cho trợ lý giọng nói) rồi mới gộp vào.")
bullet("Đóng gói ứng dụng Android thành tệp APK bản release và bản Web bằng lệnh flutter build web; máy chủ Flask "
       "phục vụ website công khai và trang quản trị.")
body("Bảng 5.1 tóm tắt cấu trúc thư mục mã nguồn cốt lõi của hệ thống HeatWatch, tách bạch giữa chương trình trạm đo, "
     "máy chủ xử lý – học sâu, ứng dụng đa nền tảng và bộ công cụ kiểm thử.", keep=True)
table_caption(1, 5, "Cấu trúc thư mục mã nguồn cốt lõi của hệ thống HeatWatch", restart=True)
keep_table(table(["Thư mục / Thành phần", "Vai trò chính trong hệ thống"], [
    ["firmware/heatwatch_a7680/", "Chương trình C++ cho ESP32 đọc cảm biến SHT31, GPS, mưa, bụi, hiển thị OLED và gửi MQTT qua 4G A7680C"],
    ["backend/ (app.py, accounts.py, alerts_notifier.py, notify_links.py, rain_routes.py, route_heat.py, voice_assistant.py)",
     "Máy chủ Flask, REST API, nhận MQTT, quản trị, cảnh báo Telegram, tìm đường Valhalla và trợ lý giọng nói"],
    ["backend/ml/", "Tiền xử lý dữ liệu, huấn luyện và tinh chỉnh LSTM (train_model.py, auto_finetune.py, ml_service.py)"],
    ["lib/ và test/", "Mã nguồn Flutter (Android, Web) và bộ kiểm thử tự động phía ứng dụng"],
    ["tool/", "Công cụ tạo tài khoản quản trị (manage_admin.py) và đóng gói ứng dụng (check_flutter.ps1)"],
], [3400, TEXT_W - 3400], header_center=True, size=11.5))
after_table()

H("5.1.2. Cấu hình môi trường và cài đặt hệ thống", 3)
label("Yêu cầu phần cứng và phần mềm:")
bullet_l("Máy tính chạy Windows 10/11, RAM từ 8 GB; kết nối Internet.")
bullet_l("Python 3.13 cùng các thư viện trong backend/requirements.txt (Flask, paho-mqtt, PyMySQL, TensorFlow…).")
bullet_l("Laragon chạy MySQL ở cổng 3307 với cơ sở dữ liệu iot_db.")
bullet_l("Flutter SDK để đóng gói ứng dụng; Arduino IDE có gói hỗ trợ ESP32 để nạp firmware.")
bullet_l("Trạm đo ESP32 có thẻ SIM 4G còn dữ liệu di động; điện thoại Android để cài ứng dụng.")
label("Cấu hình cơ sở dữ liệu:")
bullet_l("Bật MySQL trong Laragon và tạo cơ sở dữ liệu iot_db. Khi khởi động, máy chủ tự tạo 7 bảng (CREATE TABLE "
       "IF NOT EXISTS) và bổ sung cột còn thiếu nếu bảng được tạo từ phiên bản cũ.")
label("Cấu hình máy chủ Flask (tệp backend/.env):")
bullet_l("Kết nối MySQL: DB_HOST, DB_PORT=3307, DB_NAME=iot_db, DB_USER, DB_PASSWORD.")
bullet_l("MQTT: MQTT_BROKER=broker.emqx.io, MQTT_PORT=1883, MQTT_TOPIC=iot/heatindex/tien01/data (trùng với "
       "chủ đề khai báo trong firmware).")
bullet_l("Tài khoản quản trị: tạo bằng lệnh python tool/manage_admin.py; tệp cấu hình chỉ lưu bản băm mật khẩu.")
bullet_l("Trợ lý AI: đăng ký Google AI Studio, lấy GEMINI_API_KEY và điền vào tệp .env; khóa chỉ nằm trên máy chủ, "
       "ứng dụng không giữ khóa.")
bullet_l("Bot Telegram: tạo bot bằng @BotFather, sau đó điền mã và tên của bot vào hai biến TELEGRAM_BOT_TOKEN, "
       "TELEGRAM_BOT_USERNAME.")
bullet_l("Email xác minh và đặt lại mật khẩu: điền SMTP_USER và SMTP_PASSWORD (mật khẩu ứng dụng của Gmail).")
bullet_l("Chạy máy chủ: python -m pip install -r backend/requirements.txt, sau đó python backend/app.py; kiểm tra "
       "trạng thái tại địa chỉ /api/health.")
bullet_l("Truy cập từ xa: khi khởi động, máy chủ tự bật đường hầm ngrok với tên miền cố định (biến NGROK_DOMAIN) để "
       "ứng dụng trên điện thoại không cùng mạng Wi-Fi vẫn kết nối được qua HTTPS.")
label("Nạp firmware và cài ứng dụng:")
bullet_l("Mở firmware/heatwatch_a7680 bằng Arduino IDE, chọn bo mạch ESP32, kiểm tra MQTT_TOPIC và APN của nhà mạng "
       "rồi nạp vào trạm đo.")
bullet_l("Đóng gói ứng dụng bằng tool/check_flutter.ps1 -Task release-apk, chép tệp app-release.apk vào điện thoại "
       "để cài; bản Web đóng gói bằng tác vụ web của cùng công cụ.")

H("5.2. Trạm đo IoT", 2)
body("Các linh kiện của trạm đo (ESP32, SHT31, mô-đun 4G A7680C, GPS, cảm biến mưa, cảm biến bụi và màn hình OLED) "
     "được đặt trong một vỏ hộp thiết kế riêng (tệp heatwatch_enclosure_v2.scad). Hình 5.1 là mô hình 3D của vỏ hộp: "
     "mặt trước có cửa sổ màn hình OLED; cảm biến bụi gắn ở hông phải; mặt sau có cổng USB-C và giắc nguồn DC; cảm "
     "biến SHT31 đặt trong khoang cách nhiệt có 5 khe gió vát 45°; ăng-ten 4G loại dán FPC nằm trong hộp; tấm cảm biến "
     "mưa đặt nghiêng 15° trên mặt ngoài nắp.")
pair_fig = C4 / "h4_vo_hop.png"
figure(pair_fig, 15.5, 5, "Mô hình 3D vỏ hộp trạm đo (mặt trước và mặt sau)", restart=True)
body("Bảng 5.2 tổng hợp sơ đồ đấu nối chân GPIO giữa vi điều khiển ESP32 và các linh kiện của trạm đo ESP32_01 "
     "(đối chiếu trực tiếp từ tệp heatwatch_a7680.ino).", keep=True)
table_caption(2, 5, "Sơ đồ đấu nối chân GPIO của trạm đo ESP32_01")
keep_table(table(["Linh kiện", "Giao tiếp", "Chân ESP32", "Ghi chú kỹ thuật"], [
    ["SIMCom A7680C", "UART2 (115200 baud)", "GPIO16 (RX), GPIO17 (TX)", "Truyền MQTT bằng tập lệnh AT qua 4G"],
    ["GPS ATGM336H", "UART1 (9600 baud)", "GPIO32 (RX), GPIO33 (TX)", "Đọc tọa độ NMEA qua TinyGPSPlus"],
    ["SHT31 & OLED SSD1306", "I²C", "GPIO21 (SDA), GPIO22 (SCL)", "Dùng chung bus I²C; OLED địa chỉ 0x3C"],
    ["Cảm biến mưa LM393", "Digital + ADC", "GPIO25 (DO), GPIO34 (AO)", "Xác nhận mưa qua 3 mẫu liên tiếp"],
    ["Sharp GP2Y1010AU0F", "Digital + ADC2", "GPIO14 (LED), GPIO27 (Vo)", "Cầu chia áp 0,6 hạ 5 V xuống ≤ 3,3 V"],
], [2200, 1750, 2150, TEXT_W - 6100], header_center=True, size=11.5))
after_table()

H("5.3. Giao diện website công khai", 2)
body("Hình 5.2 minh họa giao diện website công khai không cần đăng nhập. Bên trái là bản đồ ảnh vệ tinh với các trạm "
     "đo, mỗi trạm có vòng màu theo 5 mức nóng bức; bên phải là thời tiết hiện tại ở trạm gần người xem (nhiệt độ, "
     "độ ẩm, trạng thái mưa) và khung dự báo 5 giờ tới. Ở thời điểm chụp, trạm thật vừa hoạt động lại sau khi tắt nên "
     "khung dự báo ghi rõ hệ thống đang thu thập thêm dữ liệu, chưa đủ 12 giờ liên tục để dự báo.", keep=True)
figure(C4 / "h4_web_cong_khai.png", 14.0, 5, "Giao diện website công khai")

H("5.4. Giao diện ứng dụng cho người dùng", 2)
H("5.4.1. Giao diện đăng nhập và đăng ký", 3)
figure(C4 / "h4_dang_nhap_dang_ky.png", 8.0, 5, "Giao diện đăng nhập và đăng ký tài khoản")
body("Hình 5.3 minh họa màn hình đăng nhập và đăng ký tài khoản. Khi mở ứng dụng, người dùng đăng nhập bằng email và "
     "mật khẩu, bấm “Đăng nhập bằng Google”, hoặc chọn “Đăng ký ngay” để tạo tài khoản mới với họ tên, email, mật khẩu "
     "tối thiểu 8 ký tự và đồng ý điều khoản. Màn hình đăng nhập có liên kết “Quên mật khẩu?” để nhận liên kết đặt lại "
     "qua email.")
H("5.4.2. Giao diện thời tiết và cảnh báo", 3)
figure(C4 / "h4_thoi_tiet_canh_bao.png", 8.0, 5, "Giao diện thời tiết khu vực và theo dõi cảnh báo")
body("Trong Hình 5.4, tab Thời tiết hiển thị số đo trực tiếp của trạm gần nhất: nhiệt độ, độ ẩm, chỉ số nóng bức và "
     "trạng thái mưa tại trạm, kèm khung dự báo LSTM 5 giờ tới. Tab Cảnh báo tóm tắt mạng lưới giám sát (số trạm đo, "
     "số trạm đang hoạt động, số trạm có cảnh báo), thang màu 5 mức và nhật ký các đợt nóng của trạm thật, không gồm "
     "trạm mô phỏng.")
H("5.4.3. Giao diện bản đồ và tìm đường tránh nóng", 3)
figure(C4 / "h4_ban_do_tim_duong.png", 7.6, 5, "Giao diện bản đồ trạm đo và nhập lộ trình")
body("Hình 5.5 cho thấy tab Bản đồ hiển thị vị trí người dùng và các trạm đo trên nền ảnh vệ tinh; trạm mô phỏng được "
     "ghi nhãn “Mô phỏng”. Khung Tìm đường tránh nóng cho phép chọn điểm đi (vị trí hiện tại hoặc nhập tay), điểm đến, "
     "phương tiện xe máy và thời điểm khởi hành (đi ngay hoặc chọn giờ trong 5 giờ tới).")
figure(C4 / "h4_ket_qua_tim_duong.png", 7.6, 5, "Chọn đúng địa chỉ và kết quả tìm đường")
body("Sau khi người dùng nhập điểm đến, ứng dụng hiện danh sách địa chỉ khớp để chọn đúng nơi cần đến. Kết quả trong "
     "Hình 5.6 là lộ trình tới Chợ Thủ Dầu Một: hệ thống trả về 2 tuyến xe máy, mỗi tuyến ghi thời gian, quãng đường "
     "và chỉ số nóng bức cao nhất dọc tuyến (41,7 °C). Do chỉ 67% thời gian đi có số đo của trạm trong bán kính "
     "2 km (chưa đạt yêu cầu 100% thời gian đi có số liệu), ứng dụng ghi rõ chưa xếp hạng tuyến theo nóng bức thay vì "
     "tự đưa ra khuyến nghị. Nút Bắt đầu mở chế độ dẫn đường theo GPS.")
H("5.4.4. Giao diện trợ lý AI", 3)
figure(C4 / "h4_tro_ly.png", 8.0, 5, "Giao diện trợ lý AI HeatWatch")
body("Người dùng nói “Xin chào trợ lý” khi ứng dụng đang mở hoặc bấm biểu tượng trợ lý ở góc màn hình để mở khung "
     "trò chuyện, sau đó nói vào micro hoặc gõ lệnh; im lặng khoảng 6 giây thì trợ lý tự đóng. "
     "Trong Hình 5.7, câu hỏi “Ở đây bây giờ nóng không?” được trả lời bằng số đo thật của Trạm 01: chỉ số nóng bức "
     "41,3 °C, mức Nguy hiểm, kèm lời khuyên uống nước và tránh ra nắng.")
H("5.4.5. Giao diện cài đặt và kết nối Telegram", 3)
figure(C4 / "h4_cai_dat_telegram.png", 8.0, 5, "Giao diện cài đặt tài khoản và cảnh báo qua Telegram")
body("Hình 5.8 thể hiện tab Cài đặt với tài khoản đang đăng nhập và trạng thái xác minh email, các nút đổi mật khẩu, "
     "đăng xuất, xóa tài khoản; tùy chọn giao diện sáng/tối, ngôn ngữ Việt/Anh; bật gọi trợ lý bằng câu “Xin chào trợ "
     "lý”. Khung Cảnh báo qua Telegram cho biết tài khoản đã liên kết bot, có nút mở cuộc trò chuyện, gửi tin thử và "
     "hủy liên kết. Email và tên Telegram trong hình đã được làm mờ.")

H("5.5. Giao diện cho quản trị viên", 2)
body("Các màn hình quản trị từ Hình 5.9 đến Hình 5.16 trình bày tám chức năng điều hành của quản trị viên trên cổng /admin.")
for i, (sub, img, cap, txt) in enumerate([
    ("5.5.1. Giao diện tổng quan", "h4_admin_tong_quan.png", "Giao diện tổng quan trang quản trị",
     "Hình 5.9 thể hiện trang tổng quan: tổng số trạm đo, số trạm đang kết nối, số trạm đang cảnh báo và thời điểm "
     "đồng bộ gần nhất; bản đồ trực tiếp hiển thị vị trí các trạm, danh sách bên phải cho chỉ số nóng bức, nhiệt độ, "
     "độ ẩm và trạng thái của từng trạm. Dữ liệu tự cập nhật mỗi 15 giây và nhận cảnh báo tức thời qua luồng sự kiện."),
    ("5.5.2. Giao diện quản lý thiết bị", "h4_admin_thiet_bi.png", "Giao diện quản lý thiết bị",
     "Trong Hình 5.10, quản trị viên xem danh sách trạm cùng tọa độ, nguồn vị trí, chỉ số nóng bức và số đo gần nhất; "
     "thêm trạm mới, xem chi tiết tình trạng linh kiện, sửa tên và tọa độ hoặc tạm ngưng trạm. Trạm tạm ngưng vẫn "
     "giữ nguyên lịch sử."),
    ("5.5.3. Giao diện lịch sử và xuất CSV", "h4_admin_lich_su.png", "Giao diện lịch sử đo và xuất CSV",
     "Hình 5.11 cho phép chọn trạm và khoảng thời gian, vẽ biểu đồ chỉ số nóng bức, nhiệt độ, độ ẩm và liệt kê từng "
     "bản ghi kèm mức cảnh báo; nút Xuất CSV tải dữ liệu đang lọc về máy."),
    ("5.5.4. Giao diện dự báo và đánh giá mô hình", "h4_admin_du_bao.png", "Giao diện dự báo và đánh giá mô hình LSTM",
     "Hình 5.12 hiển thị dự báo 5 giờ tới của trạm (khi đủ 12 giờ dữ liệu liên tiếp) và các chỉ số đánh giá mô hình "
     "LSTM: MAE = 1,90 °C, RMSE = 2,52 °C, R² = 0,61 trên tập kiểm tra, cùng sai số theo từng mốc +1 đến +5 giờ. Nhãn "
     "“Dữ liệu mô phỏng (CSV)” nhắc rằng các chỉ số này đo trên dữ liệu mô phỏng."),
    ("5.5.5. Giao diện quản lý người dùng", "h4_admin_nguoi_dung.png", "Giao diện quản lý người dùng",
     "Trong Hình 5.13, quản trị viên xem danh sách tài khoản ứng dụng, ngày tạo, trạng thái liên kết Telegram và trạng "
     "thái hoạt động; có thể đặt lại mật khẩu tạm (mật khẩu chỉ hiện một lần) hoặc khóa, mở khóa tài khoản."),
    ("5.5.6. Giao diện cài đặt bot Telegram", "h4_admin_bot.png", "Giao diện cài đặt bot Telegram",
     "Hình 5.14 hiển thị bot đang dùng và cho phép đổi ảnh đại diện của bot (JPG hoặc PNG, tối đa 2 MB)."),
    ("5.5.7. Giao diện yêu cầu hỗ trợ", "h4_admin_ho_tro.png", "Giao diện yêu cầu hỗ trợ",
     "Hình 5.15 là nơi quản trị viên xem các yêu cầu người dùng gửi từ ứng dụng, cập nhật trạng thái và gửi câu trả "
     "lời về Telegram của người dùng. Ở thời điểm chụp chưa có yêu cầu nào."),
    ("5.5.8. Giao diện cảnh báo trực tiếp", "h4_admin_canh_bao.png", "Giao diện danh sách cảnh báo trực tiếp",
     "Hình 5.16 liệt kê các đợt nóng bức của trạm thật, gộp các bản tin liên tiếp thành một đợt và ghi chỉ số cao "
     "nhất, thời gian bắt đầu – kết thúc, số bản tin. Quản trị viên có thể bật âm thanh và thông báo của trình duyệt "
     "khi có cảnh báo mới."),
]):
    H(sub, 3)
    figure(C4 / img, 13.0, 5, cap)
    body(txt)

H("5.6. Kiểm thử hệ thống", 2)
body("Hệ thống được kiểm thử theo hai cách: kiểm thử thủ công trên hệ thống thật ngày 16/12/2026 (Trạm 01 đang gửi "
     "số đo, máy chủ Flask chạy trên máy phát triển) và chạy bộ kiểm thử tự động của máy chủ và ứng dụng. Bảng 5.3 "
     "tổng hợp kết quả kiểm thử tự động ở lần chạy gần nhất ngày 18/12/2026.")
table_caption(3, 5, "Kết quả kiểm thử tự động")
table(["Thành phần", "Công cụ", "Số ca kiểm thử", "Kết quả"],
      [["Máy chủ Flask, trợ lý, tìm đường, tài khoản, cảnh báo", "Python unittest (22 bộ kiểm thử)", "450",
        "450 đạt"],
       ["Ứng dụng Flutter", "flutter test", "294", "292 đạt, 2 bỏ qua (ca chụp ảnh xem trước)"]],
      [3300, 2300, 1300, TEXT_W - 6900], header_center=True, center_cols=(2,), size=13)
after_table()
body("Bảng 5.4 liệt kê các ca kiểm thử thủ công chính. Cột Kết quả chỉ ghi “Đạt” cho ca đã có kiểm thử tự động tương "
     "ứng hoặc đã thao tác trực tiếp trên hệ thống thật.")
table_caption(4, 5, "Danh sách ca kiểm thử thủ công của hệ thống")
TC = [
    ["Đăng ký tài khoản hợp lệ", "Họ tên, email mới, mật khẩu 8 ký tự trở lên, nhập lại khớp, đồng ý điều khoản",
     "Tạo tài khoản vai trò user, email chưa xác minh, gửi email chứa liên kết xác minh"],
    ["Đăng ký email đã tồn tại", "Đăng ký lại bằng email đã có", "Báo “Email này đã được đăng ký. Hãy đăng nhập.”"],
    ["Đăng nhập đúng", "Email và mật khẩu đúng", "Vào màn hình chính của ứng dụng"],
    ["Đăng nhập sai mật khẩu", "Email đúng, mật khẩu sai", "Báo “Email hoặc mật khẩu không đúng.”"],
    ["Đăng nhập sai nhiều lần", "Nhập sai 10 lần liên tiếp", "Tạm khóa đăng nhập 15 phút"],
    ["Quên mật khẩu", "Yêu cầu liên kết đặt lại, nhập mật khẩu mới", "Đăng nhập được bằng mật khẩu mới, các phiên cũ bị hủy"],
    ["Trạm gửi bản tin hợp lệ", "Trạm 01 gửi số đo qua MQTT",
     "Số đo được lưu, website và ứng dụng hiện số đo mới"],
    ["Bản tin sai hoặc trạm bị tạm ngưng", "Độ ẩm ngoài 0–100% hoặc mã trạm đã tạm ngưng", "Bỏ qua, không lưu số đo"],
    ["Dự báo khi thiếu dữ liệu", "Trạm chưa đủ 12 giờ số đo liên tục", "Báo cần đủ 12 giờ liên tiếp, không tự bù số liệu"],
    ["Tìm đường hai điểm quá gần", "Điểm đi và điểm đến cách nhau dưới 50 m",
     "Báo hai điểm cần cách nhau ít nhất 50 m"],
    ["Tìm đường tránh nóng", "Điểm đến “Chợ Thủ Dầu Một”, xe máy, đi ngay",
     "Hiện danh sách địa chỉ để chọn, trả về các tuyến kèm chỉ số nóng bức cao nhất; không xếp hạng khi thiếu số liệu"],
    ["Hỏi trợ lý", "Gõ “Ở đây bây giờ nóng không?”", "Trả lời theo số đo của trạm gần nhất và mức nóng bức"],
    ["Gemini hết hạn mức", "Gemini trả lỗi 429", "Trợ lý chuyển sang bộ hiểu lệnh có sẵn, vẫn trả lời"],
    ["Tạm tắt cảnh báo Telegram", "Bấm nút “Tắt cảnh báo 2 giờ” trong tin cảnh báo", "Không gửi cảnh báo cho người đó trong 2 giờ"],
    ["Thêm trạm trùng mã", "Quản trị viên thêm trạm có mã đã tồn tại", "Báo “Mã thiết bị đã tồn tại.”"],
]
rows = [[str(i + 1), *r, "Đạt"] for i, r in enumerate(TC)]
rows.append([str(len(TC) + 1), "Mở mục Cài đặt bot Telegram và Yêu cầu hỗ trợ",
             "Quản trị viên bấm hai mục này ở thanh bên",
             "Hiện đúng nội dung của từng mục",
             "Đạt (sau khi sửa)"])
table(["STT", "Tên ca kiểm thử", "Dữ liệu vào / Các bước", "Kết quả mong đợi", "Kết quả"], rows,
      [650, 1950, 2350, 2537, 1300], header_center=True, center_cols=(0, 4), size=11.5)
after_table()
body("Ca kiểm thử 16 phát hiện lỗi trong quá trình kiểm thử: hai mục Cài đặt bot Telegram và Yêu cầu hỗ trợ chưa được "
     "khai báo trong danh sách thẻ của trang quản trị nên bấm vào không chuyển trang. Lỗi đã được sửa trong tệp "
     "dashboard.js và admin.css ngày 16/12/2026, sau đó kiểm tra lại đạt.")

H("5.7. Đánh giá mức độ hoàn thành mục tiêu", 2)
body("Bảng 5.5 đối chiếu mười nhóm chức năng, cụ thể hóa từ bốn mục tiêu ở phần Mở đầu, với kết quả thực tế và minh "
     "chứng tương ứng trong báo cáo. Những nhóm còn giới hạn được ghi rõ ở cột Mức độ.")
table_caption(5, 5, "Đánh giá mức độ hoàn thành các chức năng của hệ thống")
EVAL = [
    ["Thu thập dữ liệu tại trạm đo", "Trạm ESP32 đọc cảm biến, gửi số đo qua 4G/MQTT mỗi 10 giây",
     "Hình 5.1, UC-08, Mục 4.5.5", "Hoàn thành (có giới hạn): trạm thật gửi chưa liên tục, chuỗi dài nhất 6 giờ (10/12/2026)"],
    ["Lưu trữ và quản lý dữ liệu", "Máy chủ Flask kiểm tra bản tin, lưu vào 7 bảng MySQL; quản lý trạm, xuất CSV",
     "Mục 3.6, Hình 5.10, Hình 5.11", "Hoàn thành"],
    ["Tính và phân loại chỉ số nóng bức", "Tính chỉ số nóng bức, phân 5 mức dựa trên NOAA/NWS, hiển thị màu trên bản đồ",
     "Bảng 1.1, Hình 5.2, Hình 5.4", "Hoàn thành"],
    ["Dự báo 5 giờ tới bằng LSTM", "Mô hình đạt MAE = 1,90 °C, R² = 0,61; dự báo khi trạm có đủ 12 giờ số đo liên tục",
     "Bảng 4.3, Bảng 4.4, Hình 5.12", "Hoàn thành (có giới hạn): mới đánh giá trên dữ liệu mô phỏng; theo MAE từ mốc +3 đến +5 giờ chưa hơn cùng giờ hôm trước"],
    ["Cảnh báo qua Telegram và thông báo ứng dụng", "Gửi cảnh báo Telegram khi chỉ số nóng bức từ 41 °C, chống gửi trùng, tạm tắt 2 giờ; hỗ trợ thông báo nền trên ứng dụng",
     "UC-07, UC-09, Hình 5.8", "Hoàn thành (Telegram đã chạy; thông báo nền Android chưa thử thực địa đầy đủ)"],
    ["Website và ứng dụng di động", "Website công khai, trang quản trị, ứng dụng Flutter Android và Web",
     "Hình 5.2 – 5.16", "Hoàn thành (chưa đóng gói bản iOS)"],
    ["Tìm đường tránh nóng", "Gợi ý tuyến xe máy, đánh giá nóng bức dọc tuyến, dẫn đường theo GPS",
     "UC-05, Hình 5.5, Hình 5.6", "Hoàn thành (có giới hạn): chỉ xếp hạng khi đủ số liệu trạm; chưa thử khi đi xe thật"],
    ["Trợ lý AI giọng nói", "Hỏi đáp tiếng Việt bằng Gemini, có bộ hiểu lệnh dự phòng",
     "UC-06, Hình 5.7", "Hoàn thành (có giới hạn): chưa thử giọng nói thật trên điện thoại"],
    ["Tài khoản và phân quyền", "Đăng ký, xác minh email, quên mật khẩu, khóa tài khoản; quản trị viên riêng",
     "UC-01 – UC-03, UC-11, Hình 5.3, Hình 5.13", "Hoàn thành"],
    ["Trung thực dữ liệu", "Trạm mô phỏng gắn nhãn, không dùng để cảnh báo; API dự báo trả cờ mô phỏng; trợ lý chỉ dùng số đo của hệ thống",
     "Mục 3.1.2, Mục 4.6, Hình 5.4", "Hoàn thành"],
]
t53 = table(["Mục tiêu", "Kết quả đạt được", "Minh chứng", "Mức độ"], EVAL,
            [1900, 3100, 1700, TEXT_W - 6700], header_center=True)
for r_i, row in enumerate(t53.rows):
    trpr = row._tr.get_or_add_trPr()
    trpr.insert(0, OxmlElement("w:cantSplit"))
    if r_i < 2:  # tiêu đề luôn đi cùng dòng dữ liệu đầu tiên
        for c in row.cells:
            for par in c.paragraphs:
                par.paragraph_format.keep_with_next = True
after_table()
body("Như vậy, sáu trên mười nhóm chức năng đã hoàn thành (trong đó ứng dụng chưa có bản iOS và thông báo nền Android "
     "chưa thử thực địa đầy đủ, riêng kênh cảnh báo chính qua Telegram đã chạy thực tế); bốn nhóm còn lại (thu thập "
     "dữ liệu tại trạm thật, dự báo LSTM, tìm đường tránh nóng và trợ lý giọng nói) đã chạy được trên hệ thống nhưng "
     "còn cần dữ liệu thật hoặc thử nghiệm thực địa để khẳng định hiệu quả.")

# ================================================================ KẾT LUẬN VÀ KIẾN NGHỊ
H("KẾT LUẬN VÀ KIẾN NGHỊ")
md("1. Kết quả đạt được")
body("Đề tài đã xây dựng hệ thống HeatWatch vận hành khép kín từ trạm đo tại chỗ đến người dùng cuối; sáu trên mười "
     "nhóm chức năng hoàn thành (riêng bản iOS chưa đóng gói và thông báo nền Android chưa thử thực địa đầy đủ), bốn "
     "nhóm còn lại đã chạy trên hệ thống nhưng còn cần chuỗi dữ liệu thật đủ dài hoặc thử nghiệm thực địa (đối chiếu "
     "chi tiết tại Bảng 5.5). Các kết quả chính gồm:")
item("Trạm đo IoT: Chế tạo trạm ESP32 với cảm biến SHT31, GPS, cảm biến mưa, cảm biến bụi và màn hình OLED đặt "
     "trong vỏ hộp riêng; trạm gửi số đo qua mạng 4G bằng giao thức MQTT mỗi 10 giây và đã gửi dữ liệu thật về máy chủ.")
item("Máy chủ và dữ liệu: Máy chủ Flask kết hợp MySQL kiểm tra từng bản tin, lưu số đo, tính chỉ số nóng bức và phân "
     "loại theo thang 5 mức dựa trên NOAA/NWS; trạm mô phỏng luôn được gắn nhãn riêng và không dùng để cảnh báo.")
item("Mô hình dự báo: Mô hình LSTM tiền huấn luyện – tinh chỉnh dự báo chỉ số nóng bức 5 giờ tới, đạt MAE = 1,90 °C, "
     "RMSE = 2,52 °C và R² = 0,61 trên tập kiểm tra mô phỏng, tốt hơn LSTM chưa tinh chỉnh và Persistence ở mọi mốc. "
     "So với cách lấy giá trị cùng giờ hôm trước, LSTM có MAE thấp hơn ở hai mốc đầu (+1 và +2 giờ), cao hơn từ mốc "
     "+3 đến +5 giờ, nhưng đạt RMSE (2,52 °C so với 2,69 °C) và R² (0,61 so với 0,56) tốt hơn trên toàn bộ 5 mốc.")
item("Ứng dụng người dùng: Website công khai, trang quản trị 8 màn hình và ứng dụng Flutter chạy trên Android và "
     "Web, có tài khoản email, giao diện sáng/tối và hai ngôn ngữ Việt/Anh.")
item("Cảnh báo và hỗ trợ ra quyết định: Bot Telegram gửi cảnh báo khi chỉ số nóng bức từ 41 °C, có chống gửi trùng "
     "và nút tạm tắt 2 giờ; chức năng tìm đường tránh nóng đánh giá các tuyến theo số đo trạm và chỉ xếp hạng khi đủ "
     "số liệu; trợ lý AI tiếng Việt trả lời theo số đo thật và tự chuyển sang bộ hiểu lệnh có sẵn khi Gemini lỗi.")
item("Kiểm thử: 450/450 ca kiểm thử tự động của máy chủ và 292 ca của ứng dụng Flutter đạt (2 ca bỏ qua), cùng 16 "
     "ca kiểm thử thủ công trên hệ thống thật (Bảng 5.3, Bảng 5.4).", after=120)

md("2. Hạn chế còn tồn tại")
body("Bên cạnh các kết quả trên, do giới hạn về thời gian, kinh phí và dữ liệu đo thực tế, đề tài còn những hạn chế sau:")
item("Mật độ trạm thật thấp: Mới có một trạm đo thật (ESP32_01); các trạm còn lại là trạm mô phỏng. Chỉ số nóng bức "
     "đánh giá cho tuyến đường có thể phải dùng số liệu từ trạm mô phỏng (kết quả trả kèm tỷ lệ quãng đường theo từng "
     "nguồn số liệu), nên chức năng tìm đường chưa được kiểm chứng trên mạng lưới trạm thật.")
item("Đánh giá mô hình trên dữ liệu mô phỏng: Trạm thật chưa có chuỗi liên tục đủ 17 giờ để đánh giá dự báo 5 giờ; "
     "R² = 0,61 mới đo trên dữ liệu mô phỏng, mô hình chưa khai thác chu kỳ ngày – đêm ở các mốc xa và tệp gốc của bộ "
     "tiền huấn luyện không còn lưu trong kho mã nguồn.")
item("Cảm biến chưa hiệu chuẩn: Số đo bụi mới dựa trên thông số nhà sản xuất nên chỉ dùng để tham khảo; trạm thật đo "
     "nóng hơn và khô hơn dữ liệu ERA5-Land nhưng chưa đối chiếu với máy đo chuẩn, vỏ hộp chưa có tấm chắn bức xạ nên "
     "cảnh báo có thể bị kích hoạt sớm hơn thực tế.")
item("Hạ tầng thử nghiệm: Máy chủ còn chạy trên máy tính cá nhân, truy cập từ xa qua đường hầm ngrok miễn phí và "
     "dùng broker MQTT công cộng không mật khẩu (tiềm ẩn rủi ro giả mạo bản tin); mã đặt lại mật khẩu, bộ đếm chống "
     "dò mật khẩu và trạng thái tạm tắt/chống gửi trùng cảnh báo lưu trong bộ nhớ máy chủ nên mất khi khởi động lại.")
item("Nền tảng di động: Chưa đóng gói ứng dụng iOS (cần máy Mac); chưa thử đầy đủ trên điện thoại Android thật các "
     "chức năng nhận giọng nói, thông báo nền và dẫn đường GPS khi di chuyển.", after=120)

md("3. Kiến nghị và hướng phát triển")
body("Để hệ thống có thể đưa vào sử dụng thực tế, đề tài đề xuất các hướng phát triển sau:")
item("Mở rộng mạng lưới trạm đo: Lắp thêm trạm thật tại ngã tư, chợ, trường học và khu đông dân cư; cho trạm chạy "
     "liên tục nhiều tháng để có dữ liệu thật, sau đó huấn luyện lại và đánh giá mô hình trên dữ liệu này.")
item("Cải thiện mô hình dự báo: Kéo dài cửa sổ đầu vào lên 24 giờ và thêm đặc trưng giờ trong ngày để khai thác chu "
     "kỳ ngày – đêm; bổ sung tốc độ gió, bức xạ mặt trời; so sánh thêm với các mô hình khác như GRU.")
item("Hiệu chuẩn cảm biến: Lắp tấm chắn bức xạ cho cảm biến SHT31, đặt nhiệt kế – ẩm kế chuẩn đối chiếu cạnh trạm "
     "và thử nghiệm khi bật/tắt mô-đun 4G để tách ảnh hưởng tự nóng trong hộp; hiệu chuẩn cảm biến bụi để bổ sung "
     "cảnh báo chất lượng không khí.")
item("Triển khai thực tế: Đưa máy chủ lên dịch vụ đám mây có tên miền và chứng chỉ riêng, chuyển sang broker MQTT "
     "riêng có xác thực và mã hóa TLS; lưu trữ trạng thái phiên, mã đặt lại mật khẩu và trạng thái cảnh báo vào cơ sở "
     "dữ liệu hoặc bộ nhớ đệm bền vững.")
item("Phát hành ứng dụng: Đóng gói bản iOS, phát hành trên kho ứng dụng và thử nghiệm với người dùng thật; phối hợp "
     "với cơ quan địa phương để hỗ trợ cảnh báo nắng nóng cho người dân.", after=120)


# ================================================================ TÀI LIỆU THAM KHẢO
H("TÀI LIỆU THAM KHẢO")
REFS = [
    'World Health Organization, “Heat and health,” WHO Fact Sheet. [Trực tuyến]. Available: https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health. [Đã truy cập 16 12 2026].',
    'S. Hochreiter và J. Schmidhuber, “Long Short-Term Memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997, doi: 10.1162/neco.1997.9.8.1735.',
    'L. P. Rothfusz, “The Heat Index ‘Equation’ (or, More Than You Ever Wanted to Know About Heat Index),” NWS Southern Region Headquarters, Fort Worth, TX, Technical Attachment SR 90-23, 01 07 1990. [Trực tuyến]. Available: https://www.weather.gov/media/ffc/ta_htindx.PDF. [Đã truy cập 16 12 2026].',
    'National Weather Service, “What is the heat index?,” NWS Amarillo, TX. [Trực tuyến]. Available: https://www.weather.gov/ama/heatindex. [Đã truy cập 16 12 2026].',
    'Y. Zhu, S. A. Al-Ahmed, M. Z. Shakir, và J. I. Olszewska, “LSTM-Based IoT-Enabled CO2 Steady-State Forecasting for Indoor Air Quality Monitoring,” Electronics, vol. 12, no. 1, p. 107, 2023, doi: 10.3390/electronics12010107.',
    'M. A. Nauman, M. Saeed, O. Saidani, T. Javed, L. Almuqren, R. N. Bashir, và R. Jahangir, “IoT and Ensemble Long-Short-Term-Memory-Based Evapotranspiration Forecasting for Riyadh,” Sensors, vol. 23, no. 17, p. 7583, 2023, doi: 10.3390/s23177583.',
    'Espressif Systems, “ESP32 Series Datasheet,” Version 5.3. [Trực tuyến]. Available: https://documentation.espressif.com/esp32_datasheet_en.pdf. [Đã truy cập 16 12 2026].',
    'Sensirion, “SHT31-DIS-B – ±2% (0-100%RH) Digital humidity and temperature sensor,” Sensirion. [Trực tuyến]. Available: https://sensirion.com/products/catalog/SHT31-DIS-B. [Đã truy cập 16 12 2026].',
    'A. Banks và R. Gupta, Eds., “MQTT Version 3.1.1,” OASIS Standard, 29 10 2014. [Trực tuyến]. Available: https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html. [Đã truy cập 16 12 2026].',
    'Pallets, “Welcome to Flask – Flask Documentation (3.1.x),” Pallets. [Trực tuyến]. Available: https://flask.palletsprojects.com/en/stable/. [Đã truy cập 16 12 2026].',
    'MySQL, “MySQL 8.4 Reference Manual,” dev.mysql.com. [Trực tuyến]. Available: https://dev.mysql.com/doc/refman/8.4/en/. [Đã truy cập 16 12 2026].',
    'Keras, “LSTM layer,” Keras 3 API documentation. [Trực tuyến]. Available: https://keras.io/api/layers/recurrent_layers/lstm/. [Đã truy cập 16 12 2026].',
    'Flutter, “FAQ,” Flutter documentation. [Trực tuyến]. Available: https://docs.flutter.dev/resources/faq. [Đã truy cập 16 12 2026].',
    'OpenStreetMap Foundation, “Copyright and License,” OpenStreetMap. [Trực tuyến]. Available: https://www.openstreetmap.org/copyright. [Đã truy cập 16 12 2026].',
    'Nominatim developer community, “Nominatim 5.3.3 Manual,” nominatim.org. [Trực tuyến]. Available: https://nominatim.org/release-docs/latest/. [Đã truy cập 16 12 2026].',
    'Valhalla, “Valhalla Docs,” valhalla.github.io. [Trực tuyến]. Available: https://valhalla.github.io/valhalla/. [Đã truy cập 16 12 2026].',
    'Google, “Gemini API Documentation,” ai.google.dev. [Trực tuyến]. Available: https://ai.google.dev/gemini-api/docs. [Đã truy cập 16 12 2026].',
    'Alpha Cephei, “VOSK Offline Speech Recognition API,” alphacephei.com. [Trực tuyến]. Available: https://alphacephei.com/vosk/. [Đã truy cập 16 12 2026].',
    'Telegram, “Telegram Bot API,” Telegram Core Documentation. [Trực tuyến]. Available: https://core.telegram.org/bots/api. [Đã truy cập 16 12 2026].',
    'Open-Meteo, “Weather Forecast API & Historical Weather API,” Open-Meteo.com. [Trực tuyến]. Available: https://open-meteo.com/en/docs. [Đã truy cập 16 12 2026].',
    'Copernicus Climate Change Service, “ERA5-Land hourly data from 1950 to present,” Climate Data Store, 2019, doi: 10.24381/cds.e2161bac. [Trực tuyến]. Available: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land. [Đã truy cập 16 12 2026].',
]
def _ref_fmt(r):
    r = re.sub(r"\b(\d{2}) (\d{2}) (\d{4})\b", r"\1/\2/\3", r)
    return r.replace("[Trực tuyến]. Available:", "[Trực tuyến]. Địa chỉ:").replace("[Đã truy cập", "[Truy cập")
for _i, _r in enumerate(REFS, 1):
    _p = P(f"[{_i}]\t{_ref_fmt(_r)}", raw=True, first=-567, left=567, after=120, line=288, align=WD_ALIGN_PARAGRAPH.LEFT)
    _p.paragraph_format.tab_stops.add_tab_stop(Twips(567))

# ---------------------------------------------------------------- cấu hình section (làm sau cùng)
def clean(section):
    for tag in ("w:pgBorders", "w:pgNumType", "w:titlePg"):
        for e in section._sectPr.findall(qn(tag)):
            section._sectPr.remove(e)

secs = list(doc.sections)
assert len(secs) == 4, len(secs)
cover_out, cover_in, front, chap = secs
for s in secs:
    clean(s)
for s in (cover_out, cover_in):
    sect_setup(s)
    page_border(s)
sect_setup(front); sect_setup(chap)
page_numbers(front, "lowerRoman", 1)
page_numbers(chap, "decimal", 1)
empty_footer(cover_out)
empty_footer(cover_in)
for s in (front, chap):
    footer_number(s)
for s in secs:
    s.header.is_linked_to_previous = False

doc.core_properties.title = "Báo cáo tốt nghiệp – " + TITLE.capitalize()
doc.core_properties.author = "Lê Đức Tiến"
doc.save(OUT)
print("saved", OUT)

