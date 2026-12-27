"""Performances et disponibilite (ADMIN).

Confidentialite medicale : seul le fait qu'un joueur soit indisponible pour motif medical est
expose, jamais de diagnostic ni de detail.
"""
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.core.errors import AppError
from app.models.sport import (
    POSITION_GROUPS,
    AbsenceType,
    Match,
    MatchPlayerStat,
    Player,
    PlayerAbsence,
    Position,
    TrainingAttendance,
    TrainingSession,
)
from app.schemas.sport import AbsenceCreate, AbsenceRead, AbsenceUpdate
from app.permissions.scopes import ADMIN_CAPABILITIES
from app.services import ipg, player_space
from app.services.activity import record_activity
from app.services.sport import (
    absence_read,
    active_absences,
    aggregate_player_stats,
    aggregate_training,
    player_reads,
    ratio,
)

router = APIRouter(tags=["Performances et disponibilite"])

ABSENCE_LABELS = {
    "medical": "motif medical", "suspension": "suspension", "authorized": "absence autorisee",
    "international": "selection", "personal": "motif personnel",
}


@router.get("/performance/players", summary="Statistiques agregees par joueur")
def performance_players(
    _: AdminUser,
    db: DbSession,
    team_id: UUID | None = None,
    position: Position | None = None,
    season: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    players_statement = select(Player).options(selectinload(Player.team)).where(Player.status == "active")
    if team_id:
        players_statement = players_statement.where(Player.team_id == team_id)
    if position:
        players_statement = players_statement.where(Player.primary_position == position)
    players = list(db.scalars(players_statement.order_by(Player.last_name)))
    ids = [player.id for player in players]

    stats_statement = (
        select(MatchPlayerStat)
        .join(Match)
        .where(MatchPlayerStat.player_id.in_(ids), Match.archived_at.is_(None), Match.status == "played")
    )
    training_statement = (
        select(TrainingAttendance)
        .join(TrainingSession)
        .options(selectinload(TrainingAttendance.session))
        .where(TrainingAttendance.player_id.in_(ids), TrainingSession.archived_at.is_(None))
    )
    if season:
        stats_statement = stats_statement.where(Match.season == season)
    if date_from:
        start = datetime.combine(date_from, time.min, UTC)
        stats_statement = stats_statement.where(Match.kickoff_at >= start)
        training_statement = training_statement.where(TrainingSession.starts_at >= start)
    if date_to:
        end = datetime.combine(date_to, time.max, UTC)
        stats_statement = stats_statement.where(Match.kickoff_at <= end)
        training_statement = training_statement.where(TrainingSession.starts_at <= end)

    match_totals = aggregate_player_stats(db.scalars(stats_statement)) if ids else {}
    training_totals = aggregate_training(db.scalars(training_statement)) if ids else {}
    reads = {read.id: read for read in player_reads(db, players)}
    rows = []
    for player in players:
        read = reads[player.id]
        rows.append(
            {
                "player_id": player.id,
                "name": f"{player.first_name} {player.last_name}",
                "photo": player.photo,
                "team_name": read.team_name,
                "position": player.primary_position,
                "position_group": POSITION_GROUPS[player.primary_position],
                "jersey_number": player.jersey_number,
                "availability": read.availability.status,
                **(match_totals.get(player.id) or {"matches": 0, "minutes": 0}),
                **(training_totals.get(player.id) or {"training_sessions": 0}),
            }
        )
    return {"players": rows, "count": len(rows)}


@router.get("/performance/ipg", summary="Classement IPG de tous les joueurs actifs (ADMIN)")
def ipg_ranking(
    _: AdminUser,
    db: DbSession,
    team_id: UUID | None = None,
    position_group: str | None = None,
    period_days: Annotated[int, Query(ge=14, le=180)] = 45,
) -> dict:
    statement = select(Player).options(selectinload(Player.team)).where(Player.status == "active")
    if team_id:
        statement = statement.where(Player.team_id == team_id)
    players = [p for p in db.scalars(statement.order_by(Player.last_name))
               if not position_group or POSITION_GROUPS[p.primary_position] == position_group]
    end = date.today()
    start = end - timedelta(days=period_days - 1)
    visible = player_space.visible_dimensions(ADMIN_CAPABILITIES)
    return {"period": [start, end], "players": player_space.ipg_ranking(db, players, start, end, visible),
            "visible_dimensions": sorted(visible), "methodology": ipg.methodology()}


@router.get("/performance/players/{player_id}", summary="Sept dimensions et IPG d'un joueur (ADMIN)")
def player_performance(player_id: UUID, _: AdminUser, db: DbSession,
                       period_days: Annotated[int, Query(ge=14, le=180)] = 45) -> dict:
    player = get_or_404(db, Player, player_id, "Joueur")
    return player_space.performance(db, player, period_days, player_space.visible_dimensions(ADMIN_CAPABILITIES))


@router.get("/performance/ipg/methodology", summary="Methodologie de l'IPG (ponderations, seuils, referentiels)")
def ipg_methodology(_: AdminUser) -> dict:
    return ipg.methodology()


@router.get("/availability/summary", summary="Indicateurs de disponibilite")
def availability_summary(_: AdminUser, db: DbSession, team_id: UUID | None = None) -> dict:
    statement = select(Player).options(selectinload(Player.team)).where(Player.status == "active")
    if team_id:
        statement = statement.where(Player.team_id == team_id)
    players = list(db.scalars(statement.order_by(Player.last_name)))
    absences = active_absences(db, [player.id for player in players])
    by_reason = {reason.value: 0 for reason in AbsenceType}
    for absence in absences.values():
        by_reason[absence.type.value] += 1
    available = len(players) - len(absences)
    return {
        "total": len(players),
        "available": available,
        "unavailable": len(absences),
        "availability_rate": ratio(available, len(players)),
        "by_reason": by_reason,
        "players": [read.model_dump() for read in player_reads(db, players)],
    }


@router.get("/availability/absences", response_model=list[AbsenceRead], summary="Absences et indisponibilites")
def list_absences(
    _: AdminUser,
    db: DbSession,
    team_id: UUID | None = None,
    type: AbsenceType | None = None,
    active_only: bool = False,
) -> list[AbsenceRead]:
    statement = select(PlayerAbsence).join(Player).options(
        selectinload(PlayerAbsence.player).selectinload(Player.team)
    )
    if team_id:
        statement = statement.where(Player.team_id == team_id)
    if type:
        statement = statement.where(PlayerAbsence.type == type)
    reads = [absence_read(absence) for absence in db.scalars(statement.order_by(PlayerAbsence.start_date.desc()))]
    return [read for read in reads if read.is_active] if active_only else reads


@router.post("/availability/absences", response_model=AbsenceRead, status_code=201, summary="Declarer une absence")
def create_absence(payload: AbsenceCreate, admin: AdminUser, db: DbSession) -> AbsenceRead:
    if payload.type == AbsenceType.MEDICAL:
        raise AppError(
            403, "forbidden", "Les indisponibilites medicales sont declarees par le staff medical uniquement"
        )
    player = get_or_404(db, Player, payload.player_id, "Joueur")
    absence = PlayerAbsence(**payload.model_dump())
    db.add(absence)
    db.flush()
    db.refresh(absence)
    record_activity(
        db, admin, "created", "absence", absence.id,
        f"Indisponibilite ({ABSENCE_LABELS[absence.type.value]}) : {player.first_name} {player.last_name}",
    )
    db.commit()
    return absence_read(absence)


@router.patch("/availability/absences/{absence_id}", response_model=AbsenceRead, summary="Modifier une absence")
def update_absence(absence_id: UUID, payload: AbsenceUpdate, admin: AdminUser, db: DbSession) -> AbsenceRead:
    absence = get_or_404(db, PlayerAbsence, absence_id, "Absence")
    if absence.type == AbsenceType.MEDICAL:
        raise AppError(403, "forbidden", "Une indisponibilite medicale est geree par le staff medical")
    data = payload.model_dump(exclude_unset=True)
    end_date = data.get("end_date", absence.end_date)
    if end_date is not None and end_date < absence.start_date:
        raise AppError(422, "validation_error", "La date de fin doit etre posterieure a la date de debut")
    for field, value in data.items():
        setattr(absence, field, value)
    player = absence.player
    record_activity(db, admin, "updated", "absence", absence.id, f"Indisponibilite modifiee : {player.first_name} {player.last_name}")
    db.commit()
    db.refresh(absence)
    return absence_read(absence)
