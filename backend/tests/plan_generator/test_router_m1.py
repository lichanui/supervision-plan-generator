"""FastAPI router and RBAC tests for M1 endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_rules_evaluate_and_config_creation_api(client: TestClient) -> None:
    eval_resp = client.post(
        "/api/plan-generator/rules/evaluate",
        headers={"X-User-Role": "site_supervisor"},
        json={
            "budget_amount": "55000000",
            "project_type": "public_building",
            "has_pcm": True,
            "has_mep_equipment": True,
            "include_ext_chapters": {"ch10_osh_env": True, "ch11_flood_prevention": True},
        },
    )
    assert eval_resp.status_code == 200
    data = eval_resp.json()
    assert data["budget_tier"] == "over_50m"
    assert data["responsibility_matrix"]["code"] == "public_building_with_pcm"
    assert data["enabled_chapter_nos"] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]

    cfg_resp = client.post(
        "/api/plan-generator/configs",
        headers={"X-User-Role": "supervision_manager"},
        json={
            "project_id": 101,
            "budget_amount": "55000000",
            "project_type": "public_building",
            "has_pcm": True,
            "has_mep_equipment": True,
            "include_ext_chapters": {"ch10_osh_env": True, "ch11_flood_prevention": True},
            "overview": {
                "project_name": "新式模組化種豬舍及周邊設施二期工程",
                "owner_agency": "農業部畜產試驗所",
                "project_location": "臺南市新化區牧場路112號",
                "contract_amount": "55000000",
                "contract_duration": "365日曆天",
                "design_unit": "示範建築師事務所",
                "supervision_unit": "示範建築師事務所",
                "contractor_name": "示範營造股份有限公司",
            },
        },
    )
    assert cfg_resp.status_code == 201
    cfg = cfg_resp.json()
    assert cfg["budget_tier"] == "over_50m"
    assert cfg["budget_amount"] == "55000000"

    get_resp = client.get(
        f"/api/plan-generator/configs/{cfg['id']}",
        headers={"X-User-Role": "owner"},
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["overview_json"]["project_name"] == "新式模組化種豬舍及周邊設施二期工程"


def test_rbac_blocks_contractor_and_owner_edits(client: TestClient) -> None:
    # Contractor is blocked from viewing or editing supervision plan generator
    resp_contractor = client.get(
        "/api/plan-generator/standards/summary",
        headers={"X-User-Role": "contractor"},
    )
    assert resp_contractor.status_code == 403

    # Owner can view standards summary, but cannot mutate/match/edit configs
    resp_owner_view = client.get(
        "/api/plan-generator/standards/summary",
        headers={"X-User-Role": "owner"},
    )
    assert resp_owner_view.status_code == 200
    assert resp_owner_view.json()["construction_work_items"] == 32

    resp_owner_edit = client.post(
        "/api/plan-generator/boq/match",
        headers={"X-User-Role": "owner"},
        json=[{"item_no": "1", "pcces_code": "03310", "description": "預拌混凝土"}],
    )
    assert resp_owner_edit.status_code == 403


def test_boq_match_endpoint(client: TestClient) -> None:
    resp = client.post(
        "/api/plan-generator/boq/match",
        headers={"X-User-Role": "site_supervisor"},
        json=[
            {"item_no": "1", "pcces_code": "03310", "description": "預拌混凝土 280 kgf/cm²"},
            {"item_no": "2", "pcces_code": "15300", "description": "消防泵浦及火警受信總機"},
        ],
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["matched_count"] == 2
    assert payload["detected_mep_equipment"] is True
