"""API IA ``/api/ai`` (phase 12) : resultats des modules ML et recommandations, selon le role.

- ``/ai/me`` : PLAYER, ses propres resultats (joueur resolu depuis le jeton) ;
- ``/ai/staff/...`` : STAFF, joueurs des equipes affectees, modules selon le profil interne ;
- ``/ai/admin/...`` : ADMIN, etat des modules, agregats et fiche IA d'un joueur (sans donnee medicale).
Les controles d'acces sont faits ici et dans ``app.ai.tools`` ; le frontend ne fait qu'afficher.
"""
from uuid import UUID

from fastapi import APIRouter

from app.ai import tools
from app.api.deps import AdminUser, DbSession
from app.api.routes.player import PlayerUser
from app.permissions.staff_context import Staff
from app.schemas.ai import AIAdminOverview, AIInsights, AIStatus, AITeamOverview

router = APIRouter(prefix="/ai", tags=["IA"])


@router.get("/me", response_model=AIInsights, summary="Mes resultats IA et recommandations (PLAYER)")
def my_insights(user: PlayerUser, db: DbSession) -> dict:
    return tools.player_self(db, user)


@router.get("/staff/players/{player_id}", response_model=AIInsights,
            summary="Resultats IA d'un joueur d'une equipe affectee (modules selon le profil STAFF)")
def staff_player(player_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return tools.staff_player(db, ctx, player_id)


@router.get("/staff/overview", response_model=AITeamOverview,
            summary="Synthese IA de l'effectif affecte (profil, ecarts de fatigue, vigilance selon le profil)")
def staff_overview(ctx: Staff, db: DbSession, team_id: UUID | None = None) -> dict:
    return tools.team_overview(db, ctx, team_id)


@router.get("/admin/status", response_model=AIStatus, summary="Etat des modules IA (sans chargement)")
def admin_status(_: AdminUser) -> dict:
    return tools.ai_status()


@router.get("/admin/overview", response_model=AIAdminOverview, summary="Agregats operationnels des modules IA (ADMIN)")
def admin_overview(_: AdminUser, db: DbSession) -> dict:
    return tools.admin_overview(db)


@router.get("/admin/players/{player_id}", response_model=AIInsights, summary="Resultats IA d'un joueur (ADMIN, sans donnee medicale)")
def admin_player(player_id: UUID, _: AdminUser, db: DbSession) -> dict:
    return tools.admin_player(db, player_id)
