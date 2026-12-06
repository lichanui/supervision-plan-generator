"""Mixed-orientation (Portrait + Landscape) Supervision Plan DOCX renderer.

Combines:
- docxtpl (Jinja2) for front-matter master template (cover, approval stamps, review comments, TOC)
- python-docx for dynamic chapter sections, Portrait/Landscape orientation switching,
  repeating multi-page table headers (<w:tblHeader/>), non-splitting rows (<w:cantSplit/>),
  Graphviz 300 DPI PNG diagrams, and SSOT Table 7.2 (Landscape) / Table 7.3 (Portrait) rendering.
"""

from __future__ import annotations

from collections import OrderedDict
from datetime import date
import io
import json
from pathlib import Path
import tempfile
from typing import Any

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from docxtpl import DocxTemplate

from app.modules.plan_generator.diagram_builder import (
    build_audit_7step_flow_png,
    build_construction_review_flow_png,
    build_mep_test_flow_png,
    build_org_chart_png,
    build_quality_review_flow_png,
)
from app.modules.plan_generator.schemas import (
    BoqItemInput,
    PageOrientation,
    PlanRenderPayload,
    ProjectType,
    RuleEvaluationResult,
    StdConstructionSpecSchema,
    StdMaterialSpecSchema,
    StdMepTestSpecSchema,
)
from app.modules.plan_generator.template_builder import (
    CJK_FONT,
    DEFAULT_MASTER_TEMPLATE_PATH,
    LIGHT_BG_HEX,
    NAVY_HEX,
    apply_rfonts_element,
    build_master_template,
    configure_table_borders,
    set_cell_margins,
    set_cell_shading,
    set_doc_default_font,
    set_row_cant_split,
    set_row_repeat_header,
    set_run_font,
)

PARTIALS_PATH = Path(__file__).resolve().parent / "templates" / "partials" / "plan_partials.json"

PORTRAIT_WIDTH_CM = 21.0
PORTRAIT_HEIGHT_CM = 29.7
PORTRAIT_MARGIN_LR_CM = 2.0
PORTRAIT_USABLE_CM = PORTRAIT_WIDTH_CM - 2 * PORTRAIT_MARGIN_LR_CM  # 17.0 cm

LANDSCAPE_WIDTH_CM = 29.7
LANDSCAPE_HEIGHT_CM = 21.0
LANDSCAPE_MARGIN_LR_CM = 1.8
LANDSCAPE_USABLE_CM = LANDSCAPE_WIDTH_CM - 2 * LANDSCAPE_MARGIN_LR_CM  # 26.1 cm

ORIENTATION_LABELS: dict[PageOrientation, str] = {
    PageOrientation.PORTRAIT: "A4 直向",
    PageOrientation.LANDSCAPE: "A4 橫向",
    PageOrientation.MIXED_LANDSCAPE_PORTRAIT: "A4 橫向＋直向混排",
}


def _load_partials() -> dict[str, Any]:
    with PARTIALS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _add_page_number_field(paragraph, field_name: str) -> None:
    """Insert a Word dynamic field (PAGE or NUMPAGES) into a footer paragraph."""
    run_begin = paragraph.add_run()
    set_run_font(run_begin, size_pt=9, color=RGBColor(0x59, 0x59, 0x59))
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    set_run_font(run_instr, size_pt=9, color=RGBColor(0x59, 0x59, 0x59))
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field_name} "
    run_instr._r.append(instr)

    run_sep = paragraph.add_run()
    set_run_font(run_sep, size_pt=9, color=RGBColor(0x59, 0x59, 0x59))
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    run_end = paragraph.add_run()
    set_run_font(run_end, size_pt=9, color=RGBColor(0x59, 0x59, 0x59))
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def _configure_section(
    section,
    *,
    landscape: bool,
    header_text: str,
    version_no: int,
) -> None:
    """Configure A4 portrait or landscape page size, margins, and unlinked header/footer."""
    if landscape:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width = Cm(LANDSCAPE_WIDTH_CM)
        section.page_height = Cm(LANDSCAPE_HEIGHT_CM)
        section.left_margin = Cm(LANDSCAPE_MARGIN_LR_CM)
        section.right_margin = Cm(LANDSCAPE_MARGIN_LR_CM)
        section.top_margin = Cm(1.6)
        section.bottom_margin = Cm(1.6)
    else:
        section.orientation = WD_ORIENT.PORTRAIT
        section.page_width = Cm(PORTRAIT_WIDTH_CM)
        section.page_height = Cm(PORTRAIT_HEIGHT_CM)
        section.left_margin = Cm(PORTRAIT_MARGIN_LR_CM)
        section.right_margin = Cm(PORTRAIT_MARGIN_LR_CM)
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)

    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    hdr_p = section.header.paragraphs[0]
    hdr_p.clear()
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(
        hdr_p.add_run(f"{header_text} — 監造計畫書（第 {version_no} 版）"),
        size_pt=8.5,
        color=RGBColor(0x59, 0x59, 0x59),
    )

    ftr_p = section.footer.paragraphs[0]
    ftr_p.clear()
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(ftr_p.add_run("第 "), size_pt=9, color=RGBColor(0x59, 0x59, 0x59))
    _add_page_number_field(ftr_p, "PAGE")
    set_run_font(ftr_p.add_run(" 頁 ／ 共 "), size_pt=9, color=RGBColor(0x59, 0x59, 0x59))
    _add_page_number_field(ftr_p, "NUMPAGES")
    set_run_font(ftr_p.add_run(" 頁"), size_pt=9, color=RGBColor(0x59, 0x59, 0x59))


