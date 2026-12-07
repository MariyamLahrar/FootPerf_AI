"""Dependances FastAPI pour l'identite et l'etat du compte."""
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import get_access_token_subject
from app.core.database import get_db
from app.core.errors import AppError
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None:
        raise AppError(401, "unauthorized", "Jeton Bearer requis")
    subject = get_access_token_subject(credentials.credentials)
    try:
        user_id = UUID(subject)
    except ValueError as exc:
        raise AppError(401, "unauthorized", "Jeton invalide ou expire") from exc

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise AppError(401, "unauthorized", "Compte invalide ou desactive")
    return user
