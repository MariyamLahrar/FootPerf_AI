"""Tableaux de bord a acces restreint."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User, UserRole
from app.permissions.dependencies import require_roles
from app.schemas.dashboard import DashboardSummary

router = APIRouter(prefix="/dashboard", tags=["Tableaux de bord"])


@router.get("/admin", response_model=DashboardSummary, summary="Synthese globale ADMIN")
def admin_dashboard(
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    role_rows = db.execute(
        select(User.role, func.count(User.id)).group_by(User.role)
    ).all()
    role_counts = {role.value: count for role, count in role_rows}
    return DashboardSummary(
        role=UserRole.ADMIN,
        kpis={
            "total_users": sum(role_counts.values()),
            "admins": role_counts.get(UserRole.ADMIN.value, 0),
            "staff": role_counts.get(UserRole.STAFF.value, 0),
            "players": role_counts.get(UserRole.PLAYER.value, 0),
            "active_users": db.scalar(
                select(func.count(User.id)).where(User.is_active.is_(True))
            ) or 0,
        },
        recent_users=list(
            db.scalars(select(User).order_by(User.created_at.desc()).limit(5)).all()
        ),
    )


@router.get("/staff", response_model=DashboardSummary, summary="Synthese STAFF")
def staff_dashboard(
    _: Annotated[User, Depends(require_roles(UserRole.STAFF))],
) -> DashboardSummary:
    return DashboardSummary(
        role=UserRole.STAFF,
        kpis={},
        empty_message="Les données des équipes et des joueurs apparaîtront ici une fois les modules alimentés.",
    )


@router.get("/player", response_model=DashboardSummary, summary="Synthese PLAYER")
def player_dashboard(
    _: Annotated[User, Depends(require_roles(UserRole.PLAYER))],
) -> DashboardSummary:
    return DashboardSummary(
        role=UserRole.PLAYER,
        kpis={},
        empty_message="Vos statistiques et recommandations apparaîtront ici une fois vos données disponibles.",
    )
