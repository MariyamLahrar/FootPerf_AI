"""Hachage des mots de passe, jetons d'acces JWT et refresh tokens opaques."""
import hashlib
import secrets
import string
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import AppError

PASSWORD_MIN_LENGTH = 10


def hash_password(password: str) -> str:
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        raise ValueError("Le mot de passe depasse la limite de 72 octets de bcrypt")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed_password: str) -> bool:
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        return False
    return bcrypt.checkpw(encoded, hashed_password.encode("ascii"))


def password_policy_error(password: str) -> str | None:
    """Retourne un message si le mot de passe ne respecte pas la politique, sinon None."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return f"Le mot de passe doit contenir au moins {PASSWORD_MIN_LENGTH} caracteres"
    if len(password.encode("utf-8")) > 72:
        return "Le mot de passe depasse la longueur maximale autorisee"
    if not any(char.isalpha() for char in password) or not any(char.isdigit() for char in password):
        return "Le mot de passe doit contenir au moins une lettre et un chiffre"
    return None


def generate_temporary_password() -> str:
    """Mot de passe aleatoire de 16 caracteres respectant la politique."""
    alphabet = string.ascii_letters + string.digits
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(16))
        if password_policy_error(candidate) is None:
            return candidate


def create_access_token(subject: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": subject, "type": "access", "iat": now, "exp": expires_at},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def get_access_token_subject(token: str) -> str:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.InvalidTokenError as exc:
        raise AppError(401, "unauthorized", "Jeton invalide ou expire") from exc

    subject = payload.get("sub")
    if payload.get("type") != "access" or not isinstance(subject, str) or not subject:
        raise AppError(401, "unauthorized", "Jeton invalide ou expire")
    return subject


def new_refresh_token() -> tuple[str, str]:
    """Retourne (jeton en clair pour le cookie, hash SHA-256 a stocker)."""
    token = secrets.token_urlsafe(48)
    return token, hash_refresh_token(token)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
