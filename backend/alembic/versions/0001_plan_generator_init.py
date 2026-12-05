"""Create plan_generator 6 incremental tables and integration tables.

Revision ID: 0001_plan_generator_init
Revises:
Create Date: 2026-12-04
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_plan_generator_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "contract_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("contract_no", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("project_name", sa.String(length=255), nullable=False),
        sa.Column("budget_amount", sa.Numeric(precision=18, scale=0), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_contract_versions_project_id", "contract_versions", ["project_id"])

    op.create_table(
        "boq_items",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "contract_version_id",
            sa.Integer(),
            sa.ForeignKey("contract_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_no", sa.String(length=64), nullable=False),
        sa.Column("pcces_code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("description", sa.String(length=512), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False, server_default="式"),
        sa.Column("quantity", sa.Numeric(precision=18, scale=4), nullable=False, server_default="0"),
        sa.Column("unit_price", sa.Numeric(precision=18, scale=0), nullable=False, server_default="0"),
        sa.Column("amount", sa.Numeric(precision=18, scale=0), nullable=False, server_default="0"),
        sa.Column("is_major_item", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_boq_items_contract_version_id", "boq_items", ["contract_version_id"])
    op.create_index("ix_boq_items_pcces_code", "boq_items", ["pcces_code"])

    op.create_table(
        "plan_gen_configs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "contract_version_id",
            sa.Integer(),
            sa.ForeignKey("contract_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("budget_amount", sa.Numeric(precision=18, scale=0), nullable=False),
        sa.Column("budget_tier", sa.String(length=32), nullable=False),
        sa.Column("project_type", sa.String(length=32), nullable=False),
        sa.Column("has_pcm", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_mep_equipment", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("include_audit_chapter", sa.Boolean(), nullable=True),
        sa.Column("include_ext_chapters", sa.JSON(), nullable=False),
        sa.Column("overview_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_plan_gen_configs_project_id", "plan_gen_configs", ["project_id"])
    op.create_index(
        "ix_plan_gen_configs_contract_version_id", "plan_gen_configs", ["contract_version_id"]
    )

    op.create_table(
        "std_material_specs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("pcces_code_prefix", sa.String(length=32), nullable=False),
        sa.Column("material_name", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("keywords_json", sa.JSON(), nullable=False),
        sa.Column("spec_standard", sa.String(length=255), nullable=False),
        sa.Column("need_sampling", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("need_factory_inspect", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sampling_timing", sa.String(length=128), nullable=False),
        sa.Column("sampling_frequency", sa.String(length=128), nullable=False),
        sa.Column("required_docs_json", sa.JSON(), nullable=False),
    )
    op.create_index("ix_std_material_specs_pcces_code_prefix", "std_material_specs", ["pcces_code_prefix"])
    op.create_index("ix_std_material_specs_material_name", "std_material_specs", ["material_name"])

    op.create_table(
        "std_construction_specs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("pcces_code_prefix", sa.String(length=32), nullable=False),
        sa.Column("work_item_name", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("keywords_json", sa.JSON(), nullable=False),
        sa.Column("is_concealed_or_critical", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column("sub_stage", sa.String(length=64), nullable=False),
        sa.Column("check_item", sa.String(length=128), nullable=False),
        sa.Column("standard_quantitative", sa.String(length=255), nullable=False),
        sa.Column("tolerance", sa.String(length=128), nullable=False),
        sa.Column("check_timing", sa.String(length=128), nullable=False),
        sa.Column("is_hold_point", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("check_method", sa.String(length=128), nullable=False),
        sa.Column("check_frequency", sa.String(length=128), nullable=False),
        sa.Column("nonconformity_action", sa.Text(), nullable=False),
        sa.Column("record_doc", sa.String(length=128), nullable=False),
    )
    op.create_index(
        "ix_std_construction_specs_pcces_code_prefix",
        "std_construction_specs",
        ["pcces_code_prefix"],
    )
    op.create_index(
        "ix_std_construction_specs_work_item_name", "std_construction_specs", ["work_item_name"]
    )

    op.create_table(
        "std_mep_test_specs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("pcces_code_prefix", sa.String(length=32), nullable=False),
        sa.Column("equipment_category", sa.String(length=128), nullable=False),
        sa.Column("keywords_json", sa.JSON(), nullable=False),
        sa.Column("test_stage", sa.String(length=32), nullable=False),
        sa.Column("check_item", sa.String(length=128), nullable=False),
        sa.Column("standard_quantitative", sa.String(length=255), nullable=False),
        sa.Column("check_timing", sa.String(length=128), nullable=False),
        sa.Column("check_method", sa.String(length=128), nullable=False),
        sa.Column("check_frequency", sa.String(length=128), nullable=False),
        sa.Column("nonconformity_action", sa.Text(), nullable=False),
        sa.Column("record_doc", sa.String(length=128), nullable=False),
        sa.Column("required_report_codes_json", sa.JSON(), nullable=False),
    )
    op.create_index("ix_std_mep_test_specs_pcces_code_prefix", "std_mep_test_specs", ["pcces_code_prefix"])
    op.create_index("ix_std_mep_test_specs_equipment_category", "std_mep_test_specs", ["equipment_category"])

    op.create_table(
        "plan_drafts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "config_id",
            sa.Integer(),
            sa.ForeignKey("plan_gen_configs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="草稿"),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("review_comments_json", sa.JSON(), nullable=False),
        sa.Column("docx_path", sa.String(length=512), nullable=True),
        sa.Column("odt_path", sa.String(length=512), nullable=True),
        sa.Column("pdf_path", sa.String(length=512), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=True),
        sa.Column("approved_by", sa.String(length=64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_plan_drafts_project_id", "plan_drafts", ["project_id"])
    op.create_index("ix_plan_drafts_config_id", "plan_drafts", ["config_id"])

    op.create_table(
        "plan_qa_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "plan_draft_id",
            sa.Integer(),
            sa.ForeignKey("plan_drafts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("warning_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_plan_qa_reports_plan_draft_id", "plan_qa_reports", ["plan_draft_id"])

    op.create_table(
        "supervision_plans",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "plan_draft_id",
            sa.Integer(),
            sa.ForeignKey("plan_drafts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("approved_by", sa.String(length=64), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("docx_path", sa.String(length=512), nullable=True),
        sa.Column("odt_path", sa.String(length=512), nullable=True),
        sa.Column("pdf_path", sa.String(length=512), nullable=True),
    )
    op.create_index("ix_supervision_plans_project_id", "supervision_plans", ["project_id"])

    op.create_table(
        "inspection_hold_points",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "supervision_plan_id",
            sa.Integer(),
            sa.ForeignKey("supervision_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("work_item_name", sa.String(length=128), nullable=False),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column("check_item", sa.String(length=128), nullable=False),
        sa.Column("standard_quantitative", sa.String(length=255), nullable=False),
        sa.Column("check_timing", sa.String(length=128), nullable=False),
    )
    op.create_index("ix_inspection_hold_points_project_id", "inspection_hold_points", ["project_id"])
    op.create_index(
        "ix_inspection_hold_points_supervision_plan_id",
        "inspection_hold_points",
        ["supervision_plan_id"],
    )

    op.create_table(
        "inspection_checklist_templates",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "supervision_plan_id",
            sa.Integer(),
            sa.ForeignKey("supervision_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("work_item_name", sa.String(length=128), nullable=False),
        sa.Column("items_json", sa.JSON(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index(
        "ix_inspection_checklist_templates_project_id",
        "inspection_checklist_templates",
        ["project_id"],
    )
    op.create_index(
        "ix_inspection_checklist_templates_supervision_plan_id",
        "inspection_checklist_templates",
        ["supervision_plan_id"],
    )


def downgrade() -> None:
    op.drop_table("inspection_checklist_templates")
    op.drop_table("inspection_hold_points")
    op.drop_table("supervision_plans")
    op.drop_table("plan_qa_reports")
    op.drop_table("plan_drafts")
    op.drop_table("std_mep_test_specs")
    op.drop_table("std_construction_specs")
    op.drop_table("std_material_specs")
    op.drop_table("plan_gen_configs")
    op.drop_table("boq_items")
    op.drop_table("contract_versions")
