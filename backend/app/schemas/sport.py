"""Schemas du domaine sportif (equipes, staff, joueurs, matchs, entrainements)."""
from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.models.sport import (
    AbsenceType,
    AttendanceStatus,
    Intensity,
    MatchStatus,
    Position,
    RecordStatus,
    SportStatus,
    StaffProfile,
    StaffStatus,
    StrongFoot,
    TeamStatus,
    TrainingStatus,
    TrainingType,
)
from app.schemas.common import CleanStr, ImageData, Season

Name = Annotated[CleanStr, Field(min_length=1, max_length=80)]


class Ref(BaseModel):
    id: UUID
    name: str


# =========================================================================== Teams
class TeamBase(BaseModel):
    name: Annotated[CleanStr, Field(min_length=2, max_length=100)]
    logo: ImageData = None
    category: Annotated[CleanStr, Field(min_length=1, max_length=50)]
    season: Season
    competition: Annotated[CleanStr | None, Field(max_length=100)] = None
    description: Annotated[CleanStr | None, Field(max_length=2000)] = None


class TeamCreate(TeamBase):
    pass


class TeamUpdate(BaseModel):
    name: Annotated[CleanStr | None, Field(min_length=2, max_length=100)] = None
    logo: ImageData = None
    category: Annotated[CleanStr | None, Field(min_length=1, max_length=50)] = None
    season: Season | None = None
    competition: Annotated[CleanStr | None, Field(max_length=100)] = None
    description: Annotated[CleanStr | None, Field(max_length=2000)] = None
    status: TeamStatus | None = None


class TeamRead(TeamBase):
    id: UUID
    status: TeamStatus
    is_demo: bool
    players_count: int = 0
    staff_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class IdList(BaseModel):
    ids: list[UUID] = Field(default_factory=list, max_length=200)


# =========================================================================== Staff
class StaffBase(BaseModel):
    first_name: Name
    last_name: Name
    email: EmailStr | None = None
    phone: Annotated[CleanStr | None, Field(max_length=30, pattern=r"^[0-9+ ().-]{6,30}$")] = None
    profile: StaffProfile
    responsibilities: Annotated[CleanStr | None, Field(max_length=2000)] = None
    user_id: UUID | None = None


class StaffCreate(StaffBase):
    team_ids: list[UUID] = Field(default_factory=list)


