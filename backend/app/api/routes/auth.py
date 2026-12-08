"""Connexion, sessions (refresh token en cookie httpOnly), profil et mot de passe."""
from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.auth.security import create_access_token, hash_password, verify_password
from app.core.config import get_settings
from app.core.errors import AppError
from app.models.user import User
from app.schemas.auth import LoginRequest, PasswordChange, ProfileUpdate, TokenResponse, UserRead
from app.services.sessions import (
    REFRESH_COOKIE,
    clear_refresh_cookie,
    issue_refresh_token,
    revoke_all_sessions,
    revoke_refresh_token,
    rotate_refresh_token,
    set_refresh_cookie,
)

router = APIRouter(prefix="/auth", tags=["Authentification"])


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        expires_in=get_settings().access_token_expire_minutes * 60,
    )


@router.post("/login", response_model=TokenResponse, summary="Ouvrir une session")
def login(credentials: LoginRequest, request: Request, response: Response, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == str(credentials.email)))
    if user is None or not verify_password(credentials.password, user.hashed_password):
        raise AppError(401, "unauthorized", "Adresse e-mail ou mot de passe invalide")
    if not user.is_active:
        raise AppError(401, "unauthorized", "Compte invalide ou desactive")

    user.last_login_at = datetime.now(UTC)
    refresh_token = issue_refresh_token(db, user, request.headers.get("user-agent"))
    db.commit()
    set_refresh_cookie(response, refresh_token)
    return _token_response(user)


@router.post("/refresh", response_model=TokenResponse, summary="Renouveler le jeton d'acces")
def refresh(request: Request, response: Response, db: DbSession) -> TokenResponse:
    try:
        user, refresh_token = rotate_refresh_token(
            db, request.cookies.get(REFRESH_COOKIE), request.headers.get("user-agent")
        )
    except AppError:
        clear_refresh_cookie(response)
        raise
    db.commit()
    set_refresh_cookie(response, refresh_token)
    return _token_response(user)


@router.post("/logout", status_code=204, summary="Fermer la session courante")
def logout(request: Request, db: DbSession) -> Response:
    revoke_refresh_token(db, request.cookies.get(REFRESH_COOKIE))
    db.commit()
    response = Response(status_code=204)
    clear_refresh_cookie(response)
    return response


@router.post("/logout-all", status_code=204, summary="Fermer toutes les sessions")
def logout_all(user: CurrentUser, db: DbSession) -> Response:
    revoke_all_sessions(db, user.id)
    db.commit()
    response = Response(status_code=204)
    clear_refresh_cookie(response)
    return response


@router.get("/me", response_model=UserRead, summary="Utilisateur connecte")
def read_current_user(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserRead, summary="Modifier son profil")
def update_current_user(payload: ProfileUpdate, user: CurrentUser, db: DbSession) -> User:
    data = payload.model_dump(exclude_unset=True)
    if "email" in data:
        if data["email"] is None:
            raise AppError(422, "validation_error", "L'adresse e-mail est obligatoire")
        duplicate = db.scalar(
            select(func.count(User.id)).where(User.email == data["email"], User.id != user.id)
        )
        if duplicate:
            raise AppError(409, "conflict", "Cette adresse e-mail est deja utilisee")
    for field, value in data.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password", response_model=TokenResponse, summary="Modifier son mot de passe")
def change_password(
    payload: PasswordChange, request: Request, response: Response, user: CurrentUser, db: DbSession
) -> TokenResponse:
    if not verify_password(payload.current_password, user.hashed_password):
        raise AppError(400, "invalid_password", "Le mot de passe actuel est incorrect")
    if verify_password(payload.new_password, user.hashed_password):
        raise AppError(400, "invalid_password", "Le nouveau mot de passe doit etre different de l'actuel")
    user.hashed_password = hash_password(payload.new_password)
    user.must_change_password = False
    # Toutes les autres sessions sont fermees ; la session courante recoit un nouveau jeton.
    revoke_all_sessions(db, user.id)
    refresh_token = issue_refresh_token(db, user, request.headers.get("user-agent"))
    db.commit()
    set_refresh_cookie(response, refresh_token)
    return _token_response(user)
