"""Sessions longues (refresh tokens) avec rotation et detection de reutilisation."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.security import hash_refresh_token, new_refresh_token
from app.core.config import get_settings
from app.core.errors import AppError
from app.models.user import RefreshToken, User

REFRESH_COOKIE = "footperf_refresh"
REFRESH_COOKIE_PATH = "/api/auth"


def _as_aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def issue_refresh_token(db: Session, user: User, user_agent: str | None) -> str:
    settings = get_settings()
    token, token_hash = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    return token


def rotate_refresh_token(db: Session, token: str | None, user_agent: str | None) -> tuple[User, str]:
    """Valide un refresh token, le revoque et en emet un nouveau."""
    if not token:
        raise AppError(401, "unauthorized", "Session expiree")
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(token)))
    if stored is None:
        raise AppError(401, "unauthorized", "Session expiree")
    if stored.revoked_at is not None:
        # Reutilisation d'un jeton deja consomme : vol probable, toutes les sessions sont fermees.
        revoke_all_sessions(db, stored.user_id)
        db.commit()
        raise AppError(401, "unauthorized", "Session expiree")
    if _as_aware(stored.expires_at) <= datetime.now(UTC):
        raise AppError(401, "unauthorized", "Session expiree")
    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise AppError(401, "unauthorized", "Compte invalide ou desactive")
    stored.revoked_at = datetime.now(UTC)
    return user, issue_refresh_token(db, user, user_agent)


def revoke_refresh_token(db: Session, token: str | None) -> None:
    if not token:
        return
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(token), RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def revoke_all_sessions(db: Session, user_id: UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH)
