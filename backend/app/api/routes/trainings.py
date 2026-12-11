"""Seances d'entrainement, presences et donnees physiques (ADMIN)."""
from datetime import UTC, date, datetime, time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.core.errors import AppError
from app.models.sport import (
    AttendanceStatus,
    Intensity,
    Player,
    TrainingAttendance,
    TrainingSession,
    TrainingStatus,
    TrainingType,
)
from app.schemas.common import Page
from app.schemas.sport import (
    AttendanceInputList,
    AttendanceRead,
    TrainingCreate,
    TrainingDetail,
    TrainingRead,
    TrainingUpdate,
)
from app.services.activity import record_activity
from app.services.sport import ensure_team, ratio, training_read

router = APIRouter(prefix="/trainings", tags=["Entrainements"])

TYPE_LABELS = {
    "technical": "technique", "tactical": "tactique", "physical": "physique",
    "recovery": "recuperation", "match_prep": "preparation match",
}


def _label(session: TrainingSession) -> str:
    return f"{session.team.name} - seance {TYPE_LABELS[session.type.value]} du {session.starts_at:%d/%m/%Y}"


def _detail(session: TrainingSession) -> TrainingDetail:
    rows = sorted(session.attendance, key=lambda row: (row.player.jersey_number or 99, row.player.last_name))
    attendance = [
        AttendanceRead(
            player_id=row.player_id,
            status=row.status,
            minutes=row.minutes,
            distance_km=row.distance_km,
            max_speed_kmh=row.max_speed_kmh,
            sprints=row.sprints,
            accelerations=row.accelerations,
            rpe=row.rpe,
            avg_heart_rate=row.avg_heart_rate,
            max_heart_rate=row.max_heart_rate,
            player_name=f"{row.player.first_name} {row.player.last_name}",
            jersey_number=row.player.jersey_number,
            primary_position=row.player.primary_position,
            srpe=row.srpe,
        )
        for row in rows
    ]
    present = [row for row in rows if row.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE)]

    def average(field: str) -> float | None:
        values = [getattr(row, field) for row in present if getattr(row, field) is not None]
        return round(sum(values) / len(values), 1) if values else None

    loads = [row.srpe for row in present if row.srpe is not None]
    summary = {
        "attendance_rate": ratio(len(present), len(rows)),
        "present": len(present),
        "absent": len(rows) - len(present),
        "avg_rpe": average("rpe"),
        "avg_distance_km": average("distance_km"),
        "max_speed_kmh": max((row.max_speed_kmh for row in present if row.max_speed_kmh is not None), default=None),
        "total_sprints": sum(row.sprints or 0 for row in present) if present else None,
        "total_load": sum(loads) if loads else None,
        "avg_load": round(sum(loads) / len(loads)) if loads else None,
    }
    return TrainingDetail(**training_read(session).model_dump(), attendance=attendance, summary=summary)


@router.get("", response_model=Page[TrainingRead], summary="Lister les seances")
def list_trainings(
    _: AdminUser,
    db: DbSession,
    team_id: UUID | None = None,
    status: TrainingStatus | None = None,
    type: TrainingType | None = None,
    intensity: Intensity | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    include_archived: bool = False,
    order: Annotated[str, Query(pattern="^(asc|desc)$")] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 10,
) -> Page[TrainingRead]:
    statement = select(TrainingSession).options(
        selectinload(TrainingSession.team), selectinload(TrainingSession.attendance)
    )
    if not include_archived:
        statement = statement.where(TrainingSession.archived_at.is_(None))
    if team_id:
        statement = statement.where(TrainingSession.team_id == team_id)
    if status:
        statement = statement.where(TrainingSession.status == status)
    if type:
        statement = statement.where(TrainingSession.type == type)
    if intensity:
        statement = statement.where(TrainingSession.intensity == intensity)
    if date_from:
        statement = statement.where(TrainingSession.starts_at >= datetime.combine(date_from, time.min, UTC))
    if date_to:
        statement = statement.where(TrainingSession.starts_at <= datetime.combine(date_to, time.max, UTC))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    ordering = TrainingSession.starts_at.asc() if order == "asc" else TrainingSession.starts_at.desc()
    sessions = list(db.scalars(statement.order_by(ordering).offset((page - 1) * page_size).limit(page_size)))
    return Page(items=[training_read(session) for session in sessions], total=total, page=page, page_size=page_size)


