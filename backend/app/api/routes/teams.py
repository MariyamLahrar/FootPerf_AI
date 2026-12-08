"""Gestion des equipes (ADMIN)."""
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.core.errors import AppError
from app.models.sport import (
    Match,
    MatchPlayerStat,
    Player,
    StaffMember,
    Team,
    TeamStatus,
    TrainingSession,
)
from app.schemas.sport import IdList, TeamCreate, TeamRead, TeamUpdate
from app.services.activity import record_activity
from app.services.sport import (
    match_read,
    match_result,
    player_reads,
    staff_read,
    team_reads,
    training_read,
    user_emails,
)

router = APIRouter(prefix="/teams", tags=["Equipes"])


def _ensure_unique(db, name: str, season: str, team_id: UUID | None = None) -> None:
    statement = select(Team.id).where(func.lower(Team.name) == name.lower(), Team.season == season)
    if team_id is not None:
        statement = statement.where(Team.id != team_id)
    if db.scalar(statement) is not None:
        raise AppError(409, "conflict", "Une equipe porte deja ce nom pour cette saison")


@router.get("", response_model=list[TeamRead], summary="Lister les equipes")
def list_teams(
    _: AdminUser,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: TeamStatus | None = None,
    season: str | None = None,
    category: str | None = None,
) -> list[TeamRead]:
    statement = select(Team).options(selectinload(Team.staff))
    if search:
        term = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(func.lower(Team.name).like(term), func.lower(func.coalesce(Team.competition, "")).like(term))
        )
    if status:
        statement = statement.where(Team.status == status)
    if season:
        statement = statement.where(Team.season == season)
    if category:
        statement = statement.where(Team.category == category)
    teams = list(db.scalars(statement.order_by(Team.status, Team.name)).all())
    return team_reads(db, teams)


@router.get("/filters", summary="Saisons et categories disponibles")
def team_filters(_: AdminUser, db: DbSession) -> dict:
    seasons = set(db.scalars(select(Team.season).distinct())) | set(db.scalars(select(Match.season).distinct()))
    categories = db.scalars(select(Team.category).distinct().order_by(Team.category)).all()
    return {"seasons": sorted(seasons, reverse=True), "categories": list(categories)}


@router.get("/{team_id}", summary="Fiche detaillee d'une equipe")
def read_team(team_id: UUID, _: AdminUser, db: DbSession) -> dict:
    team = get_or_404(db, Team, team_id, "Equipe")
    players = list(
        db.scalars(
            select(Player)
            .where(Player.team_id == team.id, Player.status == "active")
            .order_by(Player.jersey_number.nulls_last(), Player.last_name)
        )
    )
    matches = list(
        db.scalars(
            select(Match).where(Match.team_id == team.id, Match.archived_at.is_(None)).order_by(Match.kickoff_at.desc())
        )
    )
    trainings = list(
        db.scalars(
            select(TrainingSession)
            .options(selectinload(TrainingSession.attendance))
            .where(TrainingSession.team_id == team.id, TrainingSession.archived_at.is_(None))
            .order_by(TrainingSession.starts_at.desc())
        )
    )
    participants = dict(
        db.execute(
            select(MatchPlayerStat.match_id, func.count(MatchPlayerStat.id))
            .where(MatchPlayerStat.match_id.in_([m.id for m in matches]))
            .group_by(MatchPlayerStat.match_id)
        ).all()
    ) if matches else {}
    results = [match_result(match) for match in matches]
    played = [match for match in matches if match_result(match)]
    emails = user_emails(db, [member.user_id for member in team.staff])
    return {
        "team": team_reads(db, [team])[0],
        "players": player_reads(db, players),
        "staff": [staff_read(member, emails.get(member.user_id)) for member in team.staff if member.status != "archived"],
        "matches": [match_read(match, participants.get(match.id, 0)) for match in matches],
        "trainings": [training_read(session) for session in trainings],
        "record": {
            "played": len(played),
            "wins": results.count("W"),
            "draws": results.count("D"),
            "losses": results.count("L"),
            "goals_for": sum(match.goals_for or 0 for match in played),
            "goals_against": sum(match.goals_against or 0 for match in played),
        },
    }


