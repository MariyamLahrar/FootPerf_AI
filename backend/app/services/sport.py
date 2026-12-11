"""Regles metier partagees : disponibilite, indicateurs derives, serialisation."""
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.sport import (
    AbsenceType,
    AttendanceStatus,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    PlayerAbsence,
    StaffMember,
    Team,
    TrainingAttendance,
    TrainingSession,
)
from app.models.user import User, UserRole
from app.schemas.sport import (
    AbsenceRead,
    Availability,
    MatchRead,
    PlayerRead,
    PlayerStatRead,
    Ref,
    StaffRead,
    TeamRead,
    TrainingRead,
)

STAT_FIELDS = (
    "minutes", "goals", "assists", "shots", "shots_on_target", "passes_attempted",
    "passes_completed", "dribbles_attempted", "dribbles_completed", "duels", "duels_won",
    "tackles", "interceptions", "fouls", "yellow_cards", "red_cards",
)


# ------------------------------------------------------------------ calculs generiques
def ratio(part: float | None, whole: float | None) -> float | None:
    """Pourcentage arrondi, ou None si le denominateur est absent ou nul."""
    if not whole or part is None:
        return None
    return round(100 * part / whole, 1)


def per90(value: float | None, minutes: float | None) -> float | None:
    if not minutes or value is None:
        return None
    return round(value * 90 / minutes, 2)


def derived_indicators(stat: dict) -> dict[str, float | None]:
    """Indicateurs calcules uniquement lorsque les donnees necessaires existent."""
    minutes = stat.get("minutes") or 0
    return {
        "pass_accuracy": ratio(stat.get("passes_completed"), stat.get("passes_attempted")),
        "shot_accuracy": ratio(stat.get("shots_on_target"), stat.get("shots")),
        "conversion_rate": ratio(stat.get("goals"), stat.get("shots")),
        "dribble_success": ratio(stat.get("dribbles_completed"), stat.get("dribbles_attempted")),
        "duel_success": ratio(stat.get("duels_won"), stat.get("duels")),
        "goal_contributions": (stat.get("goals") or 0) + (stat.get("assists") or 0),
        "goals_per90": per90(stat.get("goals"), minutes),
        "assists_per90": per90(stat.get("assists"), minutes),
        "xg_per90": per90(stat.get("xg"), minutes),
        "xa_per90": per90(stat.get("xa"), minutes),
        "defensive_actions_per90": per90(
            (stat.get("tackles") or 0) + (stat.get("interceptions") or 0), minutes
        ),
    }


def match_result(match: Match) -> str | None:
    if match.status != MatchStatus.PLAYED or match.goals_for is None or match.goals_against is None:
        return None
    if match.goals_for > match.goals_against:
        return "W"
    if match.goals_for < match.goals_against:
        return "L"
    return "D"


def age_on(birth_date: date | None, today: date | None = None) -> int | None:
    if birth_date is None:
        return None
    today = today or date.today()
    return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))


# ------------------------------------------------------------------ disponibilite
def active_absences(db: Session, player_ids: Iterable[UUID] | None = None, on: date | None = None) -> dict[UUID, PlayerAbsence]:
    """Absence en cours (la plus longue) pour chaque joueur concerne."""
    on = on or date.today()
    statement = select(PlayerAbsence).where(
        PlayerAbsence.start_date <= on,
        (PlayerAbsence.end_date.is_(None)) | (PlayerAbsence.end_date >= on),
    )
    if player_ids is not None:
        ids = list(player_ids)
        if not ids:
            return {}
        statement = statement.where(PlayerAbsence.player_id.in_(ids))
    result: dict[UUID, PlayerAbsence] = {}
    for absence in db.scalars(statement.order_by(PlayerAbsence.start_date)):
        current = result.get(absence.player_id)
        if current is None or (current.end_date is not None and (absence.end_date is None or absence.end_date > current.end_date)):
            result[absence.player_id] = absence
    return result


def availability_of(absence: PlayerAbsence | None) -> Availability:
    if absence is None:
        return Availability(status="available")
    return Availability(status="unavailable", reason=absence.type, until=absence.end_date)