@router.get("/{session_id}", response_model=TrainingDetail, summary="Consulter une seance")
def read_training(session_id: UUID, _: AdminUser, db: DbSession) -> TrainingDetail:
    return _detail(get_or_404(db, TrainingSession, session_id, "Seance"))


@router.post("", response_model=TrainingRead, status_code=201, summary="Planifier une seance")
def create_training(payload: TrainingCreate, admin: AdminUser, db: DbSession) -> TrainingRead:
    team = ensure_team(db, payload.team_id)
    if team.status == "archived":
        raise AppError(422, "validation_error", "Impossible de planifier une seance pour une equipe archivee")
    session = TrainingSession(**payload.model_dump())
    db.add(session)
    db.flush()
    db.refresh(session)
    record_activity(db, admin, "created", "training", session.id, f"Seance planifiee : {_label(session)}")
    db.commit()
    return training_read(session)


@router.patch("/{session_id}", response_model=TrainingRead, summary="Modifier ou annuler une seance")
def update_training(session_id: UUID, payload: TrainingUpdate, admin: AdminUser, db: DbSession) -> TrainingRead:
    session = get_or_404(db, TrainingSession, session_id, "Seance")
    data = payload.model_dump(exclude_unset=True)
    for required in ("team_id", "starts_at", "duration_min", "type", "intensity", "status"):
        if required in data and data[required] is None:
            raise AppError(422, "validation_error", f"Le champ {required} est obligatoire")
    if "team_id" in data and data["team_id"] != session.team_id:
        ensure_team(db, data["team_id"])
        if session.attendance:
            raise AppError(409, "conflict", "Supprimez les presences avant de changer l'equipe de la seance")
    if data.get("status") == TrainingStatus.CANCELLED and any(
        row.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE) for row in session.attendance
    ):
        raise AppError(409, "conflict", "Une seance avec des presences enregistrees ne peut pas etre annulee")
    previous = session.status
    for field, value in data.items():
        setattr(session, field, value)
    db.flush()
    db.refresh(session)
    verb = "annulee" if session.status == TrainingStatus.CANCELLED and previous != session.status else "modifiee"
    record_activity(db, admin, "cancelled" if verb == "annulee" else "updated", "training", session.id, f"Seance {verb} : {_label(session)}")
    db.commit()
    return training_read(session)


@router.post("/{session_id}/archive", response_model=TrainingRead, summary="Archiver ou restaurer une seance")
def archive_training(session_id: UUID, admin: AdminUser, db: DbSession) -> TrainingRead:
    session = get_or_404(db, TrainingSession, session_id, "Seance")
    session.archived_at = None if session.archived_at else datetime.now(UTC)
    record_activity(
        db, admin, "archived" if session.archived_at else "restored", "training", session.id,
        f"Seance {'archivee' if session.archived_at else 'restauree'} : {_label(session)}",
    )
    db.commit()
    return training_read(session)


@router.put("/{session_id}/attendance", response_model=TrainingDetail, summary="Presences et donnees physiques")
def save_attendance(session_id: UUID, payload: AttendanceInputList, admin: AdminUser, db: DbSession) -> TrainingDetail:
    session = get_or_404(db, TrainingSession, session_id, "Seance")
    if session.status == TrainingStatus.CANCELLED:
        raise AppError(422, "validation_error", "Impossible de saisir les presences d'une seance annulee")
    ids = [row.player_id for row in payload.rows]
    if len(ids) != len(set(ids)):
        raise AppError(422, "validation_error", "Un joueur apparait plusieurs fois")
    players = {player.id: player for player in db.scalars(select(Player).where(Player.id.in_(ids)))} if ids else {}
    for row in payload.rows:
        player = players.get(row.player_id)
        if player is None or player.team_id != session.team_id:
            raise AppError(422, "validation_error", "Chaque participant doit appartenir a l'equipe de la seance")
        if row.minutes is not None and row.minutes > session.duration_min:
            raise AppError(
                422, "validation_error",
                f"{player.first_name} {player.last_name} : minutes superieures a la duree de la seance",
            )
    session.attendance.clear()
    db.flush()
    for row in payload.rows:
        session.attendance.append(TrainingAttendance(**row.model_dump()))
    db.flush()
    db.refresh(session)
    record_activity(db, admin, "updated", "training", session.id, f"Presences enregistrees : {_label(session)}")
    db.commit()
    db.refresh(session)
    return _detail(session)
