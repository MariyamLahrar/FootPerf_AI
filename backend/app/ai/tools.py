"""Points d'entree IA securises, communs a l'API et au futur Coach Assistant (phase 13).

Chaque fonction recoit une identite **deja authentifiee** (utilisateur PLAYER, ``StaffContext`` ou ADMIN)
et resout elle-meme le perimetre : un joueur ne voit que lui, un membre du staff ses equipes affectees
et les modules couverts par son profil, l'ADMIN tout sauf le detail medical (non utilise par l'IA).
Aucune fonction n'accepte de SQL ni de filtre libre : le chatbot n'aura acces qu'a ces fonctions.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import recommendations, runtime, service
from app.core.errors import AppError
from app.models.sport import Player, RecordStatus
from app.models.user import User
from app.permissions.scopes import ADMIN_AGGREGATE_CAPABILITIES, ADMIN_CAPABILITIES, Capability
from app.permissions.staff_context import StaffContext
from app.services import player_space

SUMMARY_MODULES = ("profile", "vigilance", "fatigue")  # syntheses : pas d'estimation de performance par joueur
STATUS_NOTES = [
    "Modèles chargés à la demande puis conservés en mémoire ; variante complète de performance jamais chargée.",
    "Aucune probabilité de blessure : le modèle prédictif de blessure n'est pas validé.",
]


def _visible(capabilities: frozenset[Capability] | None) -> frozenset[str] | None:
    return None if capabilities is None else player_space.visible_dimensions(capabilities)


def _complete(db: Session, player: Player, capabilities: frozenset[Capability] | None, audience: str, role: str,
              computed_at: datetime | None = None, rules: list[dict] | None = None) -> dict:
    insights = service.player_insights(db, player, capabilities, computed_at)
    modules = insights["modules"]
    trend = []
    if "performance" in modules or "profile" in modules:  # dimensions de l'IPG : capacite view_performance
        trend = recommendations.ipg_trend(db, player, datetime.fromisoformat(insights["computed_at"]).date(), _visible(capabilities))
    insights["recommendations"] = recommendations.build(insights, trend, capabilities, audience, rules)
    insights["access"] = {"role": role, "modules": list(modules),
                          "hidden_modules": [m for m in service.MODULES if m not in modules]}
    return insights


def player_self(db: Session, user: User) -> dict:
    """PLAYER : ses propres resultats (joueur resolu depuis le jeton, jamais depuis la requete)."""
    player = player_space.current_player(db, user)
    return _complete(db, player, None, "player", "PLAYER", rules=player_space.recommendations(db, player))


def staff_player(db: Session, ctx: StaffContext, player_id: UUID) -> dict:
    """STAFF : joueur d'une equipe affectee (403 sinon), modules selon le profil interne."""
    player = ctx.player(db, player_id)
    if not service.allowed_modules(ctx.capabilities):
        raise AppError(403, "forbidden", "Votre profil ne donne accès à aucun module IA")
    return _complete(db, player, ctx.capabilities, "staff", f"STAFF/{ctx.member.profile.value}")


def admin_player(db: Session, player_id: UUID) -> dict:
    player = db.get(Player, player_id)
    if player is None:
        raise AppError(404, "not_found", "Joueur introuvable")
    return _complete(db, player, ADMIN_CAPABILITIES, "staff", "ADMIN")


def _row(insights: dict) -> dict:
    mods = insights["modules"]
    prof, fat, vig = mods.get("profile"), mods.get("fatigue"), mods.get("vigilance")
    return {"player": insights["player"],
            "profile": prof["data"].get("profile") if prof else None, "profile_status": prof["status"] if prof else None,
            "fatigue_level": fat["data"].get("level") if fat else None, "fatigue_status": fat["status"] if fat else None,
            "vigilance_level": vig["data"].get("level") if vig else None, "vigilance_status": vig["status"] if vig else None}


def team_overview(db: Session, ctx: StaffContext, team_id: UUID | None) -> dict:
    """STAFF : synthese par joueur des equipes affectees (profil, ecarts, vigilance selon le profil)."""
    teams = ctx.teams_filter(team_id)
    modules = [m for m in service.allowed_modules(ctx.capabilities) if m in SUMMARY_MODULES]
    if not modules:
        raise AppError(403, "forbidden", "Votre profil ne donne accès à aucun module IA de synthèse")
    players = list(db.scalars(select(Player).where(Player.team_id.in_(teams), Player.status == RecordStatus.ACTIVE)
                              .order_by(Player.last_name)))
    computed_at = service.now()
    rows = [_row(service.player_insights(db, player, ctx.capabilities, computed_at, only=SUMMARY_MODULES)) for player in players]
    return {"computed_at": computed_at.isoformat(timespec="seconds"), "modules": modules, "players": rows}


def ai_status() -> dict:
    return {**runtime.status(), "notes": STATUS_NOTES}


def admin_overview(db: Session) -> dict:
    """ADMIN : agregats operationnels (aucune liste nominative)."""
    computed_at = service.now()
    players = list(db.scalars(select(Player).where(Player.status == RecordStatus.ACTIVE)))
    profiles, fatigue_levels, vigilance_levels = Counter(), Counter(), Counter()
    profile_groups: dict[str, Counter] = {}
    statuses: dict[str, Counter] = {m: Counter() for m in ("profile", "fatigue", "vigilance")}
    for player in players:
        # agregats anonymes : seuls les comptages sortent de cette boucle (aucun nom, aucune equipe)
        mods = service.player_insights(db, player, ADMIN_AGGREGATE_CAPABILITIES, computed_at, only=SUMMARY_MODULES)["modules"]
        for name, module in mods.items():
            statuses[name][module["status"]] += 1
        if mods["profile"]["available"]:
            profiles[mods["profile"]["data"]["profile"]] += 1
            # groupe de postes du modele (DF / MD / FW) : le nom du profil decrit un style statistique dans ce groupe, pas un poste
            group = mods["profile"]["data"].get("role") or "?"
            profile_groups.setdefault(group, Counter())[mods["profile"]["data"]["profile"]] += 1
        if mods["fatigue"]["available"]:
            fatigue_levels[mods["fatigue"]["data"]["level"]] += 1
        if mods["vigilance"]["available"]:
            vigilance_levels[mods["vigilance"]["data"]["level"]] += 1
    return {"computed_at": computed_at.isoformat(timespec="seconds"), "status": ai_status(), "players_analysed": len(players),
            "profiles": dict(profiles), "profile_groups": {k: dict(v) for k, v in profile_groups.items()}, "statuses": {k: dict(v) for k, v in statuses.items()},
            "fatigue_levels": dict(fatigue_levels), "vigilance_levels": dict(vigilance_levels)}
