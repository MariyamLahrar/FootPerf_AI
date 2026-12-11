"""Suivi medical confidentiel (espace STAFF, profil medical uniquement).

Separation stricte :
- ``injuries`` / ``injury_updates`` : dossier medical detaille (type, zone, mecanisme,
  observations, etapes de recuperation). Accessible uniquement aux utilisateurs dotes de la
  capacite ``view_medical`` ; jamais expose a l'ADMIN ni aux autres profils STAFF.
- ``player_absences`` (type ``medical``) : disponibilite sportive PARTAGEABLE (indisponible,
  dates), sans aucun detail medical. Chaque blessure est reliee a une absence synchronisee.
- ``medical_access_logs`` : tracabilite des consultations et modifications sensibles.

Aucun diagnostic n'est genere automatiquement : toutes les donnees sont saisies par le
personnel habilite.
"""
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.sport import Player, PlayerAbsence
from app.models.types import TimestampMixin, enum_type


class InjuryStatus(StrEnum):
    INJURED = "injured"  # blesse : indisponible
    REHAB = "rehab"  # en readaptation : indisponible
    RETURN_TO_TRAINING = "return_to_training"  # reprise de l'entrainement : disponibilite limitee
    FIT = "fit"  # apte : disponible


class InjurySeverity(StrEnum):
    MINOR = "minor"  # 1 a 7 jours d'absence estimes
    MODERATE = "moderate"  # 8 a 28 jours
    SEVERE = "severe"  # plus de 28 jours


class InjuryContext(StrEnum):
    TRAINING = "training"
    MATCH = "match"
    OTHER = "other"


class ReturnDecision(StrEnum):
    NOT_CLEARED = "not_cleared"
    CLEARED_TRAINING = "cleared_training"
    CLEARED_MATCH = "cleared_match"


class Injury(TimestampMixin, Base):
    __tablename__ = "injuries"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    player_id: Mapped[UUID] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True)
    absence_id: Mapped[UUID | None] = mapped_column(ForeignKey("player_absences.id", ondelete="SET NULL"))
    recorded_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    injury_date: Mapped[date] = mapped_column(Date, nullable=False)
    injury_type: Mapped[str] = mapped_column(String(80), nullable=False)
    body_area: Mapped[str] = mapped_column(String(80), nullable=False)
    side: Mapped[str | None] = mapped_column(String(10))
    mechanism: Mapped[str | None] = mapped_column(String(160))
    context: Mapped[InjuryContext] = mapped_column(enum_type(InjuryContext, "injury_context"), nullable=False)
    severity: Mapped[InjurySeverity] = mapped_column(enum_type(InjurySeverity, "injury_severity"), nullable=False)
    status: Mapped[InjuryStatus] = mapped_column(
        enum_type(InjuryStatus, "injury_status"), nullable=False, default=InjuryStatus.INJURED
    )
    expected_return_date: Mapped[date | None] = mapped_column(Date)
    actual_return_date: Mapped[date | None] = mapped_column(Date)
    confidential_notes: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    player: Mapped[Player] = relationship()
    absence: Mapped[PlayerAbsence | None] = relationship()
    updates: Mapped[list["InjuryUpdate"]] = relationship(
        back_populates="injury", cascade="all, delete-orphan", order_by="InjuryUpdate.update_date"
    )


class InjuryUpdate(Base):
    """Etape de suivi : evolution du statut, observation confidentielle, decision de retour."""

    __tablename__ = "injury_updates"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    injury_id: Mapped[UUID] = mapped_column(ForeignKey("injuries.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    update_date: Mapped[date] = mapped_column(Date, nullable=False)
    stage: Mapped[InjuryStatus] = mapped_column(enum_type(InjuryStatus, "injury_update_stage"), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    return_decision: Mapped[ReturnDecision | None] = mapped_column(enum_type(ReturnDecision, "return_decision"))
    decided_by: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    injury: Mapped[Injury] = relationship(back_populates="updates")


class MedicalAccessLog(Base):
    """Journal des acces aux donnees medicales (consultation, creation, modification)."""

    __tablename__ = "medical_access_logs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    player_id: Mapped[UUID | None] = mapped_column(ForeignKey("players.id", ondelete="SET NULL"))
    injury_id: Mapped[UUID | None] = mapped_column(ForeignKey("injuries.id", ondelete="SET NULL"))
    detail: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
