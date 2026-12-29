"""Gestion des comptes : reservee a l'ADMIN."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.auth.security import generate_temporary_password, hash_password
from app.core.errors import AppError
from app.models.sport import Player, StaffMember, StaffProfile
from app.models.user import User, UserRole
from app.permissions.scopes import PROFILE_LABELS
from app.schemas.auth import (
    PasswordReset,
    UserCreate,
    UserCreated,
    UserDetail,
    UserRead,
    UserUpdate,
)
from app.schemas.common import Page
from app.services.activity import record_activity
from app.services.sessions import revoke_all_sessions

router = APIRouter(prefix="/users", tags=["Utilisateurs"])


def _label(user: User) -> str:
    name = " ".join(part for part in (user.first_name, user.last_name) if part)
    return f"{name} ({user.email})" if name else user.email


def _other_active_admins(db, user_id: UUID) -> int:
    return db.scalar(
        select(func.count(User.id)).where(
            User.role == UserRole.ADMIN, User.is_active.is_(True), User.id != user_id
        )
    ) or 0


def _with_staff(db, users: list[User]) -> list[UserRead]:
    """Ajoute le sous-role STAFF (entraineur, preparateur, analyste, medical) et les equipes affectees."""
    ids = [u.id for u in users if u.role == UserRole.STAFF]
    members = {m.user_id: m for m in db.scalars(
        select(StaffMember).options(selectinload(StaffMember.teams)).where(StaffMember.user_id.in_(ids)))} if ids else {}
    out = []
    for user in users:
        read = UserRead.model_validate(user)
        member = members.get(user.id)
        if member is not None:
            read.staff_profile = member.profile.value
            read.staff_profile_label = PROFILE_LABELS[StaffProfile(member.profile)]
            read.staff_member_id = member.id
            read.staff_teams = sorted(t.name for t in member.teams)
        out.append(read)
    return out


@router.get("", response_model=Page[UserRead], summary="Lister les comptes")
def list_users(
    _: AdminUser,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    role: UserRole | None = None,
    status: Literal["active", "inactive"] | None = None,
    unlinked: Annotated[bool, Query(description="Uniquement les comptes sans profil sportif")] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> Page[UserRead]:
    statement = select(User)
    if search:
        term = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(User.email).like(term),
                func.lower(func.coalesce(User.first_name, "")).like(term),
                func.lower(func.coalesce(User.last_name, "")).like(term),
            )
        )
    if role is not None:
        statement = statement.where(User.role == role)
    if status is not None:
        statement = statement.where(User.is_active.is_(status == "active"))
    if unlinked:
        statement = statement.where(
            User.id.not_in(select(StaffMember.user_id).where(StaffMember.user_id.is_not(None))),
            User.id.not_in(select(Player.user_id).where(Player.user_id.is_not(None))),
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    items = db.scalars(
        statement.order_by(User.created_at.desc(), User.email)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(items=_with_staff(db, list(items)), total=total, page=page, page_size=page_size)


@router.get("/{user_id}", response_model=UserDetail, summary="Consulter un compte")
def read_user(user_id: UUID, _: AdminUser, db: DbSession) -> UserDetail:
    user = get_or_404(db, User, user_id, "Compte")
    detail = UserDetail.model_validate(user)
    detail = detail.model_copy(update=_with_staff(db, [user])[0].model_dump(include={"staff_profile", "staff_profile_label",
                                                                                      "staff_member_id", "staff_teams"}))
    staff = db.scalar(select(StaffMember).where(StaffMember.user_id == user.id))
    player = db.scalar(select(Player).where(Player.user_id == user.id))
    profile = staff or player
    if profile is not None:
        detail.linked_profile = "staff" if staff else "player"
        detail.linked_profile_id = profile.id
        detail.linked_profile_name = f"{profile.first_name} {profile.last_name}"
    return detail


@router.post("", response_model=UserCreated, status_code=201, summary="Creer un compte")
def create_user(payload: UserCreate, admin: AdminUser, db: DbSession) -> UserCreated:
    if db.scalar(select(func.count(User.id)).where(User.email == str(payload.email))):
        raise AppError(409, "conflict", "Un compte existe deja pour cette adresse e-mail")
    temporary_password = generate_temporary_password()
    user = User(
        email=str(payload.email),
        first_name=payload.first_name,
        last_name=payload.last_name,
        role=payload.role,
        hashed_password=hash_password(temporary_password),
        must_change_password=True,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_activity(db, admin, "created", "user", user.id, f"Compte cree : {_label(user)}")
    db.commit()
    db.refresh(user)
    return UserCreated(user=UserRead.model_validate(user), temporary_password=temporary_password)


@router.patch("/{user_id}", response_model=UserRead, summary="Modifier un compte")
def update_user(user_id: UUID, payload: UserUpdate, admin: AdminUser, db: DbSession) -> User:
    user = get_or_404(db, User, user_id, "Compte")
    data = payload.model_dump(exclude_unset=True)

    for required in ("email", "role", "is_active"):
        if required in data and data[required] is None:
            raise AppError(422, "validation_error", f"Le champ {required} ne peut pas etre vide")

    loses_admin = (
        user.role == UserRole.ADMIN
        and user.is_active
        and (data.get("role", user.role) != UserRole.ADMIN or data.get("is_active", True) is False)
    )
    if loses_admin:
        if user.id == admin.id:
            raise AppError(
                409, "conflict", "Vous ne pouvez pas retirer vos propres droits d'administration"
            )
        if _other_active_admins(db, user.id) == 0:
            raise AppError(
                409, "last_admin", "Impossible : ce compte est le dernier administrateur actif"
            )

    if "email" in data and data["email"] != user.email:
        if db.scalar(select(func.count(User.id)).where(User.email == data["email"])):
            raise AppError(409, "conflict", "Cette adresse e-mail est deja utilisee")

    if "role" in data and data["role"] != user.role:
        linked = db.scalar(select(StaffMember.id).where(StaffMember.user_id == user.id)) or db.scalar(
            select(Player.id).where(Player.user_id == user.id)
        )
        if linked is not None:
            raise AppError(
                409,
                "conflict",
                "Ce compte est associe a un profil sportif : dissociez-le avant de changer son role",
            )

    was_active = user.is_active
    for field, value in data.items():
        setattr(user, field, value)
    if was_active and user.is_active is False:
        revoke_all_sessions(db, user.id)
        record_activity(db, admin, "deactivated", "user", user.id, f"Compte desactive : {_label(user)}")
    elif not was_active and user.is_active:
        record_activity(db, admin, "activated", "user", user.id, f"Compte reactive : {_label(user)}")
    else:
        record_activity(db, admin, "updated", "user", user.id, f"Compte modifie : {_label(user)}")
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/reset-password", response_model=PasswordReset, summary="Reinitialiser le mot de passe")
def reset_password(user_id: UUID, admin: AdminUser, db: DbSession) -> PasswordReset:
    user = get_or_404(db, User, user_id, "Compte")
    temporary_password = generate_temporary_password()
    user.hashed_password = hash_password(temporary_password)
    user.must_change_password = True
    revoke_all_sessions(db, user.id)
    record_activity(
        db, admin, "password_reset", "user", user.id, f"Mot de passe reinitialise : {_label(user)}"
    )
    db.commit()
    return PasswordReset(temporary_password=temporary_password)
