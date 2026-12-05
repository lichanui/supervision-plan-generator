"""M6 Tests: Approval RBAC, QA Error blocking gate, and atomic sync to the 3 control registers."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def _create_config_and_draft(
    client: TestClient,
    *,
    project_id: int,
    budget_amount: str = "68500000",
    has_mep: bool = True,
    inject_qa_error: bool = False,
) -> int:
    overview = {
        "project_name": "新式模組化種豬舍及周邊設施二期工程",
        "owner_agency": "農業部畜產試驗所",
        "project_location": "臺南市新化區牧場路112號",
        "contract_amount": budget_amount,
        "contract_duration": "365日曆天",
        "design_unit": "示範建築師事務所",
        "supervision_unit": "示範建築師事務所",
        "contractor_name": "示範營造股份有限公司",
        "contract_no": "115B007C",
    }
    cfg_resp = client.post(
        "/api/plan-generator/configs",
        headers={"X-User-Role": "supervision_manager"},
        json={
            "project_id": project_id,
            "budget_amount": budget_amount,
            "project_type": "public_building",
            "has_pcm": False,
            "has_mep_equipment": has_mep,
            "overview": overview,
        },
    )
    assert cfg_resp.status_code == 201
    config_id = cfg_resp.json()["id"]

    boq_items = [
        {"item_no": "1.1", "pcces_code": "03210", "description": "竹節鋼筋 SD420W", "unit": "t", "quantity": "100"},
        {"item_no": "1.2", "pcces_code": "03310", "description": "預拌混凝土 280 kgf/cm²", "unit": "m3", "quantity": "800"},
    ]
    if has_mep:
        boq_items.append(
            {"item_no": "2.1", "pcces_code": "16401", "description": "高低壓受配電盤設備", "unit": "組", "quantity": "2"}
        )

    staff_duties = [
        {
            "job_title": "監造主任：王大明" if inject_qa_error else "監造主任",
            "headcount": "1",
            "responsibilities": "督導工地監造業務與品質稽核。",
        }
    ]
    draft_resp = client.post(
        "/api/plan-generator/drafts",
        headers={"X-User-Role": "site_supervisor"},
        json={
            "config_id": config_id,
            "version_no": 1,
            "submission_date": "2026-12-05",
            "boq_items": boq_items,
            "staff_duties": staff_duties,
        },
    )
    assert draft_resp.status_code == 201
    return draft_resp.json()["id"]


def test_rbac_blocks_site_supervisor_and_contractor_from_approving(client: TestClient) -> None:
    draft_id = _create_config_and_draft(client, project_id=601)

    for forbidden_role in ("site_supervisor", "contractor"):
        resp = client.post(
            f"/api/plan-generator/drafts/{draft_id}/approve",
            headers={"X-User-Role": forbidden_role},
            json={"approved_by": forbidden_role},
        )
        assert resp.status_code == 403


def test_qa_error_gate_blocks_approval_with_422_and_writes_no_registers(client: TestClient) -> None:
    draft_id = _create_config_and_draft(client, project_id=602, inject_qa_error=True)

    resp = client.post(
        f"/api/plan-generator/drafts/{draft_id}/approve",
        headers={"X-User-Role": "supervision_manager"},
        json={"approved_by": "manager_01"},
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error_count"] >= 1
    assert any(f["rule_code"] == "QA_CH2_PERSONAL_NAME" for f in detail["blocking_findings"])

    # Draft remains unapproved and no control registers exist for project 602
    draft_after = client.get(
        f"/api/plan-generator/drafts/{draft_id}",
        headers={"X-User-Role": "owner"},
    ).json()
    assert draft_after["status"] == "草稿"

    reg_resp = client.get(
        "/api/plan-generator/projects/602/control-registers",
        headers={"X-User-Role": "owner"},
    )
    assert reg_resp.status_code == 404


def test_owner_approval_syncs_all_three_control_registers_and_ssot_templates(
    client: TestClient,
) -> None:
    draft_id = _create_config_and_draft(client, project_id=603, budget_amount="68500000", has_mep=True)

    # Owner is authorized to approve
    approve_resp = client.post(
        f"/api/plan-generator/drafts/{draft_id}/approve",
        headers={"X-User-Role": "owner"},
        json={"approved_by": "owner_chief_01"},
    )
    assert approve_resp.status_code == 200
    data = approve_resp.json()

    assert data["draft_status"] == "已核定"
    assert data["approved_by"] == "owner_chief_01"
    counts = data["synced_counts"]
    # 計畫書送審總表: 品質計畫 + 整體施工計畫 + 3 分項施工計畫 (鋼筋/混凝土/高低壓配電盤) = 5
    assert counts["plan_submissions"] == 5
    # 材料送審總表 (表5.1): 鋼筋 + 混凝土 + 高低壓配電盤 = 3
    assert counts["material_submissions"] == 3
    # 抽檢試驗總表 (表5.2材料3 + 表6.1機電3階段 = 6)
    assert counts["inspection_tests"] == 6
    # 檢驗停留點 (表7.1): at least 1 per critical work item (3+)
    assert counts["hold_points"] >= 3
    # 現場施工抽查範本 (表7.3數位化): 1 template per work item (3)
    assert counts["checklist_templates"] == 3

    # Verify register fetch endpoint matches synced snapshot
    reg_resp = client.get(
        "/api/plan-generator/projects/603/control-registers",
        headers={"X-User-Role": "site_supervisor"},
    )
    assert reg_resp.status_code == 200
    regs = reg_resp.json()
    assert regs["supervision_plan"]["id"] == data["supervision_plan_id"]
    assert len(regs["plan_submissions"]) == 5
    assert any(r["register_type"] == "材料檢試驗" for r in regs["inspection_tests"])
    assert any(r["register_type"] == "機電功能試運轉" for r in regs["inspection_tests"])

    # Verify SSOT hold-point marker '＊' is preserved inside digitized Table 7.3 templates
    all_tpl_items = [item for tpl in regs["checklist_templates"] for item in tpl["items_json"]]
    hp_tpl_items = [item for item in all_tpl_items if item["is_hold_point"]]
    assert len(hp_tpl_items) == counts["hold_points"]
    assert all(item["check_item"].startswith("＊") for item in hp_tpl_items)

    # Duplicate approval must be rejected with HTTP 409 Conflict
    dup_resp = client.post(
        f"/api/plan-generator/drafts/{draft_id}/approve",
        headers={"X-User-Role": "supervision_manager"},
        json={"approved_by": "manager_02"},
    )
    assert dup_resp.status_code == 409


def test_under_10m_approval_merges_sub_plans_in_submission_register(client: TestClient) -> None:
    draft_id = _create_config_and_draft(
        client, project_id=604, budget_amount="5500000", has_mep=False
    )
    resp = client.post(
        f"/api/plan-generator/drafts/{draft_id}/approve",
        headers={"X-User-Role": "supervision_manager"},
        json={"approved_by": "manager_small"},
    )
    assert resp.status_code == 200
    regs = resp.json()["registers"]
    # < 10M merges sub-item construction plans into overall -> ONLY 2 rows (品質計畫 + 整體施工計畫)
    assert len(regs["plan_submissions"]) == 2
    assert all(r["plan_category"] != "分項施工計畫" for r in regs["plan_submissions"])
    # No MEP -> zero 機電功能試運轉 entries in inspection_tests
    assert all(r["register_type"] == "材料檢試驗" for r in regs["inspection_tests"])
