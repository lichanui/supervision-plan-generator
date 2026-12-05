"""FastAPI application entrypoint mounting the Supervision Plan Generator module."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import Base, SessionLocal, engine
from app.modules.plan_generator import models as _models  # noqa: F401
from app.modules.plan_generator.router import router as plan_generator_router
from app.modules.plan_generator.seed_loader import seed_database


def create_app() -> FastAPI:
    app = FastAPI(
        title="公共工程監造計畫書生成系統 API",
        version="1.0.0",
        description="依據工程會《監造計畫製作綱要（101.12版ODF）》與品管要點建置之自動化監造計畫書模組",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db, clear_existing=False)
    app.include_router(plan_generator_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "supervision-plan-generator"}

    return app


app = create_app()
