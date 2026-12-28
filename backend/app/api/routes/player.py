"""Espace PLAYER : routes personnelles ``/api/player/me/...``.

Le joueur est toujours resolu a partir du jeton (``require_roles(PLAYER)`` puis profil associe) ;
aucune route n'accepte d'identifiant de joueur fourni par le client. Les ressources appartenant a
un autre joueur repondent 404, sans divulguer leur existence.
"""
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession
from app.chatbot.player_context import ALLOWED_SCOPES
from app.core.errors import AppError
from app.models.player_space import GoalMetric, GoalStatus, PlayerGoal
from app.models.user import User, UserRole
from app.permissions.dependencies import require_roles
from app.schemas.player import GoalCreate, GoalUpdate, PlayerProfileUpdate, RpeInput, WellnessInput, _check_target
from app.services import notifications, player_dashboard, player_space

router = APIRouter(prefix="/player/me", tags=["Espace joueur"])
PlayerUser = Annotated[User, Depends(require_roles(UserRole.PLAYER))]


def _period(date_from: date | None, date_to: date | None) -> None:
    if date_from and date_to and date_to < date_from:
        raise AppError(422, "validation_error", "La date de fin doit etre posterieure a la date de debut")


@router.get("/profile", summary="Mon profil sportif")
def get_profile(user: PlayerUser, db: DbSession) -> dict:
    return player_space.profile(db, player_space.current_player(db, user), user)