def _start_section(
    doc: Document,
    *,
    landscape: bool,
    header_text: str,
    version_no: int,
):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    _configure_section(sec, landscape=landscape, header_text=header_text, version_no=version_no)
    return sec


def _add_chapter_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{NAVY_HEX}"/></w:pBdr>'
    )
    pPr.append(pBdr)
    set_run_font(p.add_run(text), size_pt=16, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))


def _add_section_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    set_run_font(p.add_run(text), size_pt=12.5, bold=True, color=RGBColor(0x2E, 0x75, 0xB6))


def _add_table_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    set_run_font(p.add_run(text), size_pt=11, bold=True, color=RGBColor(0x1F, 0x4E, 0x79))


def _add_body_paragraph(doc: Document, text: str, *, space_after: float = 5.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    set_run_font(p.add_run(text), size_pt=10.5)


def _add_diagram_figure(doc: Document, image_path: Path, caption: str, width_cm: float) -> None:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(image_path), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(8)
    set_run_font(p_cap.add_run(caption), size_pt=9.5, bold=True, color=RGBColor(0x40, 0x40, 0x40))


def _set_fixed_table_layout(table, col_widths_cm: list[float]) -> None:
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

    # Set explicit tblGrid columns for LibreOffice compatibility
    tblGrid = table._tbl.tblGrid
    if tblGrid is not None:
        for child in list(tblGrid):
            tblGrid.remove(child)
        for w_cm in col_widths_cm:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w_cm * 567))))
            tblGrid.append(gc)


