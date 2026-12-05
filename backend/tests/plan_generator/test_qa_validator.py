"""M3 Tests: QA Validator covering all 5 error categories, zero false positives, and API/DB persistence."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.plan_generator.boq_matcher import BoqMatcher
from app.modules.plan_generator.qa_validator import run_qa_validation
from app.modules.plan_generator.rule_engine import evaluate_plan_rules
from app.modules.plan_generator.schemas import (
    BoqItemInput,
    ConstructionPhase,
    PlanRenderPayload,
    ProjectOverview,
    ProjectType,
    QaSeverity,
    ReviewCommentItem,
    RuleEngineInput,
    SpecCategory,
    StaffRoleDuty,
    StdConstructionSpecSchema,
)


def _build_clean_plan(seeded_db: Session) -> tuple[PlanRenderPayload, RuleEngineInput]:
    boq_items = [
        BoqItemInput(item_no="1.1", pcces_code="03210", description="竹節鋼筋 SD420W", unit="t", quantity=Decimal("100")),
        BoqItemInput(item_no="1.2", pcces_code="03310", description="預拌混凝土 280 kgf/cm²", unit="m3", quantity=Decimal("800")),
        BoqItemInput(item_no="2.1", pcces_code="16401", description="高低壓受配電盤設備", unit="組", quantity=Decimal("2")),
    ]
    matched = BoqMatcher.from_session(seeded_db).match_items(boq_items)
    rule_in = RuleEngineInput(
        budget_amount=Decimal("68500000"),
        project_type=ProjectType.PUBLIC_BUILDING,
        has_pcm=False,
        has_mep_equipment=True,
    )
    payload = PlanRenderPayload(
        version_no=1,
        overview=ProjectOverview(
            project_name="新式模組化種豬舍及周邊設施二期工程",
            owner_agency="農業部畜產試驗所",
            project_location="臺南市新化區牧場路112號",
            contract_amount=Decimal("68500000"),
            contract_duration="365日曆天",
            design_unit="示範建築師事務所",
            supervision_unit="示範建築師事務所",
            contractor_name="示範營造股份有限公司",
            site_environment_summary="本工程位於臺南市新化區牧場路，新建鋼筋混凝土與鋼構種豬舍及機電配電設施。",
        ),
        boq_items=boq_items,
        staff_duties=[
            StaffRoleDuty(
                job_title="監造主任",
                headcount="1",
                responsibilities="綜理現場監造業務、覆核品質計畫與施工計畫審查並執行品質稽核。",
            ),
            StaffRoleDuty(
                job_title="現場監造人員",
                headcount="2",
                responsibilities="執行日常施工抽查、檢驗停留點現場查驗、材料抽試驗見證與填報監造報表。",
            ),
            StaffRoleDuty(
                job_title="機電現場監造人員",
                headcount="1",
                responsibilities="負責高低壓配電盤與運轉類設備之圖說審查、廠驗及三階段試運轉抽驗。",
            ),
        ],
        material_specs=matched.material_specs,
        construction_specs=matched.construction_specs,
        mep_test_specs=matched.mep_test_specs,
    )
    return payload, rule_in


def test_clean_seeded_plan_passes_with_zero_errors_and_zero_warnings(seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)
    rules = evaluate_plan_rules(rule_in)
    err_cnt, warn_cnt, findings = run_qa_validation(
        payload, rules, config_budget_amount=rule_in.budget_amount
    )
    assert err_cnt == 0, f"Unexpected errors: {findings}"
    assert warn_cnt == 0, f"Unexpected warnings: {findings}"


def test_error_class_1_ch2_personal_names_intercepted(seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)
    payload.staff_duties = [
        StaffRoleDuty(
            job_title="監造主任：王大明",
            headcount="1",
            responsibilities="督導工地監造作業。",
        ),
        StaffRoleDuty(
            job_title="陳建宏",
            headcount="1",
            responsibilities="由林志明擔任現場鋼筋與混凝土抽查，並向黃小姐回報進度。",
        ),
    ]
    rules = evaluate_plan_rules(rule_in)
    err_cnt, _, findings = run_qa_validation(payload, rules)

    name_errors = [f for f in findings if f.rule_code == "QA_CH2_PERSONAL_NAME"]
    assert err_cnt == len(name_errors) >= 4
    assert all(f.severity == QaSeverity.ERROR for f in name_errors)
    assert all("第2章" in f.chapter for f in name_errors)
    field_paths = {f.field_path for f in name_errors}
    assert "staff_duties[0].job_title" in field_paths
    assert "staff_duties[1].job_title" in field_paths
    assert "staff_duties[1].responsibilities" in field_paths


def test_error_class_2_ch7_all_five_prohibitions_intercepted(seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)
    bad_spec = StdConstructionSpecSchema(
        pcces_code_prefix="09999",
        work_item_name="室內裝飾工程",
        category=SpecCategory.ARCHITECTURE,
        is_concealed_or_critical=False,
        phase=ConstructionPhase.DURING,
        sub_stage="施作階段",
        check_item="品質控制",  # Prohibition 1: vague item
        standard_quantitative="符合設計圖說",  # Prohibition 2: non-quantitative
        tolerance="依規定",  # Prohibition 2: vague tolerance
        check_timing="每週",  # Prohibition 3: frequency in timing
        is_hold_point=False,
        check_method="目視",
        check_frequency="配合實際需要",  # Prohibition 3: vague frequency
        nonconformity_action="依規定辦理",  # Prohibition 4: vague action
        record_doc="施工計畫書",  # Prohibition 5: vague record doc
    )
    payload.construction_specs = [bad_spec] + payload.construction_specs
    rules = evaluate_plan_rules(rule_in)
    err_cnt, _, findings = run_qa_validation(payload, rules)

    codes = {f.rule_code for f in findings if f.severity == QaSeverity.ERROR}
    expected_5 = {
        "QA_CH7_VAGUE_ITEM",
        "QA_CH7_NON_QUANTITATIVE",
        "QA_CH7_TIMING_FREQ_CONFLATION",
        "QA_CH7_VAGUE_ACTION",
        "QA_CH7_VAGUE_RECORD",
    }
    assert expected_5.issubset(codes)
    assert err_cnt >= 6  # both standard_quantitative & tolerance + both timing & frequency
    # Verify exact localization to construction_specs[0]
    for code in expected_5:
        matched_f = [f for f in findings if f.rule_code == code]
        assert any(f.field_path.startswith("construction_specs[0].") for f in matched_f)


def test_error_class_3_missing_hold_point_on_critical_work_item(seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)
    # Strip all hold points from 鋼筋工程 (a concealed/critical structural work item)
    for spec in payload.construction_specs:
        if spec.work_item_name == "鋼筋工程":
            spec.is_hold_point = False

    rules = evaluate_plan_rules(rule_in)
    err_cnt, _, findings = run_qa_validation(payload, rules)
    hp_errors = [f for f in findings if f.rule_code == "QA_CH7_MISSING_HOLD_POINT"]
    assert err_cnt >= 1
    assert len(hp_errors) == 1
    assert "鋼筋工程" in hp_errors[0].message
    assert hp_errors[0].severity == QaSeverity.ERROR


def test_error_class_4_cross_project_residue_and_placeholders(seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)
    payload.overview.site_environment_summary = (
        "本案參考花蓮縣立體育館新建工程辦理，位於新北市板橋區文化路一段，"
        "原由十章建築師事務所設計，施工細項 TBD，另含第一期舊豬舍設施。"
    )
    payload.review_comments = [
        ReviewCommentItem(
            seq="1",
            location="第1章",
            comment="請修正 XX工程 名稱",
            response="已於高雄市鳳山區完成複勘",
        )
    ]
    rules = evaluate_plan_rules(rule_in)
    err_cnt, _, findings = run_qa_validation(
        payload,
        rules,
        known_other_project_tokens=["第一期舊豬舍"],
    )

    residue_errors = [f for f in findings if f.rule_code == "QA_CROSS_PROJECT_RESIDUE"]
    placeholder_errors = [f for f in findings if f.rule_code == "QA_PLACEHOLDER_RESIDUE"]

    assert err_cnt == len(residue_errors) + len(placeholder_errors)
    assert len(placeholder_errors) >= 2  # TBD and XX工程
    msgs = " | ".join(f.message for f in residue_errors)
    assert "新北市" in msgs
    assert "高雄市" in msgs
    assert "文化路一段" in msgs
    assert "十章建築師事務所" in msgs
    assert "花蓮縣立體育館新建工程" in msgs
    assert "第一期舊豬舍" in msgs


def test_error_class_5_cross_chapter_consistency_errors_and_warnings(seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)
    # 1. Disable has_mep_equipment even though BOQ has 高低壓受配電盤設備 -> Error
    rule_in.has_mep_equipment = False
    # 2. Empty material_specs despite BOQ items -> Error
    payload.material_specs = []
    # 3. Add an uncovered major BOQ item -> Warning
    payload.boq_items.append(
        BoqItemInput(item_no="9.1", pcces_code="99999", description="特殊自動化飼料輸送系統", is_major_item=True)
    )
    rules = evaluate_plan_rules(rule_in)
    err_cnt, warn_cnt, findings = run_qa_validation(
        payload, rules, config_budget_amount=Decimal("70000000")
    )

    err_codes = {f.rule_code for f in findings if f.severity == QaSeverity.ERROR}
    warn_codes = {f.rule_code for f in findings if f.severity == QaSeverity.WARNING}

    assert "QA_XCHAP_EMPTY_CORE_SPECS" in err_codes
    assert "QA_XCHAP_MEP_MISMATCH" in err_codes
    assert "QA_XCHAP_UNCOVERED_BOQ" in warn_codes
    assert "QA_XCHAP_BUDGET_MISMATCH" in warn_codes
    assert err_cnt >= 2
    assert warn_cnt >= 2


def test_qa_api_endpoints_and_database_persistence(client: TestClient, seeded_db: Session) -> None:
    payload, rule_in = _build_clean_plan(seeded_db)

    # 1. Stateless preview endpoint with injected error
    bad_payload = payload.model_copy(deep=True)
    bad_payload.staff_duties[0].job_title = "監造主任：張志強"
    prev_resp = client.post(
        "/api/plan-generator/qa/validate-preview",
        headers={"X-User-Role": "site_supervisor"},
        json={
            "rule_input": rule_in.model_dump(mode="json"),
            "render_payload": bad_payload.model_dump(mode="json"),
        },
    )
    assert prev_resp.status_code == 200
    prev_data = prev_resp.json()
    assert prev_data["passed"] is False
    assert prev_data["error_count"] >= 1
    assert any(f["rule_code"] == "QA_CH2_PERSONAL_NAME" for f in prev_data["findings"])

    # 2. Create config + draft, run persisted QA, and fetch latest report
    cfg_resp = client.post(
        "/api/plan-generator/configs",
        headers={"X-User-Role": "supervision_manager"},
        json={
            "project_id": 303,
            "budget_amount": "68500000",
            "project_type": "public_building",
            "has_pcm": False,
            "has_mep_equipment": True,
            "overview": payload.overview.model_dump(mode="json"),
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
            "boq_items": [b.model_dump(mode="json") for b in payload.boq_items],
            "staff_duties": [d.model_dump(mode="json") for d in payload.staff_duties],
        },
    )
    assert draft_resp.status_code == 201
    draft_id = draft_resp.json()["id"]

    qa_resp = client.post(
        f"/api/plan-generator/drafts/{draft_id}/qa",
        headers={"X-User-Role": "site_supervisor"},
        json={"known_other_project_tokens": ["他案名稱"]},
    )
    assert qa_resp.status_code == 200
    qa_data = qa_resp.json()
    assert qa_data["error_count"] == 0
    assert qa_data["warning_count"] == 0
    assert qa_data["plan_draft_id"] == draft_id

    # Owner can view latest QA report; contractor is blocked (403)
    owner_get = client.get(
        f"/api/plan-generator/drafts/{draft_id}/qa/latest",
        headers={"X-User-Role": "owner"},
    )
    assert owner_get.status_code == 200
    assert owner_get.json()["id"] == qa_data["id"]

    contractor_get = client.get(
        f"/api/plan-generator/drafts/{draft_id}/qa/latest",
        headers={"X-User-Role": "contractor"},
    )
    assert contractor_get.status_code == 403
