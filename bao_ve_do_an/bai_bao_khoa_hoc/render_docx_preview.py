# -*- coding: utf-8 -*-
"""Render Bai_Bao_Khoa_Hoc_HeatWatch_LeDucTien.docx directly to A4 PDF & PNG pages."""
import base64
import html
import os
import subprocess
import docx
from docx.oxml.ns import qn
import pymupdf

DOCX_PATH = os.path.join(os.getcwd(), "Bai_Bao_Khoa_Hoc_HeatWatch_LeDucTien.docx")
ART_DIR = r"C:\Users\Due'bass\.gemini\antigravity\brain\27c19c62-8fbf-4cd3-8b4f-75e4319e2113"
SCRATCH_DIR = os.path.join(ART_DIR, "scratch")
PAGES_DIR = os.path.join(ART_DIR, "preview_pages")
os.makedirs(SCRATCH_DIR, exist_ok=True)
os.makedirs(PAGES_DIR, exist_ok=True)

# Clean old page PNGs
for fn in os.listdir(PAGES_DIR):
    if fn.endswith(".png"):
        os.remove(os.path.join(PAGES_DIR, fn))


def align_css(val):
    m = {0: "left", 1: "center", 2: "right", 3: "justify"}
    return m.get(val, "left") if val is not None else "left"


def docx_to_html(docx_path):
    doc = docx.Document(docx_path)
    rels = doc.part.rels
    body_html = []

    def render_paragraph(p, in_table=False):
        pf = p.paragraph_format
        styles = []
        al = align_css(p.alignment)
        styles.append(f"text-align:{al}")
        if not in_table:
            if pf.left_indent:
                styles.append(f"margin-left:{pf.left_indent.cm:.2f}cm")
            if pf.first_line_indent:
                styles.append(f"text-indent:{pf.first_line_indent.cm:.2f}cm")
            sb = pf.space_before.pt if pf.space_before else 0
            sa = pf.space_after.pt if pf.space_after else 0
            styles.append(f"margin-top:{sb:.1f}pt;margin-bottom:{sa:.1f}pt")
            ls = pf.line_spacing if isinstance(pf.line_spacing, (int, float)) else 1.15
            styles.append(f"line-height:{ls:.2f}")
            if pf.keep_with_next:
                styles.append("break-after:avoid;page-break-after:avoid")
        else:
            styles.append("margin:0;line-height:1.12")

        inner = []
        # Check for inline images inside runs
        for r in p.runs:
            blips = r._r.findall(".//" + qn("a:blip"))
            if blips:
                for blip in blips:
                    rid = blip.get(qn("r:embed"))
                    if rid and rid in rels:
                        img_part = rels[rid].target_part
                        b64 = base64.b64encode(img_part.blob).decode("ascii")
                        ct = img_part.content_type
                        inner.append(
                            f'<img src="data:{ct};base64,{b64}" style="max-width:100%;height:auto;display:block;margin:2pt auto;"/>'
                        )
            txt = r.text
            if txt:
                esc = html.escape(txt).replace("\n", "<br/>")
                r_css = []
                if r.font.size:
                    r_css.append(f"font-size:{r.font.size.pt:.1f}pt")
                if r.bold:
                    r_css.append("font-weight:bold")
                if r.italic:
                    r_css.append("font-style:italic")
                if r.font.superscript:
                    esc = f"<sup>{esc}</sup>"
                if r.font.subscript:
                    esc = f"<sub>{esc}</sub>"
                if r_css:
                    inner.append(f'<span style="{";".join(r_css)}">{esc}</span>')
                else:
                    inner.append(esc)

        content = "".join(inner)
        if not content.strip():
            return '<div style="height:4pt"></div>'
        return f'<p style="{";".join(styles)}">{content}</p>'

    def render_table(tbl):
        rows_html = []
        for r_idx, row in enumerate(tbl.rows):
            tds = []
            tag = "th" if r_idx == 0 else "td"
            for cell in row.cells:
                shd = cell._tc.find(".//" + qn("w:shd"))
                fill = shd.get(qn("w:fill")) if shd is not None else None
                w_el = cell._tc.find(".//" + qn("w:tcW"))
                w_css = ""
                if w_el is not None and w_el.get(qn("w:w")):
                    w_pt = int(w_el.get(qn("w:w"))) / 20.0
                    w_css = f"width:{w_pt:.1f}pt;"
                bg_css = f"background:#{fill};" if fill and fill.lower() != "auto" else ""
                cell_inner = "".join(render_paragraph(cp, in_table=True) for cp in cell.paragraphs)
                tds.append(f'<{tag} style="{w_css}{bg_css}">{cell_inner}</{tag}>')
            rows_html.append(f'<tr>{"".join(tds)}</tr>')
        return f'<table><thead>{rows_html[0]}</thead><tbody>{"".join(rows_html[1:])}</tbody></table>'

    # Map XML elements to python-docx objects
    p_map = {p._p: p for p in doc.paragraphs}
    t_map = {t._tbl: t for t in doc.tables}
    for child in doc.element.body:
        if child in p_map:
            body_html.append(render_paragraph(p_map[child]))
        elif child in t_map:
            body_html.append(render_table(t_map[child]))

    full_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8"/>
<style>
  @page {{
    size: A4 portrait;
    margin: 2.3cm 2.5cm 2.3cm 2.5cm;
    @bottom-center {{
      content: counter(page);
      font-family: "Times New Roman", serif;
      font-size: 10.5pt;
    }}
  }}
  body {{
    font-family: "Times New Roman", Times, serif;
    font-size: 11.5pt;
    color: #000000;
    margin: 0;
    padding: 0;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    border-top: 1.2pt solid #333333;
    border-bottom: 1.2pt solid #333333;
    margin: 2pt 0 6pt 0;
    page-break-inside: auto;
  }}
  tr {{
    page-break-inside: avoid;
    break-inside: avoid;
  }}
  th, td {{
    border-bottom: 0.5pt solid #888888;
    padding: 4pt 5pt;
    vertical-align: middle;
  }}
  thead th {{
    border-bottom: 0.8pt solid #333333;
  }}
</style>
</head>
<body>
{"".join(body_html)}
</body>
</html>"""
    return full_html


html_path = os.path.join(SCRATCH_DIR, "paper_preview.html")
pdf_path = os.path.join(SCRATCH_DIR, "paper_preview.pdf")

with open(html_path, "w", encoding="utf-8") as f:
    f.write(docx_to_html(DOCX_PATH))

chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.exists(chrome):
    chrome = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

cmd = [
    chrome,
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    "--no-pdf-header-footer",
    f"--print-to-pdf={pdf_path}",
    "file:///" + html_path.replace("\\", "/"),
]
res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
print("Chrome returncode:", res.returncode)
if res.stderr:
    print("Chrome stderr:", res.stderr[:300])

pdf_doc = pymupdf.open(pdf_path)
print("Total rendered pages:", len(pdf_doc))
for i, page in enumerate(pdf_doc):
    pix = page.get_pixmap(dpi=150)
    out_png = os.path.join(PAGES_DIR, f"page_{i+1:02d}.png")
    pix.save(out_png)
print("Saved PNGs:", sorted(os.listdir(PAGES_DIR)))