def _add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    *,
    col_weights: list[float],
    total_width_cm: float,
    font_size_pt: float = 9.0,
    center_cols: set[int] | None = None,
) -> None:
    """Create a styled table with repeating header (<w:tblHeader/>) and <w:cantSplit/> rows."""
    weight_sum = sum(col_weights)
    col_widths = [total_width_cm * (w / weight_sum) for w in col_weights]
    center_cols = center_cols or set()

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    configure_table_borders(table)
    _set_fixed_table_layout(table, col_widths)

    # Header row with <w:tblHeader/> & <w:cantSplit/>
    hdr_row = table.rows[0]
    set_row_repeat_header(hdr_row)
    set_row_cant_split(hdr_row)
    for c_idx, h_text in enumerate(headers):
        cell = hdr_row.cells[c_idx]
        cell.width = Cm(col_widths[c_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, NAVY_HEX)
        set_cell_margins(cell, top=65, bottom=65, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        set_run_font(p.add_run(h_text), size_pt=font_size_pt, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))

    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx + 1]
        set_row_cant_split(row)
        bg_hex = LIGHT_BG_HEX if r_idx % 2 == 1 else None
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = Cm(col_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if bg_hex:
                set_cell_shading(cell, bg_hex)
            set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            set_run_font(p.add_run(str(val)), size_pt=font_size_pt)


# ---------------------------------------------------------------------------
# SSOT Formatting Helpers (Table 7.2 & Table 7.3 share the EXACT same strings)
# ---------------------------------------------------------------------------


def format_ssot_check_item(spec: StdConstructionSpecSchema) -> str:
    """Single Source of Truth check item label (adds ＊ prefix for hold points)."""
    return f"＊{spec.check_item}" if spec.is_hold_point else spec.check_item


def format_ssot_standard(spec: StdConstructionSpecSchema) -> str:
    """Single Source of Truth quantitative standard + tolerance string for BOTH Table 7.2 & 7.3."""
    return f"{spec.standard_quantitative}（容許誤差：{spec.tolerance}）"


def _group_construction_specs(
    specs: list[StdConstructionSpecSchema],
) -> OrderedDict[str, list[StdConstructionSpecSchema]]:
    grouped: OrderedDict[str, list[StdConstructionSpecSchema]] = OrderedDict()
    for spec in specs:
        grouped.setdefault(spec.work_item_name, []).append(spec)
    return grouped


# ---------------------------------------------------------------------------
# Chapter Renderers
# ---------------------------------------------------------------------------


def _render_ch1(
    doc: Document,
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
) -> None:
    _add_chapter_heading(doc, "第一章、監造範圍")
    ov = payload.overview
    _add_section_heading(doc, "1.1 工程概要")
    _add_styled_table(
        doc,
        headers=["欄位項目", "工程內容說明"],
        rows=[
            ["1. 工程名稱", ov.project_name],
            ["2. 工程主辦（代辦）機關", ov.owner_agency],
            ["3. 工程地點", ov.project_location],
            ["4. 契約金額（預算金額）", f"新台幣 {int(ov.contract_amount):,} 元整（{rules.budget_tier_label}）"],
            ["5. 工程期限", ov.contract_duration],
            ["6. 設計單位", ov.design_unit],
            ["7. 監造單位", ov.supervision_unit],
            ["8. 承攬廠商", ov.contractor_name],
        ],
        col_weights=[2.6, 7.4],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=9.5,
        center_cols={0},
    )
    if ov.site_environment_summary:
        _add_section_heading(doc, "1.2 客觀環境與工程規模說明")
        _add_body_paragraph(doc, ov.site_environment_summary)

    _add_section_heading(doc, "1.3 主要施工項目及數量（全書單一資料源母表）")
    _add_table_caption(doc, "表 1.1 主要施工項目及數量表")
    boq_rows = [
        [
            item.item_no,
            item.pcces_code or "—",
            item.description,
            item.unit,
            f"{item.quantity.normalize():f}" if item.quantity else "0",
        ]
        for item in payload.boq_items
    ] or [["1", "—", "（尚無匯入之主要工項，請於精靈步驟 2 匯入 PCCES 工項）", "式", "1"]]
    _add_styled_table(
        doc,
        headers=["項次", "PCCES 編碼", "主要施工項目及說明", "單位", "契約數量"],
        rows=boq_rows,
        col_weights=[1.0, 1.8, 5.0, 0.9, 1.3],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=9.0,
        center_cols={0, 1, 3, 4},
    )


def _render_ch2(
    doc: Document,
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    partials: dict[str, Any],
    diagram_dir: Path,
) -> None:
    _add_chapter_heading(doc, "第二章、監造組織及權責分工")

    _add_section_heading(doc, "2.1 監造組織架構")
    org_png = build_org_chart_png(
        diagram_dir / "org_chart.png",
        has_pcm=rules.has_pcm,
        has_mep_equipment=rules.has_mep_equipment,
        owner_label=payload.overview.owner_agency,
    )
    _add_diagram_figure(doc, org_png, "圖 2.1 監造組織架構圖（依契約屬性與 PCM 旗標自動繪製）", width_cm=15.0)

    _add_section_heading(doc, "2.2 監造組織職掌及工作項目（僅列職稱，不列人名）")
    _add_table_caption(doc, "表 2.1 監造組織工作職掌表")
    duty_rows = [[d.job_title, d.headcount, d.responsibilities] for d in payload.staff_duties]
    if not duty_rows:
        duty_rows = [
            ["監造單位負責人／建築師（技師）", "1", "綜理全案監造合約履約、核定監造計畫書及重大契約變更審查簽證。"],
            ["監造主任（品管主管）", "1", "督導現場監造團隊、覆核品質／施工計畫審查、主持工地協調會及執行內部品質稽核。"],
            ["現場監造人員", "2", "常駐工地執行日常施工抽查、檢驗停留點會驗、材料取樣見證及每日填報監造報表。"],
            ["品管稽核暨文件管制人員", "1", "維護三大管制總表、文件分類編碼歸檔、缺失改善追蹤及失效文件管制。"],
        ]
        if rules.has_mep_equipment:
            duty_rows.append(
                ["機電現場監造人員", "1", "負責水電、空調、消防、弱電及運轉類設備之圖審、廠驗見證及三階段功能試運轉抽驗。"]
            )
    _add_styled_table(
        doc,
        headers=["職稱", "配置人數", "職掌及工作項目劃分"],
        rows=duty_rows,
        col_weights=[2.6, 1.2, 6.2],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=9.0,
        center_cols={0, 1},
    )

    _add_section_heading(doc, "2.3 施工階段契約約定權責分工表（4 選 1 自動載入）")
    matrix_data = partials["responsibility_matrices"][rules.responsibility_matrix.code]
    _add_table_caption(doc, f"表 2.2 {matrix_data['title']}")
    col_count = len(matrix_data["columns"])
    weights = [1.1, 3.3] + [1.4] * (col_count - 2)
    _add_styled_table(
        doc,
        headers=matrix_data["columns"],
        rows=matrix_data["rows"],
        col_weights=weights,
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.5,
        center_cols={0, *range(2, col_count)},
    )

    if rules.project_type == ProjectType.PUBLIC_BUILDING:
        _add_body_paragraph(
            doc,
            "註：本案屬公有建築物工程，現場監造人員除每日填報「表 2.3 公共工程監造報表」外，並依建築法規定併同填具「表 2.4 建築物監造（監督、查核）報告表」。",
        )


def _render_ch3(
    doc: Document,
    rules: RuleEvaluationResult,
    diagram_dir: Path,
) -> None:
    _add_chapter_heading(doc, "第三章、品質計畫審查作業程序")
    _add_section_heading(doc, "3.1 品質計畫與品管人員審查作業流程")
    flow_png = build_quality_review_flow_png(
        diagram_dir / "quality_review_flow.png",
        has_mep_equipment=rules.has_mep_equipment,
    )
    _add_diagram_figure(doc, flow_png, "圖 3.1 品質計畫與品管人員審查流程圖", width_cm=13.5)

    _add_section_heading(doc, "3.2 品質計畫審查重點表")
    _add_table_caption(doc, "表 3.1 品質計畫審查重點表")
    rows = [
        [item.item_code, item.chapter_title, "\n".join(f"• {pt}" for pt in item.review_points), "□符合 □不符"]
        for item in rules.table_3_1_items
    ]
    _add_styled_table(
        doc,
        headers=["項次", "品質計畫章節", "審查重點內容", "審查結果"],
        rows=rows,
        col_weights=[0.9, 2.3, 5.4, 1.4],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0, 3},
    )


