"""Schemas d'entree de l'espace STAFF (les sorties sont des dictionnaires documentes)."""
from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models.medical import InjuryContext, InjurySeverity, InjuryStatus, ReturnDecision
from app.models.sport import AbsenceType, Position
from app.schemas.common import CleanStr
from app.schemas.sport import PlayerStatInput

FORMATIONS = ("4-3-3", "4-4-2", "4-2-3-1", "3-5-2", "3-4-3", "5-3-2", "4-1-4-1")


class LineupRow(BaseModel):
    player_id: UUID
    is_starter: bool = False
    position: Position | None = None
    lineup_slot: Annotated[int | None, Field(ge=0, le=10)] = None

    @model_validator(mode="after")
    def slot_only_for_starters(self):
        if not self.is_starter:
            self.lineup_slot = None
        return self


class LineupInput(BaseModel):
    formation: Annotated[str, Field(max_length=10)]
    rows: list[LineupRow] = Field(max_length=30)

    @model_validator(mode="after")
    def check_lineup(self):
        if self.formation not in FORMATIONS:
            raise ValueError(f"Schema inconnu ; schemas proposes : {', '.join(FORMATIONS)}")
        ids = [row.player_id for row in self.rows]
        if len(ids) != len(set(ids)):
            raise ValueError("Un joueur apparait plusieurs fois dans la composition")
        starters = [row for row in self.rows if row.is_starter]
        if len(starters) > 11:
            raise ValueError("Une composition ne peut pas compter plus de 11 titulaires")
        slots = [row.lineup_slot for row in starters if row.lineup_slot is not None]
        if len(slots) != len(set(slots)):
            raise ValueError("Deux titulaires occupent le meme poste sur le terrain")
        return self


class StatsInput(BaseModel):
    """Statistiques individuelles d'un match : la composition n'est pas modifiee ici."""

    rows: list[PlayerStatInput] = Field(max_length=30)


class InjuryCreate(BaseModel):
    player_id: UUID
    injury_date: date
    injury_type: Annotated[CleanStr, Field(min_length=2, max_length=80)]
    body_area: Annotated[CleanStr, Field(min_length=2, max_length=80)]
    side: Annotated[str | None, Field(pattern="^(left|right|both|none)$")] = None
    mechanism: Annotated[CleanStr | None, Field(max_length=160)] = None
    context: InjuryContext
    severity: InjurySeverity
    status: InjuryStatus = InjuryStatus.INJURED
    expected_return_date: date | None = None
    confidential_notes: Annotated[CleanStr | None, Field(max_length=4000)] = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.injury_date > date.today():
            raise ValueError("La date de la blessure ne peut pas etre dans le futur")
        if self.status == InjuryStatus.FIT:
            raise ValueError("Un nouveau dossier ne peut pas etre ouvert au statut « apte »")
        return self


class InjuryPatch(BaseModel):
    injury_type: Annotated[CleanStr | None, Field(min_length=2, max_length=80)] = None
    body_area: Annotated[CleanStr | None, Field(min_length=2, max_length=80)] = None
    side: Annotated[str | None, Field(pattern="^(left|right|both|none)$")] = None
    mechanism: Annotated[CleanStr | None, Field(max_length=160)] = None
    context: InjuryContext | None = None
    severity: InjurySeverity | None = None
    expected_return_date: date | None = None
    actual_return_date: date | None = None
    confidential_notes: Annotated[CleanStr | None, Field(max_length=4000)] = None


class InjuryFollowUp(BaseModel):
    update_date: date
    stage: InjuryStatus
    note: Annotated[CleanStr | None, Field(max_length=4000)] = None
    return_decision: ReturnDecision | None = None
    decided_by: Annotated[CleanStr | None, Field(max_length=120)] = None

    @model_validator(mode="after")
    def check_date(self):
        if self.update_date > date.today():
            raise ValueError("La date de suivi ne peut pas etre dans le futur")
        return self


class StaffAbsenceInput(BaseModel):
    player_id: UUID | None = None
    type: AbsenceType | None = None
    start_date: date | None = None
    end_date: date | None = None
    note: Annotated[CleanStr | None, Field(max_length=255)] = None


class GpsImportInput(BaseModel):
    csv: Annotated[str, Field(min_length=1, max_length=200_000)]
    confirm: bool = False
