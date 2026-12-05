"""Approval & Three Control Registers Sync Service (M6).

Upon final approval (strictly gated by RBAC + zero QA Errors):
1. Transitions PlanDraft to '已核定' and records approved_by / approved_at.
2. Writes formal SupervisionPlan row.
3. Synchronizes:
   - inspection_hold_points (Table 7.1 / Table 7.2 hold points)
   - inspection_checklist_templates (Table 7.3 digitized per work item)
   - plan_submission_registers (計畫書送審管制總表)
   - material_submission_registers (材料送審管制總表 - Table 5.1)
   - inspection_test_registers (抽檢試驗管制總表 - Table 5.2 + Table 6.1)
"""

from __future__ import annotations

from collections import OrderedDict

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.modules.plan_generator.models import (
    InspectionChecklistTemplate,
    InspectionHoldPoint,
    InspectionTestRegister,
    MaterialSubmissionRegister,
    PlanDraft,
    PlanGenConfig,
    PlanQaReport,
    PlanSubmissionRegister,
    SupervisionPlan,
)
from app.modules.plan_generator.qa_validator import run_qa_validation
from app.modules.plan_generator.rule_engine import evaluate_plan_rules
from app.modules.plan_generator.schemas import (
    DraftStatus,
    ExtChaptersConfig,
    InspectionChecklistTemplateRead,
    InspectionHoldPointRead,
    InspectionTestRegisterRead,
    MaterialSubmissionRegisterRead,
    PlanApprovalSyncResponse,
    PlanRenderPayload,
    PlanSubmissionRegisterRead,
    ProjectControlRegistersResponse,
    ProjectType,
    RuleEngineInput,
    StdConstructionSpecSchema,
    SupervisionPlanRead,
)


def _group_construction_by_work_item(
    specs: list[StdConstructionSpecSchema],
) -> OrderedDict[str, list[StdConstructionSpecSchema]]:
    grouped: OrderedDict[str, list[StdConstructionSpecSchema]] = OrderedDict()
    for spec in specs:
        grouped.setdefault(spec.work_item_name, []).append(spec)
    return grouped