def _render_ch4(
    doc: Document,
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    partials: dict[str, Any],
    diagram_dir: Path,
) -> None:
    _add_chapter_heading(doc, "第四章、施工計畫審查作業程序")
    _add_section_heading(doc, "4.1 施工計畫審查作業流程")
    flow_png = build_construction_review_flow_png(
        diagram_dir / "construction_review_flow.png",
        merge_sub_plan=rules.merge_sub_construction_plan,
        filter_asterisks=rules.filter_table_4_1_asterisks,
    )
    _add_diagram_figure(doc, flow_png, "圖 4.1 施工計畫審查作業流程圖", width_cm=13.5)

    if rules.merge_sub_construction_plan:
        _add_body_paragraph(
            doc,
            "※ 依《公共工程施工品質管理作業要點》分級規定，本案未達新台幣 1,000 萬元，分項工程施工計畫併入整體施工計畫檢討，不另單獨要求提送表 4.2 分項施工計畫審查表。",
        )
    else:
        _add_section_heading(doc, "4.2 分項工程施工計畫送審管制清單（連動第一章主要工項）")
        work_names = list(_group_construction_specs(payload.construction_specs).keys())
        sub_rows = [
            [str(i + 1), name, "該分項開工前 15 日曆天", "承攬廠商提送／監造單位審查", "依表 4.2 審查"]
            for i, name in enumerate(work_names)
        ] or [["1", "（依第 1 章主要施工項目自動連動列管）", "開工前 15 日", "承商提送／監造審查", "—"]]
        _add_styled_table(
            doc,
            headers=["項次", "分項工程施工計畫名稱", "預定提送時機", "權責分工", "審查依據"],
            rows=sub_rows,
            col_weights=[0.8, 3.4, 2.2, 2.2, 1.4],
            total_width_cm=PORTRAIT_USABLE_CM,
            font_size_pt=8.8,
            center_cols={0, 2, 4},
        )

    _add_section_heading(doc, "4.3 整體施工計畫審查重點表")
    filter_note = (
        f"（本案未達查核金額 5,000 萬元，已自動濾除 {len(rules.table_4_1_filtered_out_items)} 項帶＊號非必要項目）"
        if rules.filter_table_4_1_asterisks
        else "（本案達查核金額 5,000 萬元以上，完整保留所有 13 大項及＊號審查項目）"
    )
    _add_table_caption(doc, f"表 4.1 整體施工計畫審查重點表{filter_note}")
    t41_rows = [
        [item.item_no, f"{item.category_no}、{item.category_title}", item.description, "□符合 □不符"]
        for item in rules.table_4_1_included_items
    ]
    _add_styled_table(
        doc,
        headers=["編號", "審查大項", "審查重點說明", "審查結果"],
        rows=t41_rows,
        col_weights=[0.9, 2.3, 5.4, 1.4],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.5,
        center_cols={0, 3},
    )

    if rules.include_table_4_2:
        _add_section_heading(doc, "4.4 分項工程施工計畫審查重點表")
        _add_table_caption(doc, "表 4.2 分項工程施工計畫審查重點表")
        t42_rows = [[cat, desc, "□符合 □不符"] for cat, desc in partials["table_4_2_items"]]
        _add_styled_table(
            doc,
            headers=["審查要項", "審查重點說明", "審查結果"],
            rows=t42_rows,
            col_weights=[2.6, 6.0, 1.4],
            total_width_cm=PORTRAIT_USABLE_CM,
            font_size_pt=8.8,
            center_cols={2},
        )


def _render_ch5_landscape(doc: Document, payload: PlanRenderPayload) -> None:
    _add_chapter_heading(doc, "第五章、材料與設備抽驗程序及標準（A4 橫向）")
    _add_body_paragraph(
        doc,
        "本章材料設備管制表由第一章主要施工項目對應標準材料庫（std_material_specs）自動展開。所有取樣試驗均須委託 TAF 認證實驗室辦理並會同監造人員現場見證簽封。",
    )

    mats = payload.material_specs
    _add_table_caption(doc, "表 5.1 材料設備送審管制總表")
    t51_rows = [
        [
            str(i + 1),
            m.pcces_code_prefix,
            m.material_name,
            m.spec_standard,
            "是" if m.need_sampling else "否",
            "是" if m.need_factory_inspect else "否",
            "、".join(m.required_docs_json),
            "開工後依進度提送",
        ]
        for i, m in enumerate(mats)
    ] or [["1", "—", "（尚無材料項目）", "—", "—", "—", "—", "—"]]
    _add_styled_table(
        doc,
        headers=["項次", "PCCES 編碼", "材料／設備名稱", "契約規範與 CNS 標準", "取樣試驗", "廠驗", "送審應附資料", "備註"],
        rows=t51_rows,
        col_weights=[0.6, 1.1, 2.0, 3.0, 0.8, 0.7, 2.8, 1.2],
        total_width_cm=LANDSCAPE_USABLE_CM,
        font_size_pt=8.5,
        center_cols={0, 1, 4, 5},
    )

    _add_table_caption(doc, "表 5.2 材料設備檢（試）驗管制總表")
    t52_rows = [
        [
            str(i + 1),
            m.pcces_code_prefix,
            m.material_name,
            m.sampling_timing,
            m.sampling_frequency,
            "TAF 認證實驗室" if m.need_sampling else "監造現場書面及外觀查驗",
            "□合格 □不合格",
            "不合格立即退料運離並開立 NCR",
        ]
        for i, m in enumerate(mats)
    ] or [["1", "—", "（尚無檢試驗項目）", "—", "—", "—", "—", "—"]]
    _add_styled_table(
        doc,
        headers=["項次", "PCCES 編碼", "材料／設備名稱", "抽（取）樣時機", "規定抽（取）樣頻率", "預定試驗單位", "抽驗結果", "不合格處置"],
        rows=t52_rows,
        col_weights=[0.6, 1.1, 2.0, 2.0, 2.8, 1.8, 1.2, 2.0],
        total_width_cm=LANDSCAPE_USABLE_CM,
        font_size_pt=8.5,
        center_cols={0, 1, 6},
    )


