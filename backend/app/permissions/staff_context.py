"""Contexte d'autorisation de l'espace STAFF, resolu a chaque requete cote serveur.

Il reunit l'identite (jeton), le role STAFF, le profil interne actif, ses capacites (matrice
``PROFILE_CAPABILITIES``) et ses equipes affectees. Toutes les routes ``/api/staff-space``
passent par ce contexte : aucune decision d'acces n'est prise cote navigateur.
"""
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.models.sport import Match, Player, StaffMember, TrainingSession
from app.models.user import User, UserRole
from app.permissions.dependencies import require_roles
from app.permissions.scopes import PROFILE_CAPABILITIES, Capability, assigned_team_ids, staff_profile_of


@dataclass(frozen=True)
class StaffContext:
    user: User
    member: StaffMember
    capabilities: frozenset[Capability]
    team_ids: frozenset[UUID]

    def can(self, capability: Capability) -> bool:
        return capability in self.capabilities

    def require(self, capability: Capability) -> None:
        if capability not in self.capabilities:
            raise AppError(403, "forbidden", "Votre profil ne permet pas cette action")

    def require_team(self, team_id: UUID | None, capability: Capability = Capability.VIEW_TEAM) -> None:
        self.require(capability)
        if team_id is None or team_id not in self.team_ids:
            raise AppError(403, "forbidden", "Vous n'etes pas affecte a cette equipe")

    def teams_filter(self, team_id: UUID | None) -> frozenset[UUID]:
        """Equipes a interroger : toutes les equipes affectees, ou une seule apres controle."""
        if team_id is None:
            return self.team_ids
        self.require_team(team_id)
        return frozenset({team_id})

    def player(self, db: Session, player_id: UUID, capability: Capability = Capability.VIEW_TEAM) -> Player:
        """Joueur d'une equipe affectee ; 404 s'il n'existe pas, 403 s'il est hors perimetre."""
        player = db.get(Player, player_id)
        if player is None:
            raise AppError(404, "not_found", "Joueur introuvable")
        self.require_team(player.team_id, capability)
        return player

    def match(self, db: Session, match_id: UUID, capability: Capability = Capability.VIEW_TEAM) -> Match:
        match = db.get(Match, match_id)
        if match is None or match.archived_at is not None:
            raise AppError(404, "not_found", "Match introuvable")
        self.require_team(match.team_id, capability)
        return match

    def training(self, db: Session, session_id: UUID, capability: Capability = Capability.VIEW_TEAM) -> TrainingSession:
        session = db.get(TrainingSession, session_id)
        if session is None or session.archived_at is not None:
            raise AppError(404, "not_found", "Seance introuvable")
        self.require_team(session.team_id, capability)
        return session


def get_staff_context(
    user: Annotated[User, Depends(require_roles(UserRole.STAFF))],
    db: Annotated[Session, Depends(get_db)],
) -> StaffContext:
    member = staff_profile_of(db, user)
    if member is None:
        raise AppError(
            403, "staff_profile_missing",
            "Votre compte n'est relie a aucun profil staff actif. Contactez l'administrateur.",
        )
    return StaffContext(
        user=user,
        member=member,
        capabilities=PROFILE_CAPABILITIES[member.profile],
        team_ids=frozenset(assigned_team_ids(db, member)),
    )


Staff = Annotated[StaffContext, Depends(get_staff_context)]
