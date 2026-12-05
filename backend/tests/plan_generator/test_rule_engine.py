"""Tests for the 4D regulatory rule engine covering all 24 combinations + boundaries + extended chapters."""

from __future__ import annotations

from decimal import Decimal
import itertools

import pytest

from app.modules.plan_generator.rule_engine import (
    classify_budget_tier,
    evaluate_plan_rules,
)
from app.modules.plan_generator.schemas import (
    BudgetTier,
    ExtChaptersConfig,
    ProjectType,
    RuleEngineInput,
)

BUDGET_CASES = [
    (Decimal("85000000"), BudgetTier.OVER_50M),
    (Decimal("25000000"), BudgetTier.BETWEEN_10M_AND_50M),
    (Decimal("4500000"), BudgetTier.BETWEEN_1_5M_AND_10M),
]

ALL_24_COMBINATIONS = list(
    itertools.product(
        BUDGET_CASES,
        [ProjectType.PUBLIC_BUILDING, ProjectType.GENERAL_PUBLIC_WORKS],
        [True, False],  # has_pcm
        [True, False],  # has_mep_equipment
    )
)


def test_combination_matrix_has_exact_24_cases() -> None:
    assert len(ALL_24_COMBINATIONS) == 24


@pytest.mark.parametrize(
    ("budget_case", "project_type", "has_pcm", "has_mep"),
    ALL_24_COMBINATIONS,
    ids=[
        f"{tier.value}-{ptype.value}-pcm_{int(pcm)}-mep_{int(mep)}"
        for (_, tier), ptype, pcm, mep in ALL_24_COMBINATIONS
    ],
)
def test_all_24_regulatory_combinations(
    budget_case: tuple[Decimal, BudgetTier],
    project_type: ProjectType,
    has_pcm: bool,
    has_mep: bool,
) -> None:
    budget_amount, expected_tier = budget_case
    result = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=budget_amount,
            project_type=project_type,
            has_pcm=has_pcm,
            has_mep_equipment=has_mep,
        )
    )

    assert result.budget_tier == expected_tier

    # 1. Responsibility matrix (4-choose-1)
    expected_matrix_code = f"{project_type.value}_{'with_pcm' if has_pcm else 'without_pcm'}"
    assert result.responsibility_matrix.code == expected_matrix_code
    if has_pcm:
        assert "專案管理廠商（PCM）" in result.responsibility_matrix.parties
    else:
        assert "專案管理廠商（PCM）" not in result.responsibility_matrix.parties

    # 2. Chapter enablement by budget tier & MEP flag
    if expected_tier == BudgetTier.OVER_50M:
        expected_chapters = [1, 2, 3, 4, 5, 6, 7, 8, 9] if has_mep else [1, 2, 3, 4, 5, 7, 8, 9]
        assert result.enable_chapter_8 is True
        assert result.merge_sub_construction_plan is False
        assert result.include_table_4_2 is True
        assert result.filter_table_4_1_asterisks is False
    elif expected_tier == BudgetTier.BETWEEN_10M_AND_50M:
        expected_chapters = [1, 2, 3, 4, 5, 6, 7, 9] if has_mep else [1, 2, 3, 4, 5, 7, 9]
        assert result.enable_chapter_8 is False
        assert result.merge_sub_construction_plan is False
        assert result.include_table_4_2 is True
        assert result.filter_table_4_1_asterisks is True
    else:
        expected_chapters = [1, 3, 4, 5, 6, 7] if has_mep else [1, 3, 4, 5, 7]
        assert result.enable_chapter_8 is False
        assert result.merge_sub_construction_plan is True
        assert result.include_table_4_2 is False
        assert result.filter_table_4_1_asterisks is True

    assert result.enabled_chapter_nos == expected_chapters
    assert result.enable_chapter_6 is has_mep

    # 3. Table 3.1 item 5-5 follows has_mep_equipment strictly
    t31_codes = [item.item_code for item in result.table_3_1_items]
    assert ("5-5" in t31_codes) is has_mep

    # 4. Table 4.1 asterisk (*) filtering accuracy
    if expected_tier == BudgetTier.OVER_50M:
        assert len(result.table_4_1_filtered_out_items) == 0
        assert any(item.is_asterisk for item in result.table_4_1_included_items)
    else:
        assert len(result.table_4_1_filtered_out_items) > 0
        assert all(item.is_asterisk for item in result.table_4_1_filtered_out_items)
        assert all(not item.is_asterisk for item in result.table_4_1_included_items)

    # 5. Public building Ch.2 includes Table 2.4 when Ch.2 is enabled
    ch2 = next(ch for ch in result.chapters if ch.chapter_no == 2)
    if ch2.enabled:
        has_bldg_report = any("表 2.4" in t for t in ch2.tables)
        assert has_bldg_report is (project_type == ProjectType.PUBLIC_BUILDING)


@pytest.mark.parametrize(
    ("amount", "expected_tier"),
    [
        (Decimal("1499999"), BudgetTier.BETWEEN_1_5M_AND_10M),
        (Decimal("1500000"), BudgetTier.BETWEEN_1_5M_AND_10M),
        (Decimal("9999999"), BudgetTier.BETWEEN_1_5M_AND_10M),
        (Decimal("10000000"), BudgetTier.BETWEEN_10M_AND_50M),
        (Decimal("49999999"), BudgetTier.BETWEEN_10M_AND_50M),
        (Decimal("50000000"), BudgetTier.OVER_50M),
    ],
)
def test_exact_decimal_budget_boundaries(amount: Decimal, expected_tier: BudgetTier) -> None:
    assert classify_budget_tier(amount) == expected_tier


def test_below_public_notice_emits_warning() -> None:
    result = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=Decimal("1200000"),
            project_type=ProjectType.GENERAL_PUBLIC_WORKS,
        )
    )
    assert result.budget_tier == BudgetTier.BETWEEN_1_5M_AND_10M
    assert any("1,500,000" in w for w in result.warnings)


def test_middle_tier_optional_chapter_8_and_extended_chapters() -> None:
    result = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=Decimal("32000000"),
            project_type=ProjectType.PUBLIC_BUILDING,
            has_pcm=False,
            has_mep_equipment=True,
            include_audit_chapter=True,
            include_ext_chapters=ExtChaptersConfig(
                ch10_osh_env=True, ch11_flood_prevention=True
            ),
        )
    )
    assert result.enable_chapter_8 is True
    assert result.enabled_chapter_nos == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
    assert result.filter_table_4_1_asterisks is True


def test_small_tier_rejects_optional_chapter_8_with_warning() -> None:
    result = evaluate_plan_rules(
        RuleEngineInput(
            budget_amount=Decimal("6000000"),
            project_type=ProjectType.GENERAL_PUBLIC_WORKS,
            include_audit_chapter=True,
        )
    )
    assert result.enable_chapter_8 is False
    assert 8 not in result.enabled_chapter_nos
    assert any("第 8 章" in w for w in result.warnings)