def _render_ch6_landscape(
    doc: Document,
    payload: PlanRenderPayload,
    partials: dict[str, Any],
    diagram_dir: Path,
) -> None:
    _add_chapter_heading(doc, "第六章、設備功能運轉測試抽驗程序及標準（A4 橫向）")
    mep_png = build_mep_test_flow_png(diagram_dir / "mep_test_flow.png")
    _add_diagram_figure(doc, mep_png, "圖 6.1 運轉類機電設備三階段試運轉抽驗流程圖", width_cm=22.5)

    _add_table_caption(doc, "表 6.1 設備功能運轉測試抽驗標準表")
    t61_rows = [
        [
            t.equipment_category,
            t.test_stage.value,
            t.check_item,
            t.standard_quantitative,
            t.check_timing,
            t.check_method,
            t.check_frequency,
            t.nonconformity_action,
            f"{t.record_doc}（報告：{'/'.join(t.required_report_codes_json)}）",
        ]
        for t in payload.mep_test_specs
    ] or [["（尚無機電測試項目）", "—", "—", "—", "—", "—", "—", "—", "—"]]
    _add_styled_table(
        doc,
        headers=["設備分類", "測試階段", "管理項目", "量化管理標準", "抽驗時機", "抽驗方法", "抽驗頻率", "不合格之處置", "管理紀錄與 A–E 報告"],
        rows=t61_rows,
        col_weights=[1.5, 1.1, 1.7, 2.5, 1.3, 1.4, 1.3, 2.0, 1.7],
        total_width_cm=LANDSCAPE_USABLE_CM,
        font_size_pt=8.0,
        center_cols={1},
    )

    _add_table_caption(doc, "表 6.2 設備功能運轉試車必交測試報告清單（A–E 類）")
    _add_styled_table(
        doc,
        headers=["報告代碼", "必交報告文件名稱", "應涵蓋內容與佐證要求"],
        rows=partials["mep_required_reports"],
        col_weights=[1.2, 4.2, 6.6],
        total_width_cm=LANDSCAPE_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0},
    )


def _render_ch7_mixed(
    doc: Document,
    payload: PlanRenderPayload,
    *,
    header_text: str,
    version_no: int,
) -> None:
    """Chapter 7 mixed orientation:
    - 7.1 & Table 7.1 Hold Points -> A4 Portrait
    - 7.2 Table 7.2 Construction Inspection Standards -> A4 Landscape
    - 7.3 Table 7.3 Field Inspection Checklists -> A4 Portrait (EXACT SAME SSOT as Table 7.2)
    """
    grouped = _group_construction_specs(payload.construction_specs)

    # --- 7.1 Portrait: Table 7.1 Hold Points Summary ---
    _start_section(doc, landscape=False, header_text=header_text, version_no=version_no)
    _add_chapter_heading(doc, "第七章、施工抽查程序及標準")
    _add_section_heading(doc, "7.1 施工抽查作業程序與檢驗停留點一覽表")
    _add_body_paragraph(
        doc,
        "本工程所有隱蔽部分及重要結構／安全項目均設定為檢驗停留點（以下均加註「＊」號）。承商須於前項作業完成並辦妥自主檢查後，通知監造單位現場抽查合格簽認，始得進行次一階段施工。表 7.2 與表 7.3 由系統同一結構化資料源同步渲染，確保標準數值完全一致。",
    )
    _add_table_caption(doc, "表 7.1 施工抽查項目及檢驗停留點一覽表")
    hp_rows: list[list[str]] = []
    hp_seq = 1
    for work_name, specs in grouped.items():
        for spec in specs:
            if spec.is_hold_point:
                hp_rows.append(
                    [
                        str(hp_seq),
                        work_name,
                        spec.phase.value,
                        format_ssot_check_item(spec),
                        spec.check_timing,
                        format_ssot_standard(spec),
                    ]
                )
                hp_seq += 1
    if not hp_rows:
        hp_rows = [["1", "（尚未設定檢驗停留點）", "—", "—", "—", "—"]]
    _add_styled_table(
        doc,
        headers=["項次", "分項工程名稱", "階段", "檢驗停留點項目（＊）", "查驗時機", "量化查驗標準"],
        rows=hp_rows,
        col_weights=[0.7, 2.0, 0.9, 2.2, 1.8, 3.4],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.5,
        center_cols={0, 2},
    )

    # --- 7.2 Landscape: Table 7.2 Construction Inspection Standards (SSOT) ---
    _start_section(doc, landscape=True, header_text=header_text, version_no=version_no)
    _add_section_heading(doc, "7.2 各分項工程施工抽查標準表（A4 橫向，單一資料源）")
    for idx, (work_name, specs) in enumerate(grouped.items(), start=1):
        _add_table_caption(doc, f"表 7.2-{idx} {work_name} — 施工抽查標準表")
        rows_72 = [
            [
                spec.phase.value,
                spec.sub_stage,
                format_ssot_check_item(spec),
                format_ssot_standard(spec),
                spec.check_timing,
                spec.check_method,
                spec.check_frequency,
                spec.nonconformity_action,
                spec.record_doc,
            ]
            for spec in specs
        ]
        _add_styled_table(
            doc,
            headers=["施工階段", "子階段", "管理項目（＊停留點）", "量化管理標準與容許誤差", "抽查時機", "抽查方法", "抽查頻率", "不符合之處置", "管理紀錄"],
            rows=rows_72,
            col_weights=[0.9, 1.3, 1.8, 2.7, 1.4, 1.4, 1.4, 2.1, 1.5],
            total_width_cm=LANDSCAPE_USABLE_CM,
            font_size_pt=8.0,
            center_cols={0},
        )

    # --- 7.3 Portrait: Table 7.3 Field Inspection Checklists (EXACT SAME SSOT as Table 7.2) ---
    _start_section(doc, landscape=False, header_text=header_text, version_no=version_no)
    _add_section_heading(doc, "7.3 各分項工程施工抽查紀錄表（A4 直向，與表 7.2 同源渲染）")
    ov = payload.overview
    for idx, (work_name, specs) in enumerate(grouped.items(), start=1):
        if idx > 1:
            doc.add_page_break()
        _add_table_caption(doc, f"表 7.3-{idx} {work_name} — 施工抽查紀錄表")
        _add_styled_table(
            doc,
            headers=["工程名稱", ov.project_name, "查驗日期", "　　年　　月　　日"],
            rows=[
                ["分項工程", work_name, "檢查位置／樁號", ""],
                ["承攬廠商", ov.contractor_name, "監造單位", ov.supervision_unit],
            ],
            col_weights=[1.8, 3.8, 2.0, 2.4],
            total_width_cm=PORTRAIT_USABLE_CM,
            font_size_pt=8.5,
            center_cols={0, 2},
        )
        rows_73 = [
            [
                spec.phase.value,
                format_ssot_check_item(spec),
                format_ssot_standard(spec),
                "",
                "□合格\n□不合格",
                "",
            ]
            for spec in specs
        ]
        _add_styled_table(
            doc,
            headers=["階段", "抽查項目（＊停留點）", "抽查標準與容許誤差（同表 7.2）", "實際抽查情形（實測值）", "抽查結果", "缺失複查簽認"],
            rows=rows_73,
            col_weights=[0.9, 2.1, 3.5, 1.8, 1.2, 1.5],
            total_width_cm=PORTRAIT_USABLE_CM,
            font_size_pt=8.2,
            center_cols={0, 4},
        )
        _add_styled_table(
            doc,
            headers=["現場監造人員簽章", "監造主任覆核簽章", "承商工地主任會簽"],
            rows=[["\n日期：　年　月　日", "\n日期：　年　月　日", "\n日期：　年　月　日"]],
            col_weights=[1.0, 1.0, 1.0],
            total_width_cm=PORTRAIT_USABLE_CM,
            font_size_pt=8.5,
            center_cols={0, 1, 2},
        )


