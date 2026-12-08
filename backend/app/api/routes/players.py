"""Profils sportifs des joueurs (ADMIN)."""
import csv
import io
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.core.errors import AppError
from app.models.sport import (
    MatchPlayerStat,
    Player,
    PlayerAbsence,
    Position,
    RecordStatus,
    SportStatus,
    Team,
    TrainingAttendance,
)
from app.models.user import UserRole
from app.schemas.common import Page
from app.schemas.sport import ImportResult, PlayerCreate, PlayerImport, PlayerRead, PlayerUpdate
from app.services.activity import record_activity
from app.services.sport import (
    active_absences,
    absence_read,
    aggregate_player_stats,
    aggregate_training,
    derived_indicators,
    ensure_linkable_user,
    ensure_team,
    ensure_unique_jersey,
    match_result,
    player_reads,
)

router = APIRouter(prefix="/players", tags=["Joueurs"])

CSV_COLUMNS = (
    "first_name", "last_name", "birth_date", "nationality", "jersey_number", "primary_position",
    "secondary_position", "strong_foot", "height_cm", "weight_kg", "team", "joined_at", "sport_status",
)


def _filtered(
    search: str | None,
    team_id: UUID | None,
    position: Position | None,
    status: RecordStatus | None,
    sport_status: SportStatus | None,
):
    statement = select(Player).options(selectinload(Player.team))
    if search:
        term = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Player.first_name).like(term),
                func.lower(Player.last_name).like(term),
                func.lower(func.concat(Player.first_name, " ", Player.last_name)).like(term),
                func.lower(func.coalesce(Player.nationality, "")).like(term),
            )
        )
    if team_id:
        statement = statement.where(Player.team_id == team_id)
    if position:
        statement = statement.where(
            or_(Player.primary_position == position, Player.secondary_position == position)
        )
    if status:
        statement = statement.where(Player.status == status)
    if sport_status:
        statement = statement.where(Player.sport_status == sport_status)
    return statement


