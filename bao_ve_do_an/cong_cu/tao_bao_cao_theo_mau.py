# -*- coding: utf-8 -*-
"""Dựng báo cáo tốt nghiệp HeatWatch theo mẫu của Trường ĐH Thủ Dầu Một (bìa -> hết Chương 2)."""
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
LINE = 304             # giãn dòng của mẫu (1,27 lines)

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
style_font(normal, 14)
para_fmt(normal.paragraph_format, after=73, first=556, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
# ngôn ngữ tiếng Việt cho chính tả
lang = OxmlElement("w:lang"); lang.set(qn("w:val"), "vi-VN"); normal.element.get_or_add_rPr().append(lang)

def heading_style(name, outline, left, after, align, size=14):
    st = styles[name]
    style_font(st, size, bold=True)
    para_fmt(st.paragraph_format, before=0, after=after, line=LINE, first=0, left=left, align=align, keep=True)
    ppr = st.element.get_or_add_pPr()
    ol = ppr.find(qn("w:outlineLvl"))
    if ol is None:
        ol = OxmlElement("w:outlineLvl"); ppr.append(ol)
    ol.set(qn("w:val"), str(outline))
    return st

H1 = heading_style("Heading 1", 0, 0, 259, WD_ALIGN_PARAGRAPH.CENTER)   # CHƯƠNG / LỜI CAM ĐOAN ...
H2 = heading_style("Heading 2", 1, 370, 122, WD_ALIGN_PARAGRAPH.LEFT)   # 1.1. ...
H3 = heading_style("Heading 3", 2, 907, 122, WD_ALIGN_PARAGRAPH.LEFT)   # 1.1.1. ...

def toc_style(name, left):
    st = styles.add_style(name, 1) if name not in [s.name for s in styles] else styles[name]
    st.base_style = normal
    style_font(st, 14, bold=True)
    para_fmt(st.paragraph_format, after=120, line=LINE, first=0, left=left, align=WD_ALIGN_PARAGRAPH.LEFT)
    tabs = st.paragraph_format.tab_stops
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    tabs.add_tab_stop(Twips(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    return st

for nm, lf in (("toc 1", 0), ("toc 2", 284), ("toc 3", 567)):
    toc_style(nm, lf)
tof = toc_style("table of figures", 0)
tof.font.bold = False

cap = styles.add_style("Chu thich bang", 1)   # chú thích bảng (trên bảng)
cap.base_style = normal
style_font(cap, 13, italic=True)
para_fmt(cap.paragraph_format, before=60, after=0, line=240, first=0, left=567, align=WD_ALIGN_PARAGRAPH.LEFT, keep=True)

cap_h = styles.add_style("Chu thich hinh", 1)  # chú thích hình (dưới hình)
cap_h.base_style = normal
style_font(cap_h, 14, italic=True)
para_fmt(cap_h.paragraph_format, before=40, after=160, line=264, first=0, align=WD_ALIGN_PARAGRAPH.CENTER)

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

DASH = add_bullet(90, "-", 1134, 425)        # mục tiêu: "-" như mẫu
MINUS = add_bullet(91, "−", 851, 284)   # phương pháp: "−" như mẫu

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

def item(text, num=DASH, after=1):
    p = P(text, after=after)
    p.paragraph_format.left_indent = Twips(1134)
    p.paragraph_format.first_line_indent = Twips(-425)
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
    return P("- " + text, keep=True)

def page_break():
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0)
    p.add_run().add_break(WD_BREAK.PAGE)

def H(text, level=1):
    return doc.add_paragraph(text, style={1: "Heading 1", 2: "Heading 2", 3: "Heading 3"}[level])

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
    pf.space_after = Twips(40); pf.space_before = Twips(40); pf.line_spacing = 1.1
    pf.alignment = align
    run(p, text, bold=bold, size=size, italic=italic)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), fill)
    tcpr.append(sh)

def table(headers, rows, widths, header_fill=None, center_cols=(), header_center=False, row_h=None, size=14):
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
    order_tblpr(t)
    return t

def table_caption(num_in_chapter, chapter, text, restart=False):
    p = doc.add_paragraph(style="Chu thich bang")
    run(p, f"Bảng {chapter}.", bold=True)
    field(p, "SEQ Bảng \\* ARABIC" + (" \\r 1" if restart else ""), str(num_in_chapter), bold=True)
    run(p, ": ", bold=True)
    run(p, text)
    return p

ROOT = Path(__file__).resolve().parents[2]
ANH = ROOT / "bao_ve_do_an" / "anh"

FIG_NO = {}

def figure(path, width_cm, chapter, text, restart=False):
    """Hình căn giữa, chú thích dưới hình như mẫu: 'Hình 2.1:' đậm nghiêng, phần còn lại nghiêng."""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER; pf.first_line_indent = Twips(0)
    pf.space_before = Twips(80); pf.space_after = Twips(0); pf.line_spacing = 1.0; pf.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    c = doc.add_paragraph(style="Chu thich hinh")
    run(c, f"Hình {chapter}.", bold=True)
    FIG_NO[chapter] = 1 if restart else FIG_NO.get(chapter, 0) + 1
    field(c, "SEQ Hình \\* ARABIC" + (" \\r 1" if restart else ""), str(FIG_NO[chapter]), bold=True)
    run(c, ": ", bold=True)
    run(c, text)
    return c

def after_table():
    p = doc.add_paragraph(); p.paragraph_format.space_after = Twips(0); p.paragraph_format.line_spacing = 0.6
    return p

# ---------------------------------------------------------------- sections
def sect_setup(section, top=1134, bottom=1134, left=1985, right=1134, footer=503, header=720):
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
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "thickThinSmallGap"); b.set(qn("w:sz"), "24")
        b.set(qn("w:space"), {"top": "14", "bottom": "4", "left": "12", "right": "12"}[side])
        b.set(qn("w:color"), "1F4E79")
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
INFO = [("Sinh viên thực hiện", "Lê Đức Tiến"), ("Lớp", "D22CNTT03"), ("Khoá", "2022 – 2027"),
        ("Ngành", "Công nghệ thông tin"), ("Giảng viên hướng dẫn", "ThS. Trần Nhật Nam")]

def cover():
    c = dict(first=0, line=240, after=0)
    P("TRƯỜNG ĐẠI HỌC THỦ DẦU MỘT", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16, before=0, **c)
    P("VIỆN CÔNG NGHỆ SỐ", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16, before=60, **c)
    P("***********", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14, before=40, raw=True, **c)
    p = P(align=WD_ALIGN_PARAGRAPH.CENTER, before=700, **c)
    p.add_run().add_picture(LOGO, width=Cm(8.0))
    P("BÁO CÁO TỐT NGHIỆP", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=22, before=300, **c)
    P("ĐỀ TÀI:", align=WD_ALIGN_PARAGRAPH.LEFT, left=284, bold=True, size=14, before=1500, **c)
    P(TITLE, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=15, before=160, line=300, first=0, after=0)
    for i, (k, v) in enumerate(INFO):
        P(f"{k}: {v}", align=WD_ALIGN_PARAGRAPH.LEFT, left=2835, bold=True, size=14,
          before=1200 if i == 0 else 90, **c)
    P("Thành phố Hồ Chí Minh, tháng 12 năm 2026", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14,
      before=2500, **c)

cover()

# bìa trong (giống bìa ngoài, đánh số i)
doc.add_section(WD_SECTION.NEW_PAGE)
cover()