def _render_ch8(
    doc: Document,
    partials: dict[str, Any],
    diagram_dir: Path,
) -> None:
    _add_chapter_heading(doc, "第八章、品質稽核")
    audit_data = partials["ch8_audit_items"]

    _add_section_heading(doc, "8.1 品質稽核四大重點")
    for line in audit_data["four_focuses"]:
        _add_body_paragraph(doc, line, space_after=3.0)

    _add_section_heading(doc, "8.2 品質稽核七步驟作業流程")
    audit_png = build_audit_7step_flow_png(diagram_dir / "audit_7step_flow.png")
    _add_diagram_figure(doc, audit_png, "圖 8.1 品質稽核七步驟作業流程圖", width_cm=13.0)

    _add_table_caption(doc, "表 8.1 品質稽核作業七步驟時程與執行要點")
    _add_styled_table(
        doc,
        headers=["步驟", "作業階段", "執行內容與時限要求"],
        rows=audit_data["seven_steps"],
        col_weights=[1.2, 2.8, 6.0],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0},
    )

    _add_table_caption(doc, "表 8.2 內／外部品質稽核查對表")
    _add_styled_table(
        doc,
        headers=["稽核類別", "稽核要項", "稽核查證內容", "稽核結果"],
        rows=audit_data["checklist_rows"],
        col_weights=[1.5, 2.3, 4.8, 1.4],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0, 3},
    )


def _render_ch9(doc: Document, partials: dict[str, Any]) -> None:
    _add_chapter_heading(doc, "第九章、文件紀錄管理系統")
    ch9 = partials["ch9_doc_coding"]
    _add_body_paragraph(
        doc,
        "本工程文件（具版次修訂性質，如計畫書、施工圖）與品質紀錄（具客觀佐證性質，如試驗報告、抽查紀錄表）採分類分冊管制。失效或作廢文件須即時加蓋「作廢／僅供參考」紅章並另冊隔離，嚴防現場誤用；品質紀錄於竣工驗收後至少保存 5 年並依表 9.2 移轉主辦機關。",
    )
    _add_table_caption(doc, "表 9.1 工程文件與品質紀錄分類編碼表")
    _add_styled_table(
        doc,
        headers=["文件類別", "分類代碼", "涵蓋文件與品質紀錄內容", "保存年限"],
        rows=ch9["classification_rows"],
        col_weights=[2.0, 1.2, 4.8, 2.0],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={1, 3},
    )

    _add_table_caption(doc, "表 9.2 竣工文件紀錄移轉業主清單")
    _add_styled_table(
        doc,
        headers=["項次", "移轉文件與紀錄項目", "移轉格式與份數"],
        rows=ch9["handover_rows"],
        col_weights=[0.9, 6.3, 2.8],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0},
    )


