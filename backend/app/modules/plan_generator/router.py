"""FastAPI router for the Supervision Plan Generator module (M1 + M2 endpoints)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    UserRole,
    parse_user_role,
    require_plan_approve_role,
    require_plan_edit_role,
    require_plan_view_role,
)
from app.modules.plan_generator.boq_matcher import BoqMatcher
from app.modules.plan_generator.doc_renderer import render_supervision_plan_docx
from app.modules.plan_generator.exporter import export_all_formats
from app.modules.plan_generator.llm_assistant import ConstrainedLlmAssistant
from app.modules.plan_generator.models import (
    PlanDraft,
    PlanGenConfig,
    PlanQaReport,
    StdConstructionSpec,
    StdMaterialSpec,
    StdMepTestSpec,
)
from app.modules.plan_generator.qa_validator import run_qa_validation
from app.modules.plan_generator.rule_engine import classify_budget_tier, evaluate_plan_rules
from app.modules.plan_generator.schemas import (
    BoqItemInput,
    BoqMatchSummary,
    DraftStatus,
    ExtChaptersConfig,
    LlmDraftConstructionRequest,
    LlmDraftConstructionResponse,
    LlmDraftMepRequest,
    LlmDraftMepResponse,
    LlmPolishOverviewRequest,
    LlmPolishOverviewResponse,
    PlanApprovalSyncResponse,
    PlanApproveRequest,
    PlanDraftCreateRequest,
    PlanDraftRead,
    PlanExportResponse,
    PlanGenConfigCreate,
    PlanGenConfigRead,
    PlanQaReportRead,
    PlanRenderPayload,
    ProjectControlRegistersResponse,
    ProjectOverview,
    ProjectType,
    QaPreviewRequest,
    QaPreviewResponse,
    QaRunRequest,
    ReviewCommentsUpdateRequest,
    RuleEngineInput,
    RuleEvaluationResult,
)
from app.modules.plan_generator.seed_loader import seed_database
from app.modules.plan_generator.sync_service import (
    approve_and_sync_plan,
    get_project_control_registers,
)

router = APIRouter(prefix="/api/plan-generator", tags=["plan-generator"])

DEFAULT_EXPORT_ROOT = Path(os.getenv("PLAN_EXPORT_DIR", "./exports"))

MEDIA_TYPES: dict[str, str] = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "odt": "application/vnd.oasis.opendocument.text",
    "pdf": "application/pdf",
}


@router.post("/rules/evaluate", response_model=RuleEvaluationResult)
def evaluate_rules_endpoint(
    payload: RuleEngineInput,
    role: UserRole = Depends(parse_user_role),
) -> RuleEvaluationResult:
    """Preview 4D regulatory rule engine decisions without mutating database."""
    require_plan_view_role(role)
    return evaluate_plan_rules(payload)


@router.post(
    "/configs",
    response_model=PlanGenConfigRead,
    status_code=status.HTTP_201_CREATED,
)
def create_plan_config(
    payload: PlanGenConfigCreate,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanGenConfig:
    """Create a supervision plan generation config (restricted to supervision staff/admin)."""
    require_plan_edit_role(role)
    tier = classify_budget_tier(payload.budget_amount)
    config = PlanGenConfig(
        project_id=payload.project_id,
        contract_version_id=payload.contract_version_id,
        budget_amount=payload.budget_amount,
        budget_tier=tier.value,
        project_type=payload.project_type.value,
        has_pcm=payload.has_pcm,
        has_mep_equipment=payload.has_mep_equipment,
        include_audit_chapter=payload.include_audit_chapter,
        include_ext_chapters=payload.include_ext_chapters.model_dump(),
        overview_json=payload.overview.model_dump(mode="json"),
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


@router.get("/configs/{config_id}", response_model=PlanGenConfigRead)
def get_plan_config(
    config_id: int,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanGenConfig:
    require_plan_view_role(role)
    config = db.get(PlanGenConfig, config_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書設定檔。")
    return config


@router.post("/boq/match", response_model=BoqMatchSummary)
def match_boq_items(
    items: list[BoqItemInput],
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> BoqMatchSummary:
    """Match PCCES BOQ items against Material, Construction, and MEP standard libraries."""
    require_plan_edit_role(role)
    matcher = BoqMatcher.from_session(db)
    return matcher.match_items(items)


@router.post("/standards/seed")
def seed_standards_endpoint(
    clear_existing: bool = False,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> dict[str, int]:
    """Load initial high-frequency standard specs into the database."""
    require_plan_edit_role(role)
    return seed_database(db, clear_existing=clear_existing)


@router.get("/standards/summary")
def standards_summary(
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> dict[str, int]:
    require_plan_view_role(role)
    work_items = {
        row[0] for row in db.query(StdConstructionSpec.work_item_name).distinct().all()
    }
    return {
        "material_specs": db.query(StdMaterialSpec).count(),
        "construction_specs": db.query(StdConstructionSpec).count(),
        "construction_work_items": len(work_items),
        "mep_test_specs": db.query(StdMepTestSpec).count(),
    }


# ---------------------------------------------------------------------------
# M2 Draft Creation & Multi-format Document Export Endpoints
# ---------------------------------------------------------------------------


def _evaluate_config_rules(config: PlanGenConfig) -> RuleEvaluationResult:
    return evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=config.budget_amount,
            project_type=ProjectType(config.project_type),
            has_pcm=config.has_pcm,
            has_mep_equipment=config.has_mep_equipment,
            include_audit_chapter=config.include_audit_chapter,
            include_ext_chapters=ExtChaptersConfig.model_validate(config.include_ext_chapters or {}),
        )
    )


@router.post(
    "/drafts",
    response_model=PlanDraftRead,
    status_code=status.HTTP_201_CREATED,
)
def create_plan_draft(
    payload: PlanDraftCreateRequest,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanDraft:
    """Create a versioned PlanDraft snapshot (auto-matching BOQ specs when not explicitly provided)."""
    require_plan_edit_role(role)
    config = db.get(PlanGenConfig, payload.config_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書設定檔。")

    material_specs = payload.material_specs
    construction_specs = payload.construction_specs
    mep_test_specs = payload.mep_test_specs

    if payload.boq_items and (
        material_specs is None or construction_specs is None or mep_test_specs is None
    ):
        matched = BoqMatcher.from_session(db).match_items(payload.boq_items)
        if material_specs is None:
            material_specs = matched.material_specs
        if construction_specs is None:
            construction_specs = matched.construction_specs
        if mep_test_specs is None:
            mep_test_specs = matched.mep_test_specs

    render_payload = PlanRenderPayload(
        version_no=payload.version_no,
        status=DraftStatus.DRAFT,
        submission_date=payload.submission_date,
        overview=ProjectOverview.model_validate(config.overview_json),
        cover_config=payload.cover_config,
        approval_sheet=payload.approval_sheet,
        boq_items=payload.boq_items,
        staff_duties=payload.staff_duties,
        review_comments=payload.review_comments,
        material_specs=material_specs or [],
        construction_specs=construction_specs or [],
        mep_test_specs=mep_test_specs or [],
    )
    rules = _evaluate_config_rules(config)

    draft = PlanDraft(
        project_id=config.project_id,
        config_id=config.id,
        version_no=payload.version_no,
        status=DraftStatus.DRAFT.value,
        snapshot_json={
            "render_payload": render_payload.model_dump(mode="json"),
            "rule_evaluation": rules.model_dump(mode="json"),
        },
        review_comments_json=[c.model_dump(mode="json") for c in payload.review_comments],
        created_by=payload.created_by,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/drafts", response_model=list[PlanDraftRead])
def list_plan_drafts(
    project_id: int | None = None,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> list[PlanDraft]:
    """List saved PlanDraft versions (ordered newest first) for version comparison."""
    require_plan_view_role(role)
    query = db.query(PlanDraft)
    if project_id is not None:
        query = query.filter(PlanDraft.project_id == project_id)
    return query.order_by(PlanDraft.version_no.desc(), PlanDraft.id.desc()).all()


@router.get("/drafts/{draft_id}", response_model=PlanDraftRead)
def get_plan_draft(
    draft_id: int,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanDraft:
    require_plan_view_role(role)
    draft = db.get(PlanDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書草稿。")
    return draft


@router.patch("/drafts/{draft_id}/review-comments", response_model=PlanDraftRead)
def update_draft_review_comments(
    draft_id: int,
    payload: ReviewCommentsUpdateRequest,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanDraft:
    """Update review comment responses and revision status (草稿/送審中/修訂中)."""
    require_plan_view_role(role)
    if payload.status == DraftStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="請透過核定定版專用端點執行核定程序。",
        )
    draft = db.get(PlanDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書草稿。")
    comments_dump = [c.model_dump(mode="json") for c in payload.review_comments]
    draft.review_comments_json = comments_dump
    if payload.status is not None:
        draft.status = payload.status.value
    snapshot = dict(draft.snapshot_json or {})
    if "render_payload" in snapshot:
        rp = dict(snapshot["render_payload"])
        rp["review_comments"] = comments_dump
        if payload.status is not None:
            rp["status"] = payload.status.value
        snapshot["render_payload"] = rp
        draft.snapshot_json = snapshot
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/drafts/{draft_id}/export", response_model=PlanExportResponse)
def export_plan_draft(
    draft_id: int,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanExportResponse:
    """Render .docx (docxtpl + python-docx) and convert to .odt & .pdf via LibreOffice."""
    require_plan_edit_role(role)
    draft = db.get(PlanDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書草稿。")

    config = db.get(PlanGenConfig, draft.config_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到關聯之計畫書設定檔。")

    render_payload = PlanRenderPayload.model_validate(draft.snapshot_json["render_payload"])
    rules = _evaluate_config_rules(config)

    export_dir = Path(os.getenv("PLAN_EXPORT_DIR", str(DEFAULT_EXPORT_ROOT))).resolve() / f"draft_{draft.id}_v{draft.version_no}"
    docx_target = export_dir / f"supervision_plan_p{draft.project_id}_v{draft.version_no}.docx"

    render_supervision_plan_docx(render_payload, rules, docx_target)
    result = export_all_formats(docx_target, out_dir=export_dir)

    draft.docx_path = str(result.docx_path)
    draft.odt_path = str(result.odt_path)
    draft.pdf_path = str(result.pdf_path)
    db.commit()
    db.refresh(draft)

    return PlanExportResponse(
        draft_id=draft.id,
        version_no=draft.version_no,
        docx_path=str(result.docx_path),
        odt_path=str(result.odt_path),
        pdf_path=str(result.pdf_path),
        docx_size=result.docx_size,
        odt_size=result.odt_size,
        pdf_size=result.pdf_size,
        pdf_page_count=result.pdf_page_count,
    )


@router.get("/drafts/{draft_id}/download/{fmt}")
def download_plan_file(
    draft_id: int,
    fmt: Literal["docx", "odt", "pdf"],
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> FileResponse:
    """Download exported .docx, .odt, or .pdf artifact."""
    require_plan_view_role(role)
    draft = db.get(PlanDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書草稿。")

    path_map = {"docx": draft.docx_path, "odt": draft.odt_path, "pdf": draft.pdf_path}
    file_path_str = path_map[fmt]
    if not file_path_str or not Path(file_path_str).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"尚未產出 {fmt.upper()} 檔案，請先執行匯出。",
        )
    file_path = Path(file_path_str)
    return FileResponse(
        path=str(file_path),
        media_type=MEDIA_TYPES[fmt],
        filename=file_path.name,
    )


# ---------------------------------------------------------------------------
# M3 Automated QA Validator Endpoints
# ---------------------------------------------------------------------------


@router.post("/qa/validate-preview", response_model=QaPreviewResponse)
def preview_qa_validation(
    payload: QaPreviewRequest,
    role: UserRole = Depends(parse_user_role),
) -> QaPreviewResponse:
    """Stateless real-time QA validation for the wizard preview panel."""
    require_plan_edit_role(role)
    rules = evaluate_plan_rules(payload.rule_input)
    err_cnt, warn_cnt, findings = run_qa_validation(
        payload.render_payload,
        rules,
        config_budget_amount=payload.rule_input.budget_amount,
        known_other_project_tokens=payload.known_other_project_tokens,
    )
    return QaPreviewResponse(
        passed=err_cnt == 0,
        error_count=err_cnt,
        warning_count=warn_cnt,
        findings=findings,
    )


@router.post("/drafts/{draft_id}/qa", response_model=PlanQaReportRead)
def run_draft_qa(
    draft_id: int,
    body: QaRunRequest | None = None,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanQaReport:
    """Run full QA validation on a saved PlanDraft and persist to plan_qa_reports."""
    require_plan_edit_role(role)
    draft = db.get(PlanDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書草稿。")

    config = db.get(PlanGenConfig, draft.config_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到關聯之計畫書設定檔。")

    render_payload = PlanRenderPayload.model_validate(draft.snapshot_json["render_payload"])
    rules = _evaluate_config_rules(config)
    tokens = body.known_other_project_tokens if body else []

    err_cnt, warn_cnt, findings = run_qa_validation(
        render_payload,
        rules,
        config_budget_amount=config.budget_amount,
        known_other_project_tokens=tokens,
    )
    report = PlanQaReport(
        plan_draft_id=draft.id,
        error_count=err_cnt,
        warning_count=warn_cnt,
        findings_json=[f.model_dump(mode="json") for f in findings],
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/drafts/{draft_id}/qa/latest", response_model=PlanQaReportRead)
def get_latest_draft_qa(
    draft_id: int,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanQaReport:
    """Retrieve the latest QA report for a PlanDraft (owner can view read-only)."""
    require_plan_view_role(role)
    report = (
        db.query(PlanQaReport)
        .filter(PlanQaReport.plan_draft_id == draft_id)
        .order_by(PlanQaReport.id.desc())
        .first()
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="此草稿尚未執行 QA 防呆檢核。")
    return report


# ---------------------------------------------------------------------------
# M4 Constrained LLM Assistant Endpoints (Preview-Only, Human Review Required)
# ---------------------------------------------------------------------------


def get_llm_assistant() -> ConstrainedLlmAssistant:
    return ConstrainedLlmAssistant()


@router.post("/ai/polish-overview", response_model=LlmPolishOverviewResponse)
def ai_polish_overview(
    payload: LlmPolishOverviewRequest,
    assistant: ConstrainedLlmAssistant = Depends(get_llm_assistant),
    role: UserRole = Depends(parse_user_role),
) -> LlmPolishOverviewResponse:
    """Constrained Ch.1 environment & scale polishing (requires human preview before saving)."""
    require_plan_edit_role(role)
    return assistant.polish_chapter1_environment(payload)


@router.post("/ai/draft-construction-specs", response_model=LlmDraftConstructionResponse)
def ai_draft_construction_specs(
    payload: LlmDraftConstructionRequest,
    assistant: ConstrainedLlmAssistant = Depends(get_llm_assistant),
    role: UserRole = Depends(parse_user_role),
) -> LlmDraftConstructionResponse:
    """Constrained special work-item Table 7.2/7.3 SSOT drafting with Pydantic + QA validation."""
    require_plan_edit_role(role)
    return assistant.draft_special_construction_specs(payload)


@router.post("/ai/draft-mep-specs", response_model=LlmDraftMepResponse)
def ai_draft_mep_specs(
    payload: LlmDraftMepRequest,
    assistant: ConstrainedLlmAssistant = Depends(get_llm_assistant),
    role: UserRole = Depends(parse_user_role),
) -> LlmDraftMepResponse:
    """Constrained special MEP 3-stage testing Table 6.1 drafting with Pydantic + QA validation."""
    require_plan_edit_role(role)
    return assistant.draft_special_mep_test_specs(payload)


# ---------------------------------------------------------------------------
# M6 Final Approval & Three Control Registers Sync Endpoints
# ---------------------------------------------------------------------------


@router.post("/drafts/{draft_id}/approve", response_model=PlanApprovalSyncResponse)
def approve_plan_draft(
    draft_id: int,
    payload: PlanApproveRequest,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> PlanApprovalSyncResponse:
    """Approve a PlanDraft (manager/owner/admin only, QA errors == 0) and sync 3 control registers."""
    require_plan_approve_role(role)
    return approve_and_sync_plan(
        db,
        draft_id,
        approved_by=payload.approved_by,
        known_other_project_tokens=payload.known_other_project_tokens,
    )


@router.get(
    "/projects/{project_id}/control-registers",
    response_model=ProjectControlRegistersResponse,
)
def fetch_project_control_registers(
    project_id: int,
    supervision_plan_id: int | None = None,
    db: Session = Depends(get_db),
    role: UserRole = Depends(parse_user_role),
) -> ProjectControlRegistersResponse:
    """Fetch the 3 synced control registers, hold points, and Table 7.3 templates for a project."""
    require_plan_view_role(role)
    return get_project_control_registers(
        db,
        project_id,
        supervision_plan_id=supervision_plan_id,
    )



