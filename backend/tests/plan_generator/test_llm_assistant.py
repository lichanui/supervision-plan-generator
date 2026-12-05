"""M4 Tests: Constrained LLM Assistant (Pydantic + QA validation, auto-retry, manual fallback, RBAC)."""

from __future__ import annotations

from decimal import Decimal
import json

from fastapi.testclient import TestClient

from app.modules.plan_generator.llm_assistant import (
    ConstrainedLlmAssistant,
    UnconfiguredLlmClient,
)
from app.modules.plan_generator.router import get_llm_assistant
from app.modules.plan_generator.schemas import (
    LlmDraftConstructionRequest,
    LlmDraftMepRequest,
    LlmPolishOverviewRequest,
    LlmTaskStatus,
    ProjectOverview,
    SpecCategory,
)


class SequencedFakeLlmClient:
    """Deterministic fake LLM returning scripted raw responses per attempt while capturing feedback prompts."""

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.prompts_received: list[str] = []

    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        self.prompts_received.append(user_prompt)
        idx = min(len(self.prompts_received) - 1, len(self.responses) - 1)
        return self.responses[idx]


def _sample_overview() -> ProjectOverview:
    return ProjectOverview(
        project_name="新式模組化種豬舍及周邊設施二期工程",
        owner_agency="農業部畜產試驗所",
        project_location="臺南市新化區牧場路112號",
        contract_amount=Decimal("68500000"),
        contract_duration="365日曆天",
        design_unit="示範建築師事務所",
        supervision_unit="示範建築師事務所",
        contractor_name="示範營造股份有限公司",
    )


def _valid_construction_specs_json() -> str:
    return json.dumps(
        {
            "specs": [
                {
                    "pcces_code_prefix": "11990",
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "category": "mep",
                    "keywords_json": ["餵飼軌道", "自動餵飼"],
                    "is_concealed_or_critical": True,
                    "phase": "施工前",
                    "sub_stage": "軌道吊掛預埋與放樣",
                    "check_item": "不鏽鋼軌道水平度與吊筋載重間距",
                    "standard_quantitative": "軌道吊筋間距≦1.5m，軌道水平誤差≦±2mm/3m（SUS304厚度≧2.0mm）",
                    "tolerance": "水平±2mm/3m、間距-0/+10mm",
                    "check_timing": "軌道吊架組立完成安裝驅動馬達前",
                    "is_hold_point": True,
                    "check_method": "雷射水平儀及鋼捲尺丈量",
                    "check_frequency": "每條餵飼軌道每5m抽測1處且全線100%檢查接頭",
                    "nonconformity_action": "調整吊筋高度並補設補強支架，複測水平誤差合格後方准裝機",
                    "record_doc": "施工抽查紀錄表、軌道高程量測照片",
                },
                {
                    "pcces_code_prefix": "11990",
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "category": "mep",
                    "keywords_json": ["餵飼軌道"],
                    "is_concealed_or_critical": True,
                    "phase": "施工中",
                    "sub_stage": "控制配線與RFID感測校正",
                    "check_item": "控制線纜絕緣電阻與RFID讀取精準率",
                    "standard_quantitative": "控制迴路絕緣電阻≧1MΩ（500V高阻計）；RFID晶片讀取成功率100%（距離≦15cm）",
                    "tolerance": "絕緣≧1MΩ、誤讀率0%",
                    "check_timing": "感測器接線完成通電調校時",
                    "is_hold_point": False,
                    "check_method": "500V高阻計量測及標準耳標實測掃描",
                    "check_frequency": "每座餵飼站100%逐站實測10次讀取",
                    "nonconformity_action": "更換不良天線或重新屏蔽訊號線並重測至連續10次100%讀取成功",
                    "record_doc": "施工抽查紀錄表、RFID調校測試紀錄",
                },
                {
                    "pcces_code_prefix": "11990",
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "category": "mep",
                    "keywords_json": ["餵飼軌道"],
                    "is_concealed_or_critical": True,
                    "phase": "施工後",
                    "sub_stage": "定量投料精度驗證",
                    "check_item": "單次定量下料重量誤差與緊急停止開關功能",
                    "standard_quantitative": "定量投料實測重量誤差≦±3%（以2.0kg測試）；急停按鈕觸發≦1秒全線停機",
                    "tolerance": "重量±3%、停機≦1秒",
                    "check_timing": "系統安裝完成連續運轉驗收前",
                    "is_hold_point": False,
                    "check_method": "校正電子秤實秤及碼錶實測急停動作",
                    "check_frequency": "每區抽測20%餵飼站（不少於5站）各測3次",
                    "nonconformity_action": "重新校正螺旋送料轉速與秤重模組參數，複測連續3次落於±3%內",
                    "record_doc": "施工抽查紀錄表、定量秤重驗證報告及照片",
                },
            ]
        },
        ensure_ascii=False,
    )