@router.get("", response_model=Page[PlayerRead], summary="Lister les joueurs")
def list_players(
    _: AdminUser,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    team_id: UUID | None = None,
    position: Position | None = None,
    status: RecordStatus | None = RecordStatus.ACTIVE,
    sport_status: SportStatus | None = None,
    availability: Literal["available", "unavailable"] | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 12,
) -> Page[PlayerRead]:
    statement = _filtered(search, team_id, position, status, sport_status)
    if availability:
        unavailable_ids = list(active_absences(db).keys())
        if availability == "unavailable":
            statement = statement.where(Player.id.in_(unavailable_ids))
        elif unavailable_ids:
            statement = statement.where(Player.id.not_in(unavailable_ids))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    players = list(
        db.scalars(
            statement.order_by(Player.last_name, Player.first_name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return Page(items=player_reads(db, players), total=total, page=page, page_size=page_size)


@router.get("/{player_id}", summary="Fiche detaillee d'un joueur")
def read_player(player_id: UUID, _: AdminUser, db: DbSession) -> dict:
    player = get_or_404(db, Player, player_id, "Joueur")
    stats = list(
        db.scalars(
            select(MatchPlayerStat)
            .options(selectinload(MatchPlayerStat.match))
            .where(MatchPlayerStat.player_id == player.id)
        )
    )
    stats = [row for row in stats if row.match.archived_at is None]
    stats.sort(key=lambda row: row.match.kickoff_at, reverse=True)
    attendance = list(
        db.scalars(
            select(TrainingAttendance)
            .options(selectinload(TrainingAttendance.session))
            .where(TrainingAttendance.player_id == player.id)
        )
    )
    attendance = [row for row in attendance if row.session.archived_at is None]
    attendance.sort(key=lambda row: row.session.starts_at, reverse=True)
    absences = list(
        db.scalars(
            select(PlayerAbsence).where(PlayerAbsence.player_id == player.id).order_by(PlayerAbsence.start_date.desc())
        )
    )
    return {
        "player": player_reads(db, [player])[0],
        "season_totals": aggregate_player_stats(stats).get(player.id),
        "training_totals": aggregate_training(attendance).get(player.id),
        "matches": [
            {
                "match_id": row.match_id,
                "kickoff_at": row.match.kickoff_at,
                "opponent": row.match.opponent,
                "is_home": row.match.is_home,
                "competition": row.match.competition,
                "score": f"{row.match.goals_for}-{row.match.goals_against}" if row.match.goals_for is not None else None,
                "result": match_result(row.match),
                "is_starter": row.is_starter,
                "minutes": row.minutes,
                "goals": row.goals,
                "assists": row.assists,
                "shots": row.shots,
                "passes_completed": row.passes_completed,
                "passes_attempted": row.passes_attempted,
                "xg": row.xg,
                "yellow_cards": row.yellow_cards,
                "red_cards": row.red_cards,
                "derived": derived_indicators({field: getattr(row, field) for field in (
                    "minutes", "goals", "assists", "shots", "shots_on_target", "passes_attempted",
                    "passes_completed", "dribbles_attempted", "dribbles_completed", "duels", "duels_won",
                    "tackles", "interceptions", "xg", "xa")}),
            }
            for row in stats
        ],
        "trainings": [
            {
                "session_id": row.session_id,
                "starts_at": row.session.starts_at,
                "type": row.session.type,
                "intensity": row.session.intensity,
                "status": row.status,
                "minutes": row.minutes if row.minutes is not None else (row.session.duration_min if row.srpe is not None else None),
                "distance_km": row.distance_km,
                "max_speed_kmh": row.max_speed_kmh,
                "sprints": row.sprints,
                "rpe": row.rpe,
                "srpe": row.srpe,
            }
            for row in attendance
        ],
        "absences": [absence_read(absence) for absence in absences],
    }


def _create_player(db, payload: PlayerCreate) -> Player:
    ensure_team(db, payload.team_id)
    ensure_unique_jersey(db, payload.team_id, payload.jersey_number)
    ensure_linkable_user(db, payload.user_id, UserRole.PLAYER)
    player = Player(**payload.model_dump())
    db.add(player)
    db.flush()
    return player


@router.post("", response_model=PlayerRead, status_code=201, summary="Ajouter un joueur")
def create_player(payload: PlayerCreate, admin: AdminUser, db: DbSession) -> PlayerRead:
    player = _create_player(db, payload)
    record_activity(db, admin, "created", "player", player.id, f"Joueur ajoute : {player.first_name} {player.last_name}")
    db.commit()
    db.refresh(player)
    return player_reads(db, [player])[0]


@router.patch("/{player_id}", response_model=PlayerRead, summary="Modifier, affecter ou archiver un joueur")
def update_player(player_id: UUID, payload: PlayerUpdate, admin: AdminUser, db: DbSession) -> PlayerRead:
    player = get_or_404(db, Player, player_id, "Joueur")
    data = payload.model_dump(exclude_unset=True)
    for required in ("first_name", "last_name", "primary_position", "sport_status", "status"):
        if required in data and data[required] is None:
            raise AppError(422, "validation_error", f"Le champ {required} est obligatoire")
    merged = {field: getattr(player, field) for field in PlayerCreate.model_fields} | {
        key: value for key, value in data.items() if key in PlayerCreate.model_fields
    }
    try:
        PlayerCreate.model_validate(merged)
    except ValidationError as exc:
        raise AppError(422, "validation_error", exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    if "team_id" in data:
        ensure_team(db, data["team_id"])
    ensure_unique_jersey(db, merged["team_id"], merged["jersey_number"], player.id)
    if "user_id" in data:
        ensure_linkable_user(db, data["user_id"], UserRole.PLAYER, current_owner=player.id)
    previous_status = player.status
    for field, value in data.items():
        setattr(player, field, value)
    name = f"{player.first_name} {player.last_name}"
    if previous_status != player.status:
        if player.status == RecordStatus.ARCHIVED:
            player.team_id = None
            record_activity(db, admin, "archived", "player", player.id, f"Joueur archive : {name}")
        else:
            record_activity(db, admin, "restored", "player", player.id, f"Joueur restaure : {name}")
    else:
        record_activity(db, admin, "updated", "player", player.id, f"Joueur modifie : {name}")
    db.commit()
    db.refresh(player)
    return player_reads(db, [player])[0]


@router.post("/import", response_model=ImportResult, summary="Importer des joueurs (CSV)")
def import_players(payload: PlayerImport, admin: AdminUser, db: DbSession) -> ImportResult:
    """Import tout-ou-rien : si une ligne est invalide, aucun joueur n'est cree."""
    content = payload.content.lstrip("﻿")
    first_line = content.splitlines()[0] if content.splitlines() else ""
    delimiter = ";" if first_line.count(";") >= first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
    header = [name.strip().lower() for name in (reader.fieldnames or [])]
    missing = {"first_name", "last_name", "primary_position"} - set(header)
    if missing:
        raise AppError(422, "validation_error", f"Colonnes obligatoires manquantes : {', '.join(sorted(missing))}")
    unknown = set(header) - set(CSV_COLUMNS)
    if unknown:
        raise AppError(422, "validation_error", f"Colonnes inconnues : {', '.join(sorted(unknown))}")

    teams = {team.name.lower(): team.id for team in db.scalars(select(Team).where(Team.status == "active"))}
    errors: list[dict] = []
    valid: list[PlayerCreate] = []
    seen_numbers: set[tuple[UUID, int]] = set()
    for index, raw in enumerate(reader, start=2):
        row = {key.strip().lower(): (value or "").strip() for key, value in raw.items() if key}
        if not any(row.values()):
            continue
        team_name = row.pop("team", "")
        team_id = teams.get(team_name.lower()) if team_name else None
        if team_name and team_id is None:
            errors.append({"line": index, "message": f"Equipe inconnue : {team_name}"})
            continue
        data = {key: value for key, value in row.items() if value != ""}
        if "primary_position" in data:
            data["primary_position"] = data["primary_position"].upper()
        if "secondary_position" in data:
            data["secondary_position"] = data["secondary_position"].upper()
        if "weight_kg" in data:
            data["weight_kg"] = data["weight_kg"].replace(",", ".")
        try:
            player = PlayerCreate.model_validate({**data, "team_id": team_id})
            ensure_unique_jersey(db, player.team_id, player.jersey_number)
        except ValidationError as exc:
            first = exc.errors()[0]
            field = ".".join(str(part) for part in first["loc"])
            message = first["msg"].removeprefix("Value error, ")
            errors.append({"line": index, "message": f"{field}: {message}" if field else message})
            continue
        except AppError as exc:
            errors.append({"line": index, "message": exc.message})
            continue
        if player.team_id and player.jersey_number:
            key = (player.team_id, player.jersey_number)
            if key in seen_numbers:
                errors.append({"line": index, "message": f"Numero {player.jersey_number} en double dans le fichier"})
                continue
            seen_numbers.add(key)
        valid.append(player)

    if not valid and not errors:
        raise AppError(422, "validation_error", "Le fichier ne contient aucune ligne de joueur")
    if errors:
        return ImportResult(created=0, errors=errors)
    for player in valid:
        _create_player(db, player)
    record_activity(db, admin, "imported", "player", None, f"Import CSV : {len(valid)} joueur(s) ajoute(s)")
    db.commit()
    return ImportResult(created=len(valid), errors=[])

