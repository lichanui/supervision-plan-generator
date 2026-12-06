"""Programmatic builder for templates/master_plan.docx (docxtpl Jinja2 front-matter master)."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

CJK_FONT = "標楷體"
NAVY_HEX = "1F4E79"
LIGHT_BG_HEX = "F2F6FA"
BORDER_HEX = "BFBFBF"
BLACK_HEX = "000000"

DEFAULT_MASTER_TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "master_plan.docx"


def apply_rfonts_element(rPr, font_name: str = CJK_FONT) -> None:
    """Force ascii, hAnsi, eastAsia, and cs font faces to font_name, stripping theme overrides."""
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for theme_attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        key = qn(f"w:{theme_attr}")
        if key in rFonts.attrib:
            del rFonts.attrib[key]
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn(f"w:{attr}"), font_name)


def set_run_font(
    run,
    font_name: str = CJK_FONT,
    size_pt: float = 10.5,
    bold: bool = False,
    color: RGBColor | None = None,
) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    apply_rfonts_element(rPr, font_name)


def set_doc_default_font(doc: Document, font_name: str = CJK_FONT, size_pt: float = 10.5) -> None:
    """Configure both docDefaults and Normal style so inherited text always uses font_name."""
    styles_el = doc.styles.element
    doc_defaults = styles_el.find(qn("w:docDefaults"))
    if doc_defaults is None:
        doc_defaults = OxmlElement("w:docDefaults")
        styles_el.insert(0, doc_defaults)
    rPr_default = doc_defaults.find(qn("w:rPrDefault"))
    if rPr_default is None:
        rPr_default = OxmlElement("w:rPrDefault")
        doc_defaults.insert(0, rPr_default)
    default_rPr = rPr_default.find(qn("w:rPr"))
    if default_rPr is None:
        default_rPr = OxmlElement("w:rPr")
        rPr_default.append(default_rPr)
    apply_rfonts_element(default_rPr, font_name)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = font_name
    normal_style.font.size = Pt(size_pt)
    apply_rfonts_element(normal_style.element.get_or_add_rPr(), font_name)


def configure_table_borders(
    table,
    border_color: str = BORDER_HEX,
    *,
    outer_sz: int = 6,
    inner_sz: int = 4,
) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{border_color}"/>'
        f'  <w:left w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{border_color}"/>'
        f'  <w:bottom w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{border_color}"/>'
        f'  <w:right w:val="single" w:sz="{outer_sz}" w:space="0" w:color="{border_color}"/>'
        f'  <w:insideH w:val="single" w:sz="{inner_sz}" w:space="0" w:color="{border_color}"/>'
        f'  <w:insideV w:val="single" w:sz="{inner_sz}" w:space="0" w:color="{border_color}"/>'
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


def set_cell_vertical_text(cell, direction: str = "tbRlV") -> None:
    """Render Traditional Chinese vertical text inside a table cell (e.g. 監造單位／核定機關)."""
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:textDirection"))
    if existing is not None:
        tcPr.remove(existing)
    td = OxmlElement("w:textDirection")
    td.set(qn("w:val"), direction)
    tcPr.append(td)


def set_cell_width_cm(cell, width_cm: float) -> None:
    dxa = int(round(width_cm * 567))
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcW"))
    if existing is not None:
        tcPr.remove(existing)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(dxa))
    tcW.set(qn("w:type"), "dxa")
    tcPr.append(tcW)


def set_table_fixed_widths_cm(table, col_widths_cm: list[float]) -> None:
    tblPr = table._tbl.tblPr
    layout = parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>')
    existing_layout = tblPr.find(qn("w:tblLayout"))
    if existing_layout is not None:
        tblPr.remove(existing_layout)
    tblPr.append(layout)

    total_dxa = int(round(sum(col_widths_cm) * 567))
    tblW = parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>')
    existing_w = tblPr.find(qn("w:tblW"))
    if existing_w is not None:
        tblPr.remove(existing_w)
    tblPr.append(tblW)

    tblGrid = table._tbl.tblGrid
    if tblGrid is not None:
        for child in list(tblGrid):
            tblGrid.remove(child)
        for w_cm in col_widths_cm:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w_cm * 567))))
            tblGrid.append(gc)


def set_row_height_cm(row, height_cm: float, rule: str = "atLeast") -> None:
    trPr = row._tr.get_or_add_trPr()
    existing = trPr.find(qn("w:trHeight"))
    if existing is not None:
        trPr.remove(existing)
    trH = OxmlElement("w:trHeight")
    trH.set(qn("w:val"), str(int(round(height_cm * 567))))
    trH.set(qn("w:hRule"), rule)
    trPr.append(trH)


def set_row_repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))


def _format_cell(
    cell,
    text: str,
    *,
    bold: bool = False,
    size_pt: float = 10.0,
    align=WD_ALIGN_PARAGRAPH.LEFT,
    valign=WD_ALIGN_VERTICAL.CENTER,
    fill_hex: str | None = None,
    text_color: RGBColor | None = None,
) -> None:
    cell.vertical_alignment = valign
    set_cell_margins(cell)
    if fill_hex:
        set_cell_shading(cell, fill_hex)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(line)
        set_run_font(run, size_pt=size_pt, bold=bold, color=text_color)


def build_master_template(output_path: Path | None = None) -> Path:
    """Create the A4 Portrait docxtpl master template (cover, approval sign-off sheet, revisions, TOC) in 標楷體."""
    target = output_path or DEFAULT_MASTER_TEMPLATE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    set_doc_default_font(doc, CJK_FONT, size_pt=10.5)

    # A4 Portrait margins (21.0 x 29.7 cm, usable width 17.0 cm)
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)

    # ---------------- Page 1: 正式公文封面（標楷體） ----------------
    p_proj = doc.add_paragraph()
    p_proj.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_proj.paragraph_format.space_before = Pt(24)
    p_proj.paragraph_format.space_after = Pt(12)
    p_proj.paragraph_format.line_spacing = 1.25
    set_run_font(p_proj.add_run("{{ project_name }}"), size_pt=30, bold=True)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(120)
    p_title.paragraph_format.space_after = Pt(16)
    set_run_font(p_title.add_run("{{ cover_document_title }}"), size_pt=48, bold=True)

    p_sub_if = doc.add_paragraph()
    set_run_font(p_sub_if.add_run("{%p if cover_subtitle %}"), size_pt=10)
    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(4)
    p_sub.paragraph_format.space_after = Pt(8)
    set_run_font(p_sub.add_run("{{ cover_subtitle }}"), size_pt=16, bold=True)
    p_sub_end = doc.add_paragraph()
    set_run_font(p_sub_end.add_run("{%p endif %}"), size_pt=10)

    p_owner = doc.add_paragraph()
    p_owner.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_owner.paragraph_format.space_before = Pt(120)
    p_owner.paragraph_format.space_after = Pt(8)
    set_run_font(p_owner.add_run("{{ cover_owner_line }}"), size_pt=16)

    p_unit1 = doc.add_paragraph()
    p_unit1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_unit1.paragraph_format.space_before = Pt(2)
    p_unit1.paragraph_format.space_after = Pt(8)
    set_run_font(p_unit1.add_run("{{ cover_unit_line_1 }}"), size_pt=16)

    p_u2_if = doc.add_paragraph()
    set_run_font(p_u2_if.add_run("{%p if cover_unit_line_2 %}"), size_pt=10)
    p_unit2 = doc.add_paragraph()
    p_unit2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_unit2.paragraph_format.space_before = Pt(2)
    p_unit2.paragraph_format.space_after = Pt(8)
    set_run_font(p_unit2.add_run("{{ cover_unit_line_2 }}"), size_pt=16)
    p_u2_end = doc.add_paragraph()
    set_run_font(p_u2_end.add_run("{%p endif %}"), size_pt=10)

    p_roc_date = doc.add_paragraph()
    p_roc_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_roc_date.paragraph_format.space_before = Pt(64)
    p_roc_date.paragraph_format.space_after = Pt(0)
    set_run_font(p_roc_date.add_run("{{ cover_roc_date }}"), size_pt=18)

    doc.add_page_break()

    # ---------------- Page 2: 監造計畫送審核章表（獨立整頁、直書合併欄） ----------------
    p_stamp_title = doc.add_paragraph()
    p_stamp_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_stamp_title.paragraph_format.space_before = Pt(0)
    p_stamp_title.paragraph_format.space_after = Pt(8)
    set_run_font(p_stamp_title.add_run("{{ approval_sheet_title }}"), size_pt=16, bold=True)

    p_stamp_proj = doc.add_paragraph()
    p_stamp_proj.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_stamp_proj.paragraph_format.space_before = Pt(0)
    p_stamp_proj.paragraph_format.space_after = Pt(6)
    set_run_font(p_stamp_proj.add_run("工程名稱：{{ project_name }}"), size_pt=12)

    col_widths_cm = [1.35, 1.45, 10.4, 3.8]
    stamp_tbl = doc.add_table(rows=6, cols=4)
    stamp_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    configure_table_borders(stamp_tbl, border_color=BLACK_HEX, outer_sz=8, inner_sz=4)
    set_table_fixed_widths_cm(stamp_tbl, col_widths_cm)

    row_heights_cm = [1.6, 5.8, 1.0, 4.8, 1.0, 4.2]
    for r_idx, row in enumerate(stamp_tbl.rows):
        set_row_cant_split(row)
        set_row_height_cm(row, row_heights_cm[r_idx], rule="atLeast")
        for c_idx, w_cm in enumerate(col_widths_cm):
            set_cell_width_cm(row.cells[c_idx], w_cm)

    # Vertical merges matching reference public works approval sheet
    c_sup_label = stamp_tbl.rows[0].cells[0].merge(stamp_tbl.rows[1].cells[0])
    c_sup_name = stamp_tbl.rows[0].cells[1].merge(stamp_tbl.rows[1].cells[1])
    c_app_label = stamp_tbl.rows[2].cells[0].merge(stamp_tbl.rows[5].cells[0])
    c_app_name = stamp_tbl.rows[2].cells[1].merge(stamp_tbl.rows[5].cells[1])
    c_app_sign = stamp_tbl.rows[3].cells[3].merge(stamp_tbl.rows[5].cells[3])

    set_cell_vertical_text(c_sup_label)
    set_cell_vertical_text(c_sup_name)
    set_cell_vertical_text(c_app_label)
    set_cell_vertical_text(c_app_name)

    _format_cell(c_sup_label, "監造單位", bold=True, size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(c_sup_name, "{{ supervision_unit }}", size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(
        stamp_tbl.rows[0].cells[2],
        "提報次數：第 {{ submission_count }} 次\n提報日期：{{ submission_date_roc }}",
        size_pt=11.5,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        valign=WD_ALIGN_VERTICAL.CENTER,
    )
    _format_cell(stamp_tbl.rows[0].cells[3], "簽章欄", bold=True, size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)

    _format_cell(
        stamp_tbl.rows[1].cells[2],
        "{{ company_stamp_hint }}",
        size_pt=10.5,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        valign=WD_ALIGN_VERTICAL.BOTTOM,
    )
    _format_cell(
        stamp_tbl.rows[1].cells[3],
        "{{ supervisor_sign_hint }}",
        size_pt=9.5,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        valign=WD_ALIGN_VERTICAL.TOP,
    )

    _format_cell(c_app_label, "核定機關", bold=True, size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(c_app_name, "{{ approval_agency }}", size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[2].cells[2], "審查意見", bold=True, size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(stamp_tbl.rows[2].cells[3], "簽章欄", bold=True, size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)

    _format_cell(
        stamp_tbl.rows[3].cells[2],
        "{{ review_opinion }}",
        size_pt=11,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        valign=WD_ALIGN_VERTICAL.TOP,
    )
    _format_cell(
        c_app_sign,
        "{{ agency_sign_hint }}",
        size_pt=9.5,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        valign=WD_ALIGN_VERTICAL.TOP,
    )

    _format_cell(stamp_tbl.rows[4].cells[2], "審查結果", bold=True, size_pt=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(
        stamp_tbl.rows[5].cells[2],
        "{{ result_resubmit_box }}依修正意見重新提報\n（限定提報日期：{{ resubmit_deadline }}）\n{{ result_approved_box }}同意核定\n核定日期：{{ approval_date }}\n核定文號：{{ approval_doc_no }}",
        size_pt=11,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        valign=WD_ALIGN_VERTICAL.CENTER,
    )

    p_stamp_note = doc.add_paragraph()
    p_stamp_note.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_stamp_note.paragraph_format.space_before = Pt(6)
    p_stamp_note.paragraph_format.space_after = Pt(0)
    set_run_font(p_stamp_note.add_run("{{ approval_footer_note }}"), size_pt=10.5)

    doc.add_page_break()

    # ---------------- Page 3: 表 0.2 監造計畫審查意見回覆與修訂紀錄對照表 ----------------
    p_h02 = doc.add_paragraph()
    p_h02.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_h02.paragraph_format.space_before = Pt(0)
    p_h02.paragraph_format.space_after = Pt(8)
    set_run_font(p_h02.add_run("監造計畫審查意見回覆與修訂紀錄對照表"), size_pt=15, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))

    p_h02_proj = doc.add_paragraph()
    p_h02_proj.paragraph_format.space_after = Pt(6)
    set_run_font(p_h02_proj.add_run("工程名稱：{{ project_name }}（第 {{ version_no }} 版 ／ {{ status }}）"), size_pt=11)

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
            size_pt=10,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            fill_hex=NAVY_HEX,
            text_color=RGBColor(0xFF, 0xFF, 0xFF),
        )
    # docxtpl row loop syntax
    _format_cell(rev_tbl.rows[1].cells[0], "{%tr for item in review_comments %}", size_pt=9.5)
    _format_cell(rev_tbl.rows[2].cells[0], "{{ item.seq }}", size_pt=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(rev_tbl.rows[2].cells[1], "{{ item.location }}", size_pt=9.5)
    _format_cell(rev_tbl.rows[2].cells[2], "{{ item.comment }}", size_pt=9.5)
    _format_cell(rev_tbl.rows[2].cells[3], "{{ item.response }}", size_pt=9.5)
    _format_cell(rev_tbl.rows[2].cells[4], "{{ item.note }}", size_pt=9.5)
    _format_cell(rev_tbl.rows[3].cells[0], "{%tr endfor %}", size_pt=9.5)

    doc.add_page_break()

    # ---------------- Page 4: 目錄（動態啟用章節總覽） ----------------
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
            size_pt=10,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            fill_hex=NAVY_HEX,
            text_color=RGBColor(0xFF, 0xFF, 0xFF),
        )
    _format_cell(toc_tbl.rows[1].cells[0], "{%tr for ch in enabled_chapters %}", size_pt=9.5)
    _format_cell(toc_tbl.rows[2].cells[0], "第 {{ ch.chapter_no }} 章", size_pt=10, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    _format_cell(toc_tbl.rows[2].cells[1], "{{ ch.title }}", size_pt=10, bold=True)
    _format_cell(toc_tbl.rows[2].cells[2], "{{ ch.orientation_label }}", size_pt=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    _format_cell(toc_tbl.rows[2].cells[3], "{{ ch.tables_summary }}", size_pt=9.5)
    _format_cell(toc_tbl.rows[3].cells[0], "{%tr endfor %}", size_pt=9.5)

    doc.save(str(target))
    return target


if __name__ == "__main__":
    path = build_master_template()
    print(f"Built master template at {path}")
