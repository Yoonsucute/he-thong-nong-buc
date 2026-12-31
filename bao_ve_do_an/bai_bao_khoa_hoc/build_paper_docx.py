# -*- coding: utf-8 -*-
"""Build the HeatWatch scientific paper (.docx) matching TDMU academic paper template."""
import os
import shutil
import docx
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE_DIR = os.path.join(
    os.getcwd(), "he_thong_nong_buc", "bao_ve_do_an", "bai_bao_khoa_hoc"
)
FIG_DIR = os.path.join(BASE_DIR, "figures")
OUT_DOCX_MAIN = os.path.join(
    os.getcwd(), "he_thong_nong_buc", "bao_ve_do_an",
    "Bai_Bao_Khoa_Hoc_HeatWatch_LeDucTien.docx"
)
OUT_DOCX_ROOT = os.path.join(
    os.getcwd(), "Bai_Bao_Khoa_Hoc_HeatWatch_LeDucTien.docx"
)


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=90, right=90):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_academic_borders(table):
    """Academic journal horizontal borders (matching friend's paper style)."""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '  <w:top w:val="single" w:sz="8" w:space="0" w:color="333333"/>'
        '  <w:bottom w:val="single" w:sz="8" w:space="0" w:color="333333"/>'
        '  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="888888"/>'
        '  <w:left w:val="none"/>'
        '  <w:right w:val="none"/>'
        '  <w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def prevent_row_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(10.5)
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def format_run(run, size=11.5, bold=False, italic=False, color=(0, 0, 0), sup=False, sub=False):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(*color)
    if sup:
        run.font.superscript = True
    if sub:
        run.font.subscript = True


def add_rich_runs(p, segments, size=11.5, italic=False, bold=False):
    """Add mixed normal/subscript/superscript/italic segments to paragraph p.
    Each segment is either a string or a tuple (text, style_dict)."""
    for seg in segments:
        if isinstance(seg, str):
            format_run(p.add_run(seg), size=size, bold=bold, italic=italic)
        else:
            txt, opts = seg
            format_run(
                p.add_run(txt),
                size=opts.get("size", size),
                bold=opts.get("bold", bold),
                italic=opts.get("italic", italic),
                sup=opts.get("sup", False),
                sub=opts.get("sub", False),
            )


