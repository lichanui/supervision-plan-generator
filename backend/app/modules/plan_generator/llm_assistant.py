"""Constrained LLM Assistant for Supervision Plan Generator (M4).

Strict compliance with .agents/rules/plan-gen-rules.md Section 4:
- Scope strictly limited to:
  1. Chapter 1 objective site environment & project scale polishing
  2. Special construction work-item inspection standards drafting (Table 7.2/7.3 SSOT)
  3. Special operational MEP equipment 3-stage testing standards drafting (Table 6.1)
- NEVER alters regulatory articles, responsibility matrices, or Word OOXML.
- Every LLM output is validated against BOTH Pydantic v2 JSON Schema AND M3 QA rules
  (Five Prohibitions, hold-point requirement, cross-project residue & placeholder check).
- Automatically retries with structured error feedback; falls back cleanly to manual entry
  when retries are exhausted or no LLM provider is configured.
"""

from __future__ import annotations

import json
import os
import re
from typing import Protocol

import httpx
from pydantic import ValidationError

from app.modules.plan_generator.qa_validator import (
    _check_cross_project_residue,
    _check_single_spec_five_prohibitions,
)
from app.modules.plan_generator.schemas import (
    LlmConstructionDraftPayload,
    LlmDraftConstructionRequest,
    LlmDraftConstructionResponse,
    LlmDraftMepRequest,
    LlmDraftMepResponse,
    LlmEnvironmentPolishPayload,
    LlmMepDraftPayload,
    LlmPolishOverviewRequest,
    LlmPolishOverviewResponse,
    LlmTaskStatus,
    PlanRenderPayload,
    QaFinding,
    QaSeverity,
)

JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


class LlmClient(Protocol):
    """Minimal pluggable LLM JSON-generation client protocol."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return raw JSON string produced by an LLM provider."""


class UnconfiguredLlmClient:
    """Default client when no API key is configured; forces graceful fallback to manual entry."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        raise RuntimeError(
            "尚未設定外部 LLM API 金鑰（LLM_API_KEY 或 GEMINI_API_KEY），請改採人工填寫或先設定環境變數。"
        )


class OpenAICompatibleLlmClient:
    """HTTP client for OpenAI-compatible Chat Completions JSON mode endpoints."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 45.0,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"]


