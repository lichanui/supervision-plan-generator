"""PCCES code prefix + keyword dual matching engine & operational MEP detector."""

from __future__ import annotations

import re
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.modules.plan_generator.models import (
    StdConstructionSpec,
    StdMaterialSpec,
    StdMepTestSpec,
)
from app.modules.plan_generator.schemas import (
    BoqItemInput,
    BoqMatchHit,
    BoqMatchSummary,
    StdConstructionSpecSchema,
    StdMaterialSpecSchema,
    StdMepTestSpecSchema,
)

# Operational MEP equipment keywords (triggers Chapter 6 & Table 3.1 item 5-5)
MEP_EQUIPMENT_KEYWORDS: tuple[str, ...] = (
    "發電機",
    "泵浦",
    "幫浦",
    "抽水機",
    "加壓機",
    "空調",
    "冰水主機",
    "冷氣主機",
    "送排風機",
    "排風機",
    "電梯",
    "昇降機",
    "貨梯",
    "消防",
    "火警",
    "受信總機",
    "灑水",
    "泡沫",
    "配電盤",
    "受電盤",
    "控制盤",
    "變壓器",
    "匯流排",
    "污水處理",
    "糞尿污水",
    "消毒設備",
    "儀控",
    "監控",
    "弱電",
    "監視系統",
    "CCTV",
    "緊急廣播",
    "門禁",
    "太陽能光電",
    "逆變器",
)

# PCCES Chapter prefixes associated with operational MEP / conveying / special equipment
MEP_PCCES_PREFIXES: tuple[str, ...] = (
    "113",  # 給排水/污水處理設備
    "142",  # 電梯/昇降設備
    "151",  # 給排水/泵浦設備
    "153",  # 消防滅火設備
    "157",  # 空調冷暖通風設備
    "158",  # 通風排氣設備
    "162",  # 發電/變壓設備
    "164",  # 低壓受配電盤/匯流排
    "167",  # 弱電/通訊/監控/火警
    "168",  # 儀控/自動化控制
)


def normalize_pcces_code(code: str) -> str:
    """Strip whitespace and punctuation from PCCES codes for reliable prefix matching."""
    return re.sub(r"[^A-Za-z0-9]", "", (code or "").strip()).upper()


def is_mep_equipment_item(item: BoqItemInput) -> bool:
    """Detect whether a BOQ item represents operational MEP equipment."""
    norm_code = normalize_pcces_code(item.pcces_code)
    if norm_code and any(norm_code.startswith(prefix) for prefix in MEP_PCCES_PREFIXES):
        return True
    desc_upper = (item.description or "").upper()
    return any(kw.upper() in desc_upper for kw in MEP_EQUIPMENT_KEYWORDS)


def detect_mep_equipment(items: Sequence[BoqItemInput]) -> tuple[bool, list[str]]:
    """Scan BOQ items and return (has_mep_equipment, list_of_trigger_descriptions)."""
    triggers: list[str] = []
    for item in items:
        if is_mep_equipment_item(item):
            label = f"{item.item_no} {item.description}".strip()
            triggers.append(label)
    return (len(triggers) > 0, triggers)


def _match_spec_record(
    norm_code: str,
    description_upper: str,
    prefix: str,
    keywords: Sequence[str],
) -> tuple[bool, bool]:
    """Return (matched_by_prefix, matched_by_keyword)."""
    norm_prefix = normalize_pcces_code(prefix)
    by_prefix = bool(norm_code and norm_prefix and norm_code.startswith(norm_prefix))
    by_keyword = any(
        kw.strip() and kw.strip().upper() in description_upper for kw in keywords
    )
    return by_prefix, by_keyword


def _resolve_match_method(by_prefix: bool, by_keyword: bool) -> str:
    if by_prefix and by_keyword:
        return "both"
    if by_prefix:
        return "pcces_prefix"
    return "keyword"