def absence_read(absence: PlayerAbsence, today: date | None = None) -> AbsenceRead:
    today = today or date.today()
    player = absence.player
    confidential = absence.type == AbsenceType.MEDICAL
    return AbsenceRead(
        id=absence.id,
        player_id=player.id,
        player_name=f"{player.first_name} {player.last_name}",
        team_name=player.team.name if player.team else None,
        type=absence.type,
        start_date=absence.start_date,
        end_date=absence.end_date,
        note=None if confidential else absence.note,
        is_active=absence.start_date <= today and (absence.end_date is None or absence.end_date >= today),
        confidential=confidential,
    )


# ------------------------------------------------------------------ serialisation
def team_reads(db: Session, teams: list[Team]) -> list[TeamRead]:
    ids = [team.id for team in teams]
    players = dict(
        db.execute(
            select(Player.team_id, func.count(Player.id))
            .where(Player.team_id.in_(ids), Player.status == "active")
            .group_by(Player.team_id)
        ).all()
    ) if ids else {}
    reads = []
    for team in teams:
        read = TeamRead.model_validate(team)
        read.players_count = players.get(team.id, 0)
        read.staff_count = sum(1 for member in team.staff if member.status != "archived")
        reads.append(read)
    return reads


def staff_read(member: StaffMember, user_email: str | None = None) -> StaffRead:
    return StaffRead(
        id=member.id,
        first_name=member.first_name,
        last_name=member.last_name,
        email=member.email,
        phone=member.phone,
        profile=member.profile,
        responsibilities=member.responsibilities,
        user_id=member.user_id,
        status=member.status,
        is_demo=member.is_demo,
        teams=[Ref(id=team.id, name=team.name) for team in sorted(member.teams, key=lambda t: t.name)],
        user_email=user_email,
        created_at=member.created_at,
    )


def user_emails(db: Session, user_ids: Iterable[UUID | None]) -> dict[UUID, str]:
    ids = [user_id for user_id in user_ids if user_id]
    if not ids:
        return {}
    return dict(db.execute(select(User.id, User.email).where(User.id.in_(ids))).all())


def player_reads(db: Session, players: list[Player]) -> list[PlayerRead]:
    absences = active_absences(db, [player.id for player in players])
    emails = user_emails(db, [player.user_id for player in players])
    return [
        PlayerRead(
            **{field: getattr(player, field) for field in PlayerRead.model_fields if hasattr(player, field) and field not in ("availability", "age", "team_name", "user_email")},
            team_name=player.team.name if player.team else None,
            user_email=emails.get(player.user_id) if player.user_id else None,
            age=age_on(player.birth_date),
            availability=availability_of(absences.get(player.id)),
        )
        for player in players
    ]


def match_read(match: Match, participants: int = 0) -> MatchRead:
    return MatchRead(
        id=match.id,
        team_id=match.team_id,
        team_name=match.team.name,
        opponent=match.opponent,
        kickoff_at=match.kickoff_at,
        venue=match.venue,
        competition=match.competition,
        season=match.season,
        is_home=match.is_home,
        goals_for=match.goals_for,
        goals_against=match.goals_against,
        status=match.status,
        notes=match.notes,
        formation=match.formation,
        result=match_result(match),
        participants=participants,
        archived_at=match.archived_at,
        is_demo=match.is_demo,
    )


def stat_read(stat: MatchPlayerStat) -> PlayerStatRead:
    values = {field: getattr(stat, field) for field in (*STAT_FIELDS, "xg", "xa")}
    return PlayerStatRead(
        player_id=stat.player_id,
        is_starter=stat.is_starter,
        position=stat.position,
        **values,
        player_name=f"{stat.player.first_name} {stat.player.last_name}",
        jersey_number=stat.player.jersey_number,
        primary_position=stat.player.primary_position,
        derived=derived_indicators(values),
    )


def training_read(session: TrainingSession) -> TrainingRead:
    present = [
        row for row in session.attendance
        if row.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE)
    ]
    loads = [row.srpe for row in present if row.srpe is not None]
    return TrainingRead(
        id=session.id,
        team_id=session.team_id,
        team_name=session.team.name,
        starts_at=session.starts_at,
        duration_min=session.duration_min,
        type=session.type,
        intensity=session.intensity,
        objective=session.objective,
        description=session.description,
        location=session.location,
        status=session.status,
        exercises=session.exercises,
        participants=len(session.attendance),
        present=len(present),
        total_load=sum(loads) if loads else None,
        archived_at=session.archived_at,
        is_demo=session.is_demo,
    )


