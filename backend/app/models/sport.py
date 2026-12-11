"""Domaine sportif : equipes, staff, joueurs, absences, matchs, entrainements.

Le champ ``is_demo`` identifie les donnees synthetiques de demonstration.
"""
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.types import TimestampMixin, enum_type


# --------------------------------------------------------------------------- enums
class TeamStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class StaffProfile(StrEnum):
    COACH = "coach"
    PHYSICAL_TRAINER = "physical_trainer"
    PERFORMANCE_ANALYST = "performance_analyst"
    MEDICAL = "medical"


class StaffStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class Position(StrEnum):
    GK = "GK"
    CB = "CB"
    LB = "LB"
    RB = "RB"
    DM = "DM"
    CM = "CM"
    AM = "AM"
    LW = "LW"
    RW = "RW"
    ST = "ST"


POSITION_GROUPS: dict[Position, str] = {
    Position.GK: "Gardiens",
    Position.CB: "Défenseurs",
    Position.LB: "Défenseurs",
    Position.RB: "Défenseurs",
    Position.DM: "Milieux",
    Position.CM: "Milieux",
    Position.AM: "Milieux",
    Position.LW: "Attaquants",
    Position.RW: "Attaquants",
    Position.ST: "Attaquants",
}


class StrongFoot(StrEnum):
    LEFT = "left"
    RIGHT = "right"
    BOTH = "both"


class SportStatus(StrEnum):
    PROFESSIONAL = "professional"
    AMATEUR = "amateur"
    ACADEMY = "academy"
    LOANED = "loaned"


class RecordStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class AbsenceType(StrEnum):
    MEDICAL = "medical"  # motif confidentiel : aucun detail n'est expose a l'ADMIN
    SUSPENSION = "suspension"
    AUTHORIZED = "authorized"
    INTERNATIONAL = "international"
    PERSONAL = "personal"


class MatchStatus(StrEnum):
    SCHEDULED = "scheduled"
    PLAYED = "played"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"


class TrainingType(StrEnum):
    TECHNICAL = "technical"
    TACTICAL = "tactical"
    PHYSICAL = "physical"
    RECOVERY = "recovery"
    MATCH_PREP = "match_prep"


class Intensity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TrainingStatus(StrEnum):
    PLANNED = "planned"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class AttendanceStatus(StrEnum):
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"
    EXCUSED = "excused"


# --------------------------------------------------------------------------- tables
staff_team_assignments = Table(
    "staff_team_assignments",
    Base.metadata,
    Column("staff_id", ForeignKey("staff_members.id", ondelete="CASCADE"), primary_key=True),
    Column("team_id", ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True),
)


