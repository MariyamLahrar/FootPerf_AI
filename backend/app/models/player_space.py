"""Espace PLAYER : bien-etre quotidien, RPE declare, objectifs personnels, notifications.

Ces donnees appartiennent au joueur connecte. Elles ne modifient jamais les donnees
officielles (statistiques de match, presences, GPS) saisies par les utilisateurs habilites.
"""
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.sport import Player, TrainingSession
from app.models.types import TimestampMixin, enum_type


class GoalCategory(StrEnum):
    TECHNICAL = "technical"
    PHYSICAL = "physical"
    ATTENDANCE = "attendance"
    WELLNESS = "wellness"
    OTHER = "other"


class GoalMetric(StrEnum):
    """Indicateur suivi automatiquement (ou ``manual`` : progression saisie par le joueur)."""

    PASS_ACCURACY = "pass_accuracy"  # % sur les matchs depuis le debut de l'objectif
    GOALS = "goals"
    ASSISTS = "assists"
    MINUTES = "minutes"
    TRAINING_ATTENDANCE = "training_attendance"  # % de presence aux seances
    SLEEP_HOURS = "sleep_hours"  # moyenne declaree
    WELLNESS_SCORE = "wellness_score"  # moyenne du score 5-25
    WELLNESS_STREAK = "wellness_streak"  # nombre de questionnaires completes
    MANUAL = "manual"


class GoalStatus(StrEnum):
    ACTIVE = "active"
    ACHIEVED = "achieved"
    ARCHIVED = "archived"


class WellnessEntry(TimestampMixin, Base):
    """Questionnaire quotidien. Echelles 1 a 5 (voir app/services/wellness.py pour le sens)."""

    __tablename__ = "wellness_entries"
    __table_args__ = (
        UniqueConstraint("player_id", "entry_date", name="uq_wellness_player_day"),
        CheckConstraint("sleep_hours >= 0 AND sleep_hours <= 14", name="ck_wellness_sleep_hours"),
        CheckConstraint(
            "sleep_quality BETWEEN 1 AND 5 AND fatigue BETWEEN 1 AND 5 AND stress BETWEEN 1 AND 5 "
            "AND mood BETWEEN 1 AND 5 AND soreness BETWEEN 1 AND 5 AND motivation BETWEEN 1 AND 5",
            name="ck_wellness_scales",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    player_id: Mapped[UUID] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    sleep_hours: Mapped[float] = mapped_column(Float, nullable=False)
    sleep_quality: Mapped[int] = mapped_column(Integer, nullable=False)
    fatigue: Mapped[int] = mapped_column(Integer, nullable=False)
    stress: Mapped[int] = mapped_column(Integer, nullable=False)
    mood: Mapped[int] = mapped_column(Integer, nullable=False)
    soreness: Mapped[int] = mapped_column(Integer, nullable=False)
    motivation: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(500))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    player: Mapped[Player] = relationship()


class PlayerRpeReport(TimestampMixin, Base):
    """RPE declare par le joueur apres une seance (perception personnelle de l'effort).

    Distinct du RPE officiel saisi par le staff dans ``training_attendance``.
    """

    __tablename__ = "player_rpe_reports"
    __table_args__ = (
        UniqueConstraint("session_id", "player_id", name="uq_rpe_report_session_player"),
        CheckConstraint("rpe BETWEEN 1 AND 10", name="ck_rpe_report_range"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[UUID] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rpe: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(300))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    session: Mapped[TrainingSession] = relationship()


class PlayerGoal(TimestampMixin, Base):
    """Objectif personnel : n'affecte jamais les statistiques officielles."""

    __tablename__ = "player_goals"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    player_id: Mapped[UUID] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[GoalCategory] = mapped_column(enum_type(GoalCategory, "goal_category"), nullable=False)
    metric: Mapped[GoalMetric] = mapped_column(enum_type(GoalMetric, "goal_metric"), nullable=False)
    target_value: Mapped[float] = mapped_column(Float, nullable=False)
    manual_value: Mapped[float | None] = mapped_column(Float)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    deadline: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[GoalStatus] = mapped_column(
        enum_type(GoalStatus, "goal_status"), nullable=False, default=GoalStatus.ACTIVE
    )
    achieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Notification(Base):
    """Notification personnelle. ``dedup_key`` empeche les doublons pour un meme evenement."""

    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "dedup_key", name="uq_notification_user_key"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    body: Mapped[str | None] = mapped_column(String(300))
    link: Mapped[str | None] = mapped_column(String(200))
    dedup_key: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