class StaffUpdate(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None
    email: EmailStr | None = None
    phone: Annotated[CleanStr | None, Field(max_length=30, pattern=r"^[0-9+ ().-]{6,30}$")] = None
    profile: StaffProfile | None = None
    responsibilities: Annotated[CleanStr | None, Field(max_length=2000)] = None
    user_id: UUID | None = None
    status: StaffStatus | None = None
    team_ids: list[UUID] | None = None


class StaffRead(StaffBase):
    id: UUID
    status: StaffStatus
    is_demo: bool
    teams: list[Ref] = Field(default_factory=list)
    user_email: str | None = None
    created_at: datetime


# =========================================================================== Players
class PlayerBase(BaseModel):
    first_name: Name
    last_name: Name
    photo: ImageData = None
    birth_date: date | None = None
    nationality: Annotated[CleanStr | None, Field(max_length=60)] = None
    jersey_number: Annotated[int | None, Field(ge=1, le=99)] = None
    primary_position: Position
    secondary_position: Position | None = None
    strong_foot: StrongFoot | None = None
    height_cm: Annotated[int | None, Field(ge=140, le=220)] = None
    weight_kg: Annotated[float | None, Field(ge=40, le=130)] = None
    team_id: UUID | None = None
    joined_at: date | None = None
    sport_status: SportStatus = SportStatus.PROFESSIONAL
    user_id: UUID | None = None

    @model_validator(mode="after")
    def check_dates_and_positions(self):
        today = date.today()
        if self.birth_date and not (date(today.year - 50, 1, 1) <= self.birth_date <= date(today.year - 10, 12, 31)):
            raise ValueError("Date de naissance invalide (joueur de 10 a 50 ans)")
        if self.joined_at and self.joined_at > today:
            raise ValueError("La date d'integration ne peut pas etre dans le futur")
        if self.secondary_position and self.secondary_position == self.primary_position:
            raise ValueError("Le poste secondaire doit differer du poste principal")
        return self


class PlayerCreate(PlayerBase):
    pass


class PlayerUpdate(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None
    photo: ImageData = None
    birth_date: date | None = None
    nationality: Annotated[CleanStr | None, Field(max_length=60)] = None
    jersey_number: Annotated[int | None, Field(ge=1, le=99)] = None
    primary_position: Position | None = None
    secondary_position: Position | None = None
    strong_foot: StrongFoot | None = None
    height_cm: Annotated[int | None, Field(ge=140, le=220)] = None
    weight_kg: Annotated[float | None, Field(ge=40, le=130)] = None
    team_id: UUID | None = None
    joined_at: date | None = None
    sport_status: SportStatus | None = None
    status: RecordStatus | None = None
    user_id: UUID | None = None


class Availability(BaseModel):
    status: str  # available / unavailable
    reason: AbsenceType | None = None
    until: date | None = None


class PlayerRead(PlayerBase):
    id: UUID
    status: RecordStatus
    is_demo: bool
    team_name: str | None = None
    user_email: str | None = None
    age: int | None = None
    availability: Availability
    created_at: datetime


class PlayerImport(BaseModel):
    content: str = Field(min_length=1, max_length=500_000)


class ImportIssue(BaseModel):
    line: int
    message: str


class ImportResult(BaseModel):
    created: int
    errors: list[ImportIssue]


# =========================================================================== Absences
class AbsenceCreate(BaseModel):
    player_id: UUID
    type: AbsenceType
    start_date: date
    end_date: date | None = None
    note: Annotated[CleanStr | None, Field(max_length=255)] = None

    @model_validator(mode="after")
    def check_period(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("La date de fin doit etre posterieure a la date de debut")
        return self


class AbsenceUpdate(BaseModel):
    end_date: date | None = None
    note: Annotated[CleanStr | None, Field(max_length=255)] = None


class AbsenceRead(BaseModel):
    id: UUID
    player_id: UUID
    player_name: str
    team_name: str | None
    type: AbsenceType
    start_date: date
    end_date: date | None
    note: str | None  # toujours None pour un motif medical (confidentialite)
    is_active: bool
    confidential: bool


# =========================================================================== Matches
class MatchBase(BaseModel):
    team_id: UUID
    opponent: Annotated[CleanStr, Field(min_length=2, max_length=100)]
    kickoff_at: datetime
    venue: Annotated[CleanStr | None, Field(max_length=120)] = None
    competition: Annotated[CleanStr | None, Field(max_length=100)] = None
    season: Season
    is_home: bool = True
    goals_for: Annotated[int | None, Field(ge=0, le=30)] = None
    goals_against: Annotated[int | None, Field(ge=0, le=30)] = None
    status: MatchStatus = MatchStatus.SCHEDULED
    notes: Annotated[CleanStr | None, Field(max_length=2000)] = None
    formation: Annotated[str | None, Field(pattern=r"^[1-5](-[1-5]){2,4}$", max_length=10)] = None


def _check_match_scores(status: MatchStatus, goals_for: int | None, goals_against: int | None) -> None:
    if status == MatchStatus.PLAYED and (goals_for is None or goals_against is None):
        raise ValueError("Le score est obligatoire pour un match joue")
    if status != MatchStatus.PLAYED and (goals_for is not None or goals_against is not None):
        raise ValueError("Le score ne peut etre saisi que pour un match joue")


class MatchCreate(MatchBase):
    @model_validator(mode="after")
    def check_scores(self):
        _check_match_scores(self.status, self.goals_for, self.goals_against)
        return self


class MatchUpdate(BaseModel):
    team_id: UUID | None = None
    opponent: Annotated[CleanStr | None, Field(min_length=2, max_length=100)] = None
    kickoff_at: datetime | None = None
    venue: Annotated[CleanStr | None, Field(max_length=120)] = None
    competition: Annotated[CleanStr | None, Field(max_length=100)] = None
    season: Season | None = None
    is_home: bool | None = None
    goals_for: Annotated[int | None, Field(ge=0, le=30)] = None
    goals_against: Annotated[int | None, Field(ge=0, le=30)] = None
    status: MatchStatus | None = None
    notes: Annotated[CleanStr | None, Field(max_length=2000)] = None
    formation: Annotated[str | None, Field(pattern=r"^[1-5](-[1-5]){2,4}$", max_length=10)] = None


class MatchRead(MatchBase):
    id: UUID
    team_name: str
    result: str | None  # W / D / L
    participants: int = 0
    archived_at: datetime | None
    is_demo: bool


class PlayerStatInput(BaseModel):
    player_id: UUID
    is_starter: bool = False
    position: Position | None = None
    minutes: Annotated[int, Field(ge=0, le=130)] = 0
    goals: Annotated[int, Field(ge=0, le=15)] = 0
    assists: Annotated[int, Field(ge=0, le=15)] = 0
    shots: Annotated[int, Field(ge=0, le=40)] = 0
    shots_on_target: Annotated[int, Field(ge=0, le=40)] = 0
    passes_attempted: Annotated[int, Field(ge=0, le=200)] = 0
    passes_completed: Annotated[int, Field(ge=0, le=200)] = 0
    dribbles_attempted: Annotated[int, Field(ge=0, le=50)] = 0
    dribbles_completed: Annotated[int, Field(ge=0, le=50)] = 0
    duels: Annotated[int, Field(ge=0, le=80)] = 0
    duels_won: Annotated[int, Field(ge=0, le=80)] = 0
    tackles: Annotated[int, Field(ge=0, le=40)] = 0
    interceptions: Annotated[int, Field(ge=0, le=40)] = 0
    fouls: Annotated[int, Field(ge=0, le=20)] = 0
    yellow_cards: Annotated[int, Field(ge=0, le=2)] = 0
    red_cards: Annotated[int, Field(ge=0, le=1)] = 0
    xg: Annotated[float | None, Field(ge=0, le=10)] = None
    xa: Annotated[float | None, Field(ge=0, le=10)] = None

    @model_validator(mode="after")
    def check_consistency(self):
        pairs = (
            ("shots_on_target", "shots", "tirs cadres", "tirs"),
            ("passes_completed", "passes_attempted", "passes reussies", "passes tentees"),
            ("dribbles_completed", "dribbles_attempted", "dribbles reussis", "dribbles tentes"),
            ("duels_won", "duels", "duels gagnes", "duels disputes"),
        )
        for part, whole, part_label, whole_label in pairs:
            if getattr(self, part) > getattr(self, whole):
                raise ValueError(f"Les {part_label} ne peuvent pas depasser les {whole_label}")
        if self.goals > self.shots:
            raise ValueError("Les buts ne peuvent pas depasser le nombre de tirs")
        return self


class MatchStatsInput(BaseModel):
    rows: list[PlayerStatInput] = Field(max_length=40)


class PlayerStatRead(PlayerStatInput):
    player_name: str
    jersey_number: int | None
    primary_position: Position
    derived: dict[str, float | None]


class MatchDetail(MatchRead):
    stats: list[PlayerStatRead]
    totals: dict[str, float | int | None]


# =========================================================================== Trainings
class Exercise(BaseModel):
    name: Annotated[CleanStr, Field(min_length=2, max_length=120)]
    duration_min: Annotated[int | None, Field(ge=1, le=180)] = None
    intensity: Intensity | None = None
    notes: Annotated[CleanStr | None, Field(max_length=300)] = None


class TrainingBase(BaseModel):
    team_id: UUID
    starts_at: datetime
    duration_min: Annotated[int, Field(ge=15, le=240)]
    type: TrainingType
    intensity: Intensity
    objective: Annotated[CleanStr | None, Field(max_length=200)] = None
    description: Annotated[CleanStr | None, Field(max_length=2000)] = None
    location: Annotated[CleanStr | None, Field(max_length=120)] = None
    status: TrainingStatus = TrainingStatus.PLANNED
    exercises: list[Exercise] | None = Field(default=None, max_length=20)


class TrainingCreate(TrainingBase):
    pass


class TrainingUpdate(BaseModel):
    team_id: UUID | None = None
    starts_at: datetime | None = None
    duration_min: Annotated[int | None, Field(ge=15, le=240)] = None
    type: TrainingType | None = None
    intensity: Intensity | None = None
    objective: Annotated[CleanStr | None, Field(max_length=200)] = None
    description: Annotated[CleanStr | None, Field(max_length=2000)] = None
    location: Annotated[CleanStr | None, Field(max_length=120)] = None
    status: TrainingStatus | None = None
    exercises: list[Exercise] | None = Field(default=None, max_length=20)


class TrainingRead(TrainingBase):
    id: UUID
    team_name: str
    participants: int = 0
    present: int = 0
    total_load: int | None = None
    archived_at: datetime | None
    is_demo: bool


class AttendanceInput(BaseModel):
    player_id: UUID
    status: AttendanceStatus
    minutes: Annotated[int | None, Field(ge=0, le=240)] = None
    distance_km: Annotated[float | None, Field(ge=0, le=20)] = None
    max_speed_kmh: Annotated[float | None, Field(ge=0, le=40)] = None
    sprints: Annotated[int | None, Field(ge=0, le=150)] = None
    accelerations: Annotated[int | None, Field(ge=0, le=300)] = None
    rpe: Annotated[int | None, Field(ge=1, le=10)] = None
    avg_heart_rate: Annotated[int | None, Field(ge=40, le=220)] = None
    max_heart_rate: Annotated[int | None, Field(ge=60, le=230)] = None

    @model_validator(mode="after")
    def physical_only_when_present(self):
        if self.status in (AttendanceStatus.ABSENT, AttendanceStatus.EXCUSED):
            physical = (
                self.minutes, self.distance_km, self.max_speed_kmh, self.sprints, self.accelerations, self.rpe,
                self.avg_heart_rate, self.max_heart_rate,
            )
            if any(value is not None for value in physical):
                raise ValueError("Aucune donnee physique ne peut etre saisie pour un joueur absent")
        return self


class AttendanceInputList(BaseModel):
    rows: list[AttendanceInput] = Field(max_length=60)


class AttendanceRead(AttendanceInput):
    player_name: str
    jersey_number: int | None
    primary_position: Position
    srpe: int | None


class TrainingDetail(TrainingRead):
    attendance: list[AttendanceRead]
    summary: dict[str, float | int | None]