class Team(TimestampMixin, Base):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("name", "season", name="uq_teams_name_season"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    logo: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    season: Mapped[str] = mapped_column(String(9), nullable=False, index=True)
    competition: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[TeamStatus] = mapped_column(
        enum_type(TeamStatus, "team_status"), nullable=False, default=TeamStatus.ACTIVE
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    players: Mapped[list["Player"]] = relationship(back_populates="team")
    staff: Mapped[list["StaffMember"]] = relationship(
        secondary=staff_team_assignments, back_populates="teams"
    )


class StaffMember(TimestampMixin, Base):
    __tablename__ = "staff_members"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True
    )
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(30))
    profile: Mapped[StaffProfile] = mapped_column(
        enum_type(StaffProfile, "staff_profile"), nullable=False
    )
    responsibilities: Mapped[str | None] = mapped_column(Text)
    status: Mapped[StaffStatus] = mapped_column(
        enum_type(StaffStatus, "staff_status"), nullable=False, default=StaffStatus.ACTIVE
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    teams: Mapped[list[Team]] = relationship(
        secondary=staff_team_assignments, back_populates="staff"
    )


class Player(TimestampMixin, Base):
    __tablename__ = "players"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True
    )
    team_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), index=True
    )
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    photo: Mapped[str | None] = mapped_column(Text)
    birth_date: Mapped[date | None] = mapped_column(Date)
    nationality: Mapped[str | None] = mapped_column(String(60))
    jersey_number: Mapped[int | None] = mapped_column(Integer)
    primary_position: Mapped[Position] = mapped_column(
        enum_type(Position, "player_position"), nullable=False
    )
    secondary_position: Mapped[Position | None] = mapped_column(
        enum_type(Position, "player_secondary_position")
    )
    strong_foot: Mapped[StrongFoot | None] = mapped_column(enum_type(StrongFoot, "strong_foot"))
    height_cm: Mapped[int | None] = mapped_column(Integer)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    joined_at: Mapped[date | None] = mapped_column(Date)
    sport_status: Mapped[SportStatus] = mapped_column(
        enum_type(SportStatus, "sport_status"), nullable=False, default=SportStatus.PROFESSIONAL
    )
    status: Mapped[RecordStatus] = mapped_column(
        enum_type(RecordStatus, "player_status"), nullable=False, default=RecordStatus.ACTIVE
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    team: Mapped[Team | None] = relationship(back_populates="players")
    absences: Mapped[list["PlayerAbsence"]] = relationship(
        back_populates="player", cascade="all, delete-orphan"
    )


class PlayerAbsence(TimestampMixin, Base):
    """Indisponibilite d'un joueur. Pour le type medical, aucun diagnostic n'est stocke ici."""

    __tablename__ = "player_absences"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    player_id: Mapped[UUID] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[AbsenceType] = mapped_column(enum_type(AbsenceType, "absence_type"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(255))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    player: Mapped[Player] = relationship(back_populates="absences")


class Match(TimestampMixin, Base):
    __tablename__ = "matches"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    team_id: Mapped[UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    opponent: Mapped[str] = mapped_column(String(100), nullable=False)
    kickoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    venue: Mapped[str | None] = mapped_column(String(120))
    competition: Mapped[str | None] = mapped_column(String(100))
    season: Mapped[str] = mapped_column(String(9), nullable=False, index=True)
    is_home: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    goals_for: Mapped[int | None] = mapped_column(Integer)
    goals_against: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[MatchStatus] = mapped_column(
        enum_type(MatchStatus, "match_status"), nullable=False, default=MatchStatus.SCHEDULED
    )
    notes: Mapped[str | None] = mapped_column(Text)
    formation: Mapped[str | None] = mapped_column(String(10))  # schema de composition, ex. "4-3-3"
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    team: Mapped[Team] = relationship()
    stats: Mapped[list["MatchPlayerStat"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class MatchPlayerStat(Base):
    __tablename__ = "match_player_stats"
    __table_args__ = (UniqueConstraint("match_id", "player_id", name="uq_match_player"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    match_id: Mapped[UUID] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[UUID] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_starter: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    position: Mapped[Position | None] = mapped_column(enum_type(Position, "match_position"))
    lineup_slot: Mapped[int | None] = mapped_column(Integer)  # emplacement sur le terrain (0-10, titulaires)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    goals: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    assists: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    shots: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    shots_on_target: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passes_attempted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passes_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dribbles_attempted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dribbles_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duels: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duels_won: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tackles: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    interceptions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fouls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    yellow_cards: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    red_cards: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    xg: Mapped[float | None] = mapped_column(Float)
    xa: Mapped[float | None] = mapped_column(Float)

    match: Mapped[Match] = relationship(back_populates="stats")
    player: Mapped[Player] = relationship()


class TrainingSession(TimestampMixin, Base):
    __tablename__ = "training_sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    team_id: Mapped[UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[TrainingType] = mapped_column(enum_type(TrainingType, "training_type"), nullable=False)
    intensity: Mapped[Intensity] = mapped_column(enum_type(Intensity, "training_intensity"), nullable=False)
    objective: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(120))
    exercises: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # [{name, duration_min, intensity, notes}]
    status: Mapped[TrainingStatus] = mapped_column(
        enum_type(TrainingStatus, "training_status"), nullable=False, default=TrainingStatus.PLANNED
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    team: Mapped[Team] = relationship()
    attendance: Mapped[list["TrainingAttendance"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class TrainingAttendance(Base):
    """Presence et donnees physiques d'un joueur a une seance. sRPE = RPE x minutes."""

    __tablename__ = "training_attendance"
    __table_args__ = (UniqueConstraint("session_id", "player_id", name="uq_training_player"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[UUID] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[AttendanceStatus] = mapped_column(
        enum_type(AttendanceStatus, "attendance_status"), nullable=False
    )
    minutes: Mapped[int | None] = mapped_column(Integer)
    distance_km: Mapped[float | None] = mapped_column(Float)
    max_speed_kmh: Mapped[float | None] = mapped_column(Float)
    sprints: Mapped[int | None] = mapped_column(Integer)
    accelerations: Mapped[int | None] = mapped_column(Integer)
    rpe: Mapped[int | None] = mapped_column(Integer)
    avg_heart_rate: Mapped[int | None] = mapped_column(Integer)
    max_heart_rate: Mapped[int | None] = mapped_column(Integer)

    session: Mapped[TrainingSession] = relationship(back_populates="attendance")
    player: Mapped[Player] = relationship()

    @property
    def srpe(self) -> int | None:
        if self.rpe is None or self.status not in (AttendanceStatus.PRESENT, AttendanceStatus.LATE):
            return None
        minutes = self.minutes if self.minutes is not None else self.session.duration_min
        return self.rpe * minutes


class ActivityLog(Base):
    """Journal des operations d'administration (affiche dans « Dernieres activites »)."""

    __tablename__ = "activity_logs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36))
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