def _valid_mep_specs_json() -> str:
    return json.dumps(
        {
            "specs": [
                {
                    "pcces_code_prefix": "11995",
                    "equipment_category": "隧道式車輛消毒設備",
                    "keywords_json": ["消毒設備", "隧道式消毒"],
                    "test_stage": "單機測試",
                    "check_item": "高壓霧化泵浦絕緣電阻與單機運轉壓力",
                    "standard_quantitative": "馬達絕緣電阻≧5MΩ；霧化輸出壓力維持40~60 kgf/cm²（誤差±5%）",
                    "check_timing": "泵浦安裝接線完成未連動感測前",
                    "check_method": "500V高阻計及管路壓力表量測",
                    "check_frequency": "每台高壓泵浦100%全檢",
                    "nonconformity_action": "檢修調壓閥或更換受潮馬達繞組並重新量測至絕緣與壓力達標",
                    "record_doc": "隧道式消毒設備單機抽測紀錄表、儀器照片",
                    "required_report_codes_json": ["A", "C"],
                },
                {
                    "pcces_code_prefix": "11995",
                    "equipment_category": "隧道式車輛消毒設備",
                    "keywords_json": ["消毒設備"],
                    "test_stage": "系統運轉測試",
                    "check_item": "紅外線感應啟閉、自動配藥濃度與噴霧覆蓋率",
                    "standard_quantitative": "車輛進入感應≦2秒自動噴霧；配藥稀釋比例誤差≦±5%；車體底盤與側面噴霧覆蓋率100%",
                    "check_timing": "清水與標準藥劑系統帶載試車時",
                    "check_method": "實車通過計時、濃度試紙及目視噴嘴霧化角度",
                    "check_frequency": "每座消毒隧道連續執行5次實車測試",
                    "nonconformity_action": "清理阻塞噴嘴並重新校調定量加藥泵衝程，重測連續5次完全合格",
                    "record_doc": "隧道式消毒設備系統測試紀錄表、實車照片",
                    "required_report_codes_json": ["A", "B", "C"],
                },
                {
                    "pcces_code_prefix": "11995",
                    "equipment_category": "隧道式車輛消毒設備",
                    "keywords_json": ["消毒設備"],
                    "test_stage": "整體功能試運轉",
                    "check_item": "缺藥缺水低液位停機保護與廢液回收連動",
                    "standard_quantitative": "藥桶低液位≦10%時≦5秒自動停泵發報；廢液集水井泵浦自動抽排至污水系統零溢流",
                    "check_timing": "全場生物安全與污水系統聯合試運轉時",
                    "check_method": "模擬低液位觸發及連續運作4小時巡檢",
                    "check_frequency": "整座系統執行完整整合試運轉1次",
                    "nonconformity_action": "調整液位開關接點與PLC延遲邏輯，並重測確認零乾轉與零溢流",
                    "record_doc": "整體試運轉報告、操作維護手冊與訓練紀錄",
                    "required_report_codes_json": ["A", "B", "C", "D", "E"],
                },
            ]
        },
        ensure_ascii=False,
    )


