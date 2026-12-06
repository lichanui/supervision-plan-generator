"""Pydantic v2 schemas for Supervision Plan Generator inputs, outputs, and LLM contracts."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BudgetTier(StrEnum):
    OVER_50M = "over_50m"  # 5,000萬元以上（查核金額以上）
    BETWEEN_10M_AND_50M = "between_10m_and_50m"  # 1,000萬～未達5,000萬元
    BETWEEN_1_5M_AND_10M = "between_1_5m_and_10m"  # 150萬～未達1,000萬元（含未達150萬比照精簡）


class ProjectType(StrEnum):
    PUBLIC_BUILDING = "public_building"  # 公有建築物
    GENERAL_PUBLIC_WORKS = "general_public_works"  # 一般公共工程


class SpecCategory(StrEnum):
    ARCHITECTURE = "architecture"
    CIVIL = "civil"
    MEP = "mep"


class ConstructionPhase(StrEnum):
    BEFORE = "施工前"
    DURING = "施工中"
    AFTER = "施工後"


class MepTestStage(StrEnum):
    SINGLE_UNIT = "單機測試"
    SYSTEM_RUN = "系統運轉測試"
    INTEGRATED_TRIAL = "整體功能試運轉"


class DraftStatus(StrEnum):
    DRAFT = "草稿"
    SUBMITTED = "送審中"
    REVISING = "修訂中"
    APPROVED = "已核定"


class PageOrientation(StrEnum):
    PORTRAIT = "portrait"
    LANDSCAPE = "landscape"
    MIXED_LANDSCAPE_PORTRAIT = "mixed_landscape_portrait"


class QaSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class ExtChaptersConfig(BaseModel):
    """Extended practical chapters derived from real-world approved plans."""

    ch10_osh_env: bool = Field(default=False, description="第10章：職業安全衛生及環境保護")
    ch11_flood_prevention: bool = Field(default=False, description="第11章：汛期工程防災減災計畫")


class ProjectOverview(BaseModel):
    """Chapter 1 project overview (8 core fields + environmental description)."""

    project_name: str = Field(..., min_length=1, description="1. 工程名稱")
    owner_agency: str = Field(..., min_length=1, description="2. 工程主辦（代辦）機關")
    project_location: str = Field(..., min_length=1, description="3. 工程地點")
    contract_amount: Decimal = Field(..., ge=Decimal("0"), description="4. 契約金額（新台幣元整）")
    contract_duration: str = Field(..., min_length=1, description="5. 工程期限（日曆天／工作天）")
    design_unit: str = Field(..., min_length=1, description="6. 設計單位")
    supervision_unit: str = Field(..., min_length=1, description="7. 監造單位")
    contractor_name: str = Field(default="待決標後補列", description="8. 承攬廠商")
    contract_no: str = Field(default="", description="契約編號／標案電腦編號")
    site_environment_summary: str = Field(default="", description="工址客觀環境與工程規模概述")

    @field_validator("contract_amount", mode="before")
    @classmethod
    def quantize_ntd(cls, value: Any) -> Decimal:
        dec = Decimal(str(value))
        return dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Rule Engine Schemas
# ---------------------------------------------------------------------------


class RuleEngineInput(BaseModel):
    budget_amount: Decimal = Field(..., ge=Decimal("0"), description="工程預算金額（新台幣元整）")
    project_type: ProjectType
    has_pcm: bool = False
    has_mep_equipment: bool = False
    include_audit_chapter: bool | None = Field(
        default=None,
        description="1,000萬～未達5,000萬元級距是否選配第8章品質稽核（5,000萬以上強制啟用、未達1,000萬省略）",
    )
    include_ext_chapters: ExtChaptersConfig = Field(default_factory=ExtChaptersConfig)

    @field_validator("budget_amount", mode="before")
    @classmethod
    def quantize_budget(cls, value: Any) -> Decimal:
        dec = Decimal(str(value))
        return dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


class ResponsibilityMatrixInfo(BaseModel):
    code: str
    title: str
    project_type: ProjectType
    has_pcm: bool
    parties: list[str]
    template_key: str


class Table31Item(BaseModel):
    item_code: str
    chapter_title: str
    review_points: list[str]
    is_mep_conditional: bool = False
    enabled: bool = True


class Table41Item(BaseModel):
    category_no: str
    category_title: str
    item_no: str
    description: str
    is_asterisk: bool = False
    included: bool = True


class ChapterSpec(BaseModel):
    chapter_no: int
    title: str
    enabled: bool
    required: bool
    is_extended: bool = False
    orientation: PageOrientation
    tables: list[str]
    notes: str = ""


class RuleEvaluationResult(BaseModel):
    budget_amount: Decimal
    budget_tier: BudgetTier
    budget_tier_label: str
    project_type: ProjectType
    has_pcm: bool
    has_mep_equipment: bool
    responsibility_matrix: ResponsibilityMatrixInfo
    chapters: list[ChapterSpec]
    enabled_chapter_nos: list[int]
    enable_chapter_6: bool
    enable_chapter_8: bool
    merge_sub_construction_plan: bool
    include_table_4_2: bool
    filter_table_4_1_asterisks: bool
    table_3_1_items: list[Table31Item]
    table_4_1_included_items: list[Table41Item]
    table_4_1_filtered_out_items: list[Table41Item]
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Config & Standard Specs Schemas
# ---------------------------------------------------------------------------


class PlanGenConfigCreate(BaseModel):
    project_id: int
    contract_version_id: int | None = None
    budget_amount: Decimal = Field(..., ge=Decimal("0"))
    project_type: ProjectType
    has_pcm: bool = False
    has_mep_equipment: bool = False
    include_audit_chapter: bool | None = None
    include_ext_chapters: ExtChaptersConfig = Field(default_factory=ExtChaptersConfig)
    overview: ProjectOverview

    @field_validator("budget_amount", mode="before")
    @classmethod
    def quantize_budget(cls, value: Any) -> Decimal:
        return Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


class PlanGenConfigRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    contract_version_id: int | None
    budget_amount: Decimal
    budget_tier: BudgetTier
    project_type: ProjectType
    has_pcm: bool
    has_mep_equipment: bool
    include_audit_chapter: bool | None
    include_ext_chapters: dict[str, bool]
    overview_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class StdMaterialSpecSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    pcces_code_prefix: str
    material_name: str
    category: SpecCategory
    keywords_json: list[str] = Field(default_factory=list)
    spec_standard: str
    need_sampling: bool = True
    need_factory_inspect: bool = False
    sampling_timing: str
    sampling_frequency: str
    required_docs_json: list[str] = Field(default_factory=list)


class StdConstructionSpecSchema(BaseModel):
    """Single Source of Truth schema for Table 7.2 & Table 7.3 (and LLM draft validation)."""

    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    pcces_code_prefix: str
    work_item_name: str
    category: SpecCategory
    keywords_json: list[str] = Field(default_factory=list)
    is_concealed_or_critical: bool = False
    phase: ConstructionPhase
    sub_stage: str = Field(..., min_length=2)
    check_item: str = Field(..., min_length=2)
    standard_quantitative: str = Field(..., min_length=4)
    tolerance: str = Field(..., min_length=2)
    check_timing: str = Field(..., min_length=2)
    is_hold_point: bool = False
    check_method: str = Field(..., min_length=2)
    check_frequency: str = Field(..., min_length=2)
    nonconformity_action: str = Field(..., min_length=4)
    record_doc: str = Field(..., min_length=4)


class StdMepTestSpecSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    pcces_code_prefix: str
    equipment_category: str
    keywords_json: list[str] = Field(default_factory=list)
    test_stage: MepTestStage
    check_item: str = Field(..., min_length=2)
    standard_quantitative: str = Field(..., min_length=4)
    check_timing: str = Field(..., min_length=2)
    check_method: str = Field(..., min_length=2)
    check_frequency: str = Field(..., min_length=2)
    nonconformity_action: str = Field(..., min_length=4)
    record_doc: str = Field(..., min_length=4)
    required_report_codes_json: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# BOQ Matcher Schemas
# ---------------------------------------------------------------------------


class BoqItemInput(BaseModel):
    item_no: str
    pcces_code: str = ""
    description: str
    unit: str = "式"
    quantity: Decimal = Decimal("0")
    unit_price: Decimal = Decimal("0")
    amount: Decimal = Decimal("0")
    is_major_item: bool = True

    @field_validator("quantity", mode="before")
    @classmethod
    def quantize_qty(cls, value: Any) -> Decimal:
        return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    @field_validator("unit_price", "amount", mode="before")
    @classmethod
    def quantize_money(cls, value: Any) -> Decimal:
        return Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


class BoqMatchHit(BaseModel):
    item_no: str
    pcces_code: str
    description: str
    match_method: str  # "pcces_prefix" | "keyword" | "both"
    matched_material_names: list[str] = Field(default_factory=list)
    matched_work_item_names: list[str] = Field(default_factory=list)
    matched_mep_categories: list[str] = Field(default_factory=list)
    is_mep_equipment: bool = False


class BoqMatchSummary(BaseModel):
    total_items: int
    matched_count: int
    unmatched_count: int
    detected_mep_equipment: bool
    mep_trigger_items: list[str]
    hits: list[BoqMatchHit]
    unmatched_items: list[BoqItemInput]
    material_specs: list[StdMaterialSpecSchema]
    construction_specs: list[StdConstructionSpecSchema]
    mep_test_specs: list[StdMepTestSpecSchema]


# ---------------------------------------------------------------------------
# Draft & QA Report Schemas
# ---------------------------------------------------------------------------


class QaFinding(BaseModel):
    rule_code: str
    severity: QaSeverity
    chapter: str
    field_path: str
    message: str
    suggestion: str = ""


class PlanQaReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_draft_id: int
    error_count: int
    warning_count: int
    findings_json: list[dict[str, Any]]
    checked_at: datetime


class PlanDraftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    config_id: int
    version_no: int
    status: DraftStatus
    snapshot_json: dict[str, Any]
    review_comments_json: list[dict[str, Any]]
    docx_path: str | None
    odt_path: str | None
    pdf_path: str | None
    created_by: str | None
    approved_by: str | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# M2 Document Rendering & Export Schemas
# ---------------------------------------------------------------------------


class ReviewCommentItem(BaseModel):
    seq: str
    location: str
    comment: str
    response: str
    note: str = ""


class StaffRoleDuty(BaseModel):
    """Chapter 2 staff duty row (strictly job title only — NO personal names)."""

    job_title: str = Field(..., min_length=2)
    headcount: str = Field(default="1")
    responsibilities: str = Field(..., min_length=4)


class CoverPageConfig(BaseModel):
    """Cover page settings modeled after standard public works supervision plan cover."""

    document_title: str = Field(default="監造計畫", min_length=1, description="封面主標題（如：監造計畫、監造計畫書）")
    subtitle: str = Field(default="", description="選填副標題或版次標註（留空則採簡潔公文封面格式）")
    owner_agency_label: str = Field(default="主辦機關", min_length=1, description="主辦機關欄位名稱")
    unit_display_mode: str = Field(
        default="combined",
        description="單位顯示模式：combined（設計/監造單位合併列）或 separate（設計單位、監造單位分列）",
    )
    design_supervision_label: str = Field(default="設計/監造單位", min_length=1, description="合併顯示時之標籤")
    roc_date_text: str = Field(
        default="",
        description="封面底部民國年月（例：中華民國115年7月；留空則由提報日期自動換算）",
    )


class ApprovalSheetConfig(BaseModel):
    """Supervision Plan Approval / Sign-off Sheet (監造計畫送審核章表) settings."""

    sheet_title: str = Field(default="監造計畫送審核章表", min_length=1, description="核章表標題")
    submission_count: int | None = Field(
        default=None,
        ge=1,
        description="提報次數（第 N 次；留空則自動同步版次 version_no）",
    )
    submission_date_roc: str = Field(
        default="",
        description="提報日期民國格式（例：1150721；留空則由提報日期自動換算）",
    )
    company_stamp_hint: str = Field(default="【蓋公司章】", description="監造單位蓋章欄提示文字")
    supervisor_sign_hint: str = Field(
        default="【技師、監造主管均應簽章並簽署日期】",
        description="監造單位簽章欄提示文字",
    )
    approval_agency: str = Field(
        default="",
        description="核定機關名稱（留空則自動帶入工程主辦機關）",
    )
    review_opinion: str = Field(default="", description="審查意見預填內容（留空供核定機關填寫）")
    agency_sign_hint: str = Field(
        default="【承辦人及課室主管均應簽章並簽署日期】",
        description="核定機關簽章欄提示文字",
    )
    review_result: str = Field(
        default="pending",
        description="審查結果勾選狀態：pending（待審查空白）、resubmit（依修正意見重新提報）、approved（同意核定）",
    )
    resubmit_deadline: str = Field(default="", description="限定提報日期")
    approval_date: str = Field(default="", description="核定日期")
    approval_doc_no: str = Field(default="", description="核定文號")
    footer_note: str = Field(
        default="【監造計畫書經主辦機關核定後，應函覆監造單位，俾利據以辦理監造工作】",
        description="核章表底部附註",
    )


class PlanRenderPayload(BaseModel):
    """Full structured payload passed to doc_renderer.py."""

    version_no: int = 1
    status: DraftStatus = DraftStatus.DRAFT
    submission_date: str = ""
    overview: ProjectOverview
    cover_config: CoverPageConfig = Field(default_factory=CoverPageConfig)
    approval_sheet: ApprovalSheetConfig = Field(default_factory=ApprovalSheetConfig)
    boq_items: list[BoqItemInput] = Field(default_factory=list)
    staff_duties: list[StaffRoleDuty] = Field(default_factory=list)
    review_comments: list[ReviewCommentItem] = Field(default_factory=list)
    material_specs: list[StdMaterialSpecSchema] = Field(default_factory=list)
    construction_specs: list[StdConstructionSpecSchema] = Field(default_factory=list)
    mep_test_specs: list[StdMepTestSpecSchema] = Field(default_factory=list)


class PlanDraftCreateRequest(BaseModel):
    config_id: int
    version_no: int = Field(default=1, ge=1)
    submission_date: str = ""
    cover_config: CoverPageConfig = Field(default_factory=CoverPageConfig)
    approval_sheet: ApprovalSheetConfig = Field(default_factory=ApprovalSheetConfig)
    boq_items: list[BoqItemInput] = Field(default_factory=list)
    staff_duties: list[StaffRoleDuty] = Field(default_factory=list)
    review_comments: list[ReviewCommentItem] = Field(default_factory=list)
    material_specs: list[StdMaterialSpecSchema] | None = None
    construction_specs: list[StdConstructionSpecSchema] | None = None
    mep_test_specs: list[StdMepTestSpecSchema] | None = None
    created_by: str = "site_supervisor"


class ReviewCommentsUpdateRequest(BaseModel):
    status: DraftStatus | None = None
    review_comments: list[ReviewCommentItem] = Field(default_factory=list)


class PlanExportResponse(BaseModel):
    draft_id: int
    version_no: int
    docx_path: str
    odt_path: str
    pdf_path: str
    docx_size: int
    odt_size: int
    pdf_size: int
    pdf_page_count: int | None = None


# ---------------------------------------------------------------------------
# M3 QA Validator Schemas
# ---------------------------------------------------------------------------


class QaRunRequest(BaseModel):
    known_other_project_tokens: list[str] = Field(
        default_factory=list,
        description="選填：前案標案名稱、機關或路名，供加強攔截他案複製殘留",
    )


class QaPreviewRequest(BaseModel):
    rule_input: RuleEngineInput
    render_payload: PlanRenderPayload
    known_other_project_tokens: list[str] = Field(default_factory=list)


class QaPreviewResponse(BaseModel):
    passed: bool
    error_count: int
    warning_count: int
    findings: list[QaFinding]


# ---------------------------------------------------------------------------
# M4 Constrained LLM Assistant Schemas
# ---------------------------------------------------------------------------


class LlmTaskStatus(StrEnum):
    SUCCESS = "success"
    FALLBACK_MANUAL = "fallback_manual"


class LlmPolishOverviewRequest(BaseModel):
    overview: ProjectOverview
    raw_site_notes: str = Field(..., min_length=5, description="現場客觀環境、地形地質、既有設施與施工條件草稿")
    known_other_project_tokens: list[str] = Field(default_factory=list)


class LlmEnvironmentPolishPayload(BaseModel):
    """Strict JSON schema that the LLM must return for Ch.1 overview polishing."""

    polished_summary: str = Field(..., min_length=20, max_length=1500)
    key_site_constraints: list[str] = Field(default_factory=list, max_length=8)


class LlmPolishOverviewResponse(BaseModel):
    status: LlmTaskStatus
    requires_human_review: bool = True
    requires_manual_entry: bool = False
    attempts: int
    polished_summary: str | None = None
    key_site_constraints: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    guidance_message: str = ""


class LlmDraftConstructionRequest(BaseModel):
    item_no: str = ""
    pcces_code: str = ""
    work_item_name: str = Field(..., min_length=2)
    description: str = Field(..., min_length=2)
    category: SpecCategory = SpecCategory.ARCHITECTURE
    is_concealed_or_critical: bool = True
    project_context: str = ""


class LlmConstructionDraftPayload(BaseModel):
    """Strict JSON schema that the LLM must return for special construction specs (Table 7.2/7.3 SSOT)."""

    specs: list[StdConstructionSpecSchema] = Field(..., min_length=3, max_length=12)


class LlmDraftConstructionResponse(BaseModel):
    status: LlmTaskStatus
    requires_human_review: bool = True
    requires_manual_entry: bool = False
    attempts: int
    specs: list[StdConstructionSpecSchema] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    guidance_message: str = ""


class LlmDraftMepRequest(BaseModel):
    pcces_code: str = ""
    equipment_category: str = Field(..., min_length=2)
    description: str = Field(..., min_length=2)
    project_context: str = ""


class LlmMepDraftPayload(BaseModel):
    """Strict JSON schema that the LLM must return for special MEP 3-stage test specs (Table 6.1)."""

    specs: list[StdMepTestSpecSchema] = Field(..., min_length=3, max_length=9)


class LlmDraftMepResponse(BaseModel):
    status: LlmTaskStatus
    requires_human_review: bool = True
    requires_manual_entry: bool = False
    attempts: int
    specs: list[StdMepTestSpecSchema] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    guidance_message: str = ""


# ---------------------------------------------------------------------------
# M6 Approval & Three Control Registers Sync Schemas
# ---------------------------------------------------------------------------


class PlanApproveRequest(BaseModel):
    approved_by: str = Field(..., min_length=1, description="核定人員帳號或職稱代號")
    known_other_project_tokens: list[str] = Field(default_factory=list)


class PlanSubmissionRegisterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    supervision_plan_id: int
    plan_category: str
    plan_name: str
    due_timing: str
    review_basis: str
    status: str


class MaterialSubmissionRegisterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    supervision_plan_id: int
    pcces_code_prefix: str
    material_name: str
    spec_standard: str
    need_sampling: bool
    need_factory_inspect: bool
    required_docs_json: list[str]
    status: str


class InspectionTestRegisterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    supervision_plan_id: int
    register_type: str
    pcces_code_prefix: str
    item_name: str
    test_timing: str
    test_frequency: str
    standard_summary: str
    status: str


class InspectionHoldPointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    supervision_plan_id: int
    work_item_name: str
    phase: str
    check_item: str
    standard_quantitative: str
    check_timing: str


class InspectionChecklistTemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    supervision_plan_id: int
    work_item_name: str
    items_json: list[dict[str, Any]]
    version_no: int


class SupervisionPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    plan_draft_id: int | None
    version_no: int
    approved_by: str
    approved_at: datetime
    docx_path: str | None
    odt_path: str | None
    pdf_path: str | None


class ProjectControlRegistersResponse(BaseModel):
    supervision_plan: SupervisionPlanRead
    plan_submissions: list[PlanSubmissionRegisterRead]
    material_submissions: list[MaterialSubmissionRegisterRead]
    inspection_tests: list[InspectionTestRegisterRead]
    hold_points: list[InspectionHoldPointRead]
    checklist_templates: list[InspectionChecklistTemplateRead]


class PlanApprovalSyncResponse(BaseModel):
    draft_id: int
    draft_status: DraftStatus
    supervision_plan_id: int
    version_no: int
    approved_by: str
    approved_at: datetime
    qa_report_id: int
    qa_warning_count: int
    synced_counts: dict[str, int]
    registers: ProjectControlRegistersResponse




