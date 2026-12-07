"""Gestion des comptes : lecture reservee a l'ADMIN."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User, UserRole
from app.permissions.dependencies import require_roles
from app.schemas.auth import UserRead

router = APIRouter(prefix="/users", tags=["Utilisateurs"])


@router.get("", response_model=list[UserRead], summary="Lister les comptes (ADMIN)")
def list_users(
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    role: Annotated[UserRole | None, Query(description="Filtrer par role")] = None,
) -> list[User]:
    statement = select(User).order_by(User.created_at.desc(), User.email)
    if role is not None:
        statement = statement.where(User.role == role)
    return list(db.scalars(statement).all())