def test_construction_draft_retries_on_five_prohibition_violation_then_succeeds() -> None:
    # Attempt 1: valid JSON & Pydantic, BUT violates Ch.7 prohibitions (vague item, no quant, vague freq/action, no hold point)
    bad_attempt_1 = json.dumps(
        {
            "specs": [
                {
                    "pcces_code_prefix": "11990",
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "category": "mep",
                    "phase": "施工前",
                    "sub_stage": "準備作業",
                    "check_item": "品質控制",
                    "standard_quantitative": "符合設計圖說",
                    "tolerance": "依規定",
                    "check_timing": "施工前",
                    "is_hold_point": False,
                    "check_method": "目視",
                    "check_frequency": "配合實際需要",
                    "nonconformity_action": "依規定辦理",
                    "record_doc": "施工計畫書",
                },
                {
                    "pcces_code_prefix": "11990",
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "category": "mep",
                    "phase": "施工中",
                    "sub_stage": "安裝作業",
                    "check_item": "軌道安裝",
                    "standard_quantitative": "符合規範要求",
                    "tolerance": "適當範圍",
                    "check_timing": "安裝中",
                    "is_hold_point": False,
                    "check_method": "目視",
                    "check_frequency": "施工中",
                    "nonconformity_action": "重新施作",
                    "record_doc": "相關表單",
                },
                {
                    "pcces_code_prefix": "11990",
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "category": "mep",
                    "phase": "施工後",
                    "sub_stage": "完工驗收",
                    "check_item": "整體檢查",
                    "standard_quantitative": "符合契約規定",
                    "tolerance": "依規定",
                    "check_timing": "完工後",
                    "is_hold_point": False,
                    "check_method": "目視",
                    "check_frequency": "完工後",
                    "nonconformity_action": "限期改善",
                    "record_doc": "管理紀錄",
                },
            ]
        },
        ensure_ascii=False,
    )
    fake_client = SequencedFakeLlmClient([bad_attempt_1, f"```json\n{_valid_construction_specs_json()}\n```"])
    assistant = ConstrainedLlmAssistant(client=fake_client, max_retries=2)

    req = LlmDraftConstructionRequest(
        item_no="參.1",
        pcces_code="11990",
        work_item_name="全自動晶片餵飼軌道系統",
        description="客製化豬舍軌道與RFID自動定量餵飼系統",
        category=SpecCategory.MEP,
        is_concealed_or_critical=True,
    )
    res = assistant.draft_special_construction_specs(req)

    assert res.status == LlmTaskStatus.SUCCESS
    assert res.attempts == 2
    assert res.requires_human_review is True
    assert res.requires_manual_entry is False
    assert len(res.specs) == 3
    assert any(s.is_hold_point for s in res.specs)
    # Verify retry prompt actually injected QA violation feedback!
    assert "QA_CH7_NON_QUANTITATIVE" in fake_client.prompts_received[1]
    assert "QA_CH7_MISSING_HOLD_POINT" in fake_client.prompts_received[1]


def test_construction_draft_falls_back_to_manual_after_exhausting_retries() -> None:
    fake_client = SequencedFakeLlmClient(["not valid json at all", "{}"])
    assistant = ConstrainedLlmAssistant(client=fake_client, max_retries=1)

    req = LlmDraftConstructionRequest(
        work_item_name="特殊氣密門系統",
        description="生物安全氣密不鏽鋼門組",
    )
    res = assistant.draft_special_construction_specs(req)

    assert res.status == LlmTaskStatus.FALLBACK_MANUAL
    assert res.requires_manual_entry is True
    assert res.attempts == 2
    assert res.specs == []
    assert len(res.validation_errors) >= 1


def test_mep_draft_validates_three_stages_and_a_to_e_reports() -> None:
    # Attempt 1 misses 整體功能試運轉 & uses invalid report code 'Z'
    bad_mep = json.loads(_valid_mep_specs_json())
    bad_mep["specs"][2]["test_stage"] = "單機測試"
    bad_mep["specs"][0]["required_report_codes_json"] = ["Z"]

    fake_client = SequencedFakeLlmClient([json.dumps(bad_mep, ensure_ascii=False), _valid_mep_specs_json()])
    assistant = ConstrainedLlmAssistant(client=fake_client, max_retries=2)

    res = assistant.draft_special_mep_test_specs(
        LlmDraftMepRequest(
            pcces_code="11995",
            equipment_category="隧道式車輛消毒設備",
            description="高壓霧化自動感應消毒隧道",
        )
    )
    assert res.status == LlmTaskStatus.SUCCESS
    assert res.attempts == 2
    assert len(res.specs) == 3
    assert "QA_CH6_INCOMPLETE_STAGES" in fake_client.prompts_received[1]
    assert "QA_CH6_REPORT_CODES" in fake_client.prompts_received[1]


