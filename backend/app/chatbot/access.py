"""Identite et perimetre du Coach Assistant, resolus cote serveur a partir du jeton.

Aucune information d'autorisation ne vient du message ni de l'historique envoyes par le navigateur.

| Profil               | Capacites du chatbot                                                    | Perimetre            |
|----------------------|-------------------------------------------------------------------------|----------------------|
| PLAYER               | toutes ses propres donnees (sans dossier medical)                       | lui-meme             |
| COACH                | matrice PROFILE_CAPABILITIES (perf, charge, bien-etre)                  | equipes affectees    |
| PHYSICAL_TRAINER     | idem (commentaires des questionnaires jamais transmis au modele)        | equipes affectees    |
| PERFORMANCE_ANALYST  | performance uniquement                                                  | equipes affectees    |
| MEDICAL              | charge et bien-etre ; echeances de retour enregistrees (dates et statut | equipes affectees    |
|                      | seulement, via ``view_medical`` applicatif ; ni type, ni zone, ni notes)|                      |
| ADMIN                | agregats operationnels ; ni bien-etre (douleurs declarees), ni medical  | plateforme, sans nom |

Refus par defaut : l'ADMIN dispose de ``view_wellness`` dans l'application, mais aucun document du depot
ne justifie qu'un administrateur consulte les douleurs ou la fatigue declarees d'un joueur. Le chatbot
retire donc ces capacites a l'ADMIN (et ne lui fournit aucune donnee nominative).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.sport import Player, StaffProfile
from app.models.user import User, UserRole
from app.permissions.scopes import (
    ADMIN_CAPABILITIES,
    PROFILE_CAPABILITIES,
    PROFILE_LABELS,
    Capability,
    assigned_team_ids,
    staff_profile_of,
)
from app.permissions.staff_context import StaffContext
from app.services import player_space

# Capacites jamais utilisees par le chatbot, quel que soit le profil (pas de dossier medical, pas de
# commentaire libre, aucune ecriture).
NEVER = frozenset({
    Capability.VIEW_MEDICAL, Capability.EDIT_MEDICAL, Capability.VIEW_WELLNESS_COMMENTS,
    Capability.MANAGE_MATCHES, Capability.MANAGE_LINEUP, Capability.EDIT_MATCH_STATS, Capability.MANAGE_TRAINING,
    Capability.RECORD_ATTENDANCE, Capability.EDIT_PHYSICAL_DATA, Capability.MANAGE_AVAILABILITY,
})
# ADMIN : refus par defaut des donnees declaratives de bien-etre (douleurs, fatigue, sommeil) et de charge
# individuelle ; l'ADMIN obtient des agregats.
ADMIN_CHATBOT_CAPABILITIES = frozenset(ADMIN_CAPABILITIES - NEVER - {Capability.VIEW_WELLNESS, Capability.VIEW_LOAD})

ROLE_LABELS = {"player": "Joueur", "admin": "Administrateur"}


@dataclass(frozen=True)
class AssistantAccess:
    user: User
    role: str  # "player" | "staff" | "admin"
    profile: str  # "player", "coach", "physical_trainer", "performance_analyst", "medical", "admin"
    label: str
    capabilities: frozenset[Capability]
    player: Player | None = None  # PLAYER : le joueur connecte
    staff: StaffContext | None = None
    team_ids: frozenset = field(default_factory=frozenset)

    def can(self, *caps: Capability) -> bool:
        """Joueur : toutes ses donnees ; sinon toutes les capacites demandees doivent etre presentes."""
        return self.role == "player" or all(c in self.capabilities for c in caps)

    @property
    def ai_capabilities(self) -> frozenset[Capability] | None:
        """Capacites a transmettre aux modules IA (``None`` = le joueur sur ses propres donnees)."""
        return None if self.role == "player" else self.capabilities

    @property
    def visible_dimensions(self) -> frozenset[str] | None:
        return None if self.role == "player" else player_space.visible_dimensions(self.capabilities)


def resolve(db: Session, user: User) -> AssistantAccess:
    if user.role == UserRole.PLAYER:
        player = player_space.current_player(db, user)
        return AssistantAccess(user, "player", "player", ROLE_LABELS["player"], frozenset(), player=player)
    if user.role == UserRole.STAFF:
        member = staff_profile_of(db, user)
        if member is None:
            raise AppError(403, "staff_profile_missing", "Votre compte n'est relié à aucun profil staff actif.")
        caps = PROFILE_CAPABILITIES[member.profile]
        teams = frozenset(assigned_team_ids(db, member))
        ctx = StaffContext(user=user, member=member, capabilities=caps, team_ids=teams)
        return AssistantAccess(user, "staff", member.profile.value, PROFILE_LABELS[StaffProfile(member.profile)],
                               frozenset(caps - NEVER), staff=ctx, team_ids=teams)
    if user.role == UserRole.ADMIN:
        return AssistantAccess(user, "admin", "admin", ROLE_LABELS["admin"], ADMIN_CHATBOT_CAPABILITIES)
    raise AppError(403, "forbidden", "Rôle non pris en charge par le Coach Assistant")
