"""Gestion des membres du staff et de leurs affectations (ADMIN)."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.core.errors import AppError
from app.models.sport import StaffMember, StaffProfile, StaffStatus, Team, staff_team_assignments
from app.models.user import UserRole
from app.permissions.scopes import PROFILE_CAPABILITIES
from app.schemas.sport import StaffCreate, StaffRead, StaffUpdate
from app.services.activity import record_activity
from app.services.sport import ensure_linkable_user, staff_read, user_emails

router = APIRouter(prefix="/staff", tags=["Staff"])


def _teams(db, team_ids: list[UUID]) -> list[Team]:
    if not team_ids:
        return []
    teams = list(db.scalars(select(Team).where(Team.id.in_(set(team_ids)))))
    if len(teams) != len(set(team_ids)):
        raise AppError(422, "validation_error", "Une ou plusieurs equipes sont introuvables")
    return teams


def _read(db, member: StaffMember) -> StaffRead:
    return staff_read(member, user_emails(db, [member.user_id]).get(member.user_id))


@router.get("", response_model=list[StaffRead], summary="Lister les membres du staff")
def list_staff(
    _: AdminUser,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    profile: StaffProfile | None = None,
    status: StaffStatus | None = None,
    team_id: UUID | None = None,
) -> list[StaffRead]:
    statement = select(StaffMember).options(selectinload(StaffMember.teams))
    if search:
        term = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(StaffMember.first_name).like(term),
                func.lower(StaffMember.last_name).like(term),
                func.lower(func.coalesce(StaffMember.email, "")).like(term),
            )
        )
    if profile:
        statement = statement.where(StaffMember.profile == profile)
    if status:
        statement = statement.where(StaffMember.status == status)
    if team_id:
        statement = statement.where(
            StaffMember.id.in_(
                select(staff_team_assignments.c.staff_id).where(staff_team_assignments.c.team_id == team_id)
            )
        )
    members = list(db.scalars(statement.order_by(StaffMember.last_name, StaffMember.first_name)).all())
    emails = user_emails(db, [member.user_id for member in members])
    return [staff_read(member, emails.get(member.user_id)) for member in members]


@router.get("/capabilities", summary="Permissions metier par profil de staff")
def staff_capabilities(_: AdminUser) -> dict[str, list[str]]:
    return {profile.value: sorted(caps) for profile, caps in PROFILE_CAPABILITIES.items()}


@router.get("/{staff_id}", response_model=StaffRead, summary="Consulter une fiche staff")
def read_staff(staff_id: UUID, _: AdminUser, db: DbSession) -> StaffRead:
    return _read(db, get_or_404(db, StaffMember, staff_id, "Membre du staff"))


@router.post("", response_model=StaffRead, status_code=201, summary="Ajouter un membre du staff")
def create_staff(payload: StaffCreate, admin: AdminUser, db: DbSession) -> StaffRead:
    ensure_linkable_user(db, payload.user_id, UserRole.STAFF)
    data = payload.model_dump(exclude={"team_ids"})
    member = StaffMember(**data)
    member.teams = _teams(db, payload.team_ids)
    db.add(member)
    db.flush()
    record_activity(
        db, admin, "created", "staff", member.id, f"Staff ajoute : {member.first_name} {member.last_name}"
    )
    db.commit()
    db.refresh(member)
    return _read(db, member)


@router.patch("/{staff_id}", response_model=StaffRead, summary="Modifier, affecter ou archiver")
def update_staff(staff_id: UUID, payload: StaffUpdate, admin: AdminUser, db: DbSession) -> StaffRead:
    member = get_or_404(db, StaffMember, staff_id, "Membre du staff")
    data = payload.model_dump(exclude_unset=True)
    for required in ("first_name", "last_name", "profile", "status"):
        if required in data and data[required] is None:
            raise AppError(422, "validation_error", f"Le champ {required} est obligatoire")
    if "user_id" in data:
        ensure_linkable_user(db, data["user_id"], UserRole.STAFF, current_owner=member.id)
    if "team_ids" in data:
        member.teams = _teams(db, data.pop("team_ids") or [])
    previous_status = member.status
    for field, value in data.items():
        setattr(member, field, value)
    if member.status == StaffStatus.ARCHIVED:
        member.teams = []  # un profil archive ne conserve aucune affectation
    name = f"{member.first_name} {member.last_name}"
    if previous_status != member.status:
        labels = {"archived": "archive", "inactive": "desactive", "active": "reactive"}
        record_activity(db, admin, member.status.value, "staff", member.id, f"Staff {labels[member.status.value]} : {name}")
    else:
        record_activity(db, admin, "updated", "staff", member.id, f"Staff modifie : {name}")
    db.commit()
    db.refresh(member)
    return _read(db, member)