def test_ch1_overview_polish_blocks_foreign_city_and_retries() -> None:
    bad_polish = json.dumps(
        {
            "polished_summary": "本工程位於新北市板橋區，屬新式模組化種豬舍及周邊設施二期工程，工期365日曆天，相關配置 TBD。",
            "key_site_constraints": ["鄰近既有牧場道路"],
        },
        ensure_ascii=False,
    )
    good_polish = json.dumps(
        {
            "polished_summary": "本工程座落於臺南市新化區牧場路112號，屬新式模組化種豬舍及周邊設施二期工程，工址地勢平坦且鄰近既有畜牧區，施工期間須兼顧生物安全動線隔離與排水防汛管制。",
            "key_site_constraints": ["既有畜牧區生物安全動線管制", "汛期地表逕流臨時截排水規劃"],
        },
        ensure_ascii=False,
    )
    fake_client = SequencedFakeLlmClient([bad_polish, good_polish])
    assistant = ConstrainedLlmAssistant(client=fake_client, max_retries=2)

    res = assistant.polish_chapter1_environment(
        LlmPolishOverviewRequest(
            overview=_sample_overview(),
            raw_site_notes="基地在臺南新化牧場路，平坦，旁邊有既有豬舍要做好生物安全動線隔離跟防汛排水。",
        )
    )
    assert res.status == LlmTaskStatus.SUCCESS
    assert res.attempts == 2
    assert res.requires_human_review is True
    assert "臺南市新化區" in (res.polished_summary or "")
    assert "新北市" in fake_client.prompts_received[1]


def test_unconfigured_client_gracefully_falls_back_to_manual() -> None:
    assistant = ConstrainedLlmAssistant(client=UnconfiguredLlmClient(), max_retries=2)
    res = assistant.polish_chapter1_environment(
        LlmPolishOverviewRequest(
            overview=_sample_overview(),
            raw_site_notes="基地平坦，臨近既有牧場主幹道。",
        )
    )
    assert res.status == LlmTaskStatus.FALLBACK_MANUAL
    assert res.requires_manual_entry is True
    assert res.attempts == 1  # Immediate clean fallback without futile retries on missing API key


def test_m4_ai_endpoints_with_di_override_and_rbac(client: TestClient) -> None:
    fake = SequencedFakeLlmClient([_valid_construction_specs_json()])
    app = client.app
    app.dependency_overrides[get_llm_assistant] = lambda: ConstrainedLlmAssistant(client=fake)
    try:
        # Contractor and owner are blocked from invoking AI drafting (403)
        for denied_role in ("contractor", "owner"):
            r_deny = client.post(
                "/api/plan-generator/ai/draft-construction-specs",
                headers={"X-User-Role": denied_role},
                json={
                    "work_item_name": "全自動晶片餵飼軌道系統",
                    "description": "軌道與RFID自動餵飼",
                },
            )
            assert r_deny.status_code == 403

        # Site supervisor succeeds and receives validated specs requiring human preview
        r_ok = client.post(
            "/api/plan-generator/ai/draft-construction-specs",
            headers={"X-User-Role": "site_supervisor"},
            json={
                "pcces_code": "11990",
                "work_item_name": "全自動晶片餵飼軌道系統",
                "description": "軌道與RFID自動餵飼",
                "category": "mep",
                "is_concealed_or_critical": True,
            },
        )
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["status"] == "success"
        assert body["requires_human_review"] is True
        assert len(body["specs"]) == 3
    finally:
        app.dependency_overrides.pop(get_llm_assistant, None)