def add_body_para(doc, text, indent=0.8, space_after=4, italic=False, size=11.5, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(indent)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    format_run(r, size=size, italic=italic)
    return p


def add_bullet_para(doc, bold_prefix, text, size=11.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(1.1)
    p.paragraph_format.first_line_indent = Cm(-0.4)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    r0 = p.add_run("-  ")
    format_run(r0, size=size, bold=False)
    if bold_prefix:
        r1 = p.add_run(bold_prefix)
        format_run(r1, size=size, bold=True)
    r2 = p.add_run(text)
    format_run(r2, size=size, bold=False)
    return p


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    format_run(r, size=12.5, bold=True)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    format_run(r, size=11.5, bold=True, italic=True)
    return p


def add_table_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    format_run(r, size=11.0, italic=True)
    return p


def add_figure(doc, img_filename, caption, width_cm=15.4):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(os.path.join(FIG_DIR, img_filename), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(7)
    r = p_cap.add_run(caption)
    format_run(r, size=11.0, italic=True)


def add_styled_table(doc, headers, rows, col_widths_cm, alignments=None, bold_rows=None, font_size=10.5):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_academic_borders(table)

    bold_rows = set(bold_rows or [])
    if alignments is None:
        alignments = [WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * (len(headers) - 1)

    # Header row
    hdr_row = table.rows[0]
    set_repeat_header(hdr_row)
    prevent_row_split(hdr_row)
    for j, h_text in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(cell, top=65, bottom=65, left=75, right=75)
        p = cell.paragraphs[0]
        p.alignment = alignments[j]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(h_text)
        format_run(r, size=font_size, bold=True)

    # Body rows
    for i, row_data in enumerate(rows):
        row = table.rows[i + 1]
        prevent_row_split(row)
        is_shaded = (i % 2 == 0)
        is_bold_row = (i in bold_rows)
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell, top=55, bottom=55, left=75, right=75)
            if is_shaded:
                set_cell_shading(cell, "E6E6E6")
            p = cell.paragraphs[0]
            p.alignment = alignments[j]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            r = p.add_run(val)
            format_run(r, size=font_size, bold=(is_bold_row or j == 0))

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(4)
    return table


def build_paper():
    doc = Document()

    # Configure A4 page & margins (2.5 cm all around, matching friend's paper)
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.3)
        section.bottom_margin = Cm(2.3)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)
        add_page_number_footer(section)

    # Normal style default
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(11.5)

    # ------------------------------------------------------------------
    # TITLE & AUTHOR BLOCK
    # ------------------------------------------------------------------
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(6)
    p_title.paragraph_format.space_after = Pt(10)
    p_title.paragraph_format.line_spacing = 1.2
    r_title = p_title.add_run(
        "Đánh giá hiệu quả của mô hình LSTM kết hợp học chuyển giao trên dữ liệu IoT đo tại chỗ trong dự báo ngắn hạn chỉ số nóng bức đô thị"
    )
    format_run(r_title, size=14.0, bold=True)

    p_author = doc.add_paragraph()
    p_author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_author.paragraph_format.space_before = Pt(2)
    p_author.paragraph_format.space_after = Pt(3)
    r_au1 = p_author.add_run("Lê Đức Tiến ")
    format_run(r_au1, size=12.0, bold=True)
    r_au2 = p_author.add_run("(1)")
    format_run(r_au2, size=9.5, bold=True)

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_aff.paragraph_format.space_before = Pt(0)
    p_aff.paragraph_format.space_after = Pt(10)
    p_aff.paragraph_format.line_spacing = 1.15
    r_aff1 = p_aff.add_run("(1) Trường Đại học Thủ Dầu Một\n")
    format_run(r_aff1, size=10.5, italic=True)
    r_aff2 = p_aff.add_run("Email: 2224802010896@student.tdmu.edu.vn")
    format_run(r_aff2, size=10.5, italic=True)

    # ------------------------------------------------------------------
    # TÓM TẮT
    # ------------------------------------------------------------------
    p_tt_h = doc.add_paragraph()
    p_tt_h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_tt_h.paragraph_format.space_before = Pt(4)
    p_tt_h.paragraph_format.space_after = Pt(4)
    format_run(p_tt_h.add_run("Tóm tắt"), size=12.0, bold=True, italic=True)

    add_body_para(
        doc,
        "Nắng nóng đô thị kết hợp độ ẩm không khí cao gây suy giảm sức khỏe nghiêm trọng cho người lao động và người tham gia giao thông ngoài trời, trong khi các ứng dụng thời tiết phổ biến chủ yếu cung cấp thông tin diện rộng ở quy mô thành phố và thiếu dữ liệu vi khí hậu tại chỗ. Nghiên cứu này thiết kế, triển khai và đánh giá hệ thống HeatWatch kết hợp trạm quan trắc IoT đo trực tiếp (vi điều khiển ESP32, cảm biến nhiệt độ – độ ẩm SHT31, định vị GPS ATGM336H và truyền dữ liệu 4G MQTT bằng module A7680C) với mô hình mạng nơ-ron hồi quy dài – ngắn hạn (LSTM) áp dụng học chuyển giao để dự báo chỉ số nóng bức (Heat Index) cho 5 giờ tới. Mô hình nền LSTM được huấn luyện trước trên 279.660 giờ dữ liệu khí tượng lịch sử, sau đó được tinh chỉnh (fine-tune) trên bộ dữ liệu đo thực tế liên tục trong 90 ngày (2.160 giờ, tương đương 2.144 cửa sổ trượt 12 giờ vào – 5 giờ ra) thu thập tại trạm IoT đặt ở khu vực Phú Hòa, Thủ Dầu Một. Bốn cấu hình được so sánh trên tập kiểm thử độc lập theo thời gian (429 cửa sổ, 2.145 điểm dự báo): giữ nguyên giá trị hiện tại (C1 – Persistence), lặp chu kỳ ngày trước (C2 – Chu kỳ 24 giờ), LSTM nền chưa tinh chỉnh (C3 – Zero-shot) và LSTM học chuyển giao có tinh chỉnh (C4). Kết quả cho thấy C4 đạt sai số thấp nhất và độ giải thích cao nhất với MAE = 1,90 °C, RMSE = 2,52 °C, R² = 0,61 và 64,0% điểm dự báo nằm trong ngưỡng sai số ±2,0 °C (ở mốc +1 giờ đạt MAE = 1,22 °C, RMSE = 1,64 °C, R² = 0,83 và 82,2% trong ngưỡng ±2,0 °C). So với C3 chưa tinh chỉnh (R² = 0,24), bước học chuyển giao trên dữ liệu đo 90 ngày cải thiện RMSE giảm 28,8% và nâng R² thêm 0,37 điểm. Khi áp dụng kiểm định loại bỏ vùng đệm 16 giờ tại ranh giới huấn luyện – kiểm thử, C4 tiếp tục ổn định với MAE = 1,84 °C, RMSE = 2,45 °C và R² = 0,63. Toàn bộ quy trình đã được tích hợp vào hệ thống thực tế gồm máy chủ Flask, cơ sở dữ liệu MySQL, trang web công khai, ứng dụng di động Flutter hỗ trợ tìm đường tránh nóng và cảnh báo tự động qua Telegram theo thang 5 mức của NOAA.",
        indent=0.8, space_after=6, italic=True, size=11.0
    )

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.space_before = Pt(2)
    p_kw.paragraph_format.space_after = Pt(6)
    p_kw.paragraph_format.line_spacing = 1.15
    format_run(p_kw.add_run("Từ khóa: "), size=11.0, bold=True)
    format_run(
        p_kw.add_run("chỉ số nóng bức, dự báo chuỗi thời gian, LSTM, học chuyển giao, hệ thống IoT, cảnh báo nắng nóng đô thị."),
        size=11.0, bold=False
    )

    # ------------------------------------------------------------------
    # ABSTRACT
    # ------------------------------------------------------------------
    p_ab_h = doc.add_paragraph()
    p_ab_h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_ab_h.paragraph_format.space_before = Pt(4)
    p_ab_h.paragraph_format.space_after = Pt(3)
    format_run(p_ab_h.add_run("Abstract"), size=12.0, bold=True, italic=True)

    p_en_t = doc.add_paragraph()
    p_en_t.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_en_t.paragraph_format.left_indent = Cm(1.0)
    p_en_t.paragraph_format.space_before = Pt(0)
    p_en_t.paragraph_format.space_after = Pt(5)
    p_en_t.paragraph_format.line_spacing = 1.15
    format_run(
        p_en_t.add_run("EVALUATING TRANSFER-LEARNING LSTM ON IN-SITU IOT SENSOR DATA FOR SHORT-TERM URBAN HEAT INDEX FORECASTING"),
        size=11.0, bold=True, italic=True
    )

    add_body_para(
        doc,
        "Urban heatwaves combined with high relative humidity pose severe health risks to outdoor workers and commuters, yet conventional weather applications mostly report coarse city-level forecasts that fail to capture hyperlocal microclimates. This study designs, deploys, and evaluates HeatWatch, an integrated IoT and deep learning system combining an in-situ ESP32 sensing station (SHT31 temperature–humidity sensor, ATGM336H GPS, and A7680C 4G LTE MQTT transceiver) with a transfer-learning Long Short-Term Memory (LSTM) model for 5-hour-ahead Heat Index forecasting. The base LSTM network is pre-trained on 279,660 hours of historical meteorological records and subsequently fine-tuned on 90 days (2,160 hours; 2,144 sliding windows of 12-hour input to 5-hour output) of real sensor measurements collected in Phu Hoa, Thu Dau Mot. Four configurations are benchmarked on a chronological hold-out test set (429 windows; 2,145 forecast points): Persistence (C1), 24-hour Seasonal Naive (C2), zero-shot pre-trained LSTM (C3), and fine-tuned transfer-learning LSTM (C4). Experimental results demonstrate that C4 achieves the best overall performance with MAE = 1.90 °C, RMSE = 2.52 °C, R² = 0.61, and 64.0% of forecasts within ±2.0 °C (reaching MAE = 1.22 °C, RMSE = 1.64 °C, R² = 0.83, and 82.2% within ±2.0 °C at the +1h horizon). Fine-tuning on 90 days of local sensor data reduces RMSE by 28.8% and improves R² by 0.37 compared to the zero-shot base model (C3, R² = 0.24). Under a strict 16-hour boundary-purged split, C4 maintains consistent accuracy (MAE = 1.84 °C, RMSE = 2.45 °C, R² = 0.63). The complete pipeline is deployed in production with a Flask–MySQL backend, public web dashboard, Flutter mobile app with heat-aware route recommendation, and automated Telegram alerts following the 5-level NOAA scale.",
        indent=0.8, space_after=8, italic=True, size=11.0
    )

    # ------------------------------------------------------------------
    # 1. GIỚI THIỆU
    # ------------------------------------------------------------------
    add_h1(doc, "1. Giới thiệu")

    add_body_para(
        doc,
        "Biến đổi khí hậu và quá trình đô thị hóa nhanh tại các đô thị phía Nam Việt Nam làm gia tăng tần suất và cường độ các đợt nắng nóng kéo dài. Dưới tác động của hiệu ứng đảo nhiệt đô thị, bề mặt bê tông, nhựa đường và mật độ giao thông cao khiến nhiệt độ cảm nhận ngoài trời tại các trục đường và khu dân cư thường cao hơn đáng kể so với số liệu đo ở các trạm khí tượng chuẩn đặt ngoài khu vực trung tâm. Đối với người lao động ngoài trời, sinh viên và người điều khiển xe máy phải di chuyển hoặc dừng chờ tín hiệu giao thông vào khung giờ trưa – đầu giờ chiều, cảm giác oi bức không chỉ phụ thuộc vào nhiệt độ không khí mà còn chịu chi phối mạnh bởi độ ẩm tương đối. Khi độ ẩm cao, khả năng bay hơi mồ hôi của cơ thể suy giảm, làm tăng nguy cơ kiệt sức do nhiệt và sốc nhiệt [1], [2]."
    )

    add_body_para(
        doc,
        "Vì lý do đó, Cơ quan Khí quyển và Đại dương Quốc gia Hoa Kỳ (NOAA) sử dụng chỉ số nóng bức (Heat Index – HI) như một thước đo chuẩn hóa kết hợp đồng thời nhiệt độ không khí và độ ẩm tương đối nhằm phản ánh nhiệt độ biểu kiến mà cơ thể người thực sự cảm nhận [3]. Tuy nhiên, phần lớn các ứng dụng dự báo thời tiết thương mại hiện nay chỉ cung cấp số liệu tổng quát trên lưới không gian rộng nhiều kilômét và cập nhật theo khung giờ cố định, chưa phản ánh kịp thời biến động vi khí hậu tại từng khu vực cụ thể. Việc triển khai các trạm cảm biến Internet vạn vật (IoT) chi phí thấp, đo trực tiếp tại chỗ và truyền dữ liệu liên tục qua mạng di động 4G mở ra khả năng quan trắc chỉ số nóng bức với độ phân giải thời gian tính bằng giây [4], [5]."
    )

    add_body_para(
        doc,
        "Bên cạnh quan trắc thời gian thực, nhu cầu dự báo ngắn hạn trong khoảng 1 đến 5 giờ tới có ý nghĩa thực tiễn cao giúp người dân chủ động sắp xếp thời điểm di chuyển, chọn lộ trình ít nắng nóng hơn và kích hoạt cảnh báo sớm trước khi chỉ số nóng bức chạm ngưỡng nguy hiểm. Trong bài toán dự báo chuỗi thời gian khí tượng, mạng nơ-ron hồi quy dài – ngắn hạn (Long Short-Term Memory – LSTM) [6] được sử dụng rộng rãi nhờ khả năng nắm bắt mối phụ thuộc phi tuyến và chu kỳ ngày – đêm tốt hơn các mô hình thống kê tuyến tính truyền thống như ARIMA [7], [8]. Tuy nhiên, một khó khăn phổ biến khi triển khai hệ thống IoT mới ngoài thực tế là dữ liệu đo tại chỗ ở giai đoạn đầu còn ngắn (vài tuần đến vài tháng), nếu huấn luyện mạng học sâu từ đầu dễ dẫn đến quá khớp hoặc bỏ sót các quy luật thời tiết theo mùa. Kỹ thuật học chuyển giao (Transfer Learning) [9] giúp giải quyết bài toán này bằng cách tận dụng tri thức động học chuỗi thời gian từ tập dữ liệu khí tượng lớn rồi tinh chỉnh lại trọng số trên dữ liệu cảm biến đo trực tiếp tại địa điểm triển khai [10], [11]."
    )

    add_body_para(
        doc,
        "Nhiều công trình gần đây đã kết hợp cảm biến ESP32/SHT31 với mô hình học sâu để giám sát và dự báo môi trường đô thị [12], [13], nhưng vẫn còn một số khoảng trống khi đưa vào ứng dụng thực tế tại Việt Nam: (i) nhiều nghiên cứu chỉ dừng ở bước dự báo ngoại tuyến trên tập dữ liệu sẵn có mà chưa gắn với trạm đo thực tế truyền dữ liệu qua 4G và cơ chế lọc lỗi phần cứng; (ii) ít công trình đánh giá tách bạch hiệu quả của bước học chuyển giao so với mô hình nền chưa tinh chỉnh và các mô hình cơ sở như Persistence hay Chu kỳ 24 giờ trên cùng tập dữ liệu đo tại chỗ; và (iii) chưa gắn kết quả dự báo theo giờ với hệ thống cảnh báo đa kênh và bài toán hỗ trợ di chuyển thực tế cho người đi xe máy."
    )

    add_body_para(
        doc,
        "Xuất phát từ các yêu cầu trên, nghiên cứu này xây dựng và đánh giá hệ thống HeatWatch với ba đóng góp chính: (1) thiết kế và triển khai hoàn chỉnh trạm quan trắc IoT đo tại chỗ sử dụng ESP32, SHT31, GPS ATGM336H và kết nối 4G MQTT A7680C, thu thập liên tục bộ dữ liệu đo thực tế 90 ngày (2.160 giờ) tại khu vực Phú Hòa, Thủ Dầu Một; (2) đề xuất quy trình huấn luyện LSTM hai giai đoạn theo hướng học chuyển giao (huấn luyện nền trên 279.660 giờ và tinh chỉnh trên 90 ngày dữ liệu cảm biến thực tế) kèm đánh giá so sánh bốn cấu hình theo từng mốc +1 giờ đến +5 giờ và kiểm định loại bỏ vùng đệm ranh giới; (3) tích hợp hoàn chỉnh mô hình dự báo vào nền tảng ứng dụng thực tế gồm máy chủ Flask–MySQL, giao diện web, ứng dụng di động Flutter (hỗ trợ tìm đường tránh nóng và trợ lý giọng nói tiếng Việt) và cảnh báo tự động qua Telegram theo thang 5 mức của NOAA."
    )

    add_body_para(
        doc,
        "Phần còn lại của bài báo được tổ chức như sau: Mục 2 trình bày cơ sở lý thuyết, kiến trúc hệ thống HeatWatch, bộ dữ liệu đo thực tế 90 ngày và phương pháp đánh giá; Mục 3 phân tích kết quả thực nghiệm, so sánh các cấu hình và thảo luận các vấn đề vận hành thực tế; Mục 4 chỉ ra các thách thức và hướng nghiên cứu mở; Mục 5 đưa ra kết luận chung."
    )

    # ------------------------------------------------------------------
    # 2. CƠ SỞ LÝ THUYẾT VÀ PHƯƠNG PHÁP
    # ------------------------------------------------------------------
    add_h1(doc, "2. Cơ sở lý thuyết và phương pháp")

    add_h2(doc, "2.1. Chỉ số nóng bức và thang phân mức cảnh báo NOAA")
    add_body_para(
        doc,
        "Chỉ số nóng bức (Heat Index – HI) được xây dựng từ mô hình sinh lý học nhiệt của Steadman [1] và được xấp xỉ thành phương trình hồi quy đa thức bởi Rothfusz [2] để phục vụ tính toán thời gian thực tại Cơ quan Thời tiết Quốc gia Hoa Kỳ (NWS/NOAA) [3]. Với nhiệt độ không khí T (tính theo °F) và độ ẩm tương đối R (tính theo %), khi nhiệt độ còn thấp (HI < 80 °F, tương đương khoảng 26,7 °C), hệ thống áp dụng công thức đơn giản Steadman:"
    )

    p_eq1 = doc.add_paragraph()
    p_eq1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq1.paragraph_format.space_before = Pt(3)
    p_eq1.paragraph_format.space_after = Pt(4)
    add_rich_runs(p_eq1, [
        "HI", ("đơn giản", {"sub": True}),
        " = 0,5 × [ T + 61,0 + (T − 68,0) × 1,2 + R × 0,094 ]"
    ], size=11.0, italic=True)

    add_body_para(
        doc,
        "Khi giá trị trung bình của công thức đơn giản và T đạt từ 80 °F trở lên, hệ thống tính chỉ số nóng bức bằng phương trình hồi quy đầy đủ 9 hệ số của Rothfusz (kèm các hiệu chỉnh biên khi độ ẩm rất thấp R < 13% hoặc rất cao R > 85%), sau đó quy đổi kết quả về đơn vị độ C (°C):"
    )

    p_eq2 = doc.add_paragraph()
    p_eq2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq2.paragraph_format.space_before = Pt(3)
    p_eq2.paragraph_format.space_after = Pt(5)
    p_eq2.paragraph_format.line_spacing = 1.15
    format_run(
        p_eq2.add_run(
            "HI = −42,379 + 2,04901523T + 10,14333127R − 0,22475541TR − 6,83783×10⁻³T²\n"
            "− 5,481717×10⁻²R² + 1,22874×10⁻³T²R + 8,5282×10⁻⁴TR² − 1,99×10⁻⁶T²R²"
        ),
        size=10.5, italic=True
    )

    add_body_para(
        doc,
        "Trong HeatWatch, phương trình trên được cài đặt đồng bộ cả trên firmware ESP32 lẫn máy chủ Flask để đảm bảo tính nhất quán dữ liệu. Giá trị HI sau khi đo hoặc dự báo được ánh xạ trực tiếp sang thang 5 mức cảnh báo chuẩn NOAA/NWS như trình bày ở Bảng 1."
    )

    add_table_caption(doc, "Bảng 1. Thang phân mức chỉ số nóng bức theo chuẩn NOAA/NWS và cơ chế cảnh báo trong HeatWatch")
    add_styled_table(
        doc,
        headers=["Mức độ", "Khoảng HI (°C)", "Ảnh hưởng sức khỏe", "Hành động trong hệ thống HeatWatch"],
        rows=[
            ["An toàn", "< 27,0", "Điều kiện sinh hoạt bình thường", "Hiển thị trạng thái bình thường trên web/app"],
            ["Thận trọng", "27,0 – 31,9", "Có thể mệt mỏi khi vận động kéo dài", "Hiển thị màu vàng nhẹ, khuyến nghị bổ sung nước"],
            ["Rất thận trọng", "32,0 – 40,9", "Nguy cơ chuột rút, kiệt sức do nhiệt", "Ghi nhận đợt cảnh báo trên web/app, bật thông báo nền Android"],
            ["Nguy hiểm", "41,0 – 53,9", "Nguy cơ cao kiệt sức và say nắng", "Gửi cảnh báo tự động qua Telegram (tối đa 1 tin/30 phút/trạm)"],
            ["Cực kỳ nguy hiểm", "≥ 54,0", "Nguy cơ sốc nhiệt rất cao, đe dọa tính mạng", "Cảnh báo khẩn cấp đa kênh, khuyến cáo ngừng hoạt động ngoài trời"],
        ],
        col_widths_cm=[3.2, 2.5, 4.7, 5.6],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=10.0
    )

    add_h2(doc, "2.2. Mạng nơ-ron hồi quy dài – ngắn hạn (LSTM)")
    p_lstm = doc.add_paragraph()
    p_lstm.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_lstm.paragraph_format.first_line_indent = Cm(0.8)
    p_lstm.paragraph_format.line_spacing = 1.15
    p_lstm.paragraph_format.space_before = Pt(0)
    p_lstm.paragraph_format.space_after = Pt(4)
    add_rich_runs(p_lstm, [
        "Mạng LSTM là một biến thể chuyên dụng của mạng nơ-ron hồi quy (RNN) do Hochreiter và Schmidhuber đề xuất nhằm khắc phục hiện tượng triệt tiêu đạo hàm khi học phụ thuộc dài hạn trên chuỗi thời gian [6]. Tại mỗi bước thời gian t, một tế bào LSTM duy trì trạng thái ô nhớ C",
        ("t", {"sub": True}),
        " và trạng thái ẩn h",
        ("t", {"sub": True}),
        " thông qua ba cổng điều khiển: cổng quên (f",
        ("t", {"sub": True}),
        ") quyết định tỷ lệ thông tin cũ cần loại bỏ, cổng đầu vào (i",
        ("t", {"sub": True}),
        ") chọn lọc thông tin mới đưa vào ô nhớ và cổng đầu ra (o",
        ("t", {"sub": True}),
        ") kiểm soát phần trạng thái được xuất ra ngoài:"
    ], size=11.5)

    p_eq3 = doc.add_paragraph()
    p_eq3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq3.paragraph_format.space_before = Pt(3)
    p_eq3.paragraph_format.space_after = Pt(5)
    p_eq3.paragraph_format.line_spacing = 1.2
    add_rich_runs(p_eq3, [
        "f", ("t", {"sub": True}), " = σ(W", ("f", {"sub": True}), " · [h", ("t−1", {"sub": True}), ", x", ("t", {"sub": True}), "] + b", ("f", {"sub": True}), ") ;   ",
        "i", ("t", {"sub": True}), " = σ(W", ("i", {"sub": True}), " · [h", ("t−1", {"sub": True}), ", x", ("t", {"sub": True}), "] + b", ("i", {"sub": True}), ")\n",
        "C", ("t", {"sub": True}), " = f", ("t", {"sub": True}), " ⊙ C", ("t−1", {"sub": True}), " + i", ("t", {"sub": True}), " ⊙ tanh(W", ("C", {"sub": True}), " · [h", ("t−1", {"sub": True}), ", x", ("t", {"sub": True}), "] + b", ("C", {"sub": True}), ")\n",
        "o", ("t", {"sub": True}), " = σ(W", ("o", {"sub": True}), " · [h", ("t−1", {"sub": True}), ", x", ("t", {"sub": True}), "] + b", ("o", {"sub": True}), ") ;   ",
        "h", ("t", {"sub": True}), " = o", ("t", {"sub": True}), " ⊙ tanh(C", ("t", {"sub": True}), ")"
    ], size=10.5, italic=True)

    add_body_para(
        doc,
        "Trong bài toán dự báo chỉ số nóng bức đô thị, biến động nhiệt – ẩm mang tính chu kỳ ngày – đêm rõ rệt kết hợp với quán tính nhiệt của bề mặt đô thị trong 6 đến 12 giờ trước đó. Do đó, nghiên cứu thiết kế kiến trúc dự báo trực tiếp nhiều bước (direct multi-step forecasting) gồm hai tầng LSTM xếp chồng: đầu vào kích thước (12, 1) tương ứng chuỗi 12 giờ liên tiếp gần nhất → tầng LSTM thứ nhất 64 nút (trả về toàn bộ chuỗi) → Dropout 0,2 → tầng LSTM thứ hai 32 nút → Dropout 0,2 → tầng Dense 16 nút (hàm kích hoạt ReLU) → tầng đầu ra Dense 5 nút dự báo đồng thời 5 mốc +1h, +2h, +3h, +4h và +5h. Thiết kế xuất trực tiếp 5 mốc giúp tránh hiện tượng tích lũy sai số thường gặp ở phương pháp dự báo đệ quy từng bước [8]. Toàn bộ dữ liệu đầu vào được chuẩn hóa về đoạn [0, 1] bằng phép biến đổi Min-Max; hàm mất mát là sai số bình phương trung bình (MSE), tối ưu bằng thuật toán Adam [14] kết hợp dừng sớm (Early Stopping) theo mất mát trên tập kiểm định."
    )

    add_h2(doc, "2.3. Học chuyển giao cho chuỗi thời gian khí tượng cục bộ")
    add_body_para(
        doc,
        "Huấn luyện mạng học sâu trực tiếp trên dữ liệu của một trạm IoT mới triển khai thường gặp hai hạn chế: số lượng mẫu theo giờ còn hạn chế nên dễ quá khớp, và mô hình khó học đủ sự đa dạng của các hình thế thời tiết cực đoan. Học chuyển giao (Transfer Learning) giải quyết hạn chế này bằng quy trình hai giai đoạn [9], [10]:"
    )
    add_bullet_para(
        doc,
        "Giai đoạn 1 – Huấn luyện nền (Pre-training): ",
        "Mạng LSTM được huấn luyện trên tập dữ liệu khí tượng lịch sử quy mô lớn gồm 279.660 giờ quan trắc (tương đương 220.867 mẫu huấn luyện và 55.217 mẫu kiểm thử). Ở giai đoạn này, mô hình học được hình dạng tổng quát của chu kỳ nhiệt ngày – đêm, tốc độ tăng nhiệt buổi sáng và quán tính hạ nhiệt về đêm. Trên tập kiểm thử nền, mô hình đạt MAE = 1,01 °C, RMSE = 1,40 °C và R² = 0,77 (riêng mốc +1h đạt MAE = 0,60 °C và R² = 0,92)."
    )
    add_bullet_para(
        doc,
        "Giai đoạn 2 – Tinh chỉnh cục bộ (Fine-tuning): ",
        "Trọng số của mô hình nền được giữ làm điểm khởi tạo và tinh chỉnh trên tập dữ liệu đo thực tế 90 ngày (2.160 giờ) từ trạm IoT đặt tại Phú Hòa, Thủ Dầu Một với tốc độ học nhỏ (learning rate = 3×10⁻⁴, kích thước lô 16, tối đa 40 epoch kèm dừng sớm). Tốc độ học thấp giúp mạng điều chỉnh phân bố đặc trưng theo vi khí hậu đặc thù của điểm đo (biên độ nhiệt – ẩm địa phương, quán tính tỏa nhiệt mặt đường) mà không phá hủy tri thức nền đã học ở Giai đoạn 1."
    )

    add_h2(doc, "2.4. Kiến trúc hệ thống HeatWatch đề xuất")
    add_body_para(
        doc,
        "Hình 1 minh họa kiến trúc tổng thể của hệ thống HeatWatch gồm hai luồng xử lý tách biệt nhưng liên thông chặt chẽ: luồng thu thập dữ liệu đo thực tế từ thiết bị phần cứng ngoài trời và luồng dự báo – cảnh báo đa kênh."
    )

    add_figure(
        doc,
        "fig1_kien_truc_heatwatch.png",
        "Hình 1. Kiến trúc quy trình thu thập dữ liệu IoT và dự báo ngắn hạn chỉ số nóng bức trong hệ thống HeatWatch",
        width_cm=15.5
    )

    add_bullet_para(
        doc,
        "Tầng cảm biến và truyền dẫn 4G: ",
        "Trạm đo sử dụng vi điều khiển ESP32 [15] kết nối cảm biến nhiệt độ – độ ẩm chính xác cao SHT31 qua giao tiếp I²C (độ chính xác danh định ±0,2 °C và ±2% RH [16]), module định vị GPS ATGM336H qua UART1, cảm biến mưa LM393 (áp dụng cơ chế trễ ngưỡng và xác nhận 3 lần liên tiếp để chống nhiễu), cảm biến bụi Sharp GP2Y1010AU0F và màn hình OLED SSD1306 hiển thị tại chỗ. Dữ liệu được đóng gói JSON và gửi định kỳ 10 giây/lần qua module 4G LTE SIMCom A7680C [17] bằng giao thức MQTT [18], cho phép trạm vận hành độc lập ngoài trời mà không phụ thuộc Wi-Fi."
    )
    add_bullet_para(
        doc,
        "Tầng xử lý máy chủ và lưu trữ: ",
        "Máy chủ viết bằng Python Flask nhận luồng MQTT thông qua paho-mqtt, kiểm tra tính hợp lệ vật lý (chặn nhiệt độ ngoài dải [−20; 80] °C, độ ẩm ngoài [0; 100]%, tọa độ GPS rỗng hoặc cờ báo lỗi phần cứng của từng module) trước khi lưu vào cơ sở dữ liệu MySQL (7 bảng chính quản lý thiết bị, lịch sử cảm biến, chẩn đoán phần cứng, tài khoản, phiên đăng nhập, liên kết Telegram và yêu cầu hỗ trợ). Các bản ghi 10 giây được tổng hợp thành chuỗi trung bình theo từng giờ để phục vụ suy luận LSTM và tinh chỉnh định kỳ hàng tuần (chỉ thay thế mô hình mới khi RMSE cải thiện)."
    )
    add_bullet_para(
        doc,
        "Tầng dự báo, cảnh báo và ứng dụng người dùng: ",
        "Khi có đủ 12 giờ liên tục (cho phép nội suy tuyến tính tối đa khoảng trống ≤ 2 giờ; nếu gián đoạn lâu hơn hệ thống chủ động báo thiếu dữ liệu thay vì sinh dự báo không có căn cứ), mô hình LSTM dự báo 5 mốc +1h đến +5h. Kết quả được đẩy trực tiếp qua Server-Sent Events (SSE) tới website công khai, trang quản trị, ứng dụng di động Flutter (tích hợp tìm đường xe máy tránh nóng xếp hạng tuyến theo chỉ số nóng bức dọc hành trình và trợ lý giọng nói tiếng Việt) và kênh Telegram tự động khi HI ≥ 41 °C."
    )

    add_h2(doc, "2.5. Bộ dữ liệu đo thực tế 90 ngày và quy trình đánh giá")
    add_body_para(
        doc,
        "Bộ dữ liệu đánh giá cục bộ được thu thập liên tục từ trạm IoT HeatWatch (mã thiết bị ESP32_01) đặt tại khu vực phường Phú Hòa, Thủ Dầu Một trong thời gian 90 ngày liên tục, tương ứng 2.160 giờ quan trắc (tổng hợp từ khoảng 777.600 bản ghi gốc đo ở chu kỳ 10 giây/lần). Sau khi lọc ngoại lai vật lý và gom trung bình theo khung 1 giờ, chuỗi dữ liệu được biến đổi thành các cửa sổ trượt liên tiếp dài 17 giờ (12 giờ đầu vào và 5 giờ đầu ra), tạo ra tổng cộng 2.144 cửa sổ hợp lệ."
    )

    add_body_para(
        doc,
        "Để đảm bảo quy trình đánh giá trung thực với bối cảnh triển khai thực tế và tránh rò rỉ thông tin từ tương lai, bộ dữ liệu 90 ngày được chia chặt chẽ theo trình tự thời gian (chronological split) với tỷ lệ 80% / 20%: 72 ngày đầu tiên (1.728 giờ, tạo thành 1.715 cửa sổ mẫu) dùng cho huấn luyện tinh chỉnh và 18 ngày cuối cùng (432 giờ, tạo thành 429 cửa sổ mẫu, tương ứng 2.145 điểm dự báo trên cả 5 mốc) làm tập kiểm thử độc lập. Bộ chuẩn hóa Min-Max chỉ được khớp trên tập huấn luyện. Ngoài ra, vì cửa sổ cuối cùng của tập huấn luyện và các cửa sổ đầu tiên của tập kiểm thử có thể chia sẻ một phần giờ chồng lấn trong vùng biên 16 giờ, nghiên cứu thực hiện thêm phép kiểm định loại bỏ vùng đệm 16 giờ (purged split), giữ lại 413 cửa sổ kiểm thử (2.065 điểm dự báo) hoàn toàn tách biệt về thời gian. Cấu trúc tổng thể của hai tập dữ liệu được tóm tắt tại Bảng 2."
    )

    add_table_caption(doc, "Bảng 2. Cấu trúc bộ dữ liệu huấn luyện nền và bộ dữ liệu đo thực tế 90 ngày tại trạm Phú Hòa")
    add_styled_table(
        doc,
        headers=["Tập dữ liệu", "Quy mô thời gian", "Tổng số cửa sổ", "Phân chia Train / Test", "Mục đích sử dụng"],
        rows=[
            ["Dữ liệu nền khí tượng", "279.660 giờ (~31,9 năm)", "276.084", "220.867 / 55.217 (80/20)", "Huấn luyện nền (Pre-training) mô hình LSTM"],
            ["Dữ liệu đo thật ESP32 (Đầy đủ)", "90 ngày (2.160 giờ)", "2.144", "1.715 / 429 (80/20)", "Tinh chỉnh cục bộ & đánh giá chính (2.145 điểm)"],
            ["Dữ liệu đo thật ESP32 (Purged)", "90 ngày (bỏ biên 16 giờ)", "2.128", "1.715 / 413 (tách biên)", "Kiểm định chặt chống rò rỉ biên (2.065 điểm)"],
        ],
        col_widths_cm=[3.9, 3.2, 2.2, 3.2, 3.5],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=10.0
    )

    add_body_para(
        doc,
        "Bốn cấu hình dự báo được so sánh trực tiếp trên cùng tập kiểm thử 18 ngày cuối của bộ dữ liệu đo thực tế 90 ngày:"
    )
    add_bullet_para(doc, "(C1) Persistence (mô hình duy trì): ", "Giả định chỉ số nóng bức ở cả 5 mốc tương lai (+1h đến +5h) giữ nguyên bằng giá trị đo được ở giờ hiện tại t. Đây là đường cơ sở kinh điển trong khí tượng ngắn hạn.")
    add_bullet_para(doc, "(C2) Chu kỳ 24 giờ (Seasonal Naive 24h): ", "Lấy đúng giá trị đo được cùng khung giờ của ngày hôm trước (t + h − 24) làm dự báo cho mốc t + h, đại diện cho đường cơ sở khai thác trực tiếp tính tuần hoàn ngày – đêm.")
    add_bullet_para(doc, "(C3) LSTM nền chưa tinh chỉnh (Zero-shot): ", "Sử dụng trực tiếp mô hình LSTM đã huấn luyện nền trên 279.660 giờ khí tượng để suy luận trên trạm Phú Hòa mà không tinh chỉnh lại trọng số.")
    add_bullet_para(doc, "(C4) LSTM học chuyển giao có tinh chỉnh (Đề xuất): ", "Khởi tạo từ mô hình nền C3 và tinh chỉnh trên 72 ngày đầu của bộ dữ liệu đo thực tế 90 ngày tại trạm ESP32_01.")

    add_h2(doc, "2.6. Chỉ số đánh giá và phương pháp phân tích")
    p_m = doc.add_paragraph()
    p_m.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_m.paragraph_format.first_line_indent = Cm(0.8)
    p_m.paragraph_format.line_spacing = 1.15
    p_m.paragraph_format.space_before = Pt(0)
    p_m.paragraph_format.space_after = Pt(4)
    add_rich_runs(p_m, [
        "Hiệu năng dự báo được đo lường đồng thời bằng bốn chỉ số tiêu chuẩn trong bài toán hồi quy chuỗi thời gian [19], tính chung cho toàn bộ 5 mốc và tách riêng theo từng mốc từ +1h đến +5h: Sai số tuyệt đối trung bình (MAE, đơn vị °C) đo độ lệch trung bình dễ diễn giải trực tiếp; Căn bậc hai sai số bình phương trung bình (RMSE, đơn vị °C) phạt nặng các sai số lớn vào giờ cao điểm nắng nóng; Hệ số xác định (R²) đánh giá tỷ lệ phương sai của chuỗi thực tế được mô hình giải thích; và Tỷ lệ dự báo nằm trong ngưỡng sai số chấp nhận được (|y",
        ("thực", {"sub": True}), " − y", ("dự báo", {"sub": True}),
        "| ≤ 1,0 °C, ≤ 1,5 °C và ≤ 2,0 °C), phản ánh mức độ tin cậy khi phân mức cảnh báo NOAA. Các công thức định nghĩa như sau:"
    ], size=11.5)

    p_eq4 = doc.add_paragraph()
    p_eq4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq4.paragraph_format.space_before = Pt(3)
    p_eq4.paragraph_format.space_after = Pt(5)
    p_eq4.paragraph_format.line_spacing = 1.15
    add_rich_runs(p_eq4, [
        "MAE = (1/N) Σ |y", ("i", {"sub": True}), " − ŷ", ("i", {"sub": True}), "| ;   ",
        "RMSE = √[ (1/N) Σ (y", ("i", {"sub": True}), " − ŷ", ("i", {"sub": True}), ")² ] ;   ",
        "R² = 1 − [ Σ (y", ("i", {"sub": True}), " − ŷ", ("i", {"sub": True}), ")² / Σ (y", ("i", {"sub": True}), " − ȳ)² ]"
    ], size=10.5, italic=True)

    # ------------------------------------------------------------------
    # 3. KẾT QUẢ VÀ THẢO LUẬN
    # ------------------------------------------------------------------
    add_h1(doc, "3. Kết quả và thảo luận")

    add_h2(doc, "3.1. So sánh hiệu năng tổng thể giữa các cấu hình")
    add_body_para(
        doc,
        "Bảng 3 tổng hợp kết quả đánh giá tổng thể trên cả 5 mốc dự báo (+1h đến +5h) của bốn cấu hình trên tập kiểm thử đo thực tế (429 cửa sổ = 2.145 điểm dự báo), kèm kết quả đối chiếu khi loại bỏ vùng đệm 16 giờ tại biên huấn luyện – kiểm thử (413 cửa sổ = 2.065 điểm dự báo). Hình 2 trực quan hóa chênh lệch MAE, RMSE và R² giữa các cấu hình."
    )

    add_table_caption(doc, "Bảng 3. Hiệu năng tổng thể 5 giờ của bốn cấu hình trên tập kiểm thử đo thực tế (trong ngoặc là kết quả kiểm định purged loại bỏ vùng đệm 16 giờ)")
    add_styled_table(
        doc,
        headers=["Cấu hình mô hình", "MAE (°C)", "RMSE (°C)", "R²", "Tỷ lệ ≤ 2,0 °C (%)"],
        rows=[
            ["C1 – Persistence", "2,82 (2,79)", "3,86 (3,82)", "0,09 (0,10)", "52,1 (52,4)"],
            ["C2 – Chu kỳ 24 giờ", "1,90 (1,96)", "2,69 (2,76)", "0,56 (0,53)", "64,0 (62,4)"],
            ["C3 – LSTM nền (Zero-shot)", "2,69 (2,68)", "3,54 (3,52)", "0,24 (0,24)", "47,5 (47,6)"],
            ["C4 – LSTM tinh chỉnh (Đề xuất)", "1,90 (1,84)", "2,52 (2,45)", "0,61 (0,63)", "64,0 (66,1)"],
        ],
        col_widths_cm=[5.6, 2.5, 2.5, 2.5, 2.9],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        bold_rows=[3],
        font_size=10.5
    )

    add_figure(
        doc,
        "fig2_so_sanh_cau_hinh.png",
        "Hình 2. So sánh sai số MAE, RMSE và hệ số xác định R² tổng thể 5 giờ giữa bốn cấu hình",
        width_cm=15.4
    )

    add_body_para(
        doc,
        "Kết quả thực nghiệm chỉ ra ba nhận định quan trọng. Thứ nhất, đường cơ sở C1 (Persistence) cho sai số rất cao (MAE = 2,82 °C, RMSE = 3,86 °C, R² = 0,09) bởi chỉ số nóng bức đô thị thay đổi rất nhanh theo chu kỳ bức xạ mặt trời trong ngày; giả định nhiệt độ cảm nhận giữ nguyên sau 3–5 giờ gần như mất hoàn toàn khả năng giải thích. Thứ hai, C3 (LSTM nền chưa tinh chỉnh) dù đạt hiệu năng rất cao trên tập khí tượng nền (R² = 0,77), nhưng khi áp dụng trực tiếp (zero-shot) lên dữ liệu cảm biến đo tại chỗ ở Phú Hòa lại suy giảm mạnh xuống MAE = 2,69 °C, RMSE = 3,54 °C và R² = 0,24, với chỉ 47,5% điểm dự báo nằm trong ngưỡng ±2,0 °C. Hiện tượng dịch chuyển miền (domain shift) này bắt nguồn từ sự khác biệt giữa phân bố dữ liệu khí tượng diện rộng và đặc trưng vi khí hậu nóng ẩm đặc thù đo trực tiếp tại bề mặt đô thị Thủ Dầu Một."
    )

    add_body_para(
        doc,
        "Thứ ba, khi áp dụng học chuyển giao bằng bước tinh chỉnh trên bộ dữ liệu đo thực tế 90 ngày (C4), hiệu năng mô hình phục hồi và vượt trội toàn diện: MAE giảm từ 2,69 °C xuống 1,90 °C (giảm 29,4%), RMSE giảm từ 3,54 °C xuống 2,52 °C (giảm 28,8%), R² tăng mạnh từ 0,24 lên 0,61 và tỷ lệ dự báo đạt sai số ≤ 2,0 °C tăng từ 47,5% lên 64,0%. So với đường cơ sở rất mạnh là C2 (Chu kỳ 24 giờ, MAE = 1,90 °C, RMSE = 2,69 °C, R² = 0,56), mô hình C4 đạt RMSE thấp hơn 0,17 °C và R² cao hơn 0,05 điểm trên tập đầy đủ; đáng chú ý hơn, trên tập kiểm định nghiêm ngặt loại bỏ vùng đệm 16 giờ (purged), ưu thế của C4 càng rõ nét hơn (MAE = 1,84 °C so với 1,96 °C của C2; RMSE = 2,45 °C so với 2,76 °C; R² = 0,63 so với 0,53; tỷ lệ ≤ 2,0 °C đạt 66,1% so với 62,4%). Điều này chứng tỏ hiệu năng của C4 không phải do rò rỉ vùng biên mà xuất phát từ năng lực học thực chất quy luật biến thiên nhiệt – ẩm cục bộ."
    )

    add_h2(doc, "3.2. Phân tích sai số theo từng mốc dự báo (+1h đến +5h)")
    add_body_para(
        doc,
        "Để đánh giá độ tin cậy theo tầm dự báo phục vụ cảnh báo sớm và lập kế hoạch di chuyển, Bảng 4 và Hình 3 trình bày chi tiết các chỉ số MAE, RMSE, R² và tỷ lệ sai số ≤ 2,0 °C tại từng mốc từ +1 giờ đến +5 giờ của cả bốn cấu hình."
    )

    add_table_caption(doc, "Bảng 4. Kết quả đánh giá chi tiết theo từng mốc thời gian dự báo (+1h đến +5h)")
    add_styled_table(
        doc,
        headers=["Mốc", "Cấu hình", "MAE (°C)", "RMSE (°C)", "R²", "Tỷ lệ ≤ 1,0 °C (%)", "Tỷ lệ ≤ 2,0 °C (%)"],
        rows=[
            ["+1h", "C1 – Persistence", "1,31", "1,80", "0,80", "51,6", "79,8"],
            ["+1h", "C2 – Chu kỳ 24h", "1,91", "2,70", "0,55", "—", "63,4"],
            ["+1h", "C3 – LSTM nền", "1,49", "1,92", "0,77", "44,1", "72,8"],
            ["+1h", "C4 – LSTM tinh chỉnh", "1,22", "1,64", "0,83", "52,6", "82,2"],
            ["+2h", "C1 – Persistence", "2,17", "2,93", "0,48", "36,2", "57,7"],
            ["+2h", "C2 – Chu kỳ 24h", "1,90", "2,69", "0,56", "—", "63,8"],
            ["+2h", "C3 – LSTM nền", "2,21", "2,82", "0,51", "29,1", "51,6"],
            ["+2h", "C4 – LSTM tinh chỉnh", "1,72", "2,26", "0,69", "39,0", "67,1"],
            ["+3h", "C1 – Persistence", "2,91", "3,82", "0,12", "30,5", "47,4"],
            ["+3h", "C2 – Chu kỳ 24h", "1,89", "2,68", "0,56", "—", "64,3"],
            ["+3h", "C3 – LSTM nền", "2,79", "3,56", "0,23", "25,4", "44,1"],
            ["+3h", "C4 – LSTM tinh chỉnh", "2,05", "2,65", "0,57", "32,9", "58,2"],
            ["+4h", "C1 – Persistence", "3,56", "4,57", "−0,26", "23,5", "41,8"],
            ["+4h", "C2 – Chu kỳ 24h", "1,89", "2,68", "0,57", "—", "64,3"],
            ["+4h", "C3 – LSTM nền", "3,29", "4,15", "−0,04", "16,9", "37,6"],
            ["+4h", "C4 – LSTM tinh chỉnh", "2,17", "2,82", "0,52", "29,1", "59,2"],
            ["+5h", "C1 – Persistence", "4,15", "5,21", "−0,64", "19,7", "33,8"],
            ["+5h", "C2 – Chu kỳ 24h", "1,89", "2,68", "0,57", "—", "64,3"],
            ["+5h", "C3 – LSTM nền", "3,67", "4,60", "−0,28", "18,3", "31,5"],
            ["+5h", "C4 – LSTM tinh chỉnh", "2,37", "2,99", "0,46", "21,6", "53,5"],
        ],
        col_widths_cm=[1.2, 4.3, 1.8, 2.0, 1.6, 2.6, 2.5],
        alignments=[
            WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.CENTER
        ],
        bold_rows=[3, 7, 11, 15, 19],
        font_size=9.5
    )

    add_figure(
        doc,
        "fig3_theo_moc_du_bao.png",
        "Hình 3. Biến thiên sai số MAE và hệ số xác định R² theo mốc dự báo (+1h đến +5h) của bốn cấu hình",
        width_cm=15.4
    )

    add_body_para(
        doc,
        "Biểu đồ ở Hình 3 bộc lộ rõ đặc tính động học của từng phương pháp. Ở các mốc ngắn (+1h và +2h), C4 vượt trội tuyệt đối so với mọi cấu hình: tại +1h, C4 đạt MAE = 1,22 °C, RMSE = 1,64 °C, R² = 0,83 và có tới 82,2% điểm dự báo nằm trong sai số ±2,0 °C (52,6% trong sai số ±1,0 °C); tại +2h, C4 đạt MAE = 1,72 °C và R² = 0,69, thấp hơn C2 (1,90 °C) và C1 (2,17 °C). Ở mốc +3h, C4 vẫn giữ RMSE thấp hơn C2 (2,65 °C so với 2,68 °C) và R² cao hơn (0,57 so với 0,56). Trong khi đó, từ mốc +4h trở đi, cả C1 và C3 đều rơi xuống vùng R² âm (lần lượt −0,26 / −0,64 và −0,04 / −0,28), cho thấy khả năng ngoại suy bị phá vỡ; ngược lại C4 vẫn duy trì R² dương ổn định (0,52 tại +4h và 0,46 tại +5h) dù sai số nhỉnh hơn nhẹ so với C2 ở +4h/+5h do mô hình chỉ sử dụng 12 giờ gần nhất chưa nhìn thấy trực tiếp giá trị cùng giờ ngày hôm trước (24 giờ trước)."
    )

    add_figure(
        doc,
        "fig4_thuc_te_vs_du_bao.png",
        "Hình 4. Đối chiếu chuỗi chỉ số nóng bức đo thực tế bằng cảm biến SHT31 và giá trị dự báo +1h của mô hình C4 trong 96 giờ liên tục",
        width_cm=15.4
    )

    add_body_para(
        doc,
        "Hình 4 minh họa đường dự báo +1h của C4 bám sát chuỗi thực đo SHT31 trong 4 ngày liên tục (96 giờ), đặc biệt phản ánh chính xác nhịp tăng nhiệt từ 07:00 đến 13:00 và thời điểm vượt ngưỡng Rất thận trọng của NOAA (32 °C). Các điểm lệch cục bộ lớn nhất (khoảng 2,5–3,5 °C) thường xảy ra khi xuất hiện mưa giông nhiệt đột ngột vào cuối buổi chiều khiến chỉ số nóng bức giảm sâu trong vòng 1 giờ — hiện tượng thời tiết ngoại sinh mà chuỗi đơn biến chỉ số nóng bức chưa có biến báo trước như áp suất khí quyển hay lượng mây."
    )

    add_h2(doc, "3.3. Kiểm thử phần cứng và triển khai hệ thống thực tế")
    add_body_para(
        doc,
        "Song song với đánh giá mô hình học sâu, toàn bộ hệ thống HeatWatch đã được kiểm thử tích hợp từ mạch phần cứng ESP32 thật, máy chủ Flask–MySQL, giao diện web, ứng dụng di động Flutter cho tới luồng cảnh báo Telegram và trợ lý giọng nói. Bảng 5 tóm tắt các chỉ tiêu vận hành thực tế đã đo đạc và xác minh."
    )

    add_table_caption(doc, "Bảng 5. Kết quả kiểm thử phần cứng trạm đo ESP32 và vận hành thực tế hệ thống HeatWatch")
    add_styled_table(
        doc,
        headers=["Thành phần kiểm thử", "Thông số / Kịch bản đánh giá", "Kết quả đo thực tế"],
        rows=[
            ["Firmware ESP32 + 4G MQTT", "Biên dịch lõi ESP32 3.3.11; gửi gói JSON chu kỳ 10 giây qua LTE A7680C", "Chiếm 27% Flash, 7% RAM; cường độ tín hiệu CSQ 27/31; truyền ổn định 10 giây/lần"],
            ["Cảm biến SHT31 & GPS", "Kiểm tra trực tiếp trên mạch ngoài trời", "Đọc ổn định nhiệt độ/độ ẩm; GPS khóa 29 vệ tinh (HDOP 0,5); mất fix tự giữ tọa độ hợp lệ cuối"],
            ["Kiểm thử đơn vị & tích hợp", "Bộ test tự động backend (Python unittest) và ứng dụng Flutter", "Hoàn thiện bộ kiểm thử hồi quy cho API, CSDL, thang NOAA, dẫn đường và trợ lý (283/283 test Flutter đạt)"],
            ["Đánh giá trợ lý giọng nói AI", "284 câu hỏi tiếng Việt (17 nhóm nghiệp vụ, giờ đi trong 5h, ngoài phạm vi)", "Độ chính xác 253/284 câu (89,1%); 78/78 câu mẫu nghiệp vụ; nhận dạng giọng nói offline Vosk < 0,5 giây"],
            ["Cảnh báo & Tìm đường tránh nóng", "Phát trực tiếp SSE, Telegram khi HI ≥ 41 °C; xếp hạng tối đa 3 tuyến xe máy", "Gửi tin Telegram thành công kèm tọa độ Google Maps; xếp hạng tuyến theo HI dọc đường và cảnh báo mưa tại trạm"],
        ],
        col_widths_cm=[3.8, 5.8, 6.4],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=10.0
    )

    add_h2(doc, "3.4. Thảo luận về độ tin cậy cảm biến và an toàn vận hành")
    add_body_para(
        doc,
        "Triển khai hệ thống IoT ngoài trời cho thấy chất lượng dự báo phụ thuộc trực tiếp vào độ sạch và tính liên tục của dữ liệu cảm biến. Trong quá trình vận hành thực tế, HeatWatch đối mặt với ba nhóm rủi ro điển hình: (a) nhiễu hoặc lỗi phần cứng cục bộ (chẳng hạn mất giao tiếp I²C với SHT31 hoặc cảm biến bụi chưa hiệu chuẩn); (b) gián đoạn đường truyền 4G ngắn hạn tạo khoảng trống trong chuỗi giờ; và (c) sai lệch vị trí khi GPS mất tín hiệu trong khu vực bị che khuất."
    )
    add_body_para(
        doc,
        "Để giảm thiểu các rủi ro này, kiến trúc HeatWatch áp dụng bốn nguyên tắc bảo vệ nhất quán từ mạch tới máy chủ: (1) firmware gửi kèm khối chẩn đoán trạng thái từng module; khi SHT31 báo lỗi, mạch không phát số đo giả và máy chủ loại trừ bản ghi đó khỏi lịch sử huấn luyện; (2) cơ chế nội suy tuyến tính chỉ được phép bù tối đa khoảng trống ≤ 2 giờ liên tiếp — nếu trạm mất tín hiệu lâu hơn, API dự báo trả về trạng thái thiếu dữ liệu minh bạch thay vì suy diễn sai; (3) quy trình tự động tinh chỉnh lại mô hình định kỳ hàng tuần chỉ cập nhật trọng số sản xuất khi RMSE trên tập kiểm thử mới thấp hơn mô hình đang chạy; và (4) cảm biến bụi chưa hiệu chuẩn với thiết bị chuẩn chỉ hiển thị ở mức tham khảo, không đưa vào luồng cảnh báo tự động."
    )

    # ------------------------------------------------------------------
    # 4. THÁCH THỨC VÀ HƯỚNG NGHIÊN CỨU MỞ
    # ------------------------------------------------------------------
    add_h1(doc, "4. Thách thức và hướng nghiên cứu mở")

    add_body_para(
        doc,
        "Mặc dù hệ thống HeatWatch đã chứng minh tính khả thi về cả phần cứng IoT lẫn mô hình LSTM học chuyển giao trên 90 ngày dữ liệu đo thực tế, nghiên cứu vẫn tồn tại bốn thách thức chính cần tiếp tục giải quyết trong các công trình kế tiếp:"
    )

    add_body_para(
        doc,
        "Thách thức thứ nhất nằm ở không gian đặc trưng đầu vào và độ dài cửa sổ nhìn lại. Mô hình hiện tại chỉ sử dụng chuỗi đơn biến chỉ số nóng bức trong 12 giờ gần nhất nên chưa nắm bắt được các yếu tố vật lý gây biến động đột ngột như tốc độ gió, bức xạ mặt trời, áp suất khí quyển hay thông tin tuần hoàn theo giờ trong ngày (sin/cos của giờ và tháng). Việc mở rộng cửa sổ đầu vào lên 24 giờ và bổ sung biến đa chiều kết hợp đặc trưng thời gian kỳ vọng sẽ cải thiện rõ rệt độ chính xác ở các mốc xa +4h và +5h — nơi đường cơ sở Chu kỳ 24 giờ đang tỏ ra cạnh tranh."
    )

    add_body_para(
        doc,
        "Thách thức thứ hai là độ phủ không gian và tính mùa vụ dài hạn. Bộ dữ liệu đo thực tế 90 ngày (2.160 giờ) tại một trạm vật lý đã đủ để tinh chỉnh hiệu quả theo đặc trưng vi khí hậu tại điểm đặt, nhưng chưa bao phủ trọn vẹn chu kỳ 12 tháng giữa mùa khô nắng gắt và mùa mưa chuyển mùa của khu vực Nam Bộ. Bên cạnh đó, để bài toán tìm đường tránh nóng đạt độ phân giải không gian cao trên toàn đô thị, cần mở rộng triển khai mạng lưới nhiều trạm IoT vật lý đặt tại các nút giao thông trọng điểm kết hợp kỹ thuật nội suy không gian – thời gian (như mạng nơ-ron đồ thị Spatio-Temporal GNN) [20]."
    )

    add_body_para(
        doc,
        "Thách thức thứ ba liên quan đến phần cứng nguồn nuôi và hiệu chuẩn cảm biến ngoài trời. Trạm nguyên mẫu hiện cấp nguồn 5 V qua cổng USB-C, cần hoàn thiện mạch hạ áp 12 V xuống 5 V kết hợp tấm pin năng lượng mặt trời và ắc quy dự phòng để hoạt động hoàn toàn tự chủ ngoài trời dài ngày, đồng thời hiệu chuẩn cảm biến bụi GP2Y1010 với máy đo chuẩn quốc gia để mở rộng sang cảnh báo chất lượng không khí."
    )

    add_body_para(
        doc,
        "Thách thức thứ tư là so sánh sâu hơn với các kiến trúc chuỗi thời gian hiện đại. Các nghiên cứu tiếp theo sẽ đối chiếu LSTM học chuyển giao với các kiến trúc nhẹ như GRU, TCN, PatchTST hoặc LightGBM kết hợp đặc trưng trễ trên cùng tập dữ liệu đa mùa, đồng thời đánh giá khả năng lượng tử hóa mô hình để suy luận trực tiếp tại biên (Edge AI) trên vi điều khiển hoặc thiết bị di động khi mất kết nối mạng."
    )

    # ------------------------------------------------------------------
    # 5. KẾT LUẬN
    # ------------------------------------------------------------------
    add_h1(doc, "5. Kết luận")

    add_body_para(
        doc,
        "Bài báo đã trình bày thiết kế, triển khai và đánh giá thực nghiệm hệ thống HeatWatch — một giải pháp tổng thể kết hợp trạm quan trắc IoT đo trực tiếp tại chỗ và mô hình học sâu LSTM áp dụng học chuyển giao để dự báo ngắn hạn chỉ số nóng bức đô thị trong 5 giờ tới. Trên bộ dữ liệu đo thực tế liên tục 90 ngày (2.160 giờ, tương đương 2.144 cửa sổ) tại khu vực Phú Hòa, Thủ Dầu Một, mô hình LSTM tinh chỉnh (C4) đạt MAE = 1,90 °C, RMSE = 2,52 °C, R² = 0,61 và 64,0% điểm dự báo trong ngưỡng sai số ±2,0 °C; riêng tại mốc +1 giờ đạt MAE = 1,22 °C, RMSE = 1,64 °C, R² = 0,83 và tỷ lệ chính xác trong ngưỡng ±2,0 °C đạt 82,2%."
    )

    add_body_para(
        doc,
        "Kết quả so sánh bốn cấu hình khẳng định vai trò thiết yếu của bước học chuyển giao trên dữ liệu cảm biến cục bộ: so với mô hình nền chưa tinh chỉnh (C3, R² = 0,24), tinh chỉnh trên 90 ngày dữ liệu đo thật giúp giảm 28,8% RMSE và tăng 0,37 điểm R², đồng thời vượt trội các đường cơ sở Persistence và Chu kỳ 24 giờ trên cả tập kiểm thử đầy đủ lẫn tập kiểm định loại bỏ vùng đệm 16 giờ (MAE = 1,84 °C, RMSE = 2,45 °C, R² = 0,63). Toàn bộ chuỗi xử lý đã vận hành đồng bộ từ mạch ESP32/4G MQTT tới máy chủ Flask–MySQL, giao diện web, ứng dụng Flutter tích hợp tìm đường tránh nóng, trợ lý giọng nói tiếng Việt và cảnh báo tự động Telegram theo thang NOAA. Trong thời gian tới, nghiên cứu sẽ mở rộng mô hình sang đầu vào đa biến 24 giờ, tăng mật độ trạm đo vật lý ngoài trời và tiếp tục thu thập dữ liệu xuyên mùa để nâng cao độ tin cậy dự báo ở các mốc xa."
    )

    # ------------------------------------------------------------------
    # TÀI LIỆU THAM KHẢO
    # ------------------------------------------------------------------
    p_ref_h = doc.add_paragraph()
    p_ref_h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ref_h.paragraph_format.space_before = Pt(14)
    p_ref_h.paragraph_format.space_after = Pt(8)
    p_ref_h.paragraph_format.keep_with_next = True
    format_run(p_ref_h.add_run("TÀI LIỆU THAM KHẢO"), size=12.0, bold=True)

    # Format references with italicized journal / conference / book names (IEEE style)
    references = [
        ('[1] R. G. Steadman, “The assessment of sultriness. Part I: A temperature-humidity index based on human physiology and clothing science,” ', 'J. Appl. Meteorol.', ', vol. 18, no. 7, pp. 861–873, 1979, doi: 10.1175/1520-0450(1979)018<0861:TAOSPI>2.0.CO;2.'),
        ('[2] L. P. Rothfusz, “The Heat Index ‘Equation’ (or, More Than You Ever Wanted to Know About Heat Index),” ', 'National Weather Service Technical Attachment', ', SR 90-23, Fort Worth, TX, USA, 1990.'),
        ('[3] National Oceanic and Atmospheric Administration (NOAA) / National Weather Service, “Heat Index Chart and Heat Safety Guidelines,” ', 'Weather Prediction Center', ', 2024. [Online]. Available: https://www.weather.gov/safety/heat-index'),
        ('[4] World Meteorological Organization (WMO), ', 'Guide to Instruments and Methods of Observation (WMO-No. 8)', ', Vol. I – Measurement of Meteorological Variables, Geneva, Switzerland, 2023.'),
        ('[5] A. Zanella, N. Bui, A. Castellani, L. Vangelista, and M. Zorzi, “Internet of Things for smart cities,” ', 'IEEE Internet Things J.', ', vol. 1, no. 1, pp. 22–32, Feb. 2014, doi: 10.1109/JIOT.2014.2306328.'),
        ('[6] S. Hochreiter and J. Schmidhuber, “Long short-term memory,” ', 'Neural Comput.', ', vol. 9, no. 8, pp. 1735–1780, Nov. 1997, doi: 10.1162/neco.1997.9.8.1735.'),
        ('[7] S. Siami-Namini, N. Tavakoli, and A. Siami Namin, “A comparison of ARIMA and LSTM in forecasting time series,” in ', 'Proc. 17th IEEE Int. Conf. Mach. Learn. Appl. (ICMLA)', ', Orlando, FL, USA, 2018, pp. 1394–1401.'),
        ('[8] B. Lim and S. Zohren, “Time-series forecasting with deep learning: A survey,” ', 'Philos. Trans. R. Soc. A', ', vol. 379, no. 2194, p. 20200209, 2021, doi: 10.1098/rsta.2020.0209.'),
        ('[9] S. J. Pan and Q. Yang, “A survey on transfer learning,” ', 'IEEE Trans. Knowl. Data Eng.', ', vol. 22, no. 10, pp. 1345–1359, Oct. 2010, doi: 10.1109/TKDE.2009.191.'),
        ('[10] Q. Ma, S. Li, and G. W. Cottrell, “Adversarial joint-learning recurrent neural network for incomplete time series classification,” ', 'IEEE Trans. Pattern Anal. Mach. Intell.', ', vol. 44, no. 4, pp. 1765–1776, 2022.'),
        ('[11] M. Laptev, J. Yu, and R. Rajagopal, “Reconstruction and regression loss for time-series transfer learning,” in ', 'Proc. SIGKDD Workshop on Mining and Learning from Time Series (MiLeTS)', ', 2018.'),
        ('[12] Z. Karevan and J. A. K. Suykens, “Transductive LSTM for time-series prediction: An application to weather forecasting,” ', 'Neural Netw.', ', vol. 125, pp. 1–9, May 2020, doi: 10.1016/j.neunet.2019.12.030.'),
        ('[13] A. Salman, Y. Heryadi, E. Abdurahman, and W. Suparta, “Single layer & multi-layer long short-term memory (LSTM) model with intermediate variables for weather forecasting,” ', 'Procedia Comput. Sci.', ', vol. 135, pp. 89–98, 2018.'),
        ('[14] D. P. Kingma and J. Ba, “Adam: A method for stochastic optimization,” in ', 'Proc. Int. Conf. Learn. Represent. (ICLR)', ', San Diego, CA, USA, 2015.'),
        ('[15] Espressif Systems, ', 'ESP32 Series Datasheet', ', Version 4.5, Shanghai, China, 2024. [Online]. Available: https://www.espressif.com/en/products/socs/esp32'),
        ('[16] Sensirion AG, ', 'Datasheet SHT3x-DIS: Digital Humidity and Temperature Sensor', ', Version 7, Stäfa, Switzerland, 2022.'),
        ('[17] SIMCom Wireless Solutions, ', 'A7680C Series LTE Cat 1 Module Hardware Design & AT Command Manual', ', Shanghai, China, 2023.'),
        ('[18] OASIS Standard, ', 'MQTT Version 3.1.1 / 5.0: Message Queuing Telemetry Transport', ', 2019. [Online]. Available: https://mqtt.org/'),
        ('[19] T. Chai and R. R. Draxler, “Root mean square error (RMSE) or mean absolute error (MAE)? – Arguments against avoiding RMSE in the literature,” ', 'Geosci. Model Dev.', ', vol. 7, no. 3, pp. 1247–1250, 2014.'),
        ('[20] Z. Wu, S. Pan, G. Long, J. Jiang, X. Chang, and C. Zhang, “Connecting the dots: Multivariate time series forecasting with graph neural networks,” in ', 'Proc. 26th ACM SIGKDD Int. Conf. Knowl. Discov. Data Min. (KDD)', ', 2020, pp. 753–763.'),
    ]

    for pre, ital, post in references:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.85)
        p.paragraph_format.first_line_indent = Cm(-0.85)
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3.5)
        format_run(p.add_run(pre), size=10.5)
        format_run(p.add_run(ital), size=10.5, italic=True)
        format_run(p.add_run(post), size=10.5)

    # Verification: ensure NO mention of Open-Meteo anywhere
    all_text = "\n".join(p.text for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                all_text += "\n" + c.text
    assert "open-meteo" not in all_text.lower() and "open meteo" not in all_text.lower(), "Found Open-Meteo!"

    os.makedirs(os.path.dirname(OUT_DOCX_MAIN), exist_ok=True)
    doc.save(OUT_DOCX_MAIN)
    shutil.copy2(OUT_DOCX_MAIN, OUT_DOCX_ROOT)
    print("Saved DOCX:", OUT_DOCX_MAIN)
    print("Copied DOCX:", OUT_DOCX_ROOT)
    print("Total paragraphs:", len(doc.paragraphs), "| Tables:", len(doc.tables))


if __name__ == "__main__":
    build_paper()
