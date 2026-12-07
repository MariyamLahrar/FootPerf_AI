"""Routes de connexion et d'identite."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.security import create_access_token, verify_password
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserRead

router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post("/login", response_model=TokenResponse, summary="Ouvrir une session")
def login(
    credentials: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == str(credentials.email)))
    if user is None or not verify_password(credentials.password, user.hashed_password):
        raise AppError(401, "unauthorized", "Adresse e-mail ou mot de passe invalide")
    if not user.is_active:
        raise AppError(401, "unauthorized", "Compte invalide ou desactive")

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=UserRead, summary="Utilisateur connecte")
def read_current_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    return user
