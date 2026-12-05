"""Tests for PCCES prefix + keyword dual BOQ matcher and MEP auto-detection."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.modules.plan_generator.boq_matcher import BoqMatcher, detect_mep_equipment
from app.modules.plan_generator.schemas import BoqItemInput


def test_dual_matching_prefix_keyword_and_unmatched(seeded_db: Session) -> None:
    matcher = BoqMatcher.from_session(seeded_db)
    items = [
        # Matches by BOTH PCCES prefix (03310) and keyword (混凝土)
        BoqItemInput(
            item_no="壹.二.1",
            pcces_code="03310-001",
            description="預拌混凝土 280 kgf/cm²",
            unit="m3",
            quantity=Decimal("1250.5000"),
            unit_price=Decimal("3200"),
            amount=Decimal("4001600"),
        ),
        # Matches by PCCES prefix ONLY (description has no standard keyword)
        BoqItemInput(
            item_no="壹.二.2",
            pcces_code="0321000042",
            description="主結構張力抗震棒材 SD420W",
            unit="t",
            quantity=Decimal("85.0000"),
        ),
        # Matches by KEYWORD ONLY (empty PCCES code)
        BoqItemInput(
            item_no="壹.三.1",
            pcces_code="",
            description="屋頂PU防水層施作（含試水）",
            unit="m2",
            quantity=Decimal("620.0000"),
        ),
        # Operational MEP item (matches MEP specs + triggers Chapter 6)
        BoqItemInput(
            item_no="貳.一.1",
            pcces_code="16231-A01",
            description="緊急柴油發電機組 300kW（含ATS切換盤）",
            unit="組",
            quantity=Decimal("1"),
        ),
        # Unmatched special work item (candidate for M4 LLM drafting)
        BoqItemInput(
            item_no="參.九.1",
            pcces_code="99999",
            description="客製化全自動豬隻AI晶片餵飼軌道系統",
            unit="套",
            quantity=Decimal("2"),
        ),
    ]

    summary = matcher.match_items(items)

    assert summary.total_items == 5
    assert summary.matched_count == 4
    assert summary.unmatched_count == 1
    assert summary.unmatched_items[0].item_no == "參.九.1"
    assert summary.detected_mep_equipment is True
    assert any("發電機" in t for t in summary.mep_trigger_items)

    hits_by_no = {h.item_no: h for h in summary.hits}
    assert hits_by_no["壹.二.1"].match_method == "both"
    assert "預拌混凝土工程" in hits_by_no["壹.二.1"].matched_work_item_names
    assert hits_by_no["壹.二.2"].match_method == "both"  # SD420W keyword + 03210 prefix
    assert hits_by_no["壹.三.1"].match_method == "keyword"
    assert "屋頂及浴廁防水工程" in hits_by_no["壹.三.1"].matched_work_item_names
    assert hits_by_no["貳.一.1"].is_mep_equipment is True
    assert "緊急發電機組" in hits_by_no["貳.一.1"].matched_mep_categories

    # Pulling a matched work item pulls ALL 3 phases (施工前/施工中/施工後)
    concrete_rows = [c for c in summary.construction_specs if c.work_item_name == "預拌混凝土工程"]
    assert {r.phase.value for r in concrete_rows} == {"施工前", "施工中", "施工後"}

    # Pulling an MEP equipment pulls ALL 3 test stages (單機/系統/整體)
    gen_rows = [t for t in summary.mep_test_specs if t.equipment_category == "緊急發電機組"]
    assert {r.test_stage.value for r in gen_rows} == {"單機測試", "系統運轉測試", "整體功能試運轉"}


def test_pure_civil_boq_does_not_trigger_mep(seeded_db: Session) -> None:
    items = [
        BoqItemInput(item_no="1", pcces_code="02315", description="道路路基土方開挖與回填"),
        BoqItemInput(item_no="2", pcces_code="02722", description="級配粒料底層鋪築"),
        BoqItemInput(item_no="3", pcces_code="02742", description="密級配瀝青混凝土鋪面 t=5cm"),
        BoqItemInput(item_no="4", pcces_code="02898", description="熱拌反光道路標線"),
    ]
    has_mep, triggers = detect_mep_equipment(items)
    assert has_mep is False
    assert triggers == []

    summary = BoqMatcher.from_session(seeded_db).match_items(items)
    assert summary.detected_mep_equipment is False
    assert summary.matched_count == 4
    assert summary.mep_test_specs == []


def test_real_world_pig_farm_sample_boq_matching(seeded_db: Session) -> None:
    """Smoke test mimicking BOQ items from the real-world approved pig-farm reference plan."""
    items = [
        BoqItemInput(item_no="1", pcces_code="01510", description="假設工程（圍籬、洗車台）"),
        BoqItemInput(item_no="2", pcces_code="02252", description="擋土鋼板樁打設與拔除"),
        BoqItemInput(item_no="3", pcces_code="02240", description="點井祛水降水工程"),
        BoqItemInput(item_no="4", pcces_code="05120", description="主體鋼結構工程"),
        BoqItemInput(item_no="5", pcces_code="16401", description="高低壓受配電盤設備"),
        BoqItemInput(item_no="6", pcces_code="15150", description="糞尿污水處理設施工程"),
        BoqItemInput(item_no="7", pcces_code="16700", description="弱電及CCTV監視系統設備"),
    ]
    summary = BoqMatcher.from_session(seeded_db).match_items(items)
    assert summary.matched_count == 7
    assert summary.unmatched_count == 0
    assert summary.detected_mep_equipment is True
    assert len(summary.mep_test_specs) >= 9  # 3 MEP categories × 3 stages