# ================================================================ TRANG CHÈN BẢN SCAN
doc.add_section(WD_SECTION.NEW_PAGE)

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
    p = fp(doc, code, italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, left=TEXT_W - 2100, after=120)
    pbdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "dashed"); e.set(qn("w:sz"), "6")
        e.set(qn("w:space"), "1"); e.set(qn("w:color"), "000000"); pbdr.append(e)
    ppr = p._p.get_or_add_pPr()
    anchor = ppr.find(qn("w:spacing"))
    (anchor.addprevious(pbdr) if anchor is not None else ppr.append(pbdr))
    # khối quốc hiệu
    t = doc.add_table(rows=1, cols=2); no_borders(t); t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_widths(t, [4500, TEXT_W - 4500])
    l, r = t.rows[0].cells
    fp(l, "TRƯỜNG ĐẠI HỌC THỦ DẦU MỘT", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, first_par=True, after=0)
    fp(l, "VIỆN CÔNG NGHỆ SỐ", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    fp(l, "CHƯƠNG TRÌNH: CÔNG NGHỆ THÔNG TIN", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, after=0,
       underline=True)
    fp(r, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", bold=True, size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, first_par=True,
       after=0)
    fp(r, "Độc lập - Tự do - Hạnh phúc", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, underline=True)

def checkbox(label):
    p = fp(doc, "", size=13, left=0, after=0)
    run(p, label, size=13)
    p.paragraph_format.tab_stops.add_tab_stop(Twips(3600))
    run(p, "\t\u2610", size=15)
    return p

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
fp(doc, "PHIẾU THEO DÕI TIẾN ĐỘ", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, before=300, after=0)
fp(doc, "THỰC HIỆN BÁO CÁO TỐT NGHIỆP", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, after=200)
p = fp(doc, f"1. Họ tên sinh viên: {STUDENT}")
p.paragraph_format.tab_stops.add_tab_stop(Twips(5000))
run(p, f"\tMSSV: {MSSV}", size=13)
p = fp(doc, f"    Lớp: {CLASS}")
p.paragraph_format.tab_stops.add_tab_stop(Twips(5000))
run(p, "\tĐiện thoại: ..............................", size=13)
dots(fp(doc, "    Email: "))
fp(doc, f"2. Tên đề tài: {TOPIC}", after=120)

WEEKS = [
    ("1", "Phân tích yêu cầu, xác định tác nhân và chức năng hệ thống; viết Chương 1: lý do chọn đề tài, mục tiêu, "
          "phạm vi, đối tượng, phương pháp nghiên cứu; thiết kế sơ đồ khối trạm đo."),
    ("2", "Lắp ráp và lập trình trạm đo ESP32 (SHT31, GPS, cảm biến mưa, bụi, OLED, 4G A7680C); gửi dữ liệu qua "
          "MQTT; xây dựng máy chủ Flask và cơ sở dữ liệu MySQL."),
    ("3", "Thu thập dữ liệu, huấn luyện và tinh chỉnh mô hình LSTM dự báo chỉ số nóng bức 5 giờ tới; đánh giá "
          "MAE, RMSE, R² so với phương pháp Persistence."),
    ("4", "Xây dựng website công khai, trang quản trị và ứng dụng Flutter; cảnh báo Telegram; viết Chương 2 "
          "Công nghệ sử dụng và Chương 3 Phân tích, thiết kế hệ thống."),
    ("5", "Tích hợp tìm đường tránh nóng (Valhalla) và trợ lý giọng nói; kiểm thử, sửa lỗi; viết Chương 4 Cài đặt "
          "chương trình, Chương 5 Kết luận và kiến nghị."),
    ("6", "Hoàn thiện báo cáo theo góp ý của giảng viên hướng dẫn (nội dung, hình, bảng, định dạng); chuẩn bị slide "
          "và kịch bản demo; đóng gói mã nguồn, bản build và nộp sản phẩm."),
]
W = [900, 1900, 4087, 1900]
t = doc.add_table(rows=1, cols=4); t.style = doc.styles["Table Grid"]; t.alignment = WD_TABLE_ALIGNMENT.CENTER
set_widths(t, W)
for i, h_ in enumerate(["Tuần thứ", "Ngày", "Kế hoạch thực hiện", "Nhận xét của CBHD\n(Ký tên)"]):
    c = t.rows[0].cells[i]; c.width = Twips(W[i])
    lines = h_.split("\n")
    cell_text(c, lines[0], bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=13)
    for extra in lines[1:]:
        fp(c, extra, italic=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, after=40)
def week_row(n, plan):
    cells = t.add_row().cells
    cell_text(cells[0], n, align=WD_ALIGN_PARAGRAPH.CENTER, size=13)
    cell_text(cells[1], "..../..../2026 -\n..../..../2026".split("\n")[0], align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
    fp(cells[1], "..../..../2026", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, after=40)
    cell_text(cells[2], plan, size=13, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    cell_text(cells[3], "", size=13)
    for i, c in enumerate(cells): c.width = Twips(W[i])
for n, plan in WEEKS[:3]:
    week_row(n, plan)
mid = t.add_row().cells
m = mid[0].merge(mid[3])
cell_text(m, "Kiểm tra ngày: ..../..../2026", size=13)
fp(m, "Đánh giá mức độ công việc hoàn thành:", size=13, after=40)
p = fp(m, "Được tiếp tục: \u2610", size=13, after=40)
p.paragraph_format.tab_stops.add_tab_stop(Twips(4500))
run(p, "\tKhông tiếp tục: \u2610", size=13)
for n, plan in WEEKS[3:]:
    week_row(n, plan)
for row in t.rows[1:]:
    row.height = Twips(1100)

t = doc.add_table(rows=1, cols=2); no_borders(t); t.alignment = WD_TABLE_ALIGNMENT.CENTER
set_widths(t, [3900, TEXT_W - 3900])
l, r = t.rows[0].cells
fp(l, "Ý kiến của giảng viên hướng dẫn", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, first_par=True, before=200,
   after=0)
fp(l, "(Ký và ghi rõ họ tên)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=1300)
fp(l, GVHD, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
fp(r, "TP. Hồ Chí Minh, ngày .... tháng .... năm 2026", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
   first_par=True, before=200, after=0, size=12.5)
fp(r, "Sinh viên thực hiện", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
fp(r, "(Ký và ghi rõ họ tên)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=1300)
fp(r, STUDENT, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

# ================================================================ LỜI CAM ĐOAN
page_break()
H("LỜI CAM ĐOAN")
body("Tôi, Lê Đức Tiến, sinh viên lớp D22CNTT03, chuyên ngành Công nghệ Thông tin, Viện Công nghệ số, "
     "Trường Đại học Thủ Dầu Một, xin cam đoan rằng đồ án tốt nghiệp với đề tài “Xây dựng hệ thống dự báo "
     "chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT” là kết quả nghiên cứu và phát triển độc lập của tôi, "
     "dưới sự hướng dẫn tận tình của thầy ThS. Trần Nhật Nam.")
body("Toàn bộ nội dung, dữ liệu, mã nguồn và kết quả nghiên cứu trình bày trong đồ án này đều là trung thực và "
     "chưa từng được công bố hoặc sử dụng để phục vụ cho bất kỳ mục đích nào khác. Những số liệu được tạo bằng "
     "mô phỏng đều được ghi rõ là dữ liệu mô phỏng. Trong quá trình thực hiện, tôi đã tuân thủ nghiêm túc các quy "
     "định về đạo đức học thuật, trích dẫn đầy đủ và chính xác tất cả các nguồn tài liệu tham khảo.")
body("Tôi xin hoàn toàn chịu trách nhiệm về tính chính xác, tính độc đáo và tính trung thực của đồ án này. Nếu "
     "phát hiện bất kỳ hành vi vi phạm đạo đức học thuật nào, tôi xin sẵn sàng đối mặt với các hình thức kỷ luật "
     "theo quy định của nhà trường.")
P("Thành phố Hồ Chí Minh, ngày ..... tháng 12 năm 2026", align=WD_ALIGN_PARAGRAPH.RIGHT, first=0, after=129, before=60)
P("Người thực hiện", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=4253)
P("(Ký tên và ghi rõ họ tên)", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=4253)
P("", first=0); P("", first=0)
P("Lê Đức Tiến", align=WD_ALIGN_PARAGRAPH.CENTER, first=0, left=4253, after=600)

# ================================================================ LỜI CẢM ƠN
H("LỜI CẢM ƠN")
body("Kính thưa thầy ThS. Trần Nhật Nam và quý thầy cô Viện Công nghệ số.")
body("Trước hết, em xin bày tỏ lòng biết ơn sâu sắc và chân thành đến ThS. Trần Nhật Nam – giảng viên hướng dẫn "
     "báo cáo tốt nghiệp, người đã tận tình chỉ bảo, định hướng bài toán thực tiễn và đồng hành cùng em trong suốt "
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
     "báo 5 giờ tới từ chuỗi 12 giờ gần nhất. Trên tập kiểm thử gồm 1.065 điểm dự báo của bộ dữ liệu mô phỏng khu "
     "vực Phú Hòa, mô hình LSTM sau tinh chỉnh đạt MAE = 1,90 °C, RMSE = 2,52 °C, R² = 0,61, tốt hơn mô hình chưa "
     "tinh chỉnh (MAE = 2,69 °C) và phương pháp giữ nguyên giá trị cuối (MAE = 2,82 °C).")
body("Người dùng tương tác qua website công khai, trang quản trị và ứng dụng Flutter (Android, Web) với các chức "
     "năng: xem số đo và dự báo trên bản đồ, nhận cảnh báo qua Telegram và thông báo trên điện thoại, tìm đường "
     "tránh nóng và hỏi đáp bằng trợ lý giọng nói tiếng Việt.")
body("Báo cáo được trình bày thành 5 chương chính:", first=0, left=562)
for t in ("Chương 1: Tổng quan đề tài", "Chương 2: Công nghệ sử dụng", "Chương 3: Phân tích và thiết kế hệ thống",
          "Chương 4: Cài đặt chương trình", "Chương 5: Kết luận và kiến nghị"):
    P(t, first=0, left=562)

# ================================================================ MỤC LỤC
page_break()
H("MỤC LỤC")
p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Twips(0)
field(p, 'TOC \\o "1-3" \\h \\z \\u', "Nhấn chuột phải, chọn Update Field để cập nhật mục lục.")

# ================================================================ DANH MỤC THUẬT NGỮ VIẾT TẮT
H("DANH MỤC THUẬT NGỮ VIẾT TẮT").paragraph_format.space_before = Twips(240)
ABBR = [
    ("AI", "Trí tuệ nhân tạo"), ("API", "Giao diện lập trình ứng dụng"), ("APK", "Tệp cài đặt ứng dụng Android"),
    ("CSDL", "Cơ sở dữ liệu"), ("GPS", "Hệ thống định vị toàn cầu"), ("HI", "Chỉ số nóng bức (Heat Index)"),
    ("IoT", "Internet vạn vật"), ("LLM", "Mô hình ngôn ngữ lớn"), ("LSTM", "Mạng bộ nhớ dài – ngắn hạn"),
    ("LTE", "Mạng di động thế hệ thứ tư (4G)"), ("MAE", "Sai số tuyệt đối trung bình"),
    ("MQTT", "Giao thức truyền tin cho thiết bị IoT"), ("NOAA", "Cơ quan Khí quyển và Đại dương Quốc gia Hoa Kỳ"),
    ("NWS", "Cơ quan Thời tiết Quốc gia Hoa Kỳ"), ("OLED", "Màn hình điốt phát quang hữu cơ"),
    ("R²", "Hệ số xác định"), ("RH", "Độ ẩm tương đối"), ("RMSE", "Căn bậc hai sai số bình phương trung bình"),
    ("TTS", "Chuyển văn bản thành giọng nói"), ("UI", "Giao diện người dùng"),
]
ABBR += [("ADC", "Bộ chuyển đổi tương tự – số"), ("I²C", "Chuẩn giao tiếp nối tiếp hai dây"),
         ("IDE", "Môi trường phát triển tích hợp"), ("JSON", "Định dạng dữ liệu văn bản dạng khóa – giá trị"),
         ("OSM", "Bản đồ mở OpenStreetMap"), ("REST", "Kiểu kiến trúc giao diện web dựa trên HTTP"),
         ("STT", "Chuyển giọng nói thành văn bản"), ("UART", "Bộ truyền nhận nối tiếp không đồng bộ")]
ABBR += [("ERD", "Sơ đồ thực thể – liên kết"), ("SMTP", "Giao thức gửi thư điện tử"),
         ("UC", "Ca sử dụng (use case)"), ("UML", "Ngôn ngữ mô hình hóa thống nhất")]
ABBR += [("APN", "Tên điểm truy cập mạng di động"), ("CSV", "Tệp dữ liệu dạng bảng phân tách bằng dấu phẩy"),
         ("SDK", "Bộ công cụ phát triển phần mềm"), ("SSE", "Luồng sự kiện gửi từ máy chủ")]
ABBR.sort(key=lambda x: x[0].upper())
table(["STT", "Viết tắt", "Giải nghĩa đầy đủ (tiếng Việt)"],
      [[str(i + 1), a, b] for i, (a, b) in enumerate(ABBR)],
      [1000, 1900, TEXT_W - 2900], header_fill="DEEAF6", center_cols=(0, 1, 2), header_center=True, row_h=520)

# ================================================================ DANH MỤC BẢNG / HÌNH
h = H("DANH MỤC BẢNG"); h.paragraph_format.space_before = Twips(360)
p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Twips(0)
field(p, 'TOC \\h \\z \\c "Bảng"', "Nhấn chuột phải, chọn Update Field để cập nhật danh mục bảng.")
h = H("DANH MỤC HÌNH"); h.paragraph_format.space_before = Twips(360)
p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Twips(0)
field(p, 'TOC \\h \\z \\c "Hình"', "Nhấn chuột phải, chọn Update Field để cập nhật danh mục hình.")

# ================================================================ CHƯƠNG 1
doc.add_section(WD_SECTION.NEW_PAGE)

H("CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI")
body("Trong chương này sẽ trình bày một cái nhìn tổng quan về vấn đề nghiên cứu, bao gồm tên đề tài, lý do chọn "
     "đề tài nghiên cứu, mục tiêu nghiên cứu, phương pháp, phạm vi của nghiên cứu và đối tượng mà đề tài hướng đến. "
     "Phần này sẽ xác định rõ vị trí của đề tài trong bối cảnh nắng nóng đô thị và xu hướng ứng dụng IoT, trí tuệ "
     "nhân tạo vào cảnh báo sức khỏe cộng đồng hiện nay.")

H("1.1. Tên đề tài", 2)
indented("Xây dựng hệ thống dự báo chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT.")

H("1.2. Lý do chọn đề tài", 2)
body("Hiện nay, thời tiết nắng nóng kéo dài kết hợp độ ẩm không khí cao là tình trạng thường gặp tại các đô thị phía "
     "Nam, đặc biệt ở những khu vực đông dân cư và tập trung nhiều khu công nghiệp như phường Thủ Dầu Một, Thành phố "
     "Hồ Chí Minh (trước ngày 01/7/2025 thuộc tỉnh Bình Dương). Khi độ ẩm cao, mồ hôi khó bay hơi nên cơ thể khó tự "
     "làm mát, làm tăng nguy cơ say nắng, kiệt sức do nóng và mất nước, nhất là đối với người đi xe máy, người lao "
     "động ngoài trời, học sinh và sinh viên phải di chuyển vào buổi trưa [1].")
body("Vì vậy, nếu chỉ dựa vào nhiệt độ không khí thì chưa phản ánh đúng mức nóng mà con người cảm nhận. Chỉ số nóng "
     "bức (Heat Index) được Cơ quan Thời tiết Quốc gia Hoa Kỳ (NWS) thuộc NOAA dùng để ước tính mức nóng cơ thể cảm "
     "nhận từ nhiệt độ và độ ẩm tương đối. NWS chia chỉ số này thành bốn mức: Thận trọng (80–90 °F, khoảng 27–32 °C), "
     "Rất thận trọng (90–103 °F, khoảng 32–39 °C), Nguy hiểm (103–124 °F, khoảng 39–51 °C) và Cực kỳ nguy hiểm (từ "
     "125 °F, khoảng 52 °C trở lên) [2].")
body("Dựa trên bảng phân loại này, hệ thống của đề tài dùng thang 5 mức: dưới 27 °C là An toàn; từ 27 °C đến 32 °C là "
     "Thận trọng; từ 32 °C đến 41 °C là Rất thận trọng; từ 41 °C đến 54 °C là Nguy hiểm và từ 54 °C trở lên là Cực kỳ "
     "nguy hiểm. Hai mốc Nguy hiểm và Cực kỳ nguy hiểm của hệ thống cao hơn mốc hiện hành của NWS khoảng 2 °C. Bảng 1.1 "
     "cho thấy với cùng một nhiệt độ, độ ẩm càng cao thì chỉ số nóng bức càng tăng mạnh; chẳng hạn ở 34 °C và độ ẩm "
     "60%, chỉ số nóng bức đã vượt 41 °C, tức mức Nguy hiểm theo thang của hệ thống.")
table_caption(1, 1, "Chỉ số nóng bức (°C) theo nhiệt độ và độ ẩm tương đối", restart=True)
table(["Nhiệt độ", "RH 50%", "RH 60%", "RH 70%", "RH 80%", "Mức cao nhất"],
      [["30 °C", "31,0", "32,8", "35,0", "37,7", "Rất thận trọng"],
       ["32 °C", "34,4", "37,1", "40,4", "44,4", "Nguy hiểm"],
       ["34 °C", "38,4", "42,2", "46,8", "52,2", "Nguy hiểm"],
       ["36 °C", "43,1", "48,1", "54,2", "61,2", "Cực kỳ nguy hiểm"]],
      [1300, 1200, 1200, 1200, 1200, TEXT_W - 6100], center_cols=(0, 1, 2, 3, 4, 5), header_center=True, size=13)
after_table()
body("Tuy nhiên, các ứng dụng thời tiết phổ biến hiện nay thường chỉ cung cấp một giá trị đại diện cho cả quận hoặc "
     "cả thành phố, chưa phản ánh điều kiện tại từng tuyến đường, nút giao thông hay khu công nghiệp. Thông tin dự báo "
     "cũng ít khi gắn với mức nguy cơ cụ thể để người dân biết trong vài giờ tới có nên ra ngoài hay không. Bên cạnh "
     "đó, các ứng dụng bản đồ dẫn đường chủ yếu tối ưu theo quãng đường ngắn nhất hoặc thời gian nhanh nhất mà chưa "
     "xét đến mức nóng bức dọc tuyến đi.")
body("Trong bối cảnh chuyển đổi số, các thiết bị IoT giá thành thấp như vi điều khiển ESP32, cảm biến môi trường và "
     "mô-đun 4G ngày càng phổ biến, cùng với đó các mô hình học sâu cho dữ liệu chuỗi thời gian như LSTM [3] đã chứng tỏ "
     "hiệu quả trong bài toán dự báo ngắn hạn. Đây là điều kiện thuận lợi để xây dựng một hệ thống đo tại chỗ, dự báo "
     "và cảnh báo nóng bức với chi phí phù hợp. Bảng 1.2 so sánh hướng tiếp cận của đề tài (hệ thống HeatWatch) với các nhóm công cụ "
     "người dùng đang sử dụng.")
table_caption(2, 1, "So sánh hệ thống HeatWatch với các giải pháp hiện có")
table(["Tiêu chí", "Ứng dụng thời tiết phổ thông", "Hệ thống quan trắc IoT cơ bản", "HeatWatch"],
      [["Nguồn dữ liệu", "Trạm khí tượng, mô hình dự báo theo vùng", "Cảm biến tại chỗ, thường dùng Wi-Fi",
        "Trạm ESP32 tại chỗ, truyền 4G, có GPS"],
       ["Mức nguy cơ", "Hiển thị nhiệt độ, độ ẩm riêng rẽ", "Ngưỡng tự đặt", "Chỉ số nóng bức 5 mức dựa trên NOAA/NWS"],
       ["Dự báo ngắn hạn", "Dự báo chung theo vùng", "Thường không có", "LSTM dự báo 5 giờ tới"],
       ["Tìm đường tránh nóng", "Không có", "Không có", "So sánh tuyến đường theo mức nóng bức"],
       ["Kênh tương tác", "Ứng dụng di động", "Trang theo dõi trên web",
        "Website, ứng dụng Flutter, Telegram, trợ lý giọng nói"]],
      [1900, 2250, 2250, TEXT_W - 6400], center_cols=(), header_center=True, size=13)
after_table()
body("Xuất phát từ những yêu cầu thực tiễn nêu trên, đề tài “Xây dựng hệ thống dự báo chỉ số nóng bức bằng phương "
     "pháp học sâu kết hợp IoT” được lựa chọn nhằm nghiên cứu, thiết kế và phát triển một hệ thống giúp người dân "
     "biết trước mức nóng bức trong vài giờ tới, nhận cảnh báo khi vượt ngưỡng nguy hiểm và chọn được tuyến đường "
     "di chuyển an toàn hơn, góp phần giảm tác động của nắng nóng đến sức khỏe cộng đồng.")

H("1.3. Mục tiêu đề tài", 2)
body("Đề tài “Xây dựng hệ thống dự báo chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT” nhằm phát triển hệ "
     "thống HeatWatch khép kín từ trạm đo đến người dùng cuối: thu thập số đo tại chỗ, tính và dự báo chỉ số nóng "
     "bức, cảnh báo và hỗ trợ người dân ra quyết định di chuyển. Các mục tiêu cụ thể được chia thành ba nhóm:")
item("Mục tiêu cốt lõi (Nghiệp vụ chính): Thiết kế trạm đo dùng vi điều khiển ESP32 với cảm biến nhiệt độ – độ ẩm "
     "SHT31, mô-đun định vị GPS ATGM336H, cảm biến mưa, cảm biến bụi GP2Y1010AU0F và màn hình OLED, gửi số đo mỗi "
     "10 giây qua mạng 4G LTE (mô-đun SIMCom A7680C) bằng giao thức MQTT; xây dựng máy chủ lưu trữ dữ liệu, tính chỉ "
     "số nóng bức, phân loại theo thang 5 mức dựa trên NOAA/NWS và dự báo chỉ số nóng bức 5 giờ tới bằng mô hình LSTM "
     "từ chuỗi 12 giờ gần nhất.")
item("Mục tiêu hỗ trợ: Xây dựng website công khai và trang quản trị để quản lý trạm đo, người dùng và theo dõi mô "
     "hình; xây dựng ứng dụng đa nền tảng Flutter (Android và Web) có đăng ký, đăng nhập bằng email hoặc tài khoản Google; gửi cảnh báo qua "
     "Telegram khi chỉ số nóng bức vượt ngưỡng Nguy hiểm và hiển thị thông báo trên điện thoại.")
item("Mục tiêu mở rộng và thử nghiệm: Tìm đường tránh nóng bằng cách so sánh các tuyến đường do bộ định tuyến "
     "Valhalla gợi ý theo mức nóng bức dọc tuyến, tính từ số đo của các trạm; thử nghiệm trợ lý giọng nói tiếng Việt "
     "dùng mô hình ngôn ngữ lớn để hỏi đáp về thời tiết, mức nóng bức và tìm đường. Trợ lý chỉ trả lời dựa trên số đo "
     "của hệ thống, không tự đưa ra số liệu.", after=73)

H("1.4. Phương pháp nghiên cứu", 2)
dash_line("Thu thập số liệu và khảo sát nghiệp vụ:")
body("Tìm hiểu thang chỉ số nóng bức của NOAA/NWS và công thức hồi quy Rothfusz [4] dùng để tính chỉ số nóng bức từ "
     "nhiệt độ và độ ẩm; phân tích nhu cầu theo dõi mức nóng, nhận cảnh báo và tìm đường của người đi đường, người "
     "lao động ngoài trời tại khu vực Phú Hòa, phường Thủ Dầu Một.")
body("Thu thập dữ liệu phục vụ hệ thống: số đo thực tế do trạm ESP32_01 gửi về máy chủ; dữ liệu thời tiết lịch sử "
     "theo giờ từ các nguồn mở (Open-Meteo [5], ERA5-Land [6]) dùng để huấn luyện và so sánh mô hình. Bộ dữ liệu khu vực Phú "
     "Hòa dùng để tinh chỉnh mô hình được tạo từ Open-Meteo kết hợp dao động mô phỏng, vì vậy được ghi rõ là dữ "
     "liệu mô phỏng trong toàn bộ báo cáo.")
dash_line("Phân tích và thiết kế hệ thống:")
body("Phân tích yêu cầu: Xác định các tác nhân (người dùng, quản trị viên, trạm đo), rút ra các yêu cầu chức năng và "
     "phi chức năng của hệ thống.")
body("Thiết kế kiến trúc: Tổ chức hệ thống thành bốn lớp tách biệt gồm lớp thiết bị đo, lớp truyền thông, lớp máy "
     "chủ – trí tuệ nhân tạo và lớp ứng dụng người dùng; mô hình hóa các luồng nghiệp vụ bằng sơ đồ use case, sơ "
     "đồ hoạt động và sơ đồ tuần tự.")
body("Thiết kế cơ sở dữ liệu: Xây dựng cơ sở dữ liệu quan hệ MySQL lưu số đo, thông tin trạm, tài khoản người dùng "
     "và kết nối nhận cảnh báo.")
dash_line("Lập trình và triển khai:")
body("Phần cứng: Lập trình firmware cho ESP32 bằng Arduino (C++) để đọc cảm biến, hiển thị lên màn hình OLED và gửi "
     "dữ liệu qua 4G.")
body("Máy chủ và mô hình: Sử dụng Python với Flask, MySQL và thư viện paho-mqtt để nhận dữ liệu; huấn luyện mô hình "
     "LSTM bằng TensorFlow/Keras.")
body("Ứng dụng: Xây dựng ứng dụng Flutter cho Android và Web; website công khai và trang quản trị được máy chủ Flask "
     "phục vụ.")
dash_line("Kiểm thử và đánh giá:")
body("Viết kiểm thử tự động cho máy chủ và ứng dụng Flutter; kiểm thử các luồng chức năng trên trình duyệt và chạy "
     "thử với trạm đo thật.")
body("Đánh giá mô hình dự báo bằng cách so sánh ba phương pháp: giữ nguyên giá trị cuối (Persistence), LSTM chưa "
     "tinh chỉnh và LSTM đã tinh chỉnh, theo các chỉ số MAE, RMSE, R² và tỷ lệ dự báo có sai số trong khoảng ±1 °C, "
     "±1,5 °C, ±2 °C ở từng mốc từ +1 giờ đến +5 giờ.")

H("1.5. Phạm vi nghiên cứu", 2)
label("Về mặt chức năng (Nghiệp vụ):")
body("Đề tài tập trung thiết kế và xây dựng các chức năng cốt lõi của một hệ thống giám sát và cảnh báo nóng bức, "
     "bao gồm:")
for t in ("Thu thập, lưu trữ và hiển thị số đo nhiệt độ, độ ẩm, chỉ số nóng bức, mưa và vị trí trạm theo thời gian thực.",
          "Phân loại mức nóng bức theo thang 5 mức dựa trên NOAA/NWS và gửi cảnh báo qua Telegram, thông báo trên điện thoại.",
          "Dự báo chỉ số nóng bức 5 giờ tới bằng mô hình LSTM.",
          "Tìm đường tránh nóng dựa trên số đo của các trạm.",
          "Trợ lý giọng nói tiếng Việt hỏi đáp về thời tiết và tìm đường.",
          "Quản trị trạm đo, tài khoản người dùng và theo dõi mô hình dự báo."):
    sub(t)
body("Đề tài không đi sâu vào dự báo thời tiết dài hạn, đo chất lượng không khí theo chuẩn (cảm biến bụi chưa được "
     "hiệu chuẩn nên số đo bụi chỉ mang tính tham khảo) hay triển khai mạng lưới trạm đo trên diện rộng.")
label("Về mặt không gian và dữ liệu:")
body("Hệ thống được thử nghiệm tại khu vực Phú Hòa cũ, phường Thủ Dầu Một, Thành phố Hồ Chí Minh, với một trạm đo "
     "phần cứng thực tế (ESP32_01) kết hợp tám trạm mô phỏng (ESP32_11 đến ESP32_18) phục vụ thử nghiệm bản đồ và "
     "chức năng tìm đường. Các trạm mô phỏng luôn được gắn nhãn “Trạm mô phỏng” trên mọi giao diện.")
body("Kết quả đánh giá mô hình trong báo cáo được đo trên dữ liệu mô phỏng; việc đánh giá trên số đo thật cần trạm "
     "ESP32_01 hoạt động liên tục trong thời gian đủ dài.")
label("Về mặt công nghệ:")
body("Tập trung vào thiết kế trạm đo IoT, xây dựng máy chủ Flask với cơ sở dữ liệu MySQL và mô hình LSTM, phát triển "
     "ứng dụng Flutter cho Android và Web. Ở giai đoạn phát triển, hệ thống sử dụng broker MQTT công cộng và chạy "
     "trên máy phát triển; phiên bản iOS chưa được xây dựng và thử nghiệm.")

H("1.6. Đối tượng nghiên cứu", 2)
label("Về quy trình và hệ thống:")
sub("Quy trình thu thập, truyền, xử lý dữ liệu vi khí hậu và cảnh báo theo thời gian thực trong hệ thống IoT.")
sub("Phương pháp tính chỉ số nóng bức, mô hình mạng nơ-ron LSTM dự báo chuỗi thời gian ngắn hạn và kỹ thuật học "
    "chuyển giao (Transfer Learning).")
label("Về người dùng (User Roles):")
sub("Người dùng: người dân, người tham gia giao thông, người lao động ngoài trời và sinh viên cần theo dõi mức nóng "
    "bức, nhận cảnh báo và tìm đường.")
sub("Quản trị viên: người quản lý trạm đo, tài khoản người dùng, theo dõi dữ liệu và mô hình dự báo.")
label("Về công nghệ:")
sub("Vi điều khiển ESP32, cảm biến SHT31, mô-đun GPS ATGM336H, mô-đun 4G SIMCom A7680C và giao thức MQTT.")
sub("Python Flask, MySQL, TensorFlow/Keras, Flutter, bộ định tuyến Valhalla và Telegram Bot API.")

# ================================================================ CHƯƠNG 2
page_break()
H("CHƯƠNG 2. CÔNG NGHỆ SỬ DỤNG")
body("Chương này trình bày các thiết bị, công nghệ và nền tảng được sử dụng để xây dựng hệ thống HeatWatch, gồm "
     "phần cứng trạm đo, truyền thông IoT, máy chủ và cơ sở dữ liệu, mô hình học sâu, ứng dụng đa nền tảng và các "
     "dịch vụ hỗ trợ như bản đồ, trợ lý giọng nói và cảnh báo qua Telegram.")

H("2.1. Vi điều khiển ESP32 và Arduino IDE", 2)
body("ESP32 là vi điều khiển của hãng Espressif, tích hợp bộ xử lý lõi kép, Wi-Fi, Bluetooth, bộ chuyển đổi tương tự – "
     "số (ADC) và nhiều cổng giao tiếp như I²C, UART, SPI [7]. Trong đề tài, bo mạch ESP32 DevKit là bộ xử lý trung tâm "
     "của trạm đo: đọc cảm biến mỗi 2 giây, tính chỉ số nóng bức để hiển thị trên màn hình OLED và điều khiển mô-đun "
     "4G gửi dữ liệu về máy chủ mỗi 10 giây. Nhờ có nhiều cổng UART phần cứng, ESP32 giao tiếp đồng thời với mô-đun "
     "4G (UART2) và mô-đun GPS (UART1) mà không phải chia sẻ đường truyền.")
body("Chương trình cho ESP32 (firmware) được viết bằng C++ trên Arduino IDE với gói hỗ trợ “ESP32 by Espressif "
     "Systems” và các thư viện Adafruit SHT31, Adafruit GFX, Adafruit SSD1306 và TinyGPSPlus. Việc kết nối MQTT dùng "
     "bộ lệnh AT có sẵn của mô-đun A7680C nên firmware không cần thêm thư viện MQTT hay thư viện mạng di động.")
figure(ANH / "chuong2" / "gt_esp32_arduino.png", 9.0, 2, "Giới thiệu vi điều khiển ESP32 và Arduino IDE", restart=True)

H("2.2. Cảm biến và linh kiện của trạm đo", 2)
body("Trạm đo được lắp ghép từ các mô-đun phổ biến, giá thành thấp và dễ thay thế. Bảng 2.1 tóm tắt chức năng và "
     "cách kết nối của từng linh kiện với ESP32; Hình 2.2 là ảnh các linh kiện chính.")
table_caption(1, 2, "Các linh kiện của trạm đo HeatWatch", restart=True)
table(["Linh kiện", "Chức năng trong trạm đo", "Kết nối với ESP32"], [
    ["ESP32 DevKit", "Xử lý trung tâm, đọc cảm biến, điều khiển truyền dữ liệu", "–"],
    ["SHT31", "Đo nhiệt độ và độ ẩm tương đối, đầu vào để tính chỉ số nóng bức", "I²C (GPIO21, GPIO22)"],
    ["GPS ATGM336H", "Xác định tọa độ của trạm đo", "UART1, 9600 baud"],
    ["SIMCom A7680C", "Kết nối mạng 4G LTE, gửi bản tin MQTT về máy chủ", "UART2, 115200 baud"],
    ["Cảm biến mưa LM393", "Phát hiện mưa qua ngõ ra số và ngõ ra tương tự", "GPIO25, GPIO34 (ADC)"],
    ["Sharp GP2Y1010AU0F", "Ước lượng nồng độ bụi (chưa hiệu chuẩn, chỉ để tham khảo)", "GPIO14, GPIO27 (ADC)"],
    ["OLED SSD1306", "Hiển thị số đo và trạng thái kết nối tại trạm", "I²C (địa chỉ 0x3C)"],
], [2300, 3987, 2500], center_cols=(), header_center=True, size=13)
after_table()
figure(ANH / "chuong2" / "h2_linh_kien.png", 14.5, 2, "Các linh kiện chính của trạm đo")
body("Cảm biến SHT31 của hãng Sensirion là cảm biến số đo đồng thời nhiệt độ và độ ẩm, có độ chính xác danh định "
     "±0,2 °C và ±2 %RH (giá trị điển hình) theo nhà sản xuất [8], phù hợp để tính chỉ số nóng bức. Mô-đun GPS cho biết vị trí trạm "
     "để hiển thị trên bản đồ và dùng trong chức năng tìm đường. Cảm biến mưa giúp hệ thống nhận biết khu vực đang "
     "mưa; cảm biến bụi hiện chưa được hiệu chuẩn với máy đo chuẩn nên số đo bụi chỉ được hiển thị để tham khảo và "
     "không dùng để cảnh báo.")

H("2.3. Mô-đun 4G SIMCom A7680C và giao thức MQTT", 2)
body("A7680C là mô-đun mạng di động 4G LTE Cat 1 của hãng SIMCom, giao tiếp với vi điều khiển bằng tập lệnh AT qua "
     "cổng UART. Dùng mạng di động thay cho Wi-Fi giúp trạm đo có thể đặt ở những nơi không có Wi-Fi như ven "
     "đường, ngã tư hay khu vực ngoài trời; trạm chỉ cần nguồn điện và thẻ SIM có dữ liệu di động.")
body("MQTT là giao thức truyền tin theo mô hình xuất bản/đăng ký (publish/subscribe), gói tin nhỏ, phù hợp với "
     "đường truyền không ổn định của thiết bị IoT [9]. Trạm đo đóng vai trò bên xuất bản (publisher), gửi bản tin dạng "
     "JSON lên chủ đề (topic) iot/heatindex/tien01/data của broker broker.emqx.io, cổng 1883, mỗi 10 giây. Máy "
     "chủ Flask dùng thư viện paho-mqtt đăng ký chủ đề này để nhận bản tin và lưu vào cơ sở dữ liệu (Hình 2.4). Ở "
     "giai đoạn phát triển, hệ thống dùng broker công cộng; máy chủ và firmware đã hỗ trợ cấu hình broker riêng có "
     "tài khoản và mã hóa TLS khi triển khai thực tế.")
figure(ANH / "chuong2" / "gt_mqtt.png", 7.5, 2, "Giới thiệu giao thức MQTT")
figure(ANH / "chuong2" / "h2_mqtt.png", 15.0, 2, "Mô hình truyền dữ liệu MQTT của hệ thống")

H("2.4. Ngôn ngữ Python và framework Flask", 2)
body("Python là ngôn ngữ lập trình bậc cao có cú pháp gọn và hệ sinh thái thư viện lớn cho xử lý dữ liệu và học máy. "
     "Flask là framework web nhỏ gọn của Python [10], cho phép xây dựng giao diện lập trình REST API và trang web với ít "
     "cấu hình. Trong đề tài, máy chủ Flask là trung tâm của hệ thống: nhận dữ liệu MQTT và lưu vào cơ sở dữ liệu; "
     "cung cấp REST API cho ứng dụng Flutter và website; chạy mô hình dự báo; tính tuyến đường tránh nóng; phục vụ "
     "trợ lý giọng nói; gửi cảnh báo Telegram; quản lý tài khoản người dùng và trang quản trị. Bảng 2.2 liệt kê các "
     "thư viện Python chính của máy chủ.")
figure(ANH / "chuong2" / "gt_python_flask.png", 12.0, 2, "Giới thiệu ngôn ngữ Python và framework Flask")
table_caption(2, 2, "Các thư viện Python chính của máy chủ")
table(["Thư viện", "Công dụng trong hệ thống"], [
    ["Flask, Flask-Cors", "Xây dựng REST API, website công khai và trang quản trị"],
    ["paho-mqtt", "Nhận bản tin MQTT từ các trạm đo"],
    ["PyMySQL", "Kết nối và truy vấn cơ sở dữ liệu MySQL"],
    ["TensorFlow (Keras)", "Huấn luyện và chạy mô hình LSTM dự báo chỉ số nóng bức"],
    ["NumPy, pandas, scikit-learn, joblib", "Xử lý dữ liệu, chuẩn hóa Min-Max và lưu bộ chuẩn hóa"],
    ["flask-sock, websockets, webrtcvad", "Nhận âm thanh qua WebSocket, phát hiện đoạn có tiếng nói và chuyển "
                                           "tiếp tới dịch vụ nhận dạng giọng nói"],
    ["edge-tts, piper-tts", "Đọc câu trả lời của trợ lý thành giọng nói tiếng Việt"],
], [3300, 5487], header_center=True, size=13)
after_table()

H("2.5. Hệ quản trị cơ sở dữ liệu MySQL", 2)
body("MySQL là hệ quản trị cơ sở dữ liệu quan hệ mã nguồn mở, phổ biến và ổn định, hỗ trợ tốt việc truy vấn dữ liệu "
     "theo khoảng thời gian. Hệ thống dùng MySQL 8.4 [11] (chạy trong bộ công cụ Laragon trên máy phát triển) với cơ sở "
     "dữ liệu iot_db, gồm các bảng: sensor_logs lưu số đo theo thời gian của từng trạm; devices lưu danh mục trạm và "
     "tọa độ; device_diagnostics lưu tình trạng linh kiện; user_accounts và user_sessions lưu tài khoản và phiên đăng "
     "nhập; user_notify_links lưu liên kết nhận cảnh báo qua Telegram; support_requests lưu yêu cầu hỗ trợ "
     "của người dùng. Thiết kế chi tiết các bảng được trình bày ở Chương 3.")
figure(ANH / "chuong2" / "gt_mysql.png", 6.5, 2, "Giới thiệu hệ quản trị cơ sở dữ liệu MySQL")

H("2.6. Thư viện TensorFlow/Keras và mạng LSTM", 2)
body("TensorFlow là thư viện học máy mã nguồn mở do Google phát triển; Keras là giao diện bậc cao đi kèm giúp định "
     "nghĩa và huấn luyện mạng nơ-ron ngắn gọn [12]. LSTM (Long Short-Term Memory) [3] là một biến thể của mạng nơ-ron hồi "
     "quy, dùng cổng quên, cổng vào và cổng ra để quyết định thông tin nào được giữ lại qua các bước thời gian. Nhờ "
     "đó, LSTM học được quy luật trong chuỗi số liệu theo giờ, chẳng hạn chỉ số nóng bức thường tăng dần từ sáng, đạt "
     "đỉnh vào đầu giờ chiều rồi giảm về đêm.")
figure(ANH / "chuong2" / "gt_tensorflow_keras.png", 8.0, 2, "Giới thiệu thư viện TensorFlow và Keras")
body("Mô hình của đề tài nhận chuỗi chỉ số nóng bức của 12 giờ gần nhất và dự báo đồng thời 5 giờ tới. Kiến trúc "
     "gồm hai lớp LSTM 64 và 32 đơn vị, mỗi lớp có Dropout 0,2 để giảm quá khớp, tiếp theo là lớp Dense 16 với hàm "
     "kích hoạt ReLU và lớp đầu ra Dense 5 (Hình 2.8). Mô hình được tiền huấn luyện trên 279.660 giờ dữ liệu khí tượng "
     "theo giờ từ nguồn mở rồi tinh chỉnh trên 1.080 giờ dữ liệu khu vực Phú Hòa theo kỹ thuật học chuyển giao "
     "(Transfer Learning). Cách chuẩn "
     "bị dữ liệu và kết quả đánh giá được trình bày ở các chương sau.")
figure(ANH / "chuong2" / "h2_lstm.png", 15.5, 2, "Kiến trúc mô hình LSTM dự báo chỉ số nóng bức")

H("2.7. Framework Flutter", 2)
body("Flutter là bộ công cụ phát triển giao diện mã nguồn mở của Google, dùng ngôn ngữ Dart và cho phép một mã nguồn "
     "chạy trên nhiều nền tảng [13]. Đề tài dùng Flutter để xây dựng ứng dụng Android (tệp APK) và ứng dụng Web từ cùng "
     "một mã nguồn; cả hai trao đổi dữ liệu với máy chủ Flask qua REST API (Hình 2.10). Người dùng có thể xem chỉ số "
     "nóng bức hiện tại và dự báo, bản đồ trạm đo, cảnh báo, tìm đường tránh nóng và hỏi đáp bằng trợ lý giọng nói.")
figure(ANH / "chuong2" / "gt_flutter.png", 8.0, 2, "Giới thiệu framework Flutter")
body("Các gói (package) chính gồm: flutter_map và latlong2 để hiển thị bản đồ; http để gọi REST API; workmanager và "
     "flutter_local_notifications để kiểm tra ngầm và hiện thông báo cảnh báo trên điện thoại; speech_to_text, "
     "vosk_flutter_fixed và record để thu và nhận dạng giọng nói; flutter_tts và audioplayers để đọc câu trả lời; "
     "flutter_secure_storage để lưu phiên đăng nhập an toàn trên thiết bị.")
figure(ANH / "chuong2" / "h2_flutter.png", 15.0, 2, "Một mã nguồn Flutter cho hai nền tảng Android và Web")

H("2.8. OpenStreetMap, Nominatim và bộ định tuyến Valhalla", 2)
body("OpenStreetMap (OSM) là dữ liệu bản đồ mở của thế giới do cộng đồng xây dựng [14]. Hệ thống dùng Nominatim – dịch vụ "
     "tìm kiếm địa điểm trên dữ liệu OSM – để chuyển tên địa điểm người dùng nhập thành tọa độ [15], và Valhalla – bộ định "
     "tuyến mã nguồn mở chạy trên dữ liệu OSM – để tính các phương án đường đi thực tế [16]. Máy chủ lấy nhiều phương án "
     "tuyến từ Valhalla, đối chiếu với số đo của các trạm gần tuyến để ưu tiên tuyến ít nóng hơn và tránh khu vực đang "
     "mưa, đồng thời trả về hướng dẫn rẽ bằng tiếng Việt. Nền bản đồ trên ứng dụng và website dùng ảnh vệ tinh Esri "
     "World Imagery (Hình 2.12).")
figure(ANH / "chuong2" / "gt_osm.png", 4.0, 2, "Giới thiệu bản đồ mở OpenStreetMap")
figure(ANH / "web_tim_duong_ban_do_cat.png", 14.0, 2,
       "Tuyến đường tránh nóng do Valhalla tính, hiển thị trên ảnh vệ tinh cùng các trạm đo")

H("2.9. Google Gemini API và công nghệ giọng nói", 2)
body("Gemini là họ mô hình ngôn ngữ lớn của Google, được truy cập qua Gemini API [17]. Trong hệ thống, Gemini (mặc định "
     "mô hình gemini-3.5-flash-lite, gói miễn phí) giúp trợ lý hiểu câu nói tự do của người dùng như hỏi thời tiết, "
     "hỏi mức nóng tại một địa điểm hay yêu cầu tìm đường. Mô hình chỉ đề xuất ý định; bộ quy tắc nghiệp vụ trên "
     "máy chủ kiểm tra lại trước khi thực hiện. Khi hết hạn mức hoặc mất mạng, trợ lý tự chuyển sang bộ hiểu lệnh "
     "tiếng Việt có sẵn. Trợ lý không gửi email, mật khẩu hay dữ liệu tài khoản lên Gemini.")
figure(ANH / "chuong2" / "gt_gemini.png", 5.5, 2, "Giới thiệu Google Gemini")
body("Để chuyển giọng nói thành chữ, ứng dụng Android dùng Vosk [18] chạy ngoại tuyến ngay trên điện thoại hoặc bộ nhận "
     "dạng giọng nói của thiết bị; khi cần, máy chủ chuyển tiếp âm thanh tới dịch vụ Gemini Live để nhận dạng. Để "
     "đọc câu trả lời, ứng dụng dùng flutter_tts với giọng của thiết bị; trên trình duyệt không có giọng tiếng Việt, "
     "máy chủ tạo giọng đọc bằng edge-tts hoặc Piper (Hình 2.14).")
figure(ANH / "chuong2" / "h2_tro_ly.png", 15.5, 2, "Luồng xử lý của trợ lý giọng nói")

H("2.10. Telegram Bot API", 2)
body("Telegram Bot API cho phép chương trình gửi và nhận tin nhắn với người dùng Telegram thông qua một bot [19]. Người "
     "dùng đăng nhập ứng dụng, bấm Kết nối Telegram; ứng dụng mở bot HeatWatch bằng đường liên kết chứa mã một lần "
     "(hiệu lực 10 phút), người dùng bấm Start là liên kết xong. Khi chỉ số nóng bức tại trạm đạt ngưỡng Nguy hiểm "
     "(mặc định từ 41 °C), máy chủ gửi tin nhắn cảnh báo kèm lời khuyên sức khỏe và hai nút Tắt cảnh báo 2 giờ, Mở app; "
     "cùng một mức chỉ gửi lại cho một người sau ít nhất 30 phút để tránh làm phiền, và khi trạm trở lại dưới ngưỡng "
     "thì bot báo đã hết nguy hiểm. Người dùng gửi lệnh /stop cho bot để ngừng nhận cảnh báo.")
figure(ANH / "chuong2" / "gt_telegram.png", 4.0, 2, "Giới thiệu Telegram Bot")

# ================================================================ CHƯƠNG 3
def spec_cell_para(cell, text, first, numbered, size=13):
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

def spec_table(code, title, rows, label_w=2150, size=13):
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
    TBL3[0] += 1
    table_caption(TBL3[0], 3, caption)
    spec_table(code, title, rows)
    after_table()

def H4(text):
    return H(text, 3)

def bullet(text):
    return item(text, num=MINUS)

def db_table(name, meaning, cols):
    TBL3[0] += 1
    table_caption(TBL3[0], 3, f"Bảng {name} ({meaning})")
    table(["Tên cột", "Kiểu dữ liệu", "Mô tả"], [list(c) for c in cols], [2700, 2000, TEXT_W - 4700],
          header_center=True, size=13)
    after_table()

page_break()
H("CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")
body("Chương này trình bày quá trình phân tích và thiết kế chi tiết của hệ thống HeatWatch, bao gồm việc xác định "
     "các yêu cầu chức năng và phi chức năng, xây dựng sơ đồ use case, đặc tả use case, sơ đồ hoạt động, sơ đồ tuần "
     "tự và thiết kế cơ sở dữ liệu. Các luồng xử lý, giới hạn và thông báo lỗi được mô tả đúng theo mã nguồn của "
     "máy chủ Flask, ứng dụng Flutter và firmware trạm đo.")

H("3.1. Phân tích yêu cầu", 2)
H4("3.1.1. Yêu cầu chức năng thiết yếu")
body("Hệ thống có bốn tác nhân: khách xem website công khai, người dùng ứng dụng, quản trị viên và trạm đo IoT. "
     "Bảng 3.1 tóm tắt chức năng chính của từng vai trò.")
table_caption(1, 3, "Bảng phân quyền của các vai trò", restart=True)
table(["Vai trò", "Chức năng chính"],
      [["Khách (website công khai)", "Xem chỉ số nóng bức hiện tại, bản đồ trạm đo, lịch sử, dự báo 5 giờ và danh "
        "sách cảnh báo; không cần đăng nhập"],
       ["Người dùng (ứng dụng Android, Web)", "Đăng ký, đăng nhập bằng email; xem thời tiết, dự báo, bản đồ; tìm "
        "đường tránh nóng và dẫn đường; hỏi trợ lý giọng nói; kết nối Telegram; quản lý tài khoản"],
       ["Quản trị viên", "Đăng nhập trang quản trị; quản lý thiết bị, người dùng, bot Telegram và yêu cầu hỗ trợ; "
        "xem lịch sử, xuất CSV; theo dõi mô hình dự báo"],
       ["Trạm đo IoT", "Đo nhiệt độ, độ ẩm, vị trí, mưa, bụi và gửi bản tin qua MQTT mỗi 10 giây"]],
      [2700, TEXT_W - 2700], header_center=True, size=13)
after_table()
label("Nhóm chức năng dành cho người dùng ứng dụng:")
bullet("Đăng ký tài khoản bằng họ tên, email và mật khẩu; xác minh email qua liên kết gửi về hộp thư.")
bullet("Đăng nhập, đăng xuất; lấy lại mật khẩu bằng liên kết đặt lại gửi về email.")
bullet("Xem thời tiết tại trạm gần nhất trong bán kính 3 km: nhiệt độ, độ ẩm, chỉ số nóng bức, mức cảnh báo, mưa "
       "tại trạm; xem dự báo chỉ số nóng bức 5 giờ tới.")
bullet("Xem bản đồ các trạm đo trên nền ảnh vệ tinh, chọn trạm để xem chi tiết và lịch sử.")
bullet("Xem cảnh báo theo đợt và nhận thông báo trên điện thoại khi trạm gần ở mức Rất thận trọng trở lên.")
bullet("Tìm đường tránh nóng: nhập điểm đến, so sánh tối đa 3 tuyến theo mức nóng bức và dẫn đường theo GPS.")
bullet("Hỏi trợ lý giọng nói tiếng Việt về thời tiết, mức nóng bức, nơi nóng nhất và tìm đường.")
bullet("Kết nối tài khoản với bot Telegram để nhận cảnh báo; đổi mật khẩu, xóa tài khoản.")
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
body("Tính chính xác và trung thực của dữ liệu: Chỉ số nóng bức tính theo công thức của NWS/NOAA; thang 5 mức được "
     "khai báo ở một nơi duy nhất và dùng chung cho máy chủ, website, ứng dụng, trợ lý và firmware. Dữ liệu trạm mô "
     "phỏng luôn được gắn nhãn; trợ lý không tự đưa ra số liệu khi không có trạm đo gần.")
body("Bảo mật: Mật khẩu chỉ lưu dạng băm; token phiên lưu dạng băm SHA-256 và hết hạn sau 30 ngày; hệ thống giới hạn "
     "số lần đăng nhập sai, số lần đăng ký và số lần xin đặt lại mật khẩu. Trang quản trị dùng phiên riêng kèm mã "
     "chống giả mạo yêu cầu (CSRF). Thông tin tài khoản không được gửi lên Gemini.")
body("Tính thời gian thực: Trạm gửi số đo mỗi 10 giây; website nhận cảnh báo mới qua luồng sự kiện từ máy chủ mà "
     "không cần tải lại trang; tin cảnh báo Telegram được gửi ngay sau khi bản tin vượt ngưỡng được lưu.")
body("Khả năng chịu lỗi: Khi Gemini hết hạn mức hoặc mất mạng, trợ lý tự chuyển sang bộ hiểu lệnh tiếng Việt có sẵn; "
     "khi không đủ 12 giờ dữ liệu liên tiếp, hệ thống báo rõ chưa đủ dữ liệu thay vì tự bù số liệu.")
body("Trải nghiệm người dùng và tính đa nền tảng: Một mã nguồn Flutter chạy trên Android và trình duyệt; giao diện "
     "tiếng Việt và tiếng Anh, chế độ sáng và tối; màu sắc theo 5 mức nóng bức giúp người dùng nhận biết nhanh.")

H("3.2. Thiết kế use case", 2)
H4("3.2.1. Sơ đồ use case tổng quát")
body("Hình 3.1 thể hiện các tác nhân và nhóm chức năng chính của hệ thống. Khách và người dùng cùng xem chỉ số nóng "
     "bức, bản đồ và cảnh báo; người dùng ứng dụng có thêm các chức năng cần tài khoản; quản trị viên làm việc trên "
     "trang quản trị; trạm đo IoT là tác nhân hệ thống gửi số đo lên máy chủ.")
figure(ANH / "chuong3" / "h3_uc_tong_quat.png", 15.5, 3, "Use case tổng quát hệ thống HeatWatch", restart=True)
H4("3.2.2. Sơ đồ use case người dùng ứng dụng")
figure(ANH / "chuong3" / "h3_uc_nguoi_dung.png", 15.5, 3, "Use case người dùng ứng dụng")
H4("3.2.3. Sơ đồ use case quản trị viên")
figure(ANH / "chuong3" / "h3_uc_quan_tri.png", 15.5, 3, "Use case quản trị viên")
H4("3.2.4. Sơ đồ use case trạm đo IoT")
figure(ANH / "chuong3" / "h3_uc_tram_do.png", 15.5, 3, "Use case trạm đo IoT và tác vụ tự động")

H("3.3. Đặc tả use case", 2)
H4("3.3.1. Đặc tả use case đăng ký tài khoản")
spec("UC-01", "Đăng ký tài khoản", "Bảng đặc tả use case đăng ký tài khoản", [
    ("Mô tả", "Cho phép người dùng tạo tài khoản bằng email để sử dụng ứng dụng HeatWatch."),
    ("Actor", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng mở màn hình Đăng ký, nhập họ tên, email, mật khẩu, nhập lại mật khẩu và đánh dấu đồng ý điều "
        "khoản.",
        "Ứng dụng kiểm tra định dạng ngay khi nhập và hiện dấu tích xanh khi hợp lệ.",
        "Người dùng bấm Đăng ký; ứng dụng gửi yêu cầu tới máy chủ.",
        "Máy chủ kiểm tra dữ liệu, lưu tài khoản vào bảng user_accounts với mật khẩu đã băm và vai trò user.",
        "Máy chủ gửi email chứa liên kết xác minh (hiệu lực 24 giờ).",
        "Ứng dụng báo đăng ký thành công và chuyển sang màn hình Đăng nhập."]),
    ("Luồng sự kiện phụ", (
        "Email đã được đăng ký: báo “Email này đã được đăng ký. Hãy đăng nhập.”.",
        "Mật khẩu dưới 8 ký tự, nhập lại không khớp hoặc chưa đồng ý điều khoản: báo lỗi tại ô tương ứng.",
        "Đăng ký quá 5 lần trong một giờ từ cùng địa chỉ IP: báo thử lại sau 1 giờ.")),
    ("Tiền điều kiện", "Thiết bị có kết nối mạng; email chưa được đăng ký."),
    ("Hậu điều kiện", "Tài khoản mới được tạo; email ở trạng thái chưa xác minh cho tới khi người dùng bấm liên "
                      "kết.")])

H4("3.3.2. Đặc tả use case đăng nhập")
spec("UC-02", "Đăng nhập", "Bảng đặc tả use case đăng nhập", [
    ("Mô tả", "Xác thực người dùng để vào ứng dụng."),
    ("Actor", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng nhập email và mật khẩu, bấm Đăng nhập.",
        "Máy chủ kiểm tra số lần đăng nhập sai theo email và theo địa chỉ IP.",
        "Máy chủ đối chiếu email và mật khẩu với bảng user_accounts.",
        "Thông tin đúng: máy chủ tạo token phiên hiệu lực 30 ngày, lưu bản băm vào bảng user_sessions.",
        "Ứng dụng lưu phiên vào bộ nhớ an toàn của thiết bị và chuyển tới màn hình chính."]),
    ("Luồng sự kiện phụ", (
        "Sai email hoặc mật khẩu: báo “Email hoặc mật khẩu không đúng.”.",
        "Sai quá 10 lần trong 15 phút: báo “Đăng nhập sai quá nhiều lần. Thử lại sau 15 phút.”.",
        "Tài khoản bị khóa: báo “Tài khoản đã bị khóa. Liên hệ quản trị viên.”.",
        "Tài khoản đang dùng mật khẩu tạm do quản trị viên đặt: bắt buộc đổi mật khẩu trước khi dùng tiếp.",
        "Người dùng bấm “Đăng nhập bằng Google”: ứng dụng lấy mã xác thực của Google, máy chủ xác minh mã với "
        "Google; email đã xác minh thì đăng nhập, chưa có tài khoản thì máy chủ tự tạo tài khoản mới.")),
    ("Tiền điều kiện", "Người dùng đã có tài khoản."),
    ("Hậu điều kiện", "Người dùng ở trạng thái đã đăng nhập; phiên được giữ khi tắt ứng dụng, đến khi đăng xuất "
                      "hoặc hết hạn.")])

H4("3.3.3. Đặc tả use case quên mật khẩu")
spec("UC-03", "Quên mật khẩu", "Bảng đặc tả use case quên mật khẩu", [
    ("Mô tả", "Cho phép người dùng đặt lại mật khẩu khi quên."),
    ("Actor", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Tại màn hình Đăng nhập, người dùng bấm “Quên mật khẩu?” và nhập email.",
        "Máy chủ gửi email chứa liên kết đặt lại mật khẩu (hiệu lực 15 phút).",
        "Người dùng mở liên kết và nhập mật khẩu mới.",
        "Máy chủ cập nhật mật khẩu và hủy mọi phiên đăng nhập cũ của tài khoản."]),
    ("Luồng sự kiện phụ", (
        "Email chưa đăng ký: máy chủ vẫn trả cùng một thông báo để không lộ email nào đã có tài khoản.",
        "Xin liên kết quá 3 lần trong 15 phút: báo thử lại sau 15 phút.",
        "Liên kết hết hạn: người dùng xin liên kết mới.")),
    ("Tiền điều kiện", "Tài khoản tồn tại và không bị khóa."),
    ("Hậu điều kiện", "Mật khẩu mới có hiệu lực; người dùng đăng nhập lại bằng mật khẩu mới.")])

H4("3.3.4. Đặc tả use case xem thời tiết và dự báo")
spec("UC-04", "Xem thời tiết và dự báo 5 giờ", "Bảng đặc tả use case xem thời tiết và dự báo", [
    ("Mô tả", "Xem số đo hiện tại và dự báo chỉ số nóng bức 5 giờ tới tại trạm gần người dùng."),
    ("Actor", "Người dùng, khách"),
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
spec("UC-05", "Tìm đường tránh nóng", "Bảng đặc tả use case tìm đường tránh nóng", [
    ("Mô tả", "Gợi ý tuyến đường ít nóng hơn tới điểm đến và dẫn đường theo GPS."),
    ("Actor", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng mở tab Bản đồ, nhập điểm đến (hoặc nói với trợ lý) và chọn giờ khởi hành: đi ngay hoặc trong "
        "5 giờ tới.",
        "Máy chủ tìm tọa độ điểm đến qua Nominatim; người dùng chọn đúng địa điểm.",
        "Máy chủ xin tối đa 3 tuyến đường xe máy từ Valhalla.",
        "Máy chủ chia mỗi tuyến thành các đoạn dài không quá 2 km hoặc 5 phút đi, gán chỉ số nóng bức tại thời "
        "điểm đi qua từng đoạn từ trạm gần tuyến (trạm thật trước; số đo hiện tại hoặc dự báo LSTM).",
        "Máy chủ chấm điểm mỗi tuyến S = 0,60·E/Emax + 0,25·t/tmax + 0,15·d/dmax, trong đó E là mức phơi nhiễm "
        "nóng (mỗi phút đi tính 0 khi dưới 32 °C, tăng dần đến 1 khi từ 41 °C), t là thời gian đi, d là quãng "
        "đường; tuyến có S nhỏ nhất được đề xuất.",
        "Khi trạm thật trong 2 km quanh tuyến đang ghi nhận mưa, máy chủ kèm thông báo; cảm biến mưa chỉ dùng để "
        "báo, không tham gia chấm điểm.",
        "Ứng dụng vẽ các tuyến; người dùng chọn tuyến và bắt đầu dẫn đường theo GPS."]),
    ("Luồng sự kiện phụ", (
        "Không tìm thấy địa điểm: đề nghị người dùng nhập lại.",
        "Tuyến không đủ số liệu: ghi “chưa xếp hạng” kèm lý do và tỉ lệ thời gian đi có số liệu; đoạn thiếu số "
        "liệu được tô màu xám.")),
    ("Tiền điều kiện", "Có vị trí hiện tại của người dùng hoặc điểm xuất phát."),
    ("Hậu điều kiện", "Tuyến được chọn hiển thị trên bản đồ, dẫn đường bắt đầu.")])

H4("3.3.6. Đặc tả use case hỏi trợ lý giọng nói")
spec("UC-06", "Hỏi trợ lý giọng nói", "Bảng đặc tả use case hỏi trợ lý giọng nói", [
    ("Mô tả", "Người dùng hỏi bằng giọng nói về thời tiết, mức nóng bức hoặc yêu cầu tìm đường."),
    ("Actor", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng nói câu gọi “Xin chào trợ lý” khi ứng dụng đang mở (hoặc bấm biểu tượng trợ lý) rồi nói câu hỏi.",
        "Ứng dụng chuyển giọng nói thành chữ.",
        "Ứng dụng gửi câu hỏi kèm vị trí và mã phiên trò chuyện tới máy chủ.",
        "Máy chủ ghép số đo của trạm gần nhất, gửi Gemini cùng câu mẫu và lịch sử phiên.",
        "Máy chủ kiểm tra ý định theo quy tắc nghiệp vụ và trả về thao tác cùng câu trả lời.",
        "Ứng dụng hiện chữ, đọc câu trả lời và thực hiện thao tác (mở bản đồ, tìm đường, …)."]),
    ("Luồng sự kiện phụ", (
        "Gemini hết hạn mức hoặc mất mạng: dùng bộ hiểu lệnh tiếng Việt có sẵn.",
        "Câu hỏi thiếu thông tin (ví dụ thiếu giờ đi): trợ lý hỏi lại.",
        "Không có trạm gần nơi được hỏi: trả lời “Chưa có trạm đo gần <nơi>”.",
        "Vượt 20 câu mỗi phút: báo người dùng chờ một lát.",
        "Người dùng im lặng khoảng 6 giây: trợ lý tự đóng.")),
    ("Tiền điều kiện", "Người dùng cho phép ứng dụng dùng micro."),
    ("Hậu điều kiện", "Máy chủ giữ 10 lượt hỏi đáp gần nhất của phiên trong 30 phút.")])

H4("3.3.7. Đặc tả use case kết nối Telegram")
spec("UC-07", "Kết nối nhận cảnh báo Telegram", "Bảng đặc tả use case kết nối Telegram", [
    ("Mô tả", "Liên kết tài khoản HeatWatch với bot Telegram để nhận cảnh báo nóng bức."),
    ("Actor", "Người dùng"),
    ("Luồng sự kiện chính", [
        "Người dùng vào Cài đặt, bấm Kết nối Telegram.",
        "Máy chủ tạo mã liên kết ngẫu nhiên (hiệu lực 10 phút) và trả về đường liên kết tới bot.",
        "Ứng dụng mở Telegram; người dùng bấm Start.",
        "Bot nhận lệnh /start kèm mã; máy chủ kiểm tra mã và lưu liên kết vào bảng user_notify_links.",
        "Bot gửi tin “Liên kết HeatWatch thành công”; ứng dụng hiện Đã kết nối."]),
    ("Luồng sự kiện phụ", (
        "Mã hết hạn: bot báo, người dùng bấm kết nối lại.",
        "Máy chủ chưa cài bot: báo “Máy chủ chưa cài bot Telegram.”.",
        "Người dùng gửi /stop cho bot: hủy liên kết, ngừng nhận cảnh báo.")),
    ("Tiền điều kiện", "Người dùng đã đăng nhập và có ứng dụng Telegram."),
    ("Hậu điều kiện", "Tài khoản nhận cảnh báo nóng bức qua Telegram.")])

H4("3.3.8. Đặc tả use case gửi dữ liệu đo")
spec("UC-08", "Gửi dữ liệu đo", "Bảng đặc tả use case gửi dữ liệu đo", [
    ("Mô tả", "Trạm đo gửi số đo lên máy chủ để lưu trữ và hiển thị."),
    ("Actor", "Trạm đo IoT"),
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
spec("UC-09", "Gửi cảnh báo nóng bức", "Bảng đặc tả use case gửi cảnh báo nóng bức", [
    ("Mô tả", "Máy chủ tự động gửi cảnh báo Telegram khi chỉ số nóng bức tại trạm vượt ngưỡng Nguy hiểm."),
    ("Actor", "Máy chủ (tự động), Telegram Bot API"),
    ("Luồng sự kiện chính", [
        "Sau khi lưu bản tin, máy chủ xếp mức nóng bức theo thang NOAA.",
        "Trạm thật có chỉ số nóng bức từ 41 °C: máy chủ lấy danh sách chat đã liên kết.",
        "Với mỗi chat, kiểm tra chế độ tạm tắt và lần gửi cùng mức trong 30 phút gần nhất.",
        "Gửi tin cảnh báo gồm tên trạm, khu vực (tọa độ và Google Maps), giờ đo, mức nóng bức, lời khuyên và hai "
        "nút Tắt cảnh báo 2 giờ, Mở app.",
        "Khi trạm trở lại dưới ngưỡng, gửi tin báo đã hết nguy hiểm."]),
    ("Luồng sự kiện phụ", (
        "Người dùng bấm Tắt cảnh báo 2 giờ: ngừng gửi cảnh báo cho người đó trong 2 giờ.",
        "Người dùng đã chặn bot (Telegram trả lỗi 403): máy chủ tự xóa liên kết.")),
    ("Tiền điều kiện", "Có tài khoản đã kết nối Telegram; máy chủ đã cài bot."),
    ("Hậu điều kiện", "Người dùng nhận được cảnh báo trên Telegram.")])

H4("3.3.10. Đặc tả use case quản lý thiết bị")
spec("UC-10", "Quản lý thiết bị", "Bảng đặc tả use case quản lý thiết bị", [
    ("Mô tả", "Quản trị viên thêm, sửa, bật/tắt và tạm ngưng trạm đo."),
    ("Actor", "Quản trị viên"),
    ("Luồng sự kiện chính", [
        "Quản trị viên đăng nhập trang /admin, mở mục Quản lý thiết bị.",
        "Hệ thống hiển thị danh sách trạm: tọa độ, chỉ số nóng bức, trạng thái, bản đo gần nhất.",
        "Thêm trạm: nhập mã trạm, tên và tọa độ.",
        "Sửa trạm: đổi tên, tọa độ hoặc bật/tắt trạm.",
        "Tạm ngưng trạm: máy chủ đặt enabled = FALSE, lịch sử số đo được giữ nguyên."]),
    ("Luồng sự kiện phụ", (
        "Mã trạm đã tồn tại: báo “Mã thiết bị đã tồn tại.”.",
        "Sửa mã trạm: không cho phép, báo “Không thể thay đổi mã thiết bị.”.",
        "Phiên quản trị hết hạn hoặc thiếu mã CSRF: từ chối yêu cầu.")),
    ("Tiền điều kiện", "Quản trị viên đã đăng nhập."),
    ("Hậu điều kiện", "Bảng devices được cập nhật; trạm tạm ngưng không nhận bản tin mới.")])

H4("3.3.11. Đặc tả use case quản lý người dùng")
spec("UC-11", "Quản lý người dùng", "Bảng đặc tả use case quản lý người dùng", [
    ("Mô tả", "Quản trị viên xem, khóa/mở khóa tài khoản và đặt mật khẩu tạm cho người dùng."),
    ("Actor", "Quản trị viên"),
    ("Luồng sự kiện chính", [
        "Quản trị viên mở mục Người dùng trên trang quản trị.",
        "Hệ thống hiển thị danh sách tài khoản, ngày tạo, kết nối Telegram và trạng thái.",
        "Khóa tài khoản: máy chủ đặt locked = TRUE và hủy mọi phiên đăng nhập của tài khoản.",
        "Đặt mật khẩu tạm: máy chủ tạo mật khẩu tạm; lần đăng nhập sau người dùng bắt buộc đổi mật khẩu."]),
    ("Luồng sự kiện phụ", ("Không tìm thấy tài khoản: báo “Không tìm thấy người dùng.”.",)),
    ("Tiền điều kiện", "Quản trị viên đã đăng nhập."),
    ("Hậu điều kiện", "Bảng user_accounts được cập nhật.")])

H("3.4. Sơ đồ hoạt động", 2)
H4("3.4.1. Sơ đồ hoạt động đăng nhập")
figure(ANH / "chuong3" / "h3_hd_dang_nhap.png", 14.0, 3, "Sơ đồ hoạt động đăng nhập")
H4("3.4.2. Sơ đồ hoạt động thu thập dữ liệu và cảnh báo")
figure(ANH / "chuong3" / "h3_hd_canh_bao.png", 14.0, 3, "Sơ đồ hoạt động thu thập dữ liệu và gửi cảnh báo")
H4("3.4.3. Sơ đồ hoạt động tìm đường tránh nóng")
figure(ANH / "chuong3" / "h3_hd_tim_duong.png", 13.5, 3, "Sơ đồ hoạt động tìm đường tránh nóng")
H4("3.4.4. Sơ đồ hoạt động kết nối Telegram")
figure(ANH / "chuong3" / "h3_hd_telegram.png", 13.5, 3, "Sơ đồ hoạt động kết nối Telegram")

H("3.5. Sơ đồ tuần tự", 2)
H4("3.5.1. Sơ đồ tuần tự đăng ký và xác minh email")
figure(ANH / "chuong3" / "h3_tt_dang_ky.png", 15.0, 3, "Sơ đồ tuần tự đăng ký và xác minh email")
H4("3.5.2. Sơ đồ tuần tự gửi dữ liệu và cảnh báo")
figure(ANH / "chuong3" / "h3_tt_du_lieu.png", 15.0, 3, "Sơ đồ tuần tự gửi dữ liệu và cảnh báo")
H4("3.5.3. Sơ đồ tuần tự xem dự báo")
figure(ANH / "chuong3" / "h3_tt_du_bao.png", 15.0, 3, "Sơ đồ tuần tự xem dự báo chỉ số nóng bức")
H4("3.5.4. Sơ đồ tuần tự tìm đường tránh nóng")
figure(ANH / "chuong3" / "h3_tt_tim_duong.png", 15.5, 3, "Sơ đồ tuần tự tìm đường tránh nóng")
H4("3.5.5. Sơ đồ tuần tự hỏi trợ lý giọng nói")
figure(ANH / "chuong3" / "h3_tt_tro_ly.png", 15.0, 3, "Sơ đồ tuần tự hỏi trợ lý giọng nói")
H4("3.5.6. Sơ đồ tuần tự kết nối Telegram")
figure(ANH / "chuong3" / "h3_tt_telegram.png", 15.0, 3, "Sơ đồ tuần tự kết nối Telegram")

H("3.6. Thiết kế cơ sở dữ liệu", 2)
H4("3.6.1. Sơ đồ cơ sở dữ liệu")
body("Cơ sở dữ liệu iot_db gồm 7 bảng chia thành hai nhóm (Hình 3.15). Nhóm trạm đo gồm devices, sensor_logs và "
     "device_diagnostics; nhóm người dùng gồm user_accounts, user_sessions, user_notify_links và support_requests. "
     "Khóa ngoại của user_sessions và user_notify_links được khai báo trong MySQL kèm ràng buộc ON DELETE CASCADE: "
     "xóa tài khoản thì phiên đăng nhập và liên kết Telegram cũng bị xóa theo. Cột device_id của sensor_logs và "
     "user_id của support_requests là liên kết logic, không khai báo khóa ngoại, để trạm mới tự đăng ký được và yêu "
     "cầu hỗ trợ vẫn được giữ lại khi tài khoản bị xóa.")
figure(ANH / "chuong3" / "h3_csdl.png", 15.0, 3, "Sơ đồ cơ sở dữ liệu")
H4("3.6.2. Chi tiết các bảng")
TBL3[0] += 1
table_caption(TBL3[0], 3, "Bảng quan hệ giữa các bảng trong cơ sở dữ liệu")
table(["Quan hệ", "Ý nghĩa"],
      [["devices – sensor_logs", "Một trạm có nhiều bản ghi số đo theo thời gian"],
       ["devices – device_diagnostics", "Mỗi trạm có một bản ghi tình trạng linh kiện mới nhất"],
       ["user_accounts – user_sessions", "Một tài khoản có nhiều phiên đăng nhập trên các thiết bị"],
       ["user_accounts – user_notify_links", "Một tài khoản có liên kết nhận cảnh báo, mỗi kênh một liên kết"],
       ["user_accounts – support_requests", "Một tài khoản có thể gửi nhiều yêu cầu hỗ trợ"]],
      [3600, TEXT_W - 3600], header_center=True, size=13)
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
    ("user_id", "BIGINT", "Mã tài khoản gửi yêu cầu"),
    ("phone_masked", "VARCHAR(32)", "Số điện thoại đã che một phần"),
    ("telegram_chat_id", "VARCHAR(64)", "Mã chat Telegram để phản hồi"),
    ("category", "VARCHAR(64)", "Loại yêu cầu"),
    ("description", "TEXT", "Nội dung yêu cầu"),
    ("status", "VARCHAR(32)", "Trạng thái, mặc định “Mới”"),
    ("admin_reply", "TEXT", "Phản hồi của quản trị viên"),
    ("created_at", "DATETIME", "Thời gian gửi"),
    ("updated_at", "DATETIME", "Thời gian cập nhật")])

# ================================================================ CHƯƠNG 4
C4 = ANH / "chuong4"
page_break()
H("CHƯƠNG 4. CÀI ĐẶT CHƯƠNG TRÌNH")
body("Chương này trình bày cách triển khai hệ thống HeatWatch, giao diện của website công khai, ứng dụng di động và "
     "trang quản trị, cùng kết quả kiểm thử. Các hình giao diện được chụp ngày 16/12/2026 khi trạm đo thật Trạm 01 "
     "đang gửi số đo và 8 trạm mô phỏng chạy cùng máy chủ.")

H("4.1. Triển khai hệ thống", 2)
H("4.1.1. Quy trình phát triển và triển khai công nghệ", 3)
body("Đề tài được thực hiện theo quy trình gồm:")
bullet("Lập kế hoạch tính năng từ mục tiêu đề tài và theo dõi tiến độ trong tệp kế hoạch của dự án.")
bullet("Phát triển lần lượt từng phần: firmware trạm đo → máy chủ Flask và cơ sở dữ liệu → website → ứng dụng "
       "Flutter → mô hình dự báo LSTM và trợ lý AI.")
bullet("Sau mỗi thay đổi chạy kiểm thử tự động (Python unittest cho máy chủ, flutter test và flutter analyze cho ứng "
       "dụng), sau đó kiểm tra lại trên trình duyệt và điện thoại thật.")
bullet("Quản lý mã nguồn bằng Git: nhánh main giữ bản ổn định, mỗi nhóm tính năng làm trên một nhánh riêng (ví dụ "
       "nhánh tro-ly-giong-noi cho trợ lý giọng nói) rồi mới gộp vào.")
bullet("Đóng gói ứng dụng Android thành tệp APK bản release và bản web bằng lệnh flutter build web; máy chủ Flask "
       "phục vụ website công khai và trang quản trị.")

H("4.1.2. Cấu hình môi trường và cài đặt hệ thống", 3)
label("Yêu cầu phần cứng và phần mềm:")
bullet("Máy tính chạy Windows 10/11, RAM từ 8 GB; kết nối Internet.")
bullet("Python 3.13 cùng các thư viện trong backend/requirements.txt (Flask, paho-mqtt, PyMySQL, TensorFlow…).")
bullet("Laragon chạy MySQL ở cổng 3307 với cơ sở dữ liệu iot_db.")
bullet("Flutter SDK để đóng gói ứng dụng; Arduino IDE có gói hỗ trợ ESP32 để nạp firmware.")
bullet("Trạm đo ESP32 có thẻ SIM 4G còn dữ liệu di động; điện thoại Android để cài ứng dụng.")
label("Cấu hình cơ sở dữ liệu:")
bullet("Bật MySQL trong Laragon và tạo cơ sở dữ liệu iot_db. Khi khởi động, máy chủ tự tạo 7 bảng (CREATE TABLE "
       "IF NOT EXISTS) và bổ sung cột còn thiếu nếu bảng được tạo từ phiên bản cũ.")
label("Cấu hình máy chủ Flask (tệp backend/.env):")
bullet("Kết nối MySQL: DB_HOST, DB_PORT=3307, DB_NAME=iot_db, DB_USER, DB_PASSWORD.")
bullet("MQTT: MQTT_BROKER=broker.emqx.io, MQTT_PORT=1883, MQTT_TOPIC=iot/heatindex/tien01/data (trùng với "
       "chủ đề khai báo trong firmware).")
bullet("Tài khoản quản trị: tạo bằng lệnh python tool/manage_admin.py; tệp cấu hình chỉ lưu bản băm mật khẩu.")
bullet("Trợ lý AI: đăng ký Google AI Studio, lấy GEMINI_API_KEY và điền vào tệp .env; khóa chỉ nằm trên máy chủ, "
       "ứng dụng không giữ khóa.")
bullet("Bot Telegram: tạo bot bằng @BotFather, sau đó điền mã và tên của bot vào hai biến TELEGRAM_BOT_TOKEN, "
       "TELEGRAM_BOT_USERNAME.")
bullet("Email xác minh và đặt lại mật khẩu: điền SMTP_USER và SMTP_PASSWORD (mật khẩu ứng dụng của Gmail).")
bullet("Chạy máy chủ: python -m pip install -r backend/requirements.txt, sau đó python backend/app.py; kiểm tra "
       "trạng thái tại địa chỉ /api/health.")
label("Nạp firmware và cài ứng dụng:")
bullet("Mở firmware/heatwatch_a7680 bằng Arduino IDE, chọn bo mạch ESP32, kiểm tra MQTT_TOPIC và APN của nhà mạng "
       "rồi nạp vào trạm đo.")
bullet("Đóng gói ứng dụng bằng tool/check_flutter.ps1 -Task release-apk, chép tệp app-release.apk vào điện thoại "
       "để cài; bản web đóng gói bằng tác vụ web của cùng công cụ.")

H("4.2. Trạm đo IoT", 2)
body("Các linh kiện của trạm đo (ESP32, SHT31, mô-đun 4G A7680C, GPS, cảm biến mưa, cảm biến bụi và màn hình OLED) "
     "được đặt trong một vỏ hộp thiết kế riêng. Hình 4.1 là mô hình 3D của vỏ hộp: mặt trước có cửa sổ màn hình "
     "OLED và cảm biến bụi, mặt sau có cổng USB-C, jack nguồn DC 12 V, đầu ăng-ten 4G và lỗ thông gió cho cảm biến SHT31. Nguồn "
     "12 V được mạch hạ áp đặt trong hộp đổi xuống 5 V để cấp cho toàn trạm.")
pair_fig = C4 / "h4_vo_hop.png"
figure(pair_fig, 15.5, 4, "Mô hình 3D vỏ hộp trạm đo (mặt trước và mặt sau)", restart=True)

H("4.3. Giao diện website công khai", 2)
H("4.3.1. Giao diện thời tiết và bản đồ trạm đo", 3)
figure(C4 / "h4_web_cong_khai.png", 15.5, 4, "Giao diện website công khai")
body("Website công khai không cần đăng nhập. Bên trái là bản đồ ảnh vệ tinh với các trạm đo, mỗi trạm có vòng màu "
     "theo 5 mức nóng bức; bên phải là thời tiết hiện tại tại trạm gần người xem (nhiệt độ, độ ẩm, trạng thái mưa) "
     "và khung dự báo 5 giờ tới. Ở thời điểm chụp, trạm thật vừa hoạt động lại sau khi tắt nên khung dự báo ghi "
     "rõ hệ thống đang thu thập thêm dữ liệu, chưa đủ 12 giờ liên tục để dự báo.")

H("4.4. Giao diện ứng dụng cho người dùng", 2)
H("4.4.1. Giao diện đăng nhập và đăng ký", 3)
figure(C4 / "h4_dang_nhap_dang_ky.png", 11.0, 4, "Giao diện đăng nhập và đăng ký tài khoản")
body("Khi mở ứng dụng, người dùng đăng nhập bằng email và mật khẩu, bấm “Đăng nhập bằng Google”, hoặc chọn “Đăng ký ngay” để tạo tài khoản mới "
     "với họ tên, email, mật khẩu tối thiểu 8 ký tự và đồng ý điều khoản. Màn hình đăng nhập có liên kết “Quên mật "
     "khẩu?” để nhận liên kết đặt lại qua email.")
H("4.4.2. Giao diện thời tiết và cảnh báo", 3)
figure(C4 / "h4_thoi_tiet_canh_bao.png", 11.0, 4, "Giao diện thời tiết khu vực và theo dõi cảnh báo")
body("Tab Thời tiết hiển thị số đo trực tiếp của trạm gần nhất: nhiệt độ, độ ẩm, chỉ số nóng bức và trạng thái mưa "
     "tại trạm, kèm khung dự báo LSTM 5 giờ tới. Tab Cảnh báo tóm tắt mạng lưới giám sát (số điểm đo, số trạm đang "
     "hoạt động, số trạm có cảnh báo), thang màu 5 mức và nhật ký các đợt nóng của trạm thật, không gồm trạm mô phỏng.")
H("4.4.3. Giao diện bản đồ và tìm đường tránh nóng", 3)
figure(C4 / "h4_ban_do_tim_duong.png", 11.0, 4, "Giao diện bản đồ điểm đo và nhập lộ trình")
body("Tab Bản đồ hiển thị vị trí người dùng và các trạm đo trên nền ảnh vệ tinh; trạm mô phỏng được ghi nhãn “Mô "
     "phỏng”. Khung Tìm đường tránh nóng cho phép chọn điểm đi (vị trí hiện tại hoặc nhập tay), điểm đến, phương tiện "
     "xe máy và thời điểm khởi hành (đi ngay hoặc chọn giờ trong 5 giờ tới).")
figure(C4 / "h4_ket_qua_tim_duong.png", 11.0, 4, "Chọn đúng địa chỉ và kết quả tìm đường")
body("Sau khi người dùng nhập điểm đến, ứng dụng hiện danh sách địa chỉ khớp để chọn đúng nơi cần đến. Kết quả trong "
     "Hình 4.6 là lộ trình tới Chợ Thủ Dầu Một: hệ thống trả về 2 tuyến xe máy, mỗi tuyến ghi thời gian, quãng đường "
     "và chỉ số nóng bức cao nhất dọc tuyến (41,7 °C). Do chỉ 67% thời gian đi có số đo của trạm trong bán kính "
     "2 km, ứng dụng ghi rõ chưa xếp hạng tuyến theo nóng bức thay vì tự đưa ra khuyến nghị. Nút Bắt đầu mở chế độ "
     "dẫn đường theo GPS.")
H("4.4.4. Giao diện trợ lý AI", 3)
figure(C4 / "h4_tro_ly.png", 11.0, 4, "Giao diện trợ lý AI HeatWatch")
body("Người dùng nói “Xin chào trợ lý” khi ứng dụng đang mở hoặc bấm biểu tượng trợ lý ở góc màn hình để mở khung "
     "trò chuyện, sau đó nói vào micro hoặc gõ lệnh; im lặng khoảng 6 giây thì trợ lý tự đóng. "
     "Trong Hình 4.7, câu hỏi “Ở đây bây giờ nóng không?” được trả lời bằng số đo thật của Trạm 01: chỉ số nóng bức "
     "41,3 °C, mức Nguy hiểm, kèm lời khuyên uống nước và tránh ra nắng.")
H("4.4.5. Giao diện cài đặt và kết nối Telegram", 3)
figure(C4 / "h4_cai_dat_telegram.png", 11.0, 4, "Giao diện cài đặt tài khoản và cảnh báo qua Telegram")
body("Tab Cài đặt hiển thị tài khoản đang đăng nhập và trạng thái xác minh email, các nút đổi mật khẩu, đăng xuất, "
     "xóa tài khoản; tùy chọn giao diện sáng/tối, ngôn ngữ Việt/Anh; bật gọi trợ lý bằng câu “Xin chào trợ lý”. "
     "Khung Cảnh báo qua Telegram cho biết tài khoản đã liên kết bot, có nút mở đoạn chat, gửi tin thử và hủy liên "
     "kết. Email và tên Telegram trong hình đã được làm mờ.")

H("4.5. Giao diện cho quản trị viên", 2)
for i, (sub, img, cap, txt) in enumerate([
    ("4.5.1. Giao diện tổng quan", "h4_admin_tong_quan.png", "Giao diện tổng quan trang quản trị",
     "Trang tổng quan cho biết tổng số thiết bị, số trạm đang kết nối, số điểm đang cảnh báo và thời điểm đồng bộ gần "
     "nhất; bản đồ trực tiếp hiển thị vị trí các trạm, danh sách bên phải cho chỉ số nóng bức, nhiệt độ, độ ẩm và "
     "trạng thái của từng trạm. Dữ liệu tự cập nhật mỗi 15 giây và nhận cảnh báo tức thời qua luồng sự kiện."),
    ("4.5.2. Giao diện quản lý thiết bị", "h4_admin_thiet_bi.png", "Giao diện quản lý thiết bị",
     "Quản trị viên xem danh sách trạm cùng tọa độ, nguồn vị trí, chỉ số nóng bức và bản đo gần nhất; thêm trạm mới, "
     "xem chi tiết tình trạng linh kiện, sửa tên và tọa độ hoặc tạm ngưng trạm. Trạm tạm ngưng vẫn giữ nguyên lịch sử."),
    ("4.5.3. Giao diện lịch sử và xuất CSV", "h4_admin_lich_su.png", "Giao diện lịch sử đo và xuất CSV",
     "Màn hình cho phép chọn trạm và khoảng thời gian, vẽ biểu đồ chỉ số nóng bức, nhiệt độ, độ ẩm và liệt kê từng "
     "bản đo kèm mức cảnh báo; nút Xuất CSV tải dữ liệu đang lọc về máy."),
    ("4.5.4. Giao diện dự báo và đánh giá mô hình", "h4_admin_du_bao.png", "Giao diện dự báo và đánh giá mô hình LSTM",
     "Màn hình hiển thị dự báo 5 giờ tới của trạm (khi đủ 12 giờ dữ liệu liên tiếp) và các chỉ số đánh giá mô hình "
     "LSTM: MAE 1,90 °C, RMSE 2,52 °C, R² 0,61 trên tập kiểm tra, cùng sai số theo từng mốc +1 đến +5 giờ. Nhãn "
     "“Dữ liệu mô phỏng (CSV)” nhắc rằng các chỉ số này đo trên dữ liệu huấn luyện mô phỏng."),
    ("4.5.5. Giao diện quản lý người dùng", "h4_admin_nguoi_dung.png", "Giao diện quản lý người dùng",
     "Quản trị viên xem danh sách tài khoản ứng dụng, ngày tạo, trạng thái liên kết Telegram và trạng thái hoạt động; "
     "có thể đặt lại mật khẩu tạm (mật khẩu chỉ hiện một lần) hoặc khóa, mở khóa tài khoản."),
    ("4.5.6. Giao diện cài đặt bot Telegram", "h4_admin_bot.png", "Giao diện cài đặt bot Telegram",
     "Màn hình hiển thị bot đang dùng và cho phép đổi ảnh đại diện của bot (JPG hoặc PNG, tối đa 2 MB)."),
    ("4.5.7. Giao diện yêu cầu hỗ trợ", "h4_admin_ho_tro.png", "Giao diện yêu cầu hỗ trợ",
     "Quản trị viên xem các yêu cầu người dùng gửi từ ứng dụng, cập nhật trạng thái và gửi câu trả lời về Telegram "
     "của người dùng. Ở thời điểm chụp chưa có yêu cầu nào."),
    ("4.5.8. Giao diện cảnh báo trực tiếp", "h4_admin_canh_bao.png", "Giao diện danh sách cảnh báo trực tiếp",
     "Danh sách các đợt nóng bức của trạm thật, gộp các bản tin liên tiếp thành một đợt và ghi chỉ số cao nhất, thời "
     "gian bắt đầu – kết thúc, số bản tin. Quản trị viên có thể bật âm thanh và thông báo của trình duyệt khi có "
     "cảnh báo mới."),
]):
    H(sub, 3)
    figure(C4 / img, 15.5, 4, cap)
    body(txt)

H("4.6. Kiểm thử hệ thống", 2)
body("Hệ thống được kiểm thử theo hai cách: chạy bộ kiểm thử tự động của máy chủ và ứng dụng, và kiểm thử thủ công "
     "trên hệ thống thật ngày 16/12/2026 (Trạm 01 đang gửi số đo, máy chủ Flask chạy trên máy phát triển). Bảng "
     "4.1 tổng hợp kết quả kiểm thử tự động.")
table_caption(1, 4, "Kết quả kiểm thử tự động", restart=True)
table(["Thành phần", "Công cụ", "Số ca kiểm thử", "Kết quả"],
      [["Máy chủ Flask, trợ lý, tìm đường, tài khoản, cảnh báo", "Python unittest (18 bộ kiểm thử)", "421",
        "421 đạt"],
       ["Ứng dụng Flutter", "flutter test", "286", "284 đạt, 2 bỏ qua (ca chụp ảnh xem trước)"]],
      [3300, 2300, 1300, TEXT_W - 6900], header_center=True, center_cols=(2,), size=13)
after_table()
body("Bảng 4.2 liệt kê các testcase chính. Cột Kết quả chỉ ghi “Đạt” cho testcase đã có ca kiểm thử tự động tương "
     "ứng hoặc đã thao tác trực tiếp trên hệ thống thật.")
table_caption(2, 4, "Bảng danh sách testcase kiểm thử hệ thống")
TC = [
    ["Đăng ký tài khoản hợp lệ", "Họ tên, email mới, mật khẩu 8 ký tự trở lên, nhập lại khớp, đồng ý điều khoản",
     "Tạo tài khoản vai trò user, email chưa xác minh, gửi email chứa liên kết xác minh"],
    ["Đăng ký email đã tồn tại", "Đăng ký lại bằng email đã có", "Báo “Email này đã được đăng ký. Hãy đăng nhập.”"],
    ["Đăng nhập đúng", "Email và mật khẩu đúng", "Vào màn hình chính của ứng dụng"],
    ["Đăng nhập sai mật khẩu", "Email đúng, mật khẩu sai", "Báo “Email hoặc mật khẩu không đúng.”"],
    ["Đăng nhập sai nhiều lần", "Nhập sai 10 lần liên tiếp", "Tạm khóa đăng nhập 15 phút"],
    ["Quên mật khẩu", "Xin liên kết đặt lại, nhập mật khẩu mới", "Đăng nhập được bằng mật khẩu mới, các phiên cũ bị hủy"],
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
table(["STT", "Tên testcase", "Input/Steps", "Kết quả mong đợi", "Kết quả"], rows,
      [800, 2000, 2400, 2600, TEXT_W - 7800], header_center=True, center_cols=(0, 4), size=12)
after_table()
body("Testcase 16 phát hiện lỗi trong quá trình kiểm thử: hai mục Cài đặt bot Telegram và Yêu cầu hỗ trợ chưa được "
     "khai báo trong danh sách thẻ của trang quản trị nên bấm vào không chuyển trang. Lỗi đã được sửa trong tệp "
     "dashboard.js và admin.css ngày 16/12/2026, sau đó kiểm tra lại đạt.")

def keep_table(t):
    """Không tách bảng ngắn sang hai trang."""
    for r_i, row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if r_i < len(t.rows) - 1:
            for c in row.cells:
                for par in c.paragraphs:
                    par.paragraph_format.keep_with_next = True
    return t

H("4.7. Đánh giá mô hình dự báo", 2)
body("Mô hình LSTM được đánh giá trên bộ dữ liệu khu vực Phú Hòa gồm 1.080 giờ hợp lệ. Bộ dữ liệu được chia thành "
     "851 mẫu huấn luyện và 213 mẫu kiểm thử; mỗi mẫu dự báo 5 mốc giờ nên tập kiểm thử có 1.065 điểm dự báo. Mô hình "
     "LSTM sau tinh chỉnh được so sánh với mô hình LSTM nền (chỉ tiền huấn luyện trên 279.660 giờ, chưa tinh chỉnh) "
     "và phương pháp lấy giá trị giờ cuối làm dự báo (Persistence). Bảng 4.3 tổng hợp kết quả.")
table_caption(3, 4, "So sánh ba phương pháp dự báo trên 1.065 điểm kiểm thử")
keep_table(table(["Phương pháp", "MAE (°C)", "RMSE (°C)", "R²", "Tỷ lệ sai không quá 2 °C"],
      [["LSTM tinh chỉnh", "1,90", "2,52", "0,61", "64,0%"],
       ["LSTM nền (chưa tinh chỉnh)", "2,69", "3,54", "0,24", "47,5%"],
       ["Lấy giá trị giờ cuối (Persistence)", "2,82", "3,86", "0,09", "52,1%"]],
      [3300, 1300, 1300, 1100, TEXT_W - 7000], header_center=True, center_cols=(1, 2, 3, 4), size=13))
after_table()
body("MAE và RMSE càng thấp càng tốt; R² (hệ số xác định) càng gần 1 thì dự báo càng sát thực tế, R² bằng 0 nghĩa "
     "là không tốt hơn việc lấy giá trị trung bình, R² âm là kém hơn cả giá trị trung bình. LSTM tinh chỉnh tốt nhất "
     "ở cả bốn chỉ số: R² = 0,61 nghĩa là mô hình giải thích được khoảng 61% sự thay đổi của chỉ số nóng bức. Bảng 4.4 "
     "cho thấy sai số của LSTM tinh chỉnh tăng dần khi dự báo xa hơn.")
table_caption(4, 4, "Kết quả của LSTM tinh chỉnh theo từng mốc dự báo")
keep_table(table(["Mốc dự báo", "+1 giờ", "+2 giờ", "+3 giờ", "+4 giờ", "+5 giờ"],
      [["MAE (°C)", "1,22", "1,72", "2,05", "2,17", "2,37"],
       ["RMSE (°C)", "1,64", "2,26", "2,65", "2,82", "2,99"],
       ["R²", "0,83", "0,69", "0,57", "0,52", "0,46"],
       ["Tỷ lệ sai không quá 2 °C", "82,2%", "67,1%", "58,2%", "59,2%", "53,5%"]],
      [2700, 1200, 1200, 1200, 1200, TEXT_W - 7500], header_center=True, center_cols=(1, 2, 3, 4, 5), size=13))
after_table()
body("Ở mốc +1 giờ, sai số trung bình là 1,22 °C và 82,2% dự báo sai không quá 2 °C; đến mốc +5 giờ, sai số tăng lên "
     "2,37 °C nhưng R² vẫn dương (0,46), trong khi phương pháp lấy giá trị giờ cuối có R² âm (−0,64) ở mốc này. Các kết "
     "quả trên được tính trên bộ dữ liệu mô phỏng khu vực Phú Hòa; dữ liệu tinh chỉnh chưa phải chuỗi đo thật của trạm.")



# ================================================================ CHƯƠNG 5
page_break()
H("CHƯƠNG 5. KẾT LUẬN VÀ KIẾN NGHỊ")
H("5.1. Kết luận", 2)
H("5.1.1. Các phần đã làm được", 3)
bullet("Chế tạo trạm đo IoT dùng ESP32 với cảm biến SHT31, GPS, cảm biến mưa, cảm biến bụi và màn hình OLED; trạm "
       "gửi số đo qua mạng 4G bằng giao thức MQTT mỗi 10 giây và đã gửi dữ liệu thật về máy chủ.")
bullet("Xây dựng máy chủ Flask kết hợp MySQL: kiểm tra từng bản tin, lưu số đo, tính chỉ số nóng bức (Heat Index) "
       "và phân loại theo thang 5 mức dựa trên NOAA/NWS; trạm mô phỏng luôn được gắn nhãn riêng, không dùng để cảnh báo.")
bullet("Huấn luyện mô hình LSTM dự báo chỉ số nóng bức 5 giờ tới từ chuỗi 12 giờ gần nhất, đạt MAE 1,90 °C, "
       "RMSE 2,52 °C, R² 0,61 trên tập kiểm tra của bộ dữ liệu mô phỏng, tốt hơn mô hình chưa tinh chỉnh và phương "
       "pháp giữ nguyên giá trị cuối.")
bullet("Hoàn thiện website công khai, trang quản trị (8 màn hình) và ứng dụng Flutter chạy trên Android và Web, có "
       "tài khoản đăng ký bằng email, giao diện sáng/tối và hai ngôn ngữ Việt/Anh.")
bullet("Gửi cảnh báo nóng bức qua bot Telegram khi trạm thật có chỉ số nóng bức từ 41 °C, có chống gửi trùng và "
       "nút tạm tắt cảnh báo 2 giờ.")
bullet("Xây dựng chức năng tìm đường tránh nóng: lấy các tuyến xe máy từ Valhalla, đánh giá mức nóng bức dọc tuyến "
       "bằng số đo trạm và dự báo LSTM, chỉ xếp hạng khi đủ số liệu, kèm chế độ dẫn đường theo GPS.")
bullet("Tích hợp trợ lý AI tiếng Việt bằng Gemini, trả lời theo số đo thật của trạm, hỗ trợ tìm đường bằng câu "
       "lệnh; khi Gemini lỗi hoặc hết hạn mức, trợ lý chuyển sang bộ hiểu lệnh có sẵn.")
bullet("Kiểm thử tự động toàn bộ hệ thống: 421/421 ca kiểm thử máy chủ đạt, 284 ca kiểm thử ứng dụng Flutter đạt "
       "(2 ca bỏ qua), cùng 16 testcase thủ công trên hệ thống thật.")
table_caption(1, 5, "Đánh giá mức độ hoàn thành các chức năng của hệ thống", restart=True)
EVAL = [
    ["Thu thập dữ liệu tại trạm đo", "Trạm ESP32 đọc cảm biến, gửi số đo qua 4G/MQTT mỗi 10 giây",
     "Hình 4.1, UC-08", "Hoàn thành"],
    ["Lưu trữ và quản lý dữ liệu", "Máy chủ Flask kiểm tra bản tin, lưu vào 7 bảng MySQL; quản lý trạm, xuất CSV",
     "Mục 3.6, Hình 4.10, Hình 4.11", "Hoàn thành"],
    ["Tính và phân loại chỉ số nóng bức", "Tính Heat Index, phân 5 mức dựa trên NOAA/NWS, hiển thị màu trên bản đồ",
     "Hình 4.2, Hình 4.4", "Hoàn thành"],
    ["Dự báo 5 giờ tới bằng LSTM", "Mô hình đạt MAE 1,90 °C; dự báo khi trạm có đủ 12 giờ số đo liên tục",
     "Hình 4.12, Bảng 4.3, Bảng 4.4", "Hoàn thành (có giới hạn): mới đánh giá trên dữ liệu mô phỏng, chưa đánh giá trên dữ liệu trạm thật"],
    ["Cảnh báo qua Telegram", "Gửi cảnh báo khi chỉ số nóng bức từ 41 °C, chống gửi trùng, tạm tắt 2 giờ",
     "UC-07, UC-09, Hình 4.8", "Hoàn thành"],
    ["Website và ứng dụng di động", "Website công khai, trang quản trị, ứng dụng Flutter Android và Web",
     "Hình 4.2 – 4.16", "Hoàn thành (chưa đóng gói bản iOS)"],
    ["Tìm đường tránh nóng", "Gợi ý tuyến xe máy, đánh giá nóng bức dọc tuyến, dẫn đường theo GPS",
     "UC-05, Hình 4.5, Hình 4.6", "Hoàn thành (có giới hạn): chỉ xếp hạng khi đủ số liệu trạm; chưa thử dẫn đường khi đi xe thật"],
    ["Trợ lý AI giọng nói", "Hỏi đáp tiếng Việt bằng Gemini, có bộ hiểu lệnh dự phòng",
     "UC-06, Hình 4.7", "Hoàn thành (có giới hạn): chưa thử giọng nói thật trên điện thoại"],
    ["Tài khoản và phân quyền", "Đăng ký, xác minh email, quên mật khẩu, khóa tài khoản; quản trị viên riêng",
     "UC-01 – UC-03, UC-11, Hình 4.3, Hình 4.13", "Hoàn thành"],
]
t51 = table(["Mục tiêu", "Kết quả đạt được", "Minh chứng", "Mức độ"], EVAL,
            [1900, 3100, 1700, TEXT_W - 6700], header_center=True, size=13)
for r_i, row in enumerate(t51.rows):
    trpr = row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:cantSplit"))
    if r_i < 2:  # tiêu đề luôn đi cùng dòng dữ liệu đầu tiên
        for c in row.cells:
            for par in c.paragraphs:
                par.paragraph_format.keep_with_next = True
after_table()
H("5.1.2. Các phần chưa làm được", 3)
body("Do giới hạn về thời gian, kinh phí và dữ liệu đo thực tế, một số phần của đề tài chưa hoàn thiện, cụ thể:")
bullet("Mới có một trạm đo thật (ESP32_01); các điểm đo còn lại là trạm mô phỏng nên mật độ dữ liệu thật trong khu "
       "vực còn thấp.")
bullet("Trạm chưa chạy liên tục đủ lâu để có bộ dữ liệu thật dài ngày, nên mô hình LSTM mới được huấn luyện và đánh "
       "giá trên dữ liệu mô phỏng; độ chính xác ở mức khá (R² 0,61).")
bullet("Cảm biến bụi mới dùng thông số của nhà sản xuất, chưa hiệu chuẩn với máy đo chuẩn.")
bullet("Hệ thống còn chạy trên máy tính cá nhân, dùng broker MQTT công cộng không mật khẩu và chưa có HTTPS.")
bullet("Chưa đóng gói ứng dụng cho iOS (cần máy Mac); chưa thử đầy đủ trên điện thoại Android thật các chức năng "
       "nhận giọng nói, thông báo nền và dẫn đường GPS khi di chuyển.")
bullet("Mã đặt lại mật khẩu và bộ đếm chống dò mật khẩu đang lưu trong bộ nhớ máy chủ, sẽ mất khi khởi động lại.")
H("5.2. Kiến nghị", 2)
body("Để hệ thống có thể đưa vào sử dụng thực tế, đề tài đề xuất các hướng phát triển sau:")
bullet("Lắp thêm nhiều trạm đo thật tại các ngã tư, khu vực đông dân cư, chợ, trường học, cho trạm chạy liên tục để thu thập "
       "dữ liệu nhiều tháng, sau đó huấn luyện lại và đánh giá mô hình LSTM trên dữ liệu thật.")
bullet("Bổ sung tốc độ gió và bức xạ mặt trời làm đầu vào cho mô hình dự báo.")
bullet("Hiệu chuẩn cảm biến bụi bằng máy đo chuẩn để bổ sung cảnh báo chất lượng không khí.")
bullet("Triển khai máy chủ lên dịch vụ đám mây, dùng broker MQTT riêng có xác thực, bật HTTPS; chuyển dữ liệu phiên "
       "và mã đặt lại mật khẩu vào cơ sở dữ liệu.")
bullet("Đóng gói ứng dụng iOS, phát hành ứng dụng trên kho ứng dụng và thử nghiệm với người dùng thật.")
bullet("Kết hợp thêm nguồn dữ liệu khí tượng chính thức để mở rộng phạm vi dự báo và hỗ trợ các cơ quan địa "
       "phương trong việc cảnh báo nắng nóng cho người dân.")


# ================================================================ TÀI LIỆU THAM KHẢO
page_break()
H("TÀI LIỆU THAM KHẢO")
REFS = ['World Health Organization, “Heat and health,” WHO, 31 07 2026. [Trực tuyến]. Available: https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health. [Đã truy cập 16 12 2026].', 'National Weather Service, “What is the heat index?,” NWS Amarillo, TX. [Trực tuyến]. Available: https://www.weather.gov/ama/heatindex. [Đã truy cập 16 12 2026].', 'S. Hochreiter và J. Schmidhuber, “Long Short-Term Memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997, doi: 10.1162/neco.1997.9.8.1735.', 'L. P. Rothfusz, “The Heat Index ‘Equation’ (or, More Than You Ever Wanted to Know About Heat Index),” NWS Southern Region Headquarters, Fort Worth, TX, Technical Attachment SR 90-23, 01 07 1990. [Trực tuyến]. Available: https://www.weather.gov/media/ffc/ta_htindx.PDF. [Đã truy cập 16 12 2026].', 'Open-Meteo, “Historical Weather API,” Open-Meteo.com. [Trực tuyến]. Available: https://open-meteo.com/en/docs/historical-weather-api. [Đã truy cập 16 12 2026].', 'Copernicus Climate Change Service, “ERA5-Land hourly data from 1950 to present,” Climate Data Store, 2019, doi: 10.24381/cds.e2161bac. [Trực tuyến]. Available: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land. [Đã truy cập 16 12 2026].', 'Espressif Systems, “ESP32 Series Datasheet,” Version 5.3. [Trực tuyến]. Available: https://documentation.espressif.com/esp32_datasheet_en.pdf. [Đã truy cập 16 12 2026].', 'Sensirion, “SHT31-DIS-B – ±2% (0-100%RH) Digital humidity and temperature sensor,” Sensirion. [Trực tuyến]. Available: https://sensirion.com/products/catalog/SHT31-DIS-B. [Đã truy cập 16 12 2026].', 'A. Banks và R. Gupta, Eds., “MQTT Version 3.1.1,” OASIS Standard, 29 10 2014. [Trực tuyến]. Available: https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html. [Đã truy cập 16 12 2026].', 'Pallets, “Welcome to Flask – Flask Documentation (3.1.x),” Pallets. [Trực tuyến]. Available: https://flask.palletsprojects.com/en/stable/. [Đã truy cập 16 12 2026].', 'MySQL, “MySQL 8.4 Reference Manual,” dev.mysql.com, 10 12 2026. [Trực tuyến]. Available: https://dev.mysql.com/doc/refman/8.4/en/. [Đã truy cập 16 12 2026].', 'Keras, “LSTM layer,” Keras 3 API documentation. [Trực tuyến]. Available: https://keras.io/api/layers/recurrent_layers/lstm/. [Đã truy cập 16 12 2026].', 'Flutter, “FAQ,” Flutter documentation. [Trực tuyến]. Available: https://docs.flutter.dev/resources/faq. [Đã truy cập 16 12 2026].', 'OpenStreetMap Foundation, “Copyright and License,” OpenStreetMap. [Trực tuyến]. Available: https://www.openstreetmap.org/copyright. [Đã truy cập 16 12 2026].', 'Nominatim developer community, “Nominatim 5.3.3 Manual,” nominatim.org. [Trực tuyến]. Available: https://nominatim.org/release-docs/latest/. [Đã truy cập 16 12 2026].', 'Valhalla, “Valhalla Docs,” valhalla.github.io. [Trực tuyến]. Available: https://valhalla.github.io/valhalla/. [Đã truy cập 16 12 2026].', 'Google, “Welcome to Gemini API,” Gemini API documentation. [Trực tuyến]. Available: https://aistudio.google.com/docs. [Đã truy cập 16 12 2026].', 'Alpha Cephei, “VOSK Offline Speech Recognition API,” alphacephei.com. [Trực tuyến]. Available: https://alphacephei.com/vosk/. [Đã truy cập 16 12 2026].', 'Telegram, “Telegram Bot API,” Bot API 10.5, 22 11 2026. [Trực tuyến]. Available: https://core.telegram.org/bots/api. [Đã truy cập 16 12 2026].']
for _i, _r in enumerate(REFS, 1):
    _p = P(f"[{_i}]\t{_r}", raw=True, first=-602, left=602, after=209, line=304)
    _p.paragraph_format.tab_stops.add_tab_stop(Twips(602))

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
    sect_setup(s, top=1474, bottom=1134, left=1440, right=1440)
    page_border(s)
sect_setup(front); sect_setup(chap)
page_numbers(cover_in, "lowerRoman", 1)
page_numbers(front, "lowerRoman")
page_numbers(chap, "decimal", 1)
empty_footer(cover_out)
for s in (cover_in, front, chap):
    footer_number(s)
for s in secs:
    s.header.is_linked_to_previous = False

doc.core_properties.title = "Báo cáo tốt nghiệp – " + TITLE.capitalize()
doc.core_properties.author = "Lê Đức Tiến"
doc.save(OUT)
print("saved", OUT)

