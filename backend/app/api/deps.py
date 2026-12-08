"""Alias de dependances FastAPI reutilises par les routes."""
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.core.database import Base, get_db
from app.core.errors import AppError
from app.models.user import User, UserRole
from app.permissions.dependencies import require_roles

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


def get_or_404[M: Base](db: Session, model: type[M], object_id: UUID, label: str) -> M:
    instance = db.get(model, object_id)
    if instance is None:
        raise AppError(404, "not_found", f"{label} introuvable")
    return instance
