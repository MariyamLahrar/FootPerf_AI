"""Permissions metier du staff : matrice centralisee des capacites par profil interne.

Regles :
- l'ADMIN dispose d'un acces global, sauf aux dossiers medicaux detailles et aux
  commentaires confidentiels des questionnaires ;
- un membre du staff n'accede qu'aux equipes (actives) auxquelles il est affecte ;
- ses actions dependent de son profil interne (entraineur, preparateur, analyste, medical) ;
- principe du moindre privilege : une capacite absente de la matrice est refusee.

La matrice est documentee dans docs/staff-permissions.md ; toute modification doit y etre
reportee (un test verifie leur coherence).
"""
from enum import StrEnum
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.sport import StaffMember, StaffProfile, StaffStatus, Team, TeamStatus, staff_team_assignments
from app.models.user import User, UserRole


class Capability(StrEnum):
    VIEW_TEAM = "view_team"  # equipes affectees, effectif, calendrier
    VIEW_PERFORMANCE = "view_performance"  # statistiques, performances, comparaisons
    MANAGE_MATCHES = "manage_matches"  # creer / modifier un match, saisir le score
    MANAGE_LINEUP = "manage_lineup"  # composition, titulaires, remplacants
    EDIT_MATCH_STATS = "edit_match_stats"  # statistiques individuelles et temps de jeu
    MANAGE_TRAINING = "manage_training"  # planifier, modifier, annuler une seance
    RECORD_ATTENDANCE = "record_attendance"  # presences, absences, minutes
    EDIT_PHYSICAL_DATA = "edit_physical_data"  # donnees GPS / cardio / RPE officiel, import CSV
    VIEW_LOAD = "view_load"  # charge d'entrainement, ACWR
    VIEW_WELLNESS = "view_wellness"  # questionnaires (scores), fatigue, recuperation
    VIEW_WELLNESS_COMMENTS = "view_wellness_comments"  # commentaires libres des questionnaires
    VIEW_AVAILABILITY = "view_availability"  # disponibilite partageable (sans detail medical)
    MANAGE_AVAILABILITY = "manage_availability"  # absences non medicales (suspension, ...)
    VIEW_MEDICAL = "view_medical"  # dossiers medicaux detailles
    EDIT_MEDICAL = "edit_medical"  # blessures, suivi, decisions de retour
    VIEW_REPORTS = "view_reports"  # rapports et exports (filtres par les autres capacites)


_COMMON = {Capability.VIEW_TEAM, Capability.VIEW_AVAILABILITY, Capability.VIEW_REPORTS}

PROFILE_CAPABILITIES: dict[StaffProfile, frozenset[Capability]] = {
    StaffProfile.COACH: frozenset(
        _COMMON
        | {
            Capability.VIEW_PERFORMANCE,
            Capability.MANAGE_MATCHES,
            Capability.MANAGE_LINEUP,
            Capability.EDIT_MATCH_STATS,
            Capability.MANAGE_TRAINING,
            Capability.RECORD_ATTENDANCE,
            Capability.VIEW_LOAD,
            Capability.VIEW_WELLNESS,
            Capability.MANAGE_AVAILABILITY,
        }
    ),
    StaffProfile.PHYSICAL_TRAINER: frozenset(
        _COMMON
        | {
            Capability.VIEW_PERFORMANCE,
            Capability.MANAGE_TRAINING,
            Capability.RECORD_ATTENDANCE,
            Capability.EDIT_PHYSICAL_DATA,
            Capability.VIEW_LOAD,
            Capability.VIEW_WELLNESS,
            Capability.VIEW_WELLNESS_COMMENTS,
        }
    ),
    StaffProfile.PERFORMANCE_ANALYST: frozenset(
        _COMMON | {Capability.VIEW_PERFORMANCE, Capability.EDIT_MATCH_STATS}
    ),
    StaffProfile.MEDICAL: frozenset(
        _COMMON
        | {
            Capability.VIEW_LOAD,
            Capability.VIEW_WELLNESS,
            Capability.VIEW_WELLNESS_COMMENTS,
            Capability.MANAGE_AVAILABILITY,
            Capability.VIEW_MEDICAL,
            Capability.EDIT_MEDICAL,
        }
    ),
}

PROFILE_LABELS: dict[StaffProfile, str] = {
    StaffProfile.COACH: "Entraîneur",
    StaffProfile.PHYSICAL_TRAINER: "Préparateur physique",
    StaffProfile.PERFORMANCE_ANALYST: "Analyste de performance",
    StaffProfile.MEDICAL: "Staff médical",
}

# Capacites de l'ADMIN sur les donnees INDIVIDUELLES : tout, sauf le detail medical, les commentaires confidentiels
# et les questionnaires de bien-etre (douleurs, fatigue, sommeil, stress), conformement a la matrice documentee
# (docs/staff-permissions.md : bien-etre ADMIN ✗). Refus par defaut : aucune source n'autorise cet acces.
ADMIN_CAPABILITIES = frozenset(
    set(Capability) - {Capability.VIEW_MEDICAL, Capability.EDIT_MEDICAL, Capability.VIEW_WELLNESS_COMMENTS, Capability.VIEW_WELLNESS}
)
# Uniquement pour des AGREGATS anonymes a l'echelle de la plateforme (comptages par niveau, sans nom ni equipe) :
# jamais pour une reponse portant sur un joueur.
ADMIN_AGGREGATE_CAPABILITIES = frozenset(ADMIN_CAPABILITIES | {Capability.VIEW_WELLNESS})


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


def assigned_team_ids(db: Session, member: StaffMember) -> set[UUID]:
    """Equipes actives affectees a un membre du staff (les equipes archivees sont exclues)."""
    return set(
        db.scalars(
            select(staff_team_assignments.c.team_id)
            .join(Team, Team.id == staff_team_assignments.c.team_id)
            .where(staff_team_assignments.c.staff_id == member.id, Team.status == TeamStatus.ACTIVE)
        )
    )


def accessible_team_ids(db: Session, user: User) -> set[UUID] | None:
    """None = toutes les equipes (ADMIN) ; sinon l'ensemble des equipes affectees."""
    if user.role == UserRole.ADMIN:
        return None
    member = staff_profile_of(db, user)
    if member is None:
        return set()
    return assigned_team_ids(db, member)


def require_team_capability(db: Session, user: User, team_id: UUID, capability: Capability) -> None:
    """Leve 403 si l'utilisateur ne peut pas effectuer l'action sur cette equipe."""
    if capability not in capabilities_of(db, user):
        raise AppError(403, "forbidden", "Votre profil ne permet pas cette action")
    teams = accessible_team_ids(db, user)
    if teams is not None and team_id not in teams:
        raise AppError(403, "forbidden", "Vous n'etes pas affecte a cette equipe")
