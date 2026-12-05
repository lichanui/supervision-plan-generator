"""Loader for initial high-frequency public works standard specs (建築／土木／水電機電)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.modules.plan_generator.models import (
    StdConstructionSpec,
    StdMaterialSpec,
    StdMepTestSpec,
)
from app.modules.plan_generator.schemas import (
    StdConstructionSpecSchema,
    StdMaterialSpecSchema,
    StdMepTestSpecSchema,
)

DEFAULT_SEED_PATH = Path(__file__).resolve().parent / "templates" / "seed_standards.json"


def load_seed_json(seed_path: Path | None = None) -> dict[str, Any]:
    path = seed_path or DEFAULT_SEED_PATH
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_database(
    db: Session,
    seed_path: Path | None = None,
    clear_existing: bool = False,
) -> dict[str, int]:
    """Load validated seed standards into std_material_specs, std_construction_specs, std_mep_test_specs."""
    payload = load_seed_json(seed_path)

    if clear_existing:
        db.query(StdMaterialSpec).delete()
        db.query(StdConstructionSpec).delete()
        db.query(StdMepTestSpec).delete()
        db.flush()

    mat_count = 0
    if clear_existing or db.query(StdMaterialSpec).count() == 0:
        for raw in payload.get("material_specs", []):
            validated = StdMaterialSpecSchema.model_validate(raw)
            db.add(StdMaterialSpec(**validated.model_dump(exclude={"id"})))
            mat_count += 1

    const_count = 0
    if clear_existing or db.query(StdConstructionSpec).count() == 0:
        for raw in payload.get("construction_specs", []):
            validated = StdConstructionSpecSchema.model_validate(raw)
            db.add(StdConstructionSpec(**validated.model_dump(exclude={"id"})))
            const_count += 1

    mep_count = 0
    if clear_existing or db.query(StdMepTestSpec).count() == 0:
        for raw in payload.get("mep_test_specs", []):
            validated = StdMepTestSpecSchema.model_validate(raw)
            db.add(StdMepTestSpec(**validated.model_dump(exclude={"id"})))
            mep_count += 1

    db.commit()
    return {
        "material_specs": mat_count,
        "construction_specs": const_count,
        "mep_test_specs": mep_count,
    }