class BoqMatcher:
    """Dual-engine matcher combining PCCES code prefixes and Chinese engineering keywords."""

    def __init__(
        self,
        material_specs: Sequence[StdMaterialSpec],
        construction_specs: Sequence[StdConstructionSpec],
        mep_test_specs: Sequence[StdMepTestSpec],
    ) -> None:
        self.material_specs = list(material_specs)
        self.construction_specs = list(construction_specs)
        self.mep_test_specs = list(mep_test_specs)

    @classmethod
    def from_session(cls, db: Session) -> BoqMatcher:
        return cls(
            material_specs=db.query(StdMaterialSpec).all(),
            construction_specs=db.query(StdConstructionSpec).all(),
            mep_test_specs=db.query(StdMepTestSpec).all(),
        )

    def match_items(self, items: Sequence[BoqItemInput]) -> BoqMatchSummary:
        """Match BOQ items against Material, Construction, and MEP test libraries."""
        detected_mep, mep_triggers = detect_mep_equipment(items)

        hits: list[BoqMatchHit] = []
        unmatched: list[BoqItemInput] = []

        selected_materials: dict[int, StdMaterialSpec] = {}
        selected_constructions: dict[int, StdConstructionSpec] = {}
        selected_mep_tests: dict[int, StdMepTestSpec] = {}

        # Pre-group construction specs by work_item_name so matching a work item pulls all phases
        work_item_groups: dict[str, list[StdConstructionSpec]] = {}
        for spec in self.construction_specs:
            work_item_groups.setdefault(spec.work_item_name, []).append(spec)

        mep_category_groups: dict[str, list[StdMepTestSpec]] = {}
        for spec in self.mep_test_specs:
            mep_category_groups.setdefault(spec.equipment_category, []).append(spec)

        for item in items:
            norm_code = normalize_pcces_code(item.pcces_code)
            desc_upper = (item.description or "").upper()
            item_is_mep = is_mep_equipment_item(item)

            any_prefix = False
            any_keyword = False
            matched_mat_names: list[str] = []
            matched_work_names: list[str] = []
            matched_mep_cats: list[str] = []

            # 1. Material specs
            for idx, m_spec in enumerate(self.material_specs):
                bp, bk = _match_spec_record(
                    norm_code, desc_upper, m_spec.pcces_code_prefix, m_spec.keywords_json
                )
                if bp or bk:
                    any_prefix = any_prefix or bp
                    any_keyword = any_keyword or bk
                    key = m_spec.id if m_spec.id is not None else idx
                    selected_materials[key] = m_spec
                    if m_spec.material_name not in matched_mat_names:
                        matched_mat_names.append(m_spec.material_name)

            # 2. Construction specs (group-level match pulls entire 施工前/中/後 spec set)
            for work_name, group_specs in work_item_groups.items():
                rep = group_specs[0]
                all_keywords = set(rep.keywords_json or [])
                all_keywords.add(work_name)
                bp, bk = _match_spec_record(
                    norm_code, desc_upper, rep.pcces_code_prefix, list(all_keywords)
                )
                if bp or bk:
                    any_prefix = any_prefix or bp
                    any_keyword = any_keyword or bk
                    matched_work_names.append(work_name)
                    for idx, c_spec in enumerate(group_specs):
                        key = c_spec.id if c_spec.id is not None else hash((work_name, idx))
                        selected_constructions[key] = c_spec

            # 3. MEP test specs (group-level match pulls 單機/系統/整體 stages)
            for cat_name, group_specs in mep_category_groups.items():
                rep = group_specs[0]
                all_keywords = set(rep.keywords_json or [])
                all_keywords.add(cat_name)
                bp, bk = _match_spec_record(
                    norm_code, desc_upper, rep.pcces_code_prefix, list(all_keywords)
                )
                if bp or bk:
                    any_prefix = any_prefix or bp
                    any_keyword = any_keyword or bk
                    matched_mep_cats.append(cat_name)
                    for idx, t_spec in enumerate(group_specs):
                        key = t_spec.id if t_spec.id is not None else hash((cat_name, idx))
                        selected_mep_tests[key] = t_spec

            if matched_mat_names or matched_work_names or matched_mep_cats:
                hits.append(
                    BoqMatchHit(
                        item_no=item.item_no,
                        pcces_code=item.pcces_code,
                        description=item.description,
                        match_method=_resolve_match_method(any_prefix, any_keyword),
                        matched_material_names=matched_mat_names,
                        matched_work_item_names=matched_work_names,
                        matched_mep_categories=matched_mep_cats,
                        is_mep_equipment=item_is_mep,
                    )
                )
            else:
                unmatched.append(item)

        return BoqMatchSummary(
            total_items=len(items),
            matched_count=len(hits),
            unmatched_count=len(unmatched),
            detected_mep_equipment=detected_mep or bool(selected_mep_tests),
            mep_trigger_items=mep_triggers,
            hits=hits,
            unmatched_items=unmatched,
            material_specs=[
                StdMaterialSpecSchema.model_validate(m) for m in selected_materials.values()
            ],
            construction_specs=[
                StdConstructionSpecSchema.model_validate(c)
                for c in selected_constructions.values()
            ],
            mep_test_specs=[
                StdMepTestSpecSchema.model_validate(t) for t in selected_mep_tests.values()
            ],
        )
