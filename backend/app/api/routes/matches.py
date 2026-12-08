"""Matchs, composition et statistiques individuelles (ADMIN)."""
from datetime import UTC, date, datetime, time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.core.errors import AppError
from app.models.sport import Match, MatchPlayerStat, MatchStatus, Player
from app.schemas.common import Page
from app.schemas.sport import MatchCreate, MatchDetail, MatchRead, MatchStatsInput, MatchUpdate
from app.services.activity import record_activity
from app.services.sport import STAT_FIELDS, derived_indicators, ensure_team, match_read, stat_read

router = APIRouter(prefix="/matches", tags=["Matchs"])


def _label(match: Match) -> str:
    venue = "vs" if match.is_home else "@"
    return f"{match.team.name} {venue} {match.opponent} ({match.kickoff_at:%d/%m/%Y})"


def _detail(db, match: Match) -> MatchDetail:
    stats = sorted(match.stats, key=lambda row: (not row.is_starter, row.player.jersey_number or 99))
    reads = [stat_read(row) for row in stats]
    totals: dict = {field: sum(getattr(row, field) for row in stats) for field in STAT_FIELDS if field != "minutes"}
    for field in ("xg", "xa"):
        values = [getattr(row, field) for row in stats if getattr(row, field) is not None]
        totals[field] = round(sum(values), 2) if values else None
    totals.update({key: value for key, value in derived_indicators(totals).items() if not key.endswith("per90")})
    return MatchDetail(**match_read(match, len(stats)).model_dump(), stats=reads, totals=totals)


@router.get("", response_model=Page[MatchRead], summary="Lister les matchs")
def list_matches(
    _: AdminUser,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    team_id: UUID | None = None,
    season: str | None = None,
    status: MatchStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    include_archived: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> Page[MatchRead]:
    statement = select(Match).options(selectinload(Match.team))
    if not include_archived:
        statement = statement.where(Match.archived_at.is_(None))
    if search:
        term = f"%{search.strip().lower()}%"
        statement = statement.where(func.lower(Match.opponent).like(term))
    if team_id:
        statement = statement.where(Match.team_id == team_id)
    if season:
        statement = statement.where(Match.season == season)
    if status:
        statement = statement.where(Match.status == status)
    if date_from:
        statement = statement.where(Match.kickoff_at >= datetime.combine(date_from, time.min, UTC))
    if date_to:
        statement = statement.where(Match.kickoff_at <= datetime.combine(date_to, time.max, UTC))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    matches = list(
        db.scalars(statement.order_by(Match.kickoff_at.desc()).offset((page - 1) * page_size).limit(page_size))
    )
    counts = dict(
        db.execute(
            select(MatchPlayerStat.match_id, func.count(MatchPlayerStat.id))
            .where(MatchPlayerStat.match_id.in_([match.id for match in matches]))
            .group_by(MatchPlayerStat.match_id)
        ).all()
    ) if matches else {}
    return Page(
        items=[match_read(match, counts.get(match.id, 0)) for match in matches],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{match_id}", response_model=MatchDetail, summary="Consulter un match")
def read_match(match_id: UUID, _: AdminUser, db: DbSession) -> MatchDetail:
    return _detail(db, get_or_404(db, Match, match_id, "Match"))


@router.post("", response_model=MatchRead, status_code=201, summary="Creer un match")
def create_match(payload: MatchCreate, admin: AdminUser, db: DbSession) -> MatchRead:
    team = ensure_team(db, payload.team_id)
    if team.status == "archived":
        raise AppError(422, "validation_error", "Impossible de programmer un match pour une equipe archivee")
    match = Match(**payload.model_dump())
    db.add(match)
    db.flush()
    db.refresh(match)
    record_activity(db, admin, "created", "match", match.id, f"Match cree : {_label(match)}")
    db.commit()
    return match_read(match)


@router.patch("/{match_id}", response_model=MatchRead, summary="Modifier un match")
def update_match(match_id: UUID, payload: MatchUpdate, admin: AdminUser, db: DbSession) -> MatchRead:
    match = get_or_404(db, Match, match_id, "Match")
    data = payload.model_dump(exclude_unset=True)
    merged = {field: getattr(match, field) for field in MatchCreate.model_fields} | data
    if merged.get("status") != MatchStatus.PLAYED:
        merged["goals_for"] = merged["goals_against"] = None
        data["goals_for"] = data["goals_against"] = None
    try:
        MatchCreate.model_validate(merged)
    except ValidationError as exc:
        raise AppError(422, "validation_error", exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    if "team_id" in data and data["team_id"] != match.team_id:
        ensure_team(db, data["team_id"])
        if match.stats:
            raise AppError(409, "conflict", "Supprimez la composition avant de changer l'equipe du match")
    for field, value in data.items():
        setattr(match, field, value)
    db.flush()
    db.refresh(match)
    record_activity(db, admin, "updated", "match", match.id, f"Match modifie : {_label(match)}")
    db.commit()
    return match_read(match, len(match.stats))


@router.post("/{match_id}/archive", response_model=MatchRead, summary="Archiver un match")
def archive_match(match_id: UUID, admin: AdminUser, db: DbSession) -> MatchRead:
    match = get_or_404(db, Match, match_id, "Match")
    match.archived_at = None if match.archived_at else datetime.now(UTC)
    action = "archived" if match.archived_at else "restored"
    record_activity(db, admin, action, "match", match.id, f"Match {'archive' if match.archived_at else 'restaure'} : {_label(match)}")
    db.commit()
    return match_read(match, len(match.stats))


@router.put("/{match_id}/stats", response_model=MatchDetail, summary="Composition et statistiques")
def save_stats(match_id: UUID, payload: MatchStatsInput, admin: AdminUser, db: DbSession) -> MatchDetail:
    match = get_or_404(db, Match, match_id, "Match")
    ids = [row.player_id for row in payload.rows]
    if len(ids) != len(set(ids)):
        raise AppError(422, "validation_error", "Un joueur apparait plusieurs fois dans la composition")
    players = {player.id: player for player in db.scalars(select(Player).where(Player.id.in_(ids)))} if ids else {}
    for row in payload.rows:
        player = players.get(row.player_id)
        if player is None:
            raise AppError(422, "validation_error", "Joueur introuvable dans la composition")
        if player.team_id != match.team_id:
            raise AppError(
                422, "validation_error", f"{player.first_name} {player.last_name} n'appartient pas a l'equipe du match"
            )
    starters = sum(1 for row in payload.rows if row.is_starter)
    if starters > 11:
        raise AppError(422, "validation_error", "Une composition ne peut pas compter plus de 11 titulaires")
    has_stats = any(row.minutes or row.goals or row.assists or row.shots for row in payload.rows)
    if has_stats and match.status != MatchStatus.PLAYED:
        raise AppError(422, "validation_error", "Les statistiques ne peuvent etre saisies que pour un match joue")
    if match.goals_for is not None:
        scored = sum(row.goals for row in payload.rows)
        if scored > match.goals_for:
            raise AppError(
                422, "validation_error", f"Total des buts saisis ({scored}) superieur au score de l'equipe ({match.goals_for})"
            )
    match.stats.clear()
    db.flush()
    for row in payload.rows:
        match.stats.append(MatchPlayerStat(**row.model_dump()))
    db.flush()
    record_activity(db, admin, "updated", "match", match.id, f"Composition et statistiques : {_label(match)}")
    db.commit()
    db.refresh(match)
    return _detail(db, match)