def _render_ch10_ext(doc: Document, partials: dict[str, Any]) -> None:
    _add_chapter_heading(doc, "第十章、職業安全衛生及環境保護（實務擴充章節）")
    ch10 = partials["ch10_osh_checklists"]
    _add_body_paragraph(
        doc,
        "本章對齊公共工程職安衛管理實務與核定範本，督導承攬廠商落實職業安全衛生自動檢查、協議組織運作、緊急應變整備及施工環境保護措施。",
    )
    _add_table_caption(doc, "表 10.1 職業安全衛生自動檢查與督導實施週期表")
    _add_styled_table(
        doc,
        headers=["檢查作業項目", "實施週期", "執行權責職稱", "對應查核表單"],
        rows=ch10["periodic_rows"],
        col_weights=[3.8, 2.2, 2.2, 1.8],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={1, 3},
    )

    _add_table_caption(doc, "表 10.2 一般性及高風險作業安全衛生與環保稽查表")
    _add_styled_table(
        doc,
        headers=["危害類型", "現場查核重點與標準", "稽查結果"],
        rows=ch10["core_audit_items"],
        col_weights=[1.8, 6.8, 1.4],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0, 2},
    )


def _render_ch11_ext(doc: Document, partials: dict[str, Any]) -> None:
    _add_chapter_heading(doc, "第十一章、汛期工程防災減災計畫（實務擴充章節）")
    ch11 = partials["ch11_flood_checklists"]
    _add_body_paragraph(
        doc,
        "每年汛期（5 月 1 日至 11 月 30 日）及中央氣象署發布豪雨或颱風警報期間，監造單位應督導承商依表 11.1 辦理防汛整備自主檢查，並留存抽驗紀錄與應變照片備查。",
    )
    _add_table_caption(doc, "表 11.1 汛期工地防災減災自主檢查與抽驗總表（涵蓋表 11.2–11.7）")
    _add_styled_table(
        doc,
        headers=["表單編號", "防災抽驗設施項目", "抽驗標準與應變要求", "檢查時機／頻率"],
        rows=ch11["summary_rows"],
        col_weights=[1.2, 2.4, 4.4, 2.0],
        total_width_cm=PORTRAIT_USABLE_CM,
        font_size_pt=8.8,
        center_cols={0, 3},
    )


# ---------------------------------------------------------------------------
# Public Entrypoint
# ---------------------------------------------------------------------------


def _parse_submission_date(sub_date: str) -> date:
    text = (sub_date or "").strip()
    if text:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            pass
    return date.today()


def _format_roc_year_month(sub_date: str) -> str:
    d = _parse_submission_date(sub_date)
    return f"中華民國{d.year - 1911}年{d.month}月"


def _format_roc_compact(sub_date: str) -> str:
    d = _parse_submission_date(sub_date)
    return f"{d.year - 1911}{d.month:02d}{d.day:02d}"


def _enforce_document_font(doc: Document, font_name: str = CJK_FONT) -> None:
    """Guarantee every style, paragraph, table cell, header, and footer run uses font_name."""
    set_doc_default_font(doc, font_name)

    def _fix_paragraphs(paragraphs) -> None:
        for p in paragraphs:
            pPr = p._p.find(qn("w:pPr"))
            if pPr is not None:
                p_rPr = pPr.find(qn("w:rPr"))
                if p_rPr is not None:
                    apply_rfonts_element(p_rPr, font_name)
            for run in p.runs:
                run.font.name = font_name
                apply_rfonts_element(run._r.get_or_add_rPr(), font_name)

    def _fix_tables(tables) -> None:
        for tbl in tables:
            for row in tbl.rows:
                for cell in row.cells:
                    _fix_paragraphs(cell.paragraphs)
                    if cell.tables:
                        _fix_tables(cell.tables)

    _fix_paragraphs(doc.paragraphs)
    _fix_tables(doc.tables)
    for sec in doc.sections:
        for hf in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
            if hf is not None:
                _fix_paragraphs(hf.paragraphs)
                _fix_tables(hf.tables)


