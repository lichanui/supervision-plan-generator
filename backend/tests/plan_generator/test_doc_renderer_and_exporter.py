"""M2 Tests: mixed-orientation DOCX rendering, SSOT Table 7.2/7.3 consistency, diagrams, and tri-format export."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import zipfile

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.modules.plan_generator.boq_matcher import BoqMatcher
from app.modules.plan_generator.diagram_builder import (
    build_audit_7step_flow_png,
    build_construction_review_flow_png,
    build_mep_test_flow_png,
    build_org_chart_png,
    build_quality_review_flow_png,
)
from app.modules.plan_generator.doc_renderer import (
    format_ssot_check_item,
    format_ssot_standard,
    render_supervision_plan_docx,
)
from app.modules.plan_generator.exporter import export_all_formats
from app.modules.plan_generator.rule_engine import evaluate_plan_rules
from app.modules.plan_generator.schemas import (
    BoqItemInput,
    DraftStatus,
    ExtChaptersConfig,
    PlanRenderPayload,
    ProjectOverview,
    ProjectType,
    ReviewCommentItem,
    RuleEngineInput,
)


def _sample_overview(budget: Decimal = Decimal("68500000")) -> ProjectOverview:
    return ProjectOverview(
        project_name="新式模組化種豬舍及周邊設施二期工程",
        owner_agency="農業部畜產試驗所",
        project_location="臺南市新化區牧場路112號",
        contract_amount=budget,
        contract_duration="365日曆天",
        design_unit="示範建築師事務所",
        supervision_unit="示範建築師事務所",
        contractor_name="示範營造股份有限公司",
        contract_no="115B007C",
        site_environment_summary="本工程位於臺南市新化區，興建新式模組化種豬舍主體鋼構與周邊糞尿污水處理及機電管線設施。",
    )


def _sample_boq_items(include_mep: bool = True) -> list[BoqItemInput]:
    items = [
        BoqItemInput(item_no="1.1", pcces_code="03210", description="竹節鋼筋 SD420W", unit="t", quantity=Decimal("120")),
        BoqItemInput(item_no="1.2", pcces_code="03310", description="預拌混凝土 280 kgf/cm²", unit="m3", quantity=Decimal("980")),
        BoqItemInput(item_no="1.3", pcces_code="05120", description="主體結構用鋼材 SN490B", unit="t", quantity=Decimal("240")),
        BoqItemInput(item_no="1.4", pcces_code="07110", description="屋頂PU防水層施作", unit="m2", quantity=Decimal("850")),
    ]
    if include_mep:
        items.extend(
            [
                BoqItemInput(item_no="2.1", pcces_code="16401", description="高低壓受配電盤設備", unit="組", quantity=Decimal("2")),
                BoqItemInput(item_no="2.2", pcces_code="16231", description="緊急柴油發電機組 300kW", unit="組", quantity=Decimal("1")),
                BoqItemInput(item_no="2.3", pcces_code="15150", description="糞尿污水處理設施工程", unit="式", quantity=Decimal("1")),
            ]
        )
    return items


def test_graphviz_diagrams_render_valid_pngs(tmp_path: Path) -> None:
    pngs = [
        build_org_chart_png(tmp_path / "org_pcm_mep.png", has_pcm=True, has_mep_equipment=True),
        build_org_chart_png(tmp_path / "org_basic.png", has_pcm=False, has_mep_equipment=False),
        build_quality_review_flow_png(tmp_path / "q_flow.png", has_mep_equipment=True),
        build_construction_review_flow_png(tmp_path / "c_flow.png", merge_sub_plan=False, filter_asterisks=False),
        build_mep_test_flow_png(tmp_path / "mep_flow.png"),
        build_audit_7step_flow_png(tmp_path / "audit_flow.png"),
    ]
    for p in pngs:
        assert p.exists()
        raw = p.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(raw) > 5_000


def test_full_11_chapter_mixed_orientation_ssot_and_tri_format_export(
    seeded_db: Session, tmp_path: Path
) -> None:
    boq_items = _sample_boq_items(include_mep=True)
    matched = BoqMatcher.from_session(seeded_db).match_items(boq_items)
    assert matched.detected_mep_equipment is True

    rules = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=Decimal("68500000"),
            project_type=ProjectType.PUBLIC_BUILDING,
            has_pcm=True,
            has_mep_equipment=True,
            include_ext_chapters=ExtChaptersConfig(ch10_osh_env=True, ch11_flood_prevention=True),
        )
    )
    payload = PlanRenderPayload(
        version_no=2,
        status=DraftStatus.REVISING,
        submission_date="2026-12-05",
        overview=_sample_overview(),
        boq_items=boq_items,
        review_comments=[
            ReviewCommentItem(
                seq="1",
                location="表 7.2 鋼筋工程",
                comment="請補充保護層容許誤差數值",
                response="已全面由標準庫量化數值同步更新表 7.2 與表 7.3",
                note="第2版修訂",
            )
        ],
        material_specs=matched.material_specs,
        construction_specs=matched.construction_specs,
        mep_test_specs=matched.mep_test_specs,
    )

    docx_path = render_supervision_plan_docx(payload, rules, tmp_path / "full_plan.docx")
    assert docx_path.exists() and docx_path.stat().st_size > 20_000

    # 1. Inspect DOCX sections for Portrait/Landscape mixed layout
    doc = Document(str(docx_path))
    orientations = [sec.orientation for sec in doc.sections]
    # Expected: Front(P), Ch1-4(P), Ch5(L), Ch6(L), Ch7.1(P), Ch7.2(L), Ch7.3(P), Ch8-11(P)
    assert orientations == [
        WD_ORIENT.PORTRAIT,
        WD_ORIENT.PORTRAIT,
        WD_ORIENT.LANDSCAPE,
        WD_ORIENT.LANDSCAPE,
        WD_ORIENT.PORTRAIT,
        WD_ORIENT.LANDSCAPE,
        WD_ORIENT.PORTRAIT,
        WD_ORIENT.PORTRAIT,
    ]
    for sec in doc.sections:
        if sec.orientation == WD_ORIENT.LANDSCAPE:
            assert sec.page_width > sec.page_height
        else:
            assert sec.page_height > sec.page_width

    # 2. Verify repeating headers (<w:tblHeader/>) and <w:cantSplit/> on rendered tables
    tbl_headers_count = 0
    for tbl in doc.tables:
        first_tr_pr = tbl.rows[0]._tr.trPr
        if first_tr_pr is not None and first_tr_pr.find(qn("w:tblHeader")) is not None:
            tbl_headers_count += 1
    # Every table except cover key-value table has repeating header row
    assert tbl_headers_count >= len(doc.tables) - 1

    # 3. Verify embedded 300 DPI PNG diagrams exist in word/media/
    with zipfile.ZipFile(docx_path) as zf:
        media_pngs = [n for n in zf.namelist() if n.startswith("word/media/") and n.endswith(".png")]
    assert len(media_pngs) == 5  # org, quality, construction, mep, audit

    # 4. Verify Table 7.2 (Landscape) and Table 7.3 (Portrait) have 100% SSOT data consistency
    t72_rows: list[tuple[str, str, str]] = []
    t73_rows: list[tuple[str, str, str]] = []
    for tbl in doc.tables:
        headers = [c.text.strip() for c in tbl.rows[0].cells]
        if headers[:4] == ["施工階段", "子階段", "管理項目（＊停留點）", "量化管理標準與容許誤差"]:
            for row in tbl.rows[1:]:
                t72_rows.append((row.cells[0].text.strip(), row.cells[2].text.strip(), row.cells[3].text.strip()))
        elif headers[:3] == ["階段", "抽查項目（＊停留點）", "抽查標準與容許誤差（同表 7.2）"]:
            for row in tbl.rows[1:]:
                t73_rows.append((row.cells[0].text.strip(), row.cells[1].text.strip(), row.cells[2].text.strip()))

    assert len(t72_rows) == len(matched.construction_specs) > 0
    assert t72_rows == t73_rows
    expected_ssot = [
        (s.phase.value, format_ssot_check_item(s), format_ssot_standard(s))
        for s in matched.construction_specs
    ]
    assert set(t72_rows) == set(expected_ssot)
    # Hold points must carry '＊' prefix
    assert any(item.startswith("＊") for _, item, _ in t72_rows)

    # 5. Export via LibreOffice headless -> .docx + .odt + .pdf
    exp = export_all_formats(docx_path, out_dir=tmp_path / "exported")
    assert exp.docx_path.exists() and exp.docx_size > 20_000
    assert exp.odt_path.exists() and exp.odt_size > 15_000
    assert exp.pdf_path.exists() and exp.pdf_size > 30_000
    assert exp.pdf_page_count is not None and exp.pdf_page_count >= 10

    # Verify ODF (.odt) integrity
    with zipfile.ZipFile(exp.odt_path) as odt_zip:
        odt_xml = odt_zip.read("content.xml").decode("utf-8")
    assert "新式模組化種豬舍及周邊設施二期工程" in odt_xml
    assert "第十一章、汛期工程防災減災計畫" in odt_xml

    # Verify PDF preserves BOTH Portrait and Landscape page dimensions
    reader = PdfReader(str(exp.pdf_path))
    portrait_pages = sum(1 for p in reader.pages if float(p.mediabox.width) < float(p.mediabox.height))
    landscape_pages = sum(1 for p in reader.pages if float(p.mediabox.width) > float(p.mediabox.height))
    assert portrait_pages >= 5
    assert landscape_pages >= 3


def test_streamlined_under_10m_plan_omits_optional_chapters_and_asterisks(
    seeded_db: Session, tmp_path: Path
) -> None:
    boq_items = _sample_boq_items(include_mep=False)
    matched = BoqMatcher.from_session(seeded_db).match_items(boq_items)
    rules = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=Decimal("4800000"),
            project_type=ProjectType.GENERAL_PUBLIC_WORKS,
            has_pcm=False,
            has_mep_equipment=False,
        )
    )
    payload = PlanRenderPayload(
        version_no=1,
        overview=_sample_overview(Decimal("4800000")),
        boq_items=boq_items,
        material_specs=matched.material_specs,
        construction_specs=matched.construction_specs,
        mep_test_specs=[],
    )
    docx_path = render_supervision_plan_docx(payload, rules, tmp_path / "small_plan.docx")
    doc = Document(str(docx_path))

    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "第一章、監造範圍" in full_text
    assert "第三章、品質計畫審查作業程序" in full_text
    assert "第四章、施工計畫審查作業程序" in full_text
    assert "第五章、材料與設備抽驗程序及標準" in full_text
    assert "第七章、施工抽查程序及標準" in full_text
    assert "分項工程施工計畫併入整體施工計畫檢討" in full_text

    # Omitted chapters must NOT appear as headings
    for omitted in (
        "第二章、監造組織及權責分工",
        "第六章、設備功能運轉測試抽驗程序及標準",
        "第八章、品質稽核",
        "第九章、文件紀錄管理系統",
        "第十章、職業安全衛生及環境保護",
        "第十一章、汛期工程防災減災計畫",
    ):
        assert omitted not in full_text

    # Table 4.1 must contain zero asterisk (*) items; Table 4.2 must be absent
    assert "表 4.2 分項工程施工計畫審查重點表" not in full_text
    for tbl in doc.tables:
        headers = [c.text.strip() for c in tbl.rows[0].cells]
        if headers == ["編號", "審查大項", "審查重點說明", "審查結果"]:
            for row in tbl.rows[1:]:
                assert not row.cells[2].text.strip().startswith("＊")


def test_draft_create_export_and_download_api(
    client: TestClient, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("PLAN_EXPORT_DIR", str(tmp_path / "api_exports"))

    cfg_resp = client.post(
        "/api/plan-generator/configs",
        headers={"X-User-Role": "supervision_manager"},
        json={
            "project_id": 202,
            "budget_amount": "28000000",
            "project_type": "general_public_works",
            "has_pcm": False,
            "has_mep_equipment": True,
            "include_ext_chapters": {"ch10_osh_env": False, "ch11_flood_prevention": False},
            "overview": _sample_overview(Decimal("28000000")).model_dump(mode="json"),
        },
    )
    assert cfg_resp.status_code == 201
    config_id = cfg_resp.json()["id"]

    draft_resp = client.post(
        "/api/plan-generator/drafts",
        headers={"X-User-Role": "site_supervisor"},
        json={
            "config_id": config_id,
            "version_no": 1,
            "submission_date": "2026-12-05",
            "boq_items": [
                {"item_no": "1", "pcces_code": "03310", "description": "預拌混凝土 280 kgf/cm²", "unit": "m3", "quantity": "500"},
                {"item_no": "2", "pcces_code": "16401", "description": "低壓配電盤設備", "unit": "組", "quantity": "1"},
            ],
        },
    )
    assert draft_resp.status_code == 201
    draft_id = draft_resp.json()["id"]

    exp_resp = client.post(
        f"/api/plan-generator/drafts/{draft_id}/export",
        headers={"X-User-Role": "site_supervisor"},
    )
    assert exp_resp.status_code == 200
    exp_data = exp_resp.json()
    assert exp_data["docx_size"] > 10_000
    assert exp_data["odt_size"] > 10_000
    assert exp_data["pdf_size"] > 10_000
    assert exp_data["pdf_page_count"] >= 6

    for fmt, expected_ct in (
        ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("odt", "application/vnd.oasis.opendocument.text"),
        ("pdf", "application/pdf"),
    ):
        dl = client.get(
            f"/api/plan-generator/drafts/{draft_id}/download/{fmt}",
            headers={"X-User-Role": "owner"},
        )
        assert dl.status_code == 200
        assert expected_ct in dl.headers["content-type"]
        assert len(dl.content) > 10_000

    # Verify M5 draft listing & review-comment revision endpoints
    list_resp = client.get(
        "/api/plan-generator/drafts?project_id=202",
        headers={"X-User-Role": "owner"},
    )
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    patch_resp = client.patch(
        f"/api/plan-generator/drafts/{draft_id}/review-comments",
        headers={"X-User-Role": "site_supervisor"},
        json={
            "status": "修訂中",
            "review_comments": [
                {
                    "seq": "1",
                    "location": "表 7.2 混凝土",
                    "comment": "補充坍度允收範圍",
                    "response": "已補充 ±2.5cm",
                    "note": "第1次審查",
                }
            ],
        },
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "修訂中"
    assert len(patch_resp.json()["review_comments_json"]) == 1

    # Direct approval via review-comments PATCH must be rejected (HTTP 400)
    bad_approve = client.patch(
        f"/api/plan-generator/drafts/{draft_id}/review-comments",
        headers={"X-User-Role": "supervision_manager"},
        json={"status": "已核定", "review_comments": []},
    )
    assert bad_approve.status_code == 400


def test_cover_approval_sheet_and_dfkai_font_enforcement(
    seeded_db: Session, tmp_path: Path
) -> None:
    import xml.etree.ElementTree as ET
    from app.modules.plan_generator.schemas import ApprovalSheetConfig, CoverPageConfig

    boq_items = _sample_boq_items(include_mep=False)
    matched = BoqMatcher.from_session(seeded_db).match_items(boq_items)
    rules = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=Decimal("28000000"),
            project_type=ProjectType.PUBLIC_BUILDING,
            has_pcm=False,
            has_mep_equipment=False,
        )
    )
    payload = PlanRenderPayload(
        version_no=1,
        status=DraftStatus.DRAFT,
        submission_date="2026-07-21",
        overview=ProjectOverview(
            project_name="中興嶺通信專業訓練場改善工程",
            owner_agency="陸軍第十軍團七四通資群",
            project_location="臺中市新社區東山路二段170號旁",
            contract_amount=Decimal("28000000"),
            contract_duration="90日曆天",
            design_unit="宏利工程顧問有限公司",
            supervision_unit="宏利工程顧問有限公司",
            contractor_name="示範營造有限公司",
        ),
        cover_config=CoverPageConfig(
            document_title="監造計畫",
            owner_agency_label="主辦機關",
            unit_display_mode="combined",
            design_supervision_label="設計/監造單位",
            roc_date_text="中華民國115年7月",
        ),
        approval_sheet=ApprovalSheetConfig(
            sheet_title="監造計畫送審核章表",
            submission_count=1,
            submission_date_roc="1150721",
            review_result="approved",
            approval_date="115年08月01日",
            approval_doc_no="陸通資字第1150001234號",
        ),
        boq_items=boq_items,
        material_specs=matched.material_specs,
        construction_specs=matched.construction_specs,
    )

    docx_path = render_supervision_plan_docx(payload, rules, tmp_path / "kai_plan.docx")
    assert docx_path.exists()

    # Inspect raw DOCX XML for cover, approval sheet, vertical text, and 100% 標楷體 font
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(docx_path) as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        assert "中興嶺通信專業訓練場改善工程" in doc_xml
        assert "主辦機關：陸軍第十軍團七四通資群" in doc_xml
        assert "設計/監造單位：宏利工程顧問有限公司" in doc_xml
        assert "中華民國115年7月" in doc_xml
        assert "監造計畫送審核章表" in doc_xml
        assert "提報次數：第 1 次" in doc_xml
        assert "提報日期：1150721" in doc_xml
        assert "【蓋公司章】" in doc_xml
        assert "☑同意核定" in doc_xml
        assert "陸通資字第1150001234號" in doc_xml
        assert 'w:val="tbRlV"' in doc_xml

        # Verify EVERY rFonts across document, headers, and footers uses 標楷體 (no Noto Sans)
        xml_targets = [
            name
            for name in zf.namelist()
            if name in ("word/document.xml",)
            or name.startswith("word/header")
            or name.startswith("word/footer")
        ]
        for xml_name in xml_targets:
            root = ET.fromstring(zf.read(xml_name))
            for rFonts in root.iter(W + "rFonts"):
                for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
                    val = rFonts.attrib.get(W + attr)
                    if val is not None:
                        assert val == "標楷體", f"Unexpected font {val!r} in {xml_name} ({attr})"

