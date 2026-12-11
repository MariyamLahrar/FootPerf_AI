"""Entrees de l'espace PLAYER (les sorties sont des agregats calcules cote serveur)."""
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.player_space import GoalCategory, GoalMetric, GoalStatus
from app.schemas.common import CleanStr, ImageData

Scale = Annotated[int, Field(ge=1, le=5)]


class PlayerProfileUpdate(BaseModel):
    """Seules les informations personnelles autorisees : equipe, poste, numero et statut
    medical restent sous le controle des utilisateurs habilites (champs refuses)."""

    model_config = ConfigDict(extra="forbid")

    photo: ImageData = None
    birth_date: date | None = None
    nationality: Annotated[CleanStr | None, Field(max_length=60)] = None

    @field_validator("birth_date")
    @classmethod
    def plausible_birth_date(cls, value: date | None) -> date | None:
        if value is None:
            return value
        today = date.today()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if not 10 <= age <= 60:
            raise ValueError("La date de naissance doit correspondre a un age entre 10 et 60 ans")
        return value


class WellnessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sleep_hours: Annotated[float, Field(ge=0, le=14)]
    sleep_quality: Scale
    fatigue: Scale
    stress: Scale
    mood: Scale
    soreness: Scale
    motivation: Scale
    comment: Annotated[CleanStr | None, Field(max_length=500)] = None

    @field_validator("sleep_hours")
    @classmethod
    def half_hours(cls, value: float) -> float:
        return round(value * 4) / 4  # pas de 15 minutes


class RpeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rpe: Annotated[int, Field(ge=1, le=10)]
    comment: Annotated[CleanStr | None, Field(max_length=300)] = None


PERCENT_METRICS = {GoalMetric.PASS_ACCURACY, GoalMetric.TRAINING_ATTENDANCE}


def _check_target(metric: GoalMetric | None, target: float | None) -> None:
    if metric is None or target is None:
        return
    if metric in PERCENT_METRICS and target > 100:
        raise ValueError("Un objectif en pourcentage ne peut pas depasser 100")
    if metric == GoalMetric.SLEEP_HOURS and target > 14:
        raise ValueError("L'objectif de sommeil ne peut pas depasser 14 h")
    if metric == GoalMetric.WELLNESS_SCORE and not 5 <= target <= 25:
        raise ValueError("Le score de bien-etre cible doit etre compris entre 5 et 25")


class GoalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[CleanStr, Field(min_length=3, max_length=120)]
    category: GoalCategory
    metric: GoalMetric
    target_value: Annotated[float, Field(gt=0, le=100000)]
    start_date: date | None = None
    deadline: date
    manual_value: Annotated[float | None, Field(ge=0, le=100000)] = None

    @model_validator(mode="after")
    def check(self):
        start = self.start_date or date.today()
        if self.deadline < start:
            raise ValueError("La date limite doit etre posterieure a la date de debut")
        if (self.deadline - start).days > 366:
            raise ValueError("La duree d'un objectif est limitee a un an")
        _check_target(self.metric, self.target_value)
        if self.metric != GoalMetric.MANUAL and self.manual_value is not None:
            raise ValueError("La progression manuelle est reservee aux objectifs « suivi manuel »")
        return self


class GoalUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[CleanStr | None, Field(min_length=3, max_length=120)] = None
    target_value: Annotated[float | None, Field(gt=0, le=100000)] = None
    deadline: date | None = None
    manual_value: Annotated[float | None, Field(ge=0, le=100000)] = None
    status: GoalStatus | None = None

    @field_validator("status")
    @classmethod
    def no_manual_achievement(cls, value: GoalStatus | None) -> GoalStatus | None:
        if value == GoalStatus.ACHIEVED:
            raise ValueError("Un objectif est marque atteint automatiquement selon sa progression")
        return value
