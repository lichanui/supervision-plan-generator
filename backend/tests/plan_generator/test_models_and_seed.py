"""Tests for SQLAlchemy ORM 6 tables, Alembic migrations, and Seed Standards QA compliance."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import re

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.modules.plan_generator.models import (
    BoqItem,
    ContractVersion,
    PlanDraft,
    PlanGenConfig,
    PlanQaReport,
    StdConstructionSpec,
    StdMaterialSpec,
    StdMepTestSpec,
)
from app.modules.plan_generator.schemas import BudgetTier, ProjectType
from app.modules.plan_generator.seed_loader import load_seed_json

# Patterns representing the Chapter 7 five prohibitions (seed library MUST have 0 violations)
QUANTITATIVE_PATTERN = re.compile(r"(\d|CNS|ASTM|AWS|TAF|UL|TIA|SMACNA|AASHTO|±|≧|≦|＜|＞|%)")
VAGUE_NONCONFORMITY_SET = {"修正", "改善", "依規定辦理", "依規範辦理", "重做", "退貨", "查修"}
TIMING_ONLY_FREQUENCIES = {"施工前", "施工中", "施工後", "安裝前", "安裝中", "安裝後", "配合實際需要"}
VAGUE_CHECK_ITEMS = {"品質控制", "施工檢查", "品質維護", "一般檢查"}


def test_all_6_incremental_tables_crud_and_decimal_precision(db_session: Session) -> None:
    cv = ContractVersion(
        project_id=101,
        version_no=1,
        contract_no="115B007C",
        project_name="新式模組化種豬舍及周邊設施二期工程",
        budget_amount=Decimal("68500000"),
    )
    db_session.add(cv)
    db_session.flush()

    boq = BoqItem(
        contract_version_id=cv.id,
        item_no="1.1",
        pcces_code="03310",
        description="預拌混凝土 280 kgf/cm²",
        unit="m3",
        quantity=Decimal("1234.5678"),
        unit_price=Decimal("3250"),
        amount=Decimal("4012345"),
    )
    db_session.add(boq)

    cfg = PlanGenConfig(
        project_id=101,
        contract_version_id=cv.id,
        budget_amount=Decimal("68500000"),
        budget_tier=BudgetTier.OVER_50M.value,
        project_type=ProjectType.PUBLIC_BUILDING.value,
        has_pcm=False,
        has_mep_equipment=True,
        include_ext_chapters={"ch10_osh_env": True, "ch11_flood_prevention": True},
        overview_json={"project_name": cv.project_name},
    )
    db_session.add(cfg)
    db_session.flush()

    draft = PlanDraft(
        project_id=101,
        config_id=cfg.id,
        version_no=1,
        status="草稿",
        snapshot_json={"chapters": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]},
        review_comments_json=[],
        created_by="supervisor01",
    )
    db_session.add(draft)
    db_session.flush()

    qa = PlanQaReport(
        plan_draft_id=draft.id,
        error_count=0,
        warning_count=1,
        findings_json=[{"rule_code": "W001", "severity": "warning", "message": "提醒確認工期"}],
    )
    db_session.add(qa)
    db_session.commit()

    fetched_cfg = db_session.get(PlanGenConfig, cfg.id)
    assert fetched_cfg is not None
    assert fetched_cfg.budget_amount == Decimal("68500000")
    assert isinstance(fetched_cfg.budget_amount, Decimal)
    assert fetched_cfg.drafts[0].qa_reports[0].warning_count == 1


def test_alembic_upgrade_and_downgrade_on_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_file}"

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    expected_tables = {
        "plan_gen_configs",
        "std_material_specs",
        "std_construction_specs",
        "std_mep_test_specs",
        "plan_drafts",
        "plan_qa_reports",
        "plan_submission_registers",
        "material_submission_registers",
        "inspection_test_registers",
    }
    assert expected_tables.issubset(tables)

    command.downgrade(alembic_cfg, "base")
    tables_after = set(inspect(engine).get_table_names())
    assert expected_tables.isdisjoint(tables_after)


def test_seed_standards_count_and_zero_qa_prohibition_violations(seeded_db: Session) -> None:
    raw = load_seed_json()
    assert len(raw["material_specs"]) >= 20
    assert len(raw["mep_test_specs"]) >= 18

    materials = seeded_db.query(StdMaterialSpec).all()
    constructions = seeded_db.query(StdConstructionSpec).all()
    mep_tests = seeded_db.query(StdMepTestSpec).all()

    assert len(materials) == len(raw["material_specs"])
    assert len(constructions) == len(raw["construction_specs"])
    assert len(mep_tests) == len(raw["mep_test_specs"])

    # Verify >= 30 distinct high-frequency work items across architecture, civil, and mep
    work_items_by_cat: dict[str, set[str]] = {"architecture": set(), "civil": set(), "mep": set()}
    by_work_item: dict[str, list[StdConstructionSpec]] = {}
    for row in constructions:
        work_items_by_cat[row.category].add(row.work_item_name)
        by_work_item.setdefault(row.work_item_name, []).append(row)

    total_work_items = sum(len(s) for s in work_items_by_cat.values())
    assert total_work_items >= 30
    assert len(work_items_by_cat["architecture"]) >= 10
    assert len(work_items_by_cat["civil"]) >= 10
    assert len(work_items_by_cat["mep"]) >= 10

    # Strict QA check on EVERY construction spec row (zero violations of Ch.7 5 prohibitions)
    for work_name, rows in by_work_item.items():
        assert {r.phase for r in rows} == {"施工前", "施工中", "施工後"}, f"{work_name} 缺少施工三階段"
        if any(r.is_concealed_or_critical for r in rows):
            assert any(r.is_hold_point for r in rows), f"隱蔽/重要工項 {work_name} 缺少檢驗停留點"

        for r in rows:
            assert r.check_item.strip() not in VAGUE_CHECK_ITEMS, f"{work_name}: 管理項目過於空泛"
            assert QUANTITATIVE_PATTERN.search(r.standard_quantitative), (
                f"{work_name}/{r.check_item}: 缺乏量化數值或規範標準"
            )
            assert r.check_frequency.strip() not in TIMING_ONLY_FREQUENCIES, (
                f"{work_name}/{r.check_item}: 抽查頻率與時機混淆 ({r.check_frequency})"
            )
            assert r.nonconformity_action.strip() not in VAGUE_NONCONFORMITY_SET, (
                f"{work_name}/{r.check_item}: 不符合處置過於含糊 ({r.nonconformity_action})"
            )
            assert len(r.nonconformity_action.strip()) >= 8
            assert len(r.record_doc.strip()) >= 6

    # Strict QA check on EVERY MEP 3-stage test spec
    mep_by_cat: dict[str, list[StdMepTestSpec]] = {}
    for t in mep_tests:
        mep_by_cat.setdefault(t.equipment_category, []).append(t)
        assert QUANTITATIVE_PATTERN.search(t.standard_quantitative)
        assert t.check_frequency.strip() not in TIMING_ONLY_FREQUENCIES
        assert t.nonconformity_action.strip() not in VAGUE_NONCONFORMITY_SET
        assert len(t.required_report_codes_json) >= 1

    for cat, rows in mep_by_cat.items():
        assert {r.test_stage for r in rows} == {"單機測試", "系統運轉測試", "整體功能試運轉"}, (
            f"{cat} 缺少三階段測試"
        )