@router.patch("/profile", summary="Modifier mes informations personnelles autorisees")
def update_profile(payload: PlayerProfileUpdate, user: PlayerUser, db: DbSession) -> dict:
    player = player_space.current_player(db, user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(player, field, value)
    db.commit()
    db.refresh(player)
    return player_space.profile(db, player, user)


@router.get("/dashboard", summary="Mon tableau de bord")
def get_dashboard(user: PlayerUser, db: DbSession) -> dict:
    return player_dashboard.dashboard(db, player_space.current_player(db, user), user)


@router.get("/statistics", summary="Mes statistiques individuelles")
def get_statistics(
    user: PlayerUser,
    db: DbSession,
    season: Annotated[str | None, Query(max_length=9)] = None,
    competition: Annotated[str | None, Query(max_length=100)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    window: Annotated[int, Query(ge=1, le=10)] = 3,
) -> dict:
    _period(date_from, date_to)
    player = player_space.current_player(db, user)
    return player_space.statistics(db, player, season, competition, date_from, date_to, window)


@router.get("/matches", summary="Mes matchs")
def get_matches(
    user: PlayerUser,
    db: DbSession,
    scope: Literal["all", "upcoming", "played"] = "all",
    competition: Annotated[str | None, Query(max_length=100)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    _period(date_from, date_to)
    return player_space.matches(db, player_space.current_player(db, user), scope, competition, date_from, date_to)


@router.get("/matches/{match_id}", summary="Detail d'un match autorise")
def get_match(match_id: UUID, user: PlayerUser, db: DbSession) -> dict:
    return player_space.match_detail(db, player_space.current_player(db, user), match_id)


@router.get("/trainings", summary="Mes entrainements et donnees physiques")
def get_trainings(user: PlayerUser, db: DbSession, date_from: date | None = None, date_to: date | None = None) -> dict:
    _period(date_from, date_to)
    return player_space.trainings(db, player_space.current_player(db, user), date_from, date_to)


@router.put("/trainings/{session_id}/rpe", summary="Declarer mon RPE apres une seance")
def put_rpe(session_id: UUID, payload: RpeInput, user: PlayerUser, db: DbSession) -> dict:
    player = player_space.current_player(db, user)
    return player_space.report_rpe(db, player, session_id, payload.rpe, payload.comment)


@router.get("/wellness", summary="Mes questionnaires de bien-etre")
def get_wellness(user: PlayerUser, db: DbSession, days: Annotated[int, Query(ge=7, le=365)] = 30) -> dict:
    return player_space.wellness_overview(db, player_space.current_player(db, user), days)


@router.put("/wellness/today", summary="Enregistrer ou modifier le questionnaire du jour")
def put_wellness(payload: WellnessInput, user: PlayerUser, db: DbSession) -> dict:
    return player_space.save_today_wellness(db, player_space.current_player(db, user), payload.model_dump())


@router.get("/recovery", summary="Ma recuperation")
def get_recovery(user: PlayerUser, db: DbSession) -> dict:
    return player_space.recovery(db, player_space.current_player(db, user))


@router.get("/performance", summary="Mes performances (7 dimensions)")
def get_performance(user: PlayerUser, db: DbSession, period_days: Annotated[int, Query(ge=14, le=180)] = 45) -> dict:
    return player_space.performance(db, player_space.current_player(db, user), period_days)


# ------------------------------------------------------------------ objectifs
def _own_goal(db: DbSession, player_id: UUID, goal_id: UUID) -> PlayerGoal:
    goal = db.get(PlayerGoal, goal_id)
    if goal is None or goal.player_id != player_id:
        raise AppError(404, "not_found", "Objectif introuvable")
    return goal


@router.get("/goals", summary="Mes objectifs personnels")
def list_goals(user: PlayerUser, db: DbSession) -> list[dict]:
    return player_space.refresh_goals(db, player_space.current_player(db, user))


@router.post("/goals", status_code=201, summary="Creer un objectif personnel")
def create_goal(payload: GoalCreate, user: PlayerUser, db: DbSession) -> dict:
    player = player_space.current_player(db, user)
    data = payload.model_dump()
    data["start_date"] = data["start_date"] or date.today()
    goal = PlayerGoal(player_id=player.id, **data)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return player_space.goal_read(db, player, goal)


@router.patch("/goals/{goal_id}", summary="Modifier ou archiver un objectif")
def update_goal(goal_id: UUID, payload: GoalUpdate, user: PlayerUser, db: DbSession) -> dict:
    player = player_space.current_player(db, user)
    goal = _own_goal(db, player.id, goal_id)
    data = payload.model_dump(exclude_unset=True)
    if "manual_value" in data and goal.metric != GoalMetric.MANUAL:
        raise AppError(422, "validation_error", "La progression manuelle est reservee aux objectifs « suivi manuel »")
    if data.get("deadline") and data["deadline"] < goal.start_date:
        raise AppError(422, "validation_error", "La date limite doit etre posterieure a la date de debut")
    try:
        _check_target(goal.metric, data.get("target_value"))
    except ValueError as error:
        raise AppError(422, "validation_error", str(error)) from error
    if data.get("status") == GoalStatus.ACTIVE and goal.status == GoalStatus.ACHIEVED:
        raise AppError(422, "validation_error", "Un objectif atteint ne peut pas etre reactive")
    for field, value in data.items():
        setattr(goal, field, value)
    db.commit()
    db.refresh(goal)
    player_space.refresh_goals(db, player)
    return player_space.goal_read(db, player, goal)


@router.get("/recommendations", summary="Mes recommandations (regles)")
def get_recommendations(user: PlayerUser, db: DbSession) -> dict:
    return {
        "items": player_space.recommendations(db, player_space.current_player(db, user)),
        "ai": {"available": False, "message": "Les recommandations générées par l'intelligence artificielle seront intégrées dans le bloc IA."},
    }


# ------------------------------------------------------------------ notifications
@router.get("/notifications", summary="Mes notifications")
def get_notifications(
    user: PlayerUser,
    db: DbSession,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict:
    notifications.sync(db, user, player_space.current_player(db, user))
    return notifications.listing(db, user, unread_only, limit)


@router.post("/notifications/read-all", summary="Tout marquer comme lu")
def read_all(user: PlayerUser, db: DbSession) -> dict:
    return {"updated": notifications.mark_all_read(db, user)}


@router.post("/notifications/{notification_id}/read", summary="Marquer une notification comme lue")
def read_one(notification_id: UUID, user: PlayerUser, db: DbSession) -> dict:
    return notifications.mark_read(db, user, notification_id)


@router.get("/assistant", summary="Coach Assistant (perimetre prepare)")
def get_assistant(user: PlayerUser, db: DbSession) -> dict:
    player_space.current_player(db, user)
    return {
        "available": True,
        "message": "Coach Assistant local (Ollama, qwen2.5:3b) limité à vos propres données : /api/assistant.",
        "scopes": list(ALLOWED_SCOPES),
    }
