"""RBAC role definitions and FastAPI permission guards aligned with the Supervision System."""

from __future__ import annotations

from enum import StrEnum

from fastapi import Header, HTTPException, status


class UserRole(StrEnum):
    ADMIN = "admin"
    SUPERVISION_MANAGER = "supervision_manager"
    SITE_SUPERVISOR = "site_supervisor"
    CONTRACTOR = "contractor"
    OWNER = "owner"


# Plan generation, editing, QA validation, revision
PLAN_EDIT_ROLES: frozenset[UserRole] = frozenset(
    {UserRole.ADMIN, UserRole.SUPERVISION_MANAGER, UserRole.SITE_SUPERVISOR}
)

# Plan final approval & sync to the 3 control registers
PLAN_APPROVE_ROLES: frozenset[UserRole] = frozenset(
    {UserRole.ADMIN, UserRole.SUPERVISION_MANAGER, UserRole.OWNER}
)

# Read-only access (includes owner for review/download; contractor excluded from supervision plan editing)
PLAN_VIEW_ROLES: frozenset[UserRole] = frozenset(
    {UserRole.ADMIN, UserRole.SUPERVISION_MANAGER, UserRole.SITE_SUPERVISOR, UserRole.OWNER}
)


def parse_user_role(x_user_role: str | None = Header(default=UserRole.SITE_SUPERVISOR)) -> UserRole:
    """Resolve caller role from request header (integrates with host auth middleware)."""
    raw = (x_user_role or UserRole.SITE_SUPERVISOR).strip().lower()
    try:
        return UserRole(raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"無效的使用者角色：{x_user_role}",
        ) from exc


def require_plan_edit_role(role: UserRole) -> UserRole:
    if role not in PLAN_EDIT_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="僅限監造主管、現場監造或系統管理員執行計畫書編修與檢核。",
        )
    return role


def require_plan_approve_role(role: UserRole) -> UserRole:
    if role not in PLAN_APPROVE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="僅限監造主管、業主或系統管理員執行計畫書核定定版。",
        )
    return role


def require_plan_view_role(role: UserRole) -> UserRole:
    if role not in PLAN_VIEW_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="承商無權存取或檢視監造計畫書編撰模組。",
        )
    return role
