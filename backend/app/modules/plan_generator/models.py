"""SQLAlchemy 2.x ORM models for the Supervision Plan Generator module.

Includes:
- 6 core incremental tables:
  1. plan_gen_configs
  2. std_material_specs
  3. std_construction_specs
  4. std_mep_test_specs
  5. plan_drafts
  6. plan_qa_reports
- Host supervision system integration tables (for standalone execution & M6 sync):
  - contract_versions, boq_items, supervision_plans,
    inspection_hold_points, inspection_checklist_templates
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utc_now


# ---------------------------------------------------------------------------
# Host Supervision System Integration Tables
# ---------------------------------------------------------------------------


class ContractVersion(Base):
    """Contract version table providing project budget & BOQ baseline."""

    __tablename__ = "contract_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    contract_no: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    budget_amount: Mapped[Decimal] = mapped_column(Numeric(18, 0), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    boq_items: Mapped[list[BoqItem]] = relationship(
        "BoqItem", back_populates="contract_version", cascade="all, delete-orphan"
    )


class BoqItem(Base):
    """PCCES .xml general bill of quantities item."""

    __tablename__ = "boq_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contract_version_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("contract_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_no: Mapped[str] = mapped_column(String(64), nullable=False)
    pcces_code: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    description: Mapped[str] = mapped_column(String(512), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="式")
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 0), nullable=False, default=Decimal("0"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 0), nullable=False, default=Decimal("0"))
    is_major_item: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    contract_version: Mapped[ContractVersion] = relationship("ContractVersion", back_populates="boq_items")


class SupervisionPlan(Base):
    """Approved supervision plan record synced upon final approval (M6)."""

    __tablename__ = "supervision_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    plan_draft_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("plan_drafts.id", ondelete="SET NULL"), nullable=True
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approved_by: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    docx_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    odt_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)


class InspectionHoldPoint(Base):
    """Hold point register populated from Table 7.1 / Table 7.2 upon approval (M6)."""

    __tablename__ = "inspection_hold_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    supervision_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("supervision_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_item_name: Mapped[str] = mapped_column(String(128), nullable=False)
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    check_item: Mapped[str] = mapped_column(String(128), nullable=False)
    standard_quantitative: Mapped[str] = mapped_column(String(255), nullable=False)
    check_timing: Mapped[str] = mapped_column(String(128), nullable=False)


class InspectionChecklistTemplate(Base):
    """Field inspection checklist template digitized from Table 7.3 upon approval (M6)."""

    __tablename__ = "inspection_checklist_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    supervision_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("supervision_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_item_name: Mapped[str] = mapped_column(String(128), nullable=False)
    items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class PlanSubmissionRegister(Base):
    """Control Register 1: 計畫書送審管制總表 generated upon plan approval (M6)."""

    __tablename__ = "plan_submission_registers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    supervision_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("supervision_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_category: Mapped[str] = mapped_column(String(32), nullable=False)  # 品質計畫 / 整體施工計畫 / 分項施工計畫
    plan_name: Mapped[str] = mapped_column(String(160), nullable=False)
    due_timing: Mapped[str] = mapped_column(String(128), nullable=False)
    review_basis: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="待提送")


class MaterialSubmissionRegister(Base):
    """Control Register 2: 材料送審管制總表 (Table 5.1) generated upon plan approval (M6)."""

    __tablename__ = "material_submission_registers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    supervision_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("supervision_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pcces_code_prefix: Mapped[str] = mapped_column(String(32), nullable=False)
    material_name: Mapped[str] = mapped_column(String(128), nullable=False)
    spec_standard: Mapped[str] = mapped_column(String(255), nullable=False)
    need_sampling: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    need_factory_inspect: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    required_docs_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="待送審")


class InspectionTestRegister(Base):
    """Control Register 3: 抽檢試驗管制總表 (Table 5.2 + Table 6.1) generated upon plan approval (M6)."""

    __tablename__ = "inspection_test_registers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    supervision_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("supervision_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    register_type: Mapped[str] = mapped_column(String(32), nullable=False)  # 材料檢試驗 / 機電功能試運轉
    pcces_code_prefix: Mapped[str] = mapped_column(String(32), nullable=False)
    item_name: Mapped[str] = mapped_column(String(160), nullable=False)
    test_timing: Mapped[str] = mapped_column(String(128), nullable=False)
    test_frequency: Mapped[str] = mapped_column(String(128), nullable=False)
    standard_summary: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="待抽驗")


# ---------------------------------------------------------------------------
# 6 Core Incremental Tables for Supervision Plan Generator
# ---------------------------------------------------------------------------


class PlanGenConfig(Base):
    """1. Stores 4D regulatory rule flags, extended chapter flags, and Ch.1 overview fields."""

    __tablename__ = "plan_gen_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    contract_version_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("contract_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    budget_amount: Mapped[Decimal] = mapped_column(Numeric(18, 0), nullable=False)
    budget_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    project_type: Mapped[str] = mapped_column(String(32), nullable=False)
    has_pcm: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_mep_equipment: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    include_audit_chapter: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    include_ext_chapters: Mapped[dict[str, bool]] = mapped_column(
        JSON, nullable=False, default=lambda: {"ch10_osh_env": False, "ch11_flood_prevention": False}
    )
    overview_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    drafts: Mapped[list[PlanDraft]] = relationship(
        "PlanDraft", back_populates="config", cascade="all, delete-orphan"
    )


class StdMaterialSpec(Base):
    """2. Standard material/equipment specification library aligned with Table 5.1 & Table 5.2."""

    __tablename__ = "std_material_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pcces_code_prefix: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    material_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="architecture")
    keywords_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    spec_standard: Mapped[str] = mapped_column(String(255), nullable=False)
    need_sampling: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    need_factory_inspect: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sampling_timing: Mapped[str] = mapped_column(String(128), nullable=False)
    sampling_frequency: Mapped[str] = mapped_column(String(128), nullable=False)
    required_docs_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class StdConstructionSpec(Base):
    """3. Single Source of Truth for construction inspection standards (renders BOTH Table 7.2 & 7.3)."""

    __tablename__ = "std_construction_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pcces_code_prefix: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    work_item_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="architecture")
    keywords_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_concealed_or_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    sub_stage: Mapped[str] = mapped_column(String(64), nullable=False)
    check_item: Mapped[str] = mapped_column(String(128), nullable=False)
    standard_quantitative: Mapped[str] = mapped_column(String(255), nullable=False)
    tolerance: Mapped[str] = mapped_column(String(128), nullable=False)
    check_timing: Mapped[str] = mapped_column(String(128), nullable=False)
    is_hold_point: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    check_method: Mapped[str] = mapped_column(String(128), nullable=False)
    check_frequency: Mapped[str] = mapped_column(String(128), nullable=False)
    nonconformity_action: Mapped[str] = mapped_column(Text, nullable=False)
    record_doc: Mapped[str] = mapped_column(String(128), nullable=False)


class StdMepTestSpec(Base):
    """4. Operational MEP equipment 3-stage testing knowledge base aligned with Table 6.1."""

    __tablename__ = "std_mep_test_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pcces_code_prefix: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    equipment_category: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    keywords_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    test_stage: Mapped[str] = mapped_column(String(32), nullable=False)
    check_item: Mapped[str] = mapped_column(String(128), nullable=False)
    standard_quantitative: Mapped[str] = mapped_column(String(255), nullable=False)
    check_timing: Mapped[str] = mapped_column(String(128), nullable=False)
    check_method: Mapped[str] = mapped_column(String(128), nullable=False)
    check_frequency: Mapped[str] = mapped_column(String(128), nullable=False)
    nonconformity_action: Mapped[str] = mapped_column(Text, nullable=False)
    record_doc: Mapped[str] = mapped_column(String(128), nullable=False)
    required_report_codes_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class PlanDraft(Base):
    """5. Stores versioned plan snapshots, review comment responses, and exported file paths."""

    __tablename__ = "plan_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    config_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("plan_gen_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="草稿")
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    review_comments_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    docx_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    odt_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    config: Mapped[PlanGenConfig] = relationship("PlanGenConfig", back_populates="drafts")
    qa_reports: Mapped[list[PlanQaReport]] = relationship(
        "PlanQaReport", back_populates="draft", cascade="all, delete-orphan"
    )


class PlanQaReport(Base):
    """6. Records automated QA validation results (error_count > 0 blocks final approval)."""

    __tablename__ = "plan_qa_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_draft_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("plan_drafts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    findings_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    draft: Mapped[PlanDraft] = relationship("PlanDraft", back_populates="qa_reports")
