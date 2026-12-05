"""Programmatic builder for templates/master_plan.docx (docxtpl Jinja2 front-matter master)."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

CJK_FONT = "Noto Sans CJK TC"
NAVY_HEX = "1F4E79"
LIGHT_BG_HEX = "F2F6FA"
BORDER_HEX = "BFBFBF"

DEFAULT_MASTER_TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "master_plan.docx"


def set_run_font(run, font_name: str = CJK_FONT, size_pt: float = 10.5, bold: bool = False, color: RGBColor | None = None) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)
    rFonts.set(qn("w:cs"), font_name)


def configure_table_borders(table, border_color: str = BORDER_HEX) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'  <w:left w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'  <w:right w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f"</w:tblBorders>"
    )
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    tblPr.append(borders)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    existing = tcPr.find(qn("w:shd"))
    if existing is not None:
        tcPr.remove(existing)
    tcPr.append(shd)


def set_cell_margins(cell, top: int = 70, bottom: int = 70, left: int = 100, right: int = 100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'  <w:top w:w="{top}" w:type="dxa"/>'
        f'  <w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'  <w:left w:w="{left}" w:type="dxa"/>'
        f'  <w:right w:w="{right}" w:type="dxa"/>'
        f"</w:tcMar>"
    )
    existing = tcPr.find(qn("w:tcMar"))
    if existing is not None:
        tcPr.remove(existing)
    tcPr.append(tcMar)


def set_row_repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))


def _format_cell(cell, text: str, *, bold: bool = False, size_pt: float = 10.0, align=WD_ALIGN_PARAGRAPH.LEFT, fill_hex: str | None = None, text_color: RGBColor | None = None) -> None:
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_cell_margins(cell)
    if fill_hex:
        set_cell_shading(cell, fill_hex)
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text)
    set_run_font(run, size_pt=size_pt, bold=bold, color=text_color)


def build_master_template(output_path: Path | None = None) -> Path:
    """Create the A4 Portrait docxtpl master template (cover, stamp table, revisions, TOC)."""
    target = output_path or DEFAULT_MASTER_TEMPLATE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # Configure default Normal style font
    normal_style = doc.styles["Normal"]
    normal_style.font.name = CJK_FONT
    normal_style.font.size = Pt(10.5)
    rPr = normal_style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn(f"w:{attr}"), CJK_FONT)

    # A4 Portrait margins (21.0 x 29.7 cm)
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)

    # ---------------- Page 1: Cover ----------------
    for _ in range(2):
        doc.add_paragraph()

    p_agency = doc.add_paragraph()
    p_agency.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p_agency.add_run("{{ owner_agency }}"), size_pt=16, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))

    p_proj = doc.add_paragraph()
    p_proj.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_proj.paragraph_format.space_before = Pt(18)
    p_proj.paragraph_format.space_after = Pt(14)
    set_run_font(p_proj.add_run("{{ project_name }}"), size_pt=22, bold=True)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(24)
    set_run_font(p_title.add_run("監 造 計 畫 書"), size_pt=28, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))

    p_ver = doc.add_paragraph()
    p_ver.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ver.paragraph_format.space_after = Pt(28)
    set_run_font(p_ver.add_run("（第 {{ version_no }} 版 — {{ status }}）"), size_pt=14, bold=True)

    cover_tbl = doc.add_table(rows=6, cols=2)
    cover_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    configure_table_borders(cover_tbl)
    cover_rows = [
        ("契約／標案編號", "{{ contract_no }}"),
        ("工程預算級距", "{{ budget_tier_label }}"),
        ("設計單位", "{{ design_unit }}"),
        ("監造單位", "{{ supervision_unit }}"),
        ("承攬廠商", "{{ contractor_name }}"),
        ("提報日期", "{{ submission_date }}"),
    ]
    for i, (k, v) in enumerate(cover_rows):
        row = cover_tbl.rows[i]
        set_row_cant_split(row)
        row.cells[0].width = Cm(5.0)
        row.cells[1].width = Cm(11.5)
        _format_cell(row.cells[0], k, bold=True, size_pt=11, align=WD_ALIGN_PARAGRAPH.CENTER, fill_hex=LIGHT_BG_HEX)
        _format_cell(row.cells[1], v, size_pt=11)

    doc.add_page_break()

    # ---------------- Page 2: 表 0.1 提報核章表 & 表 0.2 修訂／審查意見對照表 ----------------
    p_h01 = doc.add_paragraph()
    p_h01.paragraph_format.space_after = Pt(6)
    set_run_font(p_h01.add_run("表 0.1 監造計畫書提報核章表"), size_pt=13, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))

    stamp_tbl = doc.add_table(rows=4, cols=4)
    stamp_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    configure_table_borders(stamp_tbl)
    stamp_headers = ["提報單位（監造單位）", "監造主任", "監造單位負責人／建築師", "主辦機關核定"]
    set_row_repeat_header(stamp_tbl.rows[0])
    for idx, h in enumerate(stamp_headers):
        _format_cell(
            stamp_tbl.rows[0].cells[idx],
            h,
            bold=True,
            size_pt=10,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            fill_hex=NAVY_HEX,
            text_color=RGBColor(0xFF, 0xFF, 0xFF),
        )
    _format_cell(stamp_tbl.rows[1].cells[0], "{{ supervision_unit }}", align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[1].cells[1], "（簽章）\n\n日期：　年　月　日", align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[1].cells[2], "（簽章）\n\n日期：　年　月　日", align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[1].cells[3], "（核定章）\n\n日期：　年　月　日", align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[2].cells[0], "提報版次", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, fill_hex=LIGHT_BG_HEX)
    _format_cell(stamp_tbl.rows[2].cells[1], "第 {{ version_no }} 版", align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[2].cells[2], "提報日期", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, fill_hex=LIGHT_BG_HEX)
    _format_cell(stamp_tbl.rows[2].cells[3], "{{ submission_date }}", align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[3].cells[0], "權責分工適用", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, fill_hex=LIGHT_BG_HEX)
    merged = stamp_tbl.rows[3].cells[1].merge(stamp_tbl.rows[3].cells[3])
    _format_cell(merged, "{{ responsibility_matrix_title }}")

    p_h02 = doc.add_paragraph()
    p_h02.paragraph_format.space_before = Pt(16)
    p_h02.paragraph_format.space_after = Pt(6)
    set_run_font(p_h02.add_run("表 0.2 審查意見回覆與修訂紀錄對照表"), size_pt=13, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))

    rev_tbl = doc.add_table(rows=4, cols=5)
    rev_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    configure_table_borders(rev_tbl)
    rev_headers = ["序號", "章節／圖表位置", "審查意見", "回覆修正情形", "備註"]
    set_row_repeat_header(rev_tbl.rows[0])
    for idx, h in enumerate(rev_headers):
        _format_cell(
            rev_tbl.rows[0].cells[idx],
            h,
            bold=True,
            size_pt=9.5,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            fill_hex=NAVY_HEX,
            text_color=RGBColor(0xFF, 0xFF, 0xFF),
        )
    # docxtpl row loop syntax
    _format_cell(rev_tbl.rows[1].cells[0], "{%tr for item in review_comments %}", size_pt=9)
    _format_cell(rev_tbl.rows[2].cells[0], "{{ item.seq }}", size_pt=9, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(rev_tbl.rows[2].cells[1], "{{ item.location }}", size_pt=9)
    _format_cell(rev_tbl.rows[2].cells[2], "{{ item.comment }}", size_pt=9)
    _format_cell(rev_tbl.rows[2].cells[3], "{{ item.response }}", size_pt=9)
    _format_cell(rev_tbl.rows[2].cells[4], "{{ item.note }}", size_pt=9)
    _format_cell(rev_tbl.rows[3].cells[0], "{%tr endfor %}", size_pt=9)

    doc.add_page_break()

    # ---------------- Page 3: 目錄（動態啟用章節總覽） ----------------
    p_toc = doc.add_paragraph()
    p_toc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc.paragraph_format.space_after = Pt(12)
    set_run_font(p_toc.add_run("目　　錄"), size_pt=18, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))

    toc_tbl = doc.add_table(rows=4, cols=4)
    toc_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    configure_table_borders(toc_tbl)
    toc_headers = ["章號", "章節名稱", "頁面方向", "主要附表與圖表"]
    set_row_repeat_header(toc_tbl.rows[0])
    for idx, h in enumerate(toc_headers):
        _format_cell(
            toc_tbl.rows[0].cells[idx],
            h,
            bold=True,
            size_pt=9.5,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            fill_hex=NAVY_HEX,
            text_color=RGBColor(0xFF, 0xFF, 0xFF),
        )
    _format_cell(toc_tbl.rows[1].cells[0], "{%tr for ch in enabled_chapters %}", size_pt=9)
    _format_cell(toc_tbl.rows[2].cells[0], "第 {{ ch.chapter_no }} 章", size_pt=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    _format_cell(toc_tbl.rows[2].cells[1], "{{ ch.title }}", size_pt=9.5, bold=True)
    _format_cell(toc_tbl.rows[2].cells[2], "{{ ch.orientation_label }}", size_pt=9, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(toc_tbl.rows[2].cells[3], "{{ ch.tables_summary }}", size_pt=9)
    _format_cell(toc_tbl.rows[3].cells[0], "{%tr endfor %}", size_pt=9)

    doc.save(str(target))
    return target


if __name__ == "__main__":
    path = build_master_template()
    print(f"Built master template at {path}")
