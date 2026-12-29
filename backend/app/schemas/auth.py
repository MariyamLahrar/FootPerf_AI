"""Schemas d'authentification, de profil et de comptes utilisateurs."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, BeforeValidator, EmailStr, Field, field_validator

from app.auth.security import password_policy_error
from app.models.user import UserRole
from app.schemas.common import CleanStr


def _normalize_email(value: object) -> object:
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _check_new_password(value: str) -> str:
    error = password_policy_error(value)
    if error:
        raise ValueError(error)
    return value


NormalizedEmail = Annotated[EmailStr, BeforeValidator(_normalize_email)]
NewPassword = Annotated[str, Field(max_length=128), AfterValidator(_check_new_password)]


class LoginRequest(BaseModel):
    email: NormalizedEmail
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def enforce_bcrypt_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Le mot de passe depasse la longueur maximale autorisee")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserRead(BaseModel):
    id: UUID
    email: NormalizedEmail
    first_name: str | None = None
    last_name: str | None = None
    role: UserRole
    is_active: bool
    must_change_password: bool = False
    last_login_at: datetime | None = None
    created_at: datetime
    # Compte STAFF : sous-role interne et equipes affectees (lecture seule, renseignes par la route ADMIN)
    staff_profile: str | None = None
    staff_profile_label: str | None = None
    staff_member_id: UUID | None = None
    staff_teams: list[str] = []

    model_config = {"from_attributes": True}


class UserDetail(UserRead):
    updated_at: datetime
    linked_profile: str | None = None  # "staff" / "player" si un profil sportif est associe
    linked_profile_id: UUID | None = None
    linked_profile_name: str | None = None


class ProfileUpdate(BaseModel):
    first_name: CleanStr | None = Field(default=None, max_length=80)
    last_name: CleanStr | None = Field(default=None, max_length=80)
    email: NormalizedEmail | None = None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword


class UserCreate(BaseModel):
    email: NormalizedEmail
    first_name: CleanStr | None = Field(default=None, max_length=80)
    last_name: CleanStr | None = Field(default=None, max_length=80)
    role: UserRole


class UserUpdate(BaseModel):
    email: NormalizedEmail | None = None
    first_name: CleanStr | None = Field(default=None, max_length=80)
    last_name: CleanStr | None = Field(default=None, max_length=80)
    role: UserRole | None = None
    is_active: bool | None = None


class UserCreated(BaseModel):
    user: UserRead
    temporary_password: str


class PasswordReset(BaseModel):
    temporary_password: str
