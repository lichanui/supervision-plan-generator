"""Add the three control register tables synced upon supervision plan approval (M6).

Revision ID: 0002_control_registers
Revises: 0001_plan_generator_init
Create Date: 2026-12-05
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_control_registers"
down_revision = "0001_plan_generator_init"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "plan_submission_registers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "supervision_plan_id",
            sa.Integer(),
            sa.ForeignKey("supervision_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("plan_category", sa.String(length=32), nullable=False),
        sa.Column("plan_name", sa.String(length=160), nullable=False),
        sa.Column("due_timing", sa.String(length=128), nullable=False),
        sa.Column("review_basis", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="待提送"),
    )
    op.create_index("ix_plan_submission_registers_project_id", "plan_submission_registers", ["project_id"])
    op.create_index(
        "ix_plan_submission_registers_supervision_plan_id",
        "plan_submission_registers",
        ["supervision_plan_id"],
    )

    op.create_table(
        "material_submission_registers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "supervision_plan_id",
            sa.Integer(),
            sa.ForeignKey("supervision_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("pcces_code_prefix", sa.String(length=32), nullable=False),
        sa.Column("material_name", sa.String(length=128), nullable=False),
        sa.Column("spec_standard", sa.String(length=255), nullable=False),
        sa.Column("need_sampling", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("need_factory_inspect", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("required_docs_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="待送審"),
    )
    op.create_index(
        "ix_material_submission_registers_project_id", "material_submission_registers", ["project_id"]
    )
    op.create_index(
        "ix_material_submission_registers_supervision_plan_id",
        "material_submission_registers",
        ["supervision_plan_id"],
    )

    op.create_table(
        "inspection_test_registers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column(
            "supervision_plan_id",
            sa.Integer(),
            sa.ForeignKey("supervision_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("register_type", sa.String(length=32), nullable=False),
        sa.Column("pcces_code_prefix", sa.String(length=32), nullable=False),
        sa.Column("item_name", sa.String(length=160), nullable=False),
        sa.Column("test_timing", sa.String(length=128), nullable=False),
        sa.Column("test_frequency", sa.String(length=128), nullable=False),
        sa.Column("standard_summary", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="待抽驗"),
    )
    op.create_index("ix_inspection_test_registers_project_id", "inspection_test_registers", ["project_id"])
    op.create_index(
        "ix_inspection_test_registers_supervision_plan_id",
        "inspection_test_registers",
        ["supervision_plan_id"],
    )


def downgrade() -> None:
    op.drop_table("inspection_test_registers")
    op.drop_table("material_submission_registers")
    op.drop_table("plan_submission_registers")
