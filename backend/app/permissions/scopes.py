"""Permissions metier du staff, preparees pour les futures interfaces STAFF.

Regles :
- l'ADMIN dispose d'un acces global (sauf aux dossiers medicaux detailles) ;
- un membre du staff n'accede qu'aux equipes auxquelles il est affecte ;
- ses actions dependent de son profil interne (entraineur, preparateur, analyste, medical).
"""
from enum import StrEnum
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.sport import StaffMember, StaffProfile, StaffStatus, staff_team_assignments
from app.models.user import User, UserRole


class Capability(StrEnum):
    VIEW_TEAM = "view_team"
    VIEW_PERFORMANCE = "view_performance"
    MANAGE_LINEUP = "manage_lineup"
    EDIT_MATCH_STATS = "edit_match_stats"
    MANAGE_TRAINING = "manage_training"
    EDIT_PHYSICAL_DATA = "edit_physical_data"
    VIEW_AVAILABILITY = "view_availability"
    MANAGE_AVAILABILITY = "manage_availability"
    VIEW_MEDICAL = "view_medical"
    EDIT_MEDICAL = "edit_medical"
    VIEW_REPORTS = "view_reports"


_COMMON = {Capability.VIEW_TEAM, Capability.VIEW_AVAILABILITY, Capability.VIEW_REPORTS}

PROFILE_CAPABILITIES: dict[StaffProfile, frozenset[Capability]] = {
    StaffProfile.COACH: frozenset(
        _COMMON
        | {
            Capability.VIEW_PERFORMANCE,
            Capability.MANAGE_LINEUP,
            Capability.EDIT_MATCH_STATS,
            Capability.MANAGE_TRAINING,
            Capability.MANAGE_AVAILABILITY,
        }
    ),
    StaffProfile.PHYSICAL_TRAINER: frozenset(
        _COMMON | {Capability.VIEW_PERFORMANCE, Capability.MANAGE_TRAINING, Capability.EDIT_PHYSICAL_DATA}
    ),
    StaffProfile.PERFORMANCE_ANALYST: frozenset(
        _COMMON | {Capability.VIEW_PERFORMANCE, Capability.EDIT_MATCH_STATS}
    ),
    StaffProfile.MEDICAL: frozenset(
        _COMMON | {Capability.MANAGE_AVAILABILITY, Capability.VIEW_MEDICAL, Capability.EDIT_MEDICAL}
    ),
}

# Capacites de l'ADMIN : tout, sauf l'acces aux dossiers medicaux detailles.
ADMIN_CAPABILITIES = frozenset(set(Capability) - {Capability.VIEW_MEDICAL, Capability.EDIT_MEDICAL})


def staff_profile_of(db: Session, user: User) -> StaffMember | None:
    if user.role != UserRole.STAFF:
        return None
    return db.scalar(
        select(StaffMember).where(StaffMember.user_id == user.id, StaffMember.status == StaffStatus.ACTIVE)
    )


def capabilities_of(db: Session, user: User) -> frozenset[Capability]:
    if user.role == UserRole.ADMIN:
        return ADMIN_CAPABILITIES
    member = staff_profile_of(db, user)
    return PROFILE_CAPABILITIES[member.profile] if member else frozenset()


def accessible_team_ids(db: Session, user: User) -> set[UUID] | None:
    """None = toutes les equipes (ADMIN) ; sinon l'ensemble des equipes affectees."""
    if user.role == UserRole.ADMIN:
        return None
    member = staff_profile_of(db, user)
    if member is None:
        return set()
    return set(
        db.scalars(
            select(staff_team_assignments.c.team_id).where(staff_team_assignments.c.staff_id == member.id)
        )
    )


def require_team_capability(db: Session, user: User, team_id: UUID, capability: Capability) -> None:
    """Leve 403 si l'utilisateur ne peut pas effectuer l'action sur cette equipe."""
    if capability not in capabilities_of(db, user):
        raise AppError(403, "forbidden", "Votre profil ne permet pas cette action")
    teams = accessible_team_ids(db, user)
    if teams is not None and team_id not in teams:
        raise AppError(403, "forbidden", "Vous n'etes pas affecte a cette equipe")