def approve_and_sync_plan(
    db: Session,
    draft_id: int,
    *,
    approved_by: str,
    known_other_project_tokens: list[str] | None = None,
) -> PlanApprovalSyncResponse:
    """Atomically validate QA gate, approve PlanDraft, and populate all 3 control registers."""
    draft = db.get(PlanDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到監造計畫書草稿。")

    if draft.status == DraftStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"草稿 #{draft.id}（第 {draft.version_no} 版）已於先前完成核定定版，不可重複回寫。",
        )

    config = db.get(PlanGenConfig, draft.config_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="找不到關聯之計畫書設定檔。")

    render_payload = PlanRenderPayload.model_validate(draft.snapshot_json["render_payload"])
    rules = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=config.budget_amount,
            project_type=ProjectType(config.project_type),
            has_pcm=config.has_pcm,
            has_mep_equipment=config.has_mep_equipment,
            include_audit_chapter=config.include_audit_chapter,
            include_ext_chapters=ExtChaptersConfig.model_validate(config.include_ext_chapters or {}),
        )
    )

    # Mandatory QA Gate: persist fresh QA report and block approval if error_count > 0
    err_cnt, warn_cnt, findings = run_qa_validation(
        render_payload,
        rules,
        config_budget_amount=config.budget_amount,
        known_other_project_tokens=known_other_project_tokens or [],
    )
    qa_report = PlanQaReport(
        plan_draft_id=draft.id,
        error_count=err_cnt,
        warning_count=warn_cnt,
        findings_json=[f.model_dump(mode="json") for f in findings],
    )
    db.add(qa_report)
    db.flush()

    if err_cnt > 0:
        db.commit()  # Persist the failed QA report for audit trail while blocking approval
        blocking = [f.model_dump(mode="json") for f in findings if f.severity.value == "error"]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": f"QA 防呆檢核未通過（共 {err_cnt} 件紅燈 Error），系統已阻擋核定定版，請先修正後重試。",
                "qa_report_id": qa_report.id,
                "error_count": err_cnt,
                "blocking_findings": blocking,
            },
        )

    now = utc_now()

    # 1. Update draft status & snapshot
    draft.status = DraftStatus.APPROVED.value
    draft.approved_by = approved_by
    draft.approved_at = now
    snapshot = dict(draft.snapshot_json or {})
    if "render_payload" in snapshot:
        rp = dict(snapshot["render_payload"])
        rp["status"] = DraftStatus.APPROVED.value
        snapshot["render_payload"] = rp
        draft.snapshot_json = snapshot

    # 2. Create formal SupervisionPlan record
    sup_plan = SupervisionPlan(
        project_id=draft.project_id,
        plan_draft_id=draft.id,
        version_no=draft.version_no,
        approved_by=approved_by,
        approved_at=now,
        docx_path=draft.docx_path,
        odt_path=draft.odt_path,
        pdf_path=draft.pdf_path,
    )
    db.add(sup_plan)
    db.flush()

    # 3. Sync Register 1: 計畫書送審管制總表
    plan_sub_rows: list[PlanSubmissionRegister] = [
        PlanSubmissionRegister(
            project_id=draft.project_id,
            supervision_plan_id=sup_plan.id,
            plan_category="品質計畫",
            plan_name="整體品質計畫書（含品管人員登錄表）",
            due_timing="開工前 15 日曆天",
            review_basis="表 3.1 品質計畫審查重點表" + ("（含第 5-5 條機電測試）" if rules.enable_chapter_6 else ""),
            status="待提送",
        ),
        PlanSubmissionRegister(
            project_id=draft.project_id,
            supervision_plan_id=sup_plan.id,
            plan_category="整體施工計畫",
            plan_name="整體施工計畫書"
            + ("（含各分項施工檢討）" if rules.merge_sub_construction_plan else ""),
            due_timing="開工前 15 日曆天",
            review_basis="表 4.1 整體施工計畫審查重點表"
            + ("（濾除＊項）" if rules.filter_table_4_1_asterisks else "（完整 13 大項）"),
            status="待提送",
        ),
    ]

    grouped_construction = _group_construction_by_work_item(render_payload.construction_specs)
    if not rules.merge_sub_construction_plan:
        for work_name in grouped_construction.keys():
            plan_sub_rows.append(
                PlanSubmissionRegister(
                    project_id=draft.project_id,
                    supervision_plan_id=sup_plan.id,
                    plan_category="分項施工計畫",
                    plan_name=f"{work_name}分項施工計畫書",
                    due_timing="該分項開工前 15 日曆天",
                    review_basis="表 4.2 分項工程施工計畫審查重點表",
                    status="待提送",
                )
            )
    db.add_all(plan_sub_rows)

    # 4. Sync Register 2: 材料送審管制總表 (Table 5.1)
    mat_sub_rows: list[MaterialSubmissionRegister] = []
    test_reg_rows: list[InspectionTestRegister] = []
    for mat in render_payload.material_specs:
        mat_sub_rows.append(
            MaterialSubmissionRegister(
                project_id=draft.project_id,
                supervision_plan_id=sup_plan.id,
                pcces_code_prefix=mat.pcces_code_prefix,
                material_name=mat.material_name,
                spec_standard=mat.spec_standard,
                need_sampling=mat.need_sampling,
                need_factory_inspect=mat.need_factory_inspect,
                required_docs_json=list(mat.required_docs_json),
                status="待送審",
            )
        )
        # Register 3 (part A): 材料檢試驗 (Table 5.2)
        test_reg_rows.append(
            InspectionTestRegister(
                project_id=draft.project_id,
                supervision_plan_id=sup_plan.id,
                register_type="材料檢試驗",
                pcces_code_prefix=mat.pcces_code_prefix,
                item_name=mat.material_name,
                test_timing=mat.sampling_timing,
                test_frequency=mat.sampling_frequency,
                standard_summary=mat.spec_standard,
                status="待抽驗",
            )
        )

    # Register 3 (part B): 機電功能試運轉 (Table 6.1, when Chapter 6 enabled)
    if rules.enable_chapter_6:
        for mep in render_payload.mep_test_specs:
            test_reg_rows.append(
                InspectionTestRegister(
                    project_id=draft.project_id,
                    supervision_plan_id=sup_plan.id,
                    register_type="機電功能試運轉",
                    pcces_code_prefix=mep.pcces_code_prefix,
                    item_name=f"{mep.equipment_category}（{mep.test_stage.value}）— {mep.check_item}",
                    test_timing=mep.check_timing,
                    test_frequency=mep.check_frequency,
                    standard_summary=mep.standard_quantitative,
                    status="待試運轉",
                )
            )
    db.add_all(mat_sub_rows)
    db.add_all(test_reg_rows)

    # 5. Sync InspectionHoldPoint (Table 7.1) & InspectionChecklistTemplate (Table 7.3 SSOT)
    hp_rows: list[InspectionHoldPoint] = []
    tpl_rows: list[InspectionChecklistTemplate] = []
    for work_name, specs in grouped_construction.items():
        checklist_items = []
        for s in specs:
            if s.is_hold_point:
                hp_rows.append(
                    InspectionHoldPoint(
                        project_id=draft.project_id,
                        supervision_plan_id=sup_plan.id,
                        work_item_name=work_name,
                        phase=s.phase.value,
                        check_item=s.check_item,
                        standard_quantitative=f"{s.standard_quantitative}（容許誤差：{s.tolerance}）",
                        check_timing=s.check_timing,
                    )
                )
            checklist_items.append(
                {
                    "phase": s.phase.value,
                    "sub_stage": s.sub_stage,
                    "check_item": f"＊{s.check_item}" if s.is_hold_point else s.check_item,
                    "is_hold_point": s.is_hold_point,
                    "standard_quantitative": s.standard_quantitative,
                    "tolerance": s.tolerance,
                    "check_timing": s.check_timing,
                    "check_method": s.check_method,
                    "check_frequency": s.check_frequency,
                    "nonconformity_action": s.nonconformity_action,
                    "record_doc": s.record_doc,
                }
            )
        tpl_rows.append(
            InspectionChecklistTemplate(
                project_id=draft.project_id,
                supervision_plan_id=sup_plan.id,
                work_item_name=work_name,
                items_json=checklist_items,
                version_no=draft.version_no,
            )
        )
    db.add_all(hp_rows)
    db.add_all(tpl_rows)

    db.commit()
    db.refresh(sup_plan)

    registers = get_project_control_registers(db, draft.project_id, supervision_plan_id=sup_plan.id)
    return PlanApprovalSyncResponse(
        draft_id=draft.id,
        draft_status=DraftStatus.APPROVED,
        supervision_plan_id=sup_plan.id,
        version_no=sup_plan.version_no,
        approved_by=approved_by,
        approved_at=sup_plan.approved_at,
        qa_report_id=qa_report.id,
        qa_warning_count=warn_cnt,
        synced_counts={
            "plan_submissions": len(registers.plan_submissions),
            "material_submissions": len(registers.material_submissions),
            "inspection_tests": len(registers.inspection_tests),
            "hold_points": len(registers.hold_points),
            "checklist_templates": len(registers.checklist_templates),
        },
        registers=registers,
    )