# ------------------------------------------------------------------ validations croisees
def ensure_team(db: Session, team_id: UUID | None) -> Team | None:
    if team_id is None:
        return None
    team = db.get(Team, team_id)
    if team is None:
        raise AppError(422, "validation_error", "Equipe introuvable")
    return team


def ensure_linkable_user(db: Session, user_id: UUID | None, role: UserRole, current_owner: UUID | None = None) -> None:
    """Verifie qu'un compte peut etre associe a un profil (bon role, pas deja associe)."""
    if user_id is None:
        return
    user = db.get(User, user_id)
    if user is None:
        raise AppError(422, "validation_error", "Compte introuvable")
    if user.role != role:
        raise AppError(422, "validation_error", f"Le compte doit avoir le role {role.value.upper()}")
    staff_owner = db.scalar(select(StaffMember.id).where(StaffMember.user_id == user_id))
    player_owner = db.scalar(select(Player.id).where(Player.user_id == user_id))
    owner = staff_owner or player_owner
    if owner is not None and owner != current_owner:
        raise AppError(409, "conflict", "Ce compte est deja associe a un autre profil")


def ensure_unique_jersey(db: Session, team_id: UUID | None, number: int | None, player_id: UUID | None = None) -> None:
    if team_id is None or number is None:
        return
    statement = select(Player.id).where(
        Player.team_id == team_id, Player.jersey_number == number, Player.status == "active"
    )
    if player_id is not None:
        statement = statement.where(Player.id != player_id)
    if db.scalar(statement) is not None:
        raise AppError(409, "conflict", f"Le numero {number} est deja attribue dans cette equipe")


# ------------------------------------------------------------------ agregats joueurs
def aggregate_player_stats(rows: Iterable[MatchPlayerStat]) -> dict[UUID, dict]:
    totals: dict[UUID, dict] = defaultdict(lambda: defaultdict(float))
    for row in rows:
        target = totals[row.player_id]
        target["matches"] += 1
        target["starts"] += 1 if row.is_starter else 0
        for field in STAT_FIELDS:
            target[field] += getattr(row, field)
        for field in ("xg", "xa"):
            value = getattr(row, field)
            if value is not None:
                target[field] += value
                target[f"{field}_count"] += 1
    result = {}
    for player_id, values in totals.items():
        clean = {key: (round(value, 2) if isinstance(value, float) and not value.is_integer() else int(value)) for key, value in values.items()}
        for field in ("xg", "xa"):
            if not values.get(f"{field}_count"):
                clean[field] = None
            clean.pop(f"{field}_count", None)
        clean.update(derived_indicators(clean))
        result[player_id] = clean
    return result


def aggregate_training(rows: Iterable[TrainingAttendance]) -> dict[UUID, dict]:
    totals: dict[UUID, dict] = defaultdict(lambda: {"sessions": 0, "present": 0, "load": 0, "distance_km": 0.0, "top_speed": None, "rpe_sum": 0, "rpe_count": 0})
    for row in rows:
        target = totals[row.player_id]
        target["sessions"] += 1
        if row.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE):
            target["present"] += 1
            if row.srpe is not None:
                target["load"] += row.srpe
            if row.distance_km is not None:
                target["distance_km"] += row.distance_km
            if row.max_speed_kmh is not None:
                target["top_speed"] = max(target["top_speed"] or 0, row.max_speed_kmh)
            if row.rpe is not None:
                target["rpe_sum"] += row.rpe
                target["rpe_count"] += 1
    result = {}
    for player_id, values in totals.items():
        result[player_id] = {
            "training_sessions": values["sessions"],
            "training_attendance_rate": ratio(values["present"], values["sessions"]),
            "training_load": values["load"],
            "training_distance_km": round(values["distance_km"], 1),
            "top_speed_kmh": values["top_speed"],
            "avg_rpe": round(values["rpe_sum"] / values["rpe_count"], 1) if values["rpe_count"] else None,
        }
    return result