def render_supervision_plan_docx(
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    output_docx_path: Path,
    *,
    master_template_path: Path | None = None,
) -> Path:
    """Render a full mixed-orientation Supervision Plan .docx from structured payload & rule result."""
    tpl_path = master_template_path or DEFAULT_MASTER_TEMPLATE_PATH
    if not tpl_path.exists():
        build_master_template(tpl_path)

    partials = _load_partials()
    ov = payload.overview
    cover = payload.cover_config
    approval = payload.approval_sheet
    sub_date = payload.submission_date or date.today().strftime("%Y-%m-%d")

    # Cover lines (aligned with standard public works supervision plan cover)
    cover_owner_line = f"{cover.owner_agency_label}：{ov.owner_agency}"
    if cover.unit_display_mode == "separate":
        cover_unit_line_1 = f"設計單位：{ov.design_unit}"
        cover_unit_line_2 = f"監造單位：{ov.supervision_unit}"
    else:
        combined_unit = (
            ov.supervision_unit
            if ov.design_unit.strip() == ov.supervision_unit.strip()
            else f"{ov.design_unit} ／ {ov.supervision_unit}"
        )
        cover_unit_line_1 = f"{cover.design_supervision_label}：{combined_unit}"
        cover_unit_line_2 = ""
    cover_roc_date = cover.roc_date_text.strip() or _format_roc_year_month(sub_date)

    # Approval Sign-off Sheet fields (監造計畫送審核章表)
    submission_count = approval.submission_count or payload.version_no
    submission_date_roc = approval.submission_date_roc.strip() or _format_roc_compact(sub_date)
    approval_agency = approval.approval_agency.strip() or ov.owner_agency
    result_resubmit_box = "☑" if approval.review_result == "resubmit" else "□"
    result_approved_box = "☑" if approval.review_result == "approved" else "□"

    enabled_chapters_ctx = [
        {
            "chapter_no": ch.chapter_no,
            "title": ch.title,
            "orientation_label": ORIENTATION_LABELS[ch.orientation],
            "tables_summary": "、".join(ch.tables) if ch.tables else "—",
        }
        for ch in rules.chapters
        if ch.enabled
    ]
    review_comments_ctx = [
        {
            "seq": c.seq,
            "location": c.location,
            "comment": c.comment,
            "response": c.response,
            "note": c.note,
        }
        for c in payload.review_comments
    ] or [
        {
            "seq": "1",
            "location": "全書初版提報",
            "comment": "首次提報審查",
            "response": "依契約及工程會綱要編製完成",
            "note": f"第 {payload.version_no} 版",
        }
    ]

    # Step 1: Render front-matter master template with docxtpl
    tpl = DocxTemplate(str(tpl_path))
    tpl.render(
        {
            "owner_agency": ov.owner_agency,
            "project_name": ov.project_name,
            "version_no": payload.version_no,
            "status": payload.status.value,
            "contract_no": ov.contract_no or "—",
            "budget_tier_label": rules.budget_tier_label,
            "design_unit": ov.design_unit,
            "supervision_unit": ov.supervision_unit,
            "contractor_name": ov.contractor_name,
            "submission_date": sub_date,
            "responsibility_matrix_title": rules.responsibility_matrix.title,
            # Cover fields
            "cover_document_title": cover.document_title,
            "cover_subtitle": cover.subtitle.strip(),
            "cover_owner_line": cover_owner_line,
            "cover_unit_line_1": cover_unit_line_1,
            "cover_unit_line_2": cover_unit_line_2,
            "cover_roc_date": cover_roc_date,
            # Approval sign-off sheet fields
            "approval_sheet_title": approval.sheet_title,
            "submission_count": submission_count,
            "submission_date_roc": submission_date_roc,
            "company_stamp_hint": approval.company_stamp_hint,
            "supervisor_sign_hint": approval.supervisor_sign_hint,
            "approval_agency": approval_agency,
            "review_opinion": approval.review_opinion,
            "agency_sign_hint": approval.agency_sign_hint,
            "result_resubmit_box": result_resubmit_box,
            "result_approved_box": result_approved_box,
            "resubmit_deadline": approval.resubmit_deadline or "　　　　　",
            "approval_date": approval.approval_date,
            "approval_doc_no": approval.approval_doc_no,
            "approval_footer_note": approval.footer_note,
            # Revisions & TOC
            "review_comments": review_comments_ctx,
            "enabled_chapters": enabled_chapters_ctx,
        }
    )

    buf = io.BytesIO()
    tpl.save(buf)
    buf.seek(0)

    # Step 2: Open with python-docx and append dynamically enabled chapters with Portrait/Landscape sections
    doc = Document(buf)
    header_text = ov.project_name
    enabled_set = set(rules.enabled_chapter_nos)

    with tempfile.TemporaryDirectory(prefix="plan_diagrams_") as tmp_dir_str:
        diagram_dir = Path(tmp_dir_str)

        # Ch.1–4: A4 Portrait section
        _start_section(doc, landscape=False, header_text=header_text, version_no=payload.version_no)
        _render_ch1(doc, payload, rules)

        if 2 in enabled_set:
            doc.add_page_break()
            _render_ch2(doc, payload, rules, partials, diagram_dir)

        if 3 in enabled_set:
            doc.add_page_break()
            _render_ch3(doc, rules, diagram_dir)

        if 4 in enabled_set:
            doc.add_page_break()
            _render_ch4(doc, payload, rules, partials, diagram_dir)

        # Ch.5: A4 Landscape section (Table 5.1 / Table 5.2)
        if 5 in enabled_set:
            _start_section(doc, landscape=True, header_text=header_text, version_no=payload.version_no)
            _render_ch5_landscape(doc, payload)

        # Ch.6: A4 Landscape section (Table 6.1 MEP Testing — conditional)
        if 6 in enabled_set:
            _start_section(doc, landscape=True, header_text=header_text, version_no=payload.version_no)
            _render_ch6_landscape(doc, payload, partials, diagram_dir)

        # Ch.7: Mixed sections (7.1 Portrait -> 7.2 Landscape -> 7.3 Portrait, SSOT synchronized)
        if 7 in enabled_set:
            _render_ch7_mixed(doc, payload, header_text=header_text, version_no=payload.version_no)

        # Ch.8, Ch.9, Ch.10 (ext), Ch.11 (ext): A4 Portrait
        post_ch7 = [ch_no for ch_no in (8, 9, 10, 11) if ch_no in enabled_set]
        if post_ch7:
            _start_section(doc, landscape=False, header_text=header_text, version_no=payload.version_no)
            for idx, ch_no in enumerate(post_ch7):
                if idx > 0:
                    doc.add_page_break()
                if ch_no == 8:
                    _render_ch8(doc, partials, diagram_dir)
                elif ch_no == 9:
                    _render_ch9(doc, partials)
                elif ch_no == 10:
                    _render_ch10_ext(doc, partials)
                elif ch_no == 11:
                    _render_ch11_ext(doc, partials)

        # Enforce 標楷體 across every style, paragraph, table, header, and footer in the document
        _enforce_document_font(doc, CJK_FONT)

        out = Path(output_docx_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out))
        return out