@router.post("", response_model=TeamRead, status_code=201, summary="Ajouter une equipe")
def create_team(payload: TeamCreate, admin: AdminUser, db: DbSession) -> TeamRead:
    _ensure_unique(db, payload.name, payload.season)
    team = Team(**payload.model_dump())
    db.add(team)
    db.flush()
    record_activity(db, admin, "created", "team", team.id, f"Equipe creee : {team.name} ({team.season})")
    db.commit()
    db.refresh(team)
    return team_reads(db, [team])[0]


@router.patch("/{team_id}", response_model=TeamRead, summary="Modifier ou archiver une equipe")
def update_team(team_id: UUID, payload: TeamUpdate, admin: AdminUser, db: DbSession) -> TeamRead:
    team = get_or_404(db, Team, team_id, "Equipe")
    data = payload.model_dump(exclude_unset=True)
    for required in ("name", "category", "season", "status"):
        if required in data and data[required] is None:
            raise AppError(422, "validation_error", f"Le champ {required} est obligatoire")
    _ensure_unique(db, data.get("name", team.name), data.get("season", team.season), team.id)
    previous_status = team.status
    for field, value in data.items():
        setattr(team, field, value)
    if previous_status != team.status:
        action = "archived" if team.status == TeamStatus.ARCHIVED else "restored"
        label = "archivee" if action == "archived" else "restauree"
        record_activity(db, admin, action, "team", team.id, f"Equipe {label} : {team.name}")
    else:
        record_activity(db, admin, "updated", "team", team.id, f"Equipe modifiee : {team.name}")
    db.commit()
    db.refresh(team)
    return team_reads(db, [team])[0]


@router.put("/{team_id}/players", summary="Definir l'effectif d'une equipe")
def assign_players(team_id: UUID, payload: IdList, admin: AdminUser, db: DbSession) -> dict:
    team = get_or_404(db, Team, team_id, "Equipe")
    wanted = set(payload.ids)
    players = list(db.scalars(select(Player).where(Player.id.in_(wanted)))) if wanted else []
    if len(players) != len(wanted):
        raise AppError(422, "validation_error", "Un ou plusieurs joueurs sont introuvables")
    if any(player.status == "archived" for player in players):
        raise AppError(422, "validation_error", "Un joueur archive ne peut pas etre affecte")
    numbers: dict[int, str] = {}
    for player in players:
        if player.jersey_number is None:
            continue
        if player.jersey_number in numbers:
            raise AppError(
                409,
                "conflict",
                f"Numero {player.jersey_number} en double : {numbers[player.jersey_number]} et "
                f"{player.first_name} {player.last_name}",
            )
        numbers[player.jersey_number] = f"{player.first_name} {player.last_name}"
    for player in db.scalars(select(Player).where(Player.team_id == team.id)):
        if player.id not in wanted:
            player.team_id = None
    for player in players:
        player.team_id = team.id
    record_activity(db, admin, "updated", "team", team.id, f"Effectif mis a jour : {team.name} ({len(players)} joueurs)")
    db.commit()
    return {"players": len(players)}


@router.put("/{team_id}/staff", summary="Definir le staff affecte a une equipe")
def assign_staff(team_id: UUID, payload: IdList, admin: AdminUser, db: DbSession) -> dict:
    team = get_or_404(db, Team, team_id, "Equipe")
    wanted = set(payload.ids)
    members = list(db.scalars(select(StaffMember).where(StaffMember.id.in_(wanted)))) if wanted else []
    if len(members) != len(wanted):
        raise AppError(422, "validation_error", "Un ou plusieurs membres du staff sont introuvables")
    if any(member.status == "archived" for member in members):
        raise AppError(422, "validation_error", "Un membre archive ne peut pas etre affecte")
    team.staff = members
    record_activity(db, admin, "updated", "team", team.id, f"Staff mis a jour : {team.name} ({len(members)} membres)")
    db.commit()
    return {"staff": len(members), "updated_at": datetime.now(UTC).isoformat()}