class GeminiLlmClient:
    """HTTP client for Google Gemini generateContent REST API in JSON mode."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 45.0,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        params = {"key": self.api_key}
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, params=params, json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]


def build_default_llm_client() -> LlmClient:
    """Resolve configured LLM provider from environment variables, else return UnconfiguredLlmClient."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        return GeminiLlmClient(
            api_key=gemini_key,
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        )
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if api_key:
        return OpenAICompatibleLlmClient(
            api_key=api_key,
            base_url=os.getenv("LLM_API_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        )
    return UnconfiguredLlmClient()


def _extract_json_text(raw: str) -> str:
    text = (raw or "").strip()
    fence_match = JSON_FENCE_RE.search(text)
    if fence_match:
        return fence_match.group(1).strip()
    return text


def _validate_construction_draft_qa(
    draft: LlmConstructionDraftPayload,
    req: LlmDraftConstructionRequest,
) -> list[str]:
    """Run strict M3 QA checks (five prohibitions, 3 phases, hold-point rule) on LLM construction draft."""
    findings: list[QaFinding] = []
    for idx, spec in enumerate(draft.specs):
        _check_single_spec_five_prohibitions(
            chapter="第7章 施工抽查標準",
            field_prefix=f"specs[{idx}]",
            item_label=spec.work_item_name,
            check_item=spec.check_item,
            standard_quantitative=spec.standard_quantitative,
            tolerance=spec.tolerance,
            check_timing=spec.check_timing,
            check_frequency=spec.check_frequency,
            nonconformity_action=spec.nonconformity_action,
            record_doc=spec.record_doc,
            findings=findings,
        )

    errors = [f"[{f.rule_code}] {f.field_path}: {f.message}" for f in findings if f.severity == QaSeverity.ERROR]

    phases = {s.phase.value for s in draft.specs}
    missing_phases = {"施工前", "施工中", "施工後"} - phases
    if missing_phases:
        errors.append(
            f"[QA_CH7_INCOMPLETE_PHASES] 特殊工項草稿缺少施工階段：{'、'.join(sorted(missing_phases))}，必須涵蓋施工前、施工中、施工後。"
        )

    if req.is_concealed_or_critical and not any(s.is_hold_point for s in draft.specs):
        errors.append(
            f"[QA_CH7_MISSING_HOLD_POINT] 隱蔽或重要工項「{req.work_item_name}」至少須包含 1 筆 is_hold_point=true 檢驗停留點。"
        )

    return errors


def _validate_mep_draft_qa(draft: LlmMepDraftPayload) -> list[str]:
    """Run strict M3 QA checks (five prohibitions + 3 test stages + A-E reports) on LLM MEP draft."""
    findings: list[QaFinding] = []
    for idx, spec in enumerate(draft.specs):
        _check_single_spec_five_prohibitions(
            chapter="第6章 設備功能運轉",
            field_prefix=f"specs[{idx}]",
            item_label=f"{spec.equipment_category}-{spec.test_stage.value}",
            check_item=spec.check_item,
            standard_quantitative=spec.standard_quantitative,
            tolerance=None,
            check_timing=spec.check_timing,
            check_frequency=spec.check_frequency,
            nonconformity_action=spec.nonconformity_action,
            record_doc=spec.record_doc,
            findings=findings,
        )

    errors = [f"[{f.rule_code}] {f.field_path}: {f.message}" for f in findings if f.severity == QaSeverity.ERROR]

    stages = {s.test_stage.value for s in draft.specs}
    missing_stages = {"單機測試", "系統運轉測試", "整體功能試運轉"} - stages
    if missing_stages:
        errors.append(
            f"[QA_CH6_INCOMPLETE_STAGES] 機電測試草稿缺少測試階段：{'、'.join(sorted(missing_stages))}。"
        )

    for idx, spec in enumerate(draft.specs):
        valid_codes = {"A", "B", "C", "D", "E"}
        if not spec.required_report_codes_json or not set(spec.required_report_codes_json).issubset(valid_codes):
            errors.append(
                f"[QA_CH6_REPORT_CODES] specs[{idx}].required_report_codes_json 必須包含有效之 A–E 報告代碼。"
            )

    return errors


def _validate_polished_overview_qa(
    polished: LlmEnvironmentPolishPayload,
    req: LlmPolishOverviewRequest,
) -> list[str]:
    """Ensure polished Ch.1 environment text introduces zero foreign project residue or placeholders."""
    ov_copy = req.overview.model_copy(deep=True)
    ov_copy.site_environment_summary = polished.polished_summary
    synthetic_payload = PlanRenderPayload(overview=ov_copy)
    findings: list[QaFinding] = []
    _check_cross_project_residue(
        synthetic_payload,
        findings,
        known_other_project_tokens=req.known_other_project_tokens,
    )
    return [
        f"[{f.rule_code}] {f.field_path}: {f.message}"
        for f in findings
        if f.severity == QaSeverity.ERROR and f.field_path == "overview.site_environment_summary"
    ]


class ConstrainedLlmAssistant:
    """Schema- and QA-constrained LLM assistant with automatic retry and manual fallback."""

    def __init__(self, client: LlmClient | None = None, max_retries: int = 2) -> None:
        self.client = client or build_default_llm_client()
        self.max_retries = max(0, max_retries)

    def polish_chapter1_environment(
        self, req: LlmPolishOverviewRequest
    ) -> LlmPolishOverviewResponse:
        """Polish Ch.1 site environment & scale description without altering legal or factual scope."""
        system_prompt = (
            "你是台灣公共工程監造計畫書專業編撰助理。你的唯一任務是潤飾「第一章 1.2 客觀環境與工程規模說明」。\n"
            "嚴格規則：\n"
            "1. 僅能根據使用者提供之事實潤飾為正式繁體中文公文／工程計畫書語體，嚴禁杜撰契約條文或變更預算金額與地點。\n"
            "2. 嚴禁出現其他縣市、他案工程名稱、他案事務所或 TBD／XX 等佔位符。\n"
            '3. 必須輸出純 JSON：{"polished_summary": "...", "key_site_constraints": ["..."]}。'
        )
        base_user_prompt = (
            f"工程名稱：{req.overview.project_name}\n"
            f"主辦機關：{req.overview.owner_agency}\n"
            f"工程地點：{req.overview.project_location}\n"
            f"契約金額：新台幣 {int(req.overview.contract_amount):,} 元整\n"
            f"工程期限：{req.overview.contract_duration}\n"
            f"現場客觀環境原始筆記：{req.raw_site_notes}\n"
            "請輸出符合 JSON Schema 之潤飾結果。"
        )

        last_errors: list[str] = []
        total_attempts = 1 + self.max_retries
        prompt = base_user_prompt

        for attempt in range(1, total_attempts + 1):
            try:
                raw = self.client.generate_json(system_prompt, prompt)
                parsed_dict = json.loads(_extract_json_text(raw))
                validated = LlmEnvironmentPolishPayload.model_validate(parsed_dict)
                qa_errors = _validate_polished_overview_qa(validated, req)
                if not qa_errors:
                    return LlmPolishOverviewResponse(
                        status=LlmTaskStatus.SUCCESS,
                        requires_human_review=True,
                        requires_manual_entry=False,
                        attempts=attempt,
                        polished_summary=validated.polished_summary,
                        key_site_constraints=validated.key_site_constraints,
                        guidance_message="AI 潤飾已通過 Pydantic 與他案殘留防呆檢核，請監造人員預覽確認後再行套用。",
                    )
                last_errors = qa_errors
            except (json.JSONDecodeError, ValidationError) as exc:
                last_errors = [f"JSON/Schema 驗證失敗：{exc}"]
            except Exception as exc:
                return LlmPolishOverviewResponse(
                    status=LlmTaskStatus.FALLBACK_MANUAL,
                    requires_human_review=True,
                    requires_manual_entry=True,
                    attempts=attempt,
                    validation_errors=[str(exc)],
                    guidance_message="AI 服務目前無法使用，已自動退回人工填寫第 1 章客觀環境說明。",
                )

            prompt = (
                f"{base_user_prompt}\n\n"
                f"前次輸出未通過驗證，請修正以下錯誤並重新輸出純 JSON：\n"
                + "\n".join(f"- {e}" for e in last_errors)
            )

        return LlmPolishOverviewResponse(
            status=LlmTaskStatus.FALLBACK_MANUAL,
            requires_human_review=True,
            requires_manual_entry=True,
            attempts=total_attempts,
            validation_errors=last_errors,
            guidance_message="AI 多次重試仍未通過防呆驗證，已退回由監造人員人工編修第 1 章環境說明。",
        )

    def draft_special_construction_specs(
        self, req: LlmDraftConstructionRequest
    ) -> LlmDraftConstructionResponse:
        """Draft Table 7.2 / Table 7.3 SSOT inspection standards for an unmatched special work item."""
        system_prompt = (
            "你是台灣公共工程品管專家。針對標準庫未收錄之特殊工項，草擬「表 7.2／表 7.3 同源施工抽查標準」。\n"
            "嚴格規則（違反任一條將遭系統退件）：\n"
            "1. 必須完整涵蓋「施工前」、「施工中」、「施工後」三階段（至少 3 筆）。\n"
            "2. 管理項目（check_item）必須具體明確，禁止寫「品質控制」「施工檢查」。\n"
            "3. 管理標準（standard_quantitative）與容許誤差（tolerance）必須含明確量化數值、單位或 CNS／ASTM／規範條文。\n"
            "4. 抽查時機（check_timing）與抽查頻率（check_frequency）嚴禁混淆，頻率須為量化次數或比率（如每批1次、100%全檢），禁止寫「配合實際需要」「施工前」。\n"
            "5. 不符合處置（nonconformity_action）須具體寫明退料／拆改／複查機制，禁止僅寫「依規定辦理」「修正」。\n"
            "6. 管理紀錄（record_doc）須指明具體表單與佐證（如「施工抽查紀錄表、現場量測照片、試驗報告」）。\n"
            "7. 隱蔽或關鍵工項至少 1 筆須設 is_hold_point=true。\n"
            '8. 僅輸出純 JSON：{"specs": [...]}。'
        )
        base_user_prompt = (
            f"特殊工項名稱：{req.work_item_name}\n"
            f"PCCES 編碼：{req.pcces_code or '09999'}\n"
            f"工項說明：{req.description}\n"
            f"分類：{req.category.value}\n"
            f"是否屬隱蔽或重要結構／機電工項：{'是' if req.is_concealed_or_critical else '否'}\n"
            f"專案補充背景：{req.project_context or '無'}\n"
            "請依 Pydantic Schema 輸出包含 specs 陣列之 JSON。"
        )

        last_errors: list[str] = []
        total_attempts = 1 + self.max_retries
        prompt = base_user_prompt

        for attempt in range(1, total_attempts + 1):
            try:
                raw = self.client.generate_json(system_prompt, prompt)
                parsed_dict = json.loads(_extract_json_text(raw))
                validated = LlmConstructionDraftPayload.model_validate(parsed_dict)
                qa_errors = _validate_construction_draft_qa(validated, req)
                if not qa_errors:
                    return LlmDraftConstructionResponse(
                        status=LlmTaskStatus.SUCCESS,
                        requires_human_review=True,
                        requires_manual_entry=False,
                        attempts=attempt,
                        specs=validated.specs,
                        guidance_message="AI 草擬之特殊工項標準已全數通過 Pydantic 與第 7 章五大禁忌檢核，請人工勾選確認後納入表 7.2／7.3。",
                    )
                last_errors = qa_errors
            except (json.JSONDecodeError, ValidationError) as exc:
                last_errors = [f"JSON/Schema 驗證失敗：{exc}"]
            except Exception as exc:
                return LlmDraftConstructionResponse(
                    status=LlmTaskStatus.FALLBACK_MANUAL,
                    requires_human_review=True,
                    requires_manual_entry=True,
                    attempts=attempt,
                    validation_errors=[str(exc)],
                    guidance_message="AI 服務無法連線或未設定金鑰，已自動退回由監造人員人工填寫該特殊工項抽查標準。",
                )

            prompt = (
                f"{base_user_prompt}\n\n"
                f"前次草稿未通過驗證，請修正以下所有違規項目並重新輸出純 JSON：\n"
                + "\n".join(f"- {e}" for e in last_errors)
            )

        return LlmDraftConstructionResponse(
            status=LlmTaskStatus.FALLBACK_MANUAL,
            requires_human_review=True,
            requires_manual_entry=True,
            attempts=total_attempts,
            validation_errors=last_errors,
            guidance_message="AI 多次重試仍未通過量化標準與五大禁忌驗證，已退回人工填寫。",
        )

    def draft_special_mep_test_specs(
        self, req: LlmDraftMepRequest
    ) -> LlmDraftMepResponse:
        """Draft Table 6.1 3-stage functional testing standards for a special operational MEP equipment."""
        system_prompt = (
            "你是台灣公共工程機電監造專家。針對標準庫未收錄之特殊運轉類機電設備，草擬「表 6.1 三階段設備功能運轉抽驗標準」。\n"
            "嚴格規則：\n"
            "1. 必須完整涵蓋「單機測試」、「系統運轉測試」、「整體功能試運轉」三階段。\n"
            "2. 每筆須含量化測試標準（數值／單位／容許誤差）、明確抽驗頻率、具體不合格處置、具體紀錄表單，以及對應之 A–E 必交報告代碼（required_report_codes_json）。\n"
            '3. 僅輸出純 JSON：{"specs": [...]}。'
        )
        base_user_prompt = (
            f"特殊機電設備分類：{req.equipment_category}\n"
            f"PCCES 編碼：{req.pcces_code or '16999'}\n"
            f"設備規格說明：{req.description}\n"
            f"專案補充背景：{req.project_context or '無'}\n"
            "請輸出包含三階段測試 specs 陣列之 JSON。"
        )

        last_errors: list[str] = []
        total_attempts = 1 + self.max_retries
        prompt = base_user_prompt

        for attempt in range(1, total_attempts + 1):
            try:
                raw = self.client.generate_json(system_prompt, prompt)
                parsed_dict = json.loads(_extract_json_text(raw))
                validated = LlmMepDraftPayload.model_validate(parsed_dict)
                qa_errors = _validate_mep_draft_qa(validated)
                if not qa_errors:
                    return LlmDraftMepResponse(
                        status=LlmTaskStatus.SUCCESS,
                        requires_human_review=True,
                        requires_manual_entry=False,
                        attempts=attempt,
                        specs=validated.specs,
                        guidance_message="AI 草擬之機電三階段測試標準已通過 Pydantic 與五大禁忌檢核，請人工預覽確認後納入表 6.1。",
                    )
                last_errors = qa_errors
            except (json.JSONDecodeError, ValidationError) as exc:
                last_errors = [f"JSON/Schema 驗證失敗：{exc}"]
            except Exception as exc:
                return LlmDraftMepResponse(
                    status=LlmTaskStatus.FALLBACK_MANUAL,
                    requires_human_review=True,
                    requires_manual_entry=True,
                    attempts=attempt,
                    validation_errors=[str(exc)],
                    guidance_message="AI 服務無法連線或未設定金鑰，已自動退回由監造人員人工填寫機電測試標準。",
                )

            prompt = (
                f"{base_user_prompt}\n\n"
                f"前次草稿未通過驗證，請修正以下所有違規項目並重新輸出純 JSON：\n"
                + "\n".join(f"- {e}" for e in last_errors)
            )

        return LlmDraftMepResponse(
            status=LlmTaskStatus.FALLBACK_MANUAL,
            requires_human_review=True,
            requires_manual_entry=True,
            attempts=total_attempts,
            validation_errors=last_errors,
            guidance_message="AI 多次重試仍未通過機電三階段測試與量化檢核，已退回人工填寫。",
        )