def get_project_control_registers(
    db: Session,
    project_id: int,
    *,
    supervision_plan_id: int | None = None,
) -> ProjectControlRegistersResponse:
    """Retrieve the latest approved SupervisionPlan and all synced registers for a project."""
    if supervision_plan_id is not None:
        sup_plan = db.get(SupervisionPlan, supervision_plan_id)
    else:
        sup_plan = (
            db.query(SupervisionPlan)
            .filter(SupervisionPlan.project_id == project_id)
            .order_by(SupervisionPlan.id.desc())
            .first()
        )
    if sup_plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"專案 {project_id} 尚未有核定定版之監造計畫書與管制總表。",
        )

    plan_subs = (
        db.query(PlanSubmissionRegister)
        .filter(PlanSubmissionRegister.supervision_plan_id == sup_plan.id)
        .order_by(PlanSubmissionRegister.id.asc())
        .all()
    )
    mat_subs = (
        db.query(MaterialSubmissionRegister)
        .filter(MaterialSubmissionRegister.supervision_plan_id == sup_plan.id)
        .order_by(MaterialSubmissionRegister.id.asc())
        .all()
    )
    tests = (
        db.query(InspectionTestRegister)
        .filter(InspectionTestRegister.supervision_plan_id == sup_plan.id)
        .order_by(InspectionTestRegister.id.asc())
        .all()
    )
    hps = (
        db.query(InspectionHoldPoint)
        .filter(InspectionHoldPoint.supervision_plan_id == sup_plan.id)
        .order_by(InspectionHoldPoint.id.asc())
        .all()
    )
    tpls = (
        db.query(InspectionChecklistTemplate)
        .filter(InspectionChecklistTemplate.supervision_plan_id == sup_plan.id)
        .order_by(InspectionChecklistTemplate.id.asc())
        .all()
    )

    return ProjectControlRegistersResponse(
        supervision_plan=SupervisionPlanRead.model_validate(sup_plan),
        plan_submissions=[PlanSubmissionRegisterRead.model_validate(r) for r in plan_subs],
        material_submissions=[MaterialSubmissionRegisterRead.model_validate(r) for r in mat_subs],
        inspection_tests=[InspectionTestRegisterRead.model_validate(r) for r in tests],
        hold_points=[InspectionHoldPointRead.model_validate(r) for r in hps],
        checklist_templates=[InspectionChecklistTemplateRead.model_validate(r) for r in tpls],
    )
