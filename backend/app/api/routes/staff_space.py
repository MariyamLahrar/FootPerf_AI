"""API de l'espace STAFF : ``/api/staff-space``.

Chaque route resout le ``StaffContext`` (role STAFF + profil interne actif + equipes
affectees) et controle la capacite requise cote serveur. Les ecritures portent sur les memes
tables que les espaces ADMIN et PLAYER.
"""
from datetime import date, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from fastapi.responses import Response
from sqlalchemy import select

from app.api.deps import DbSession
from app.chatbot.staff_context import build_staff_scope
from app.core.errors import AppError
from app.models.sport import AbsenceType, MatchStatus, PlayerAbsence, TrainingStatus, TrainingType
from app.permissions.scopes import Capability
from app.permissions.staff_context import Staff
from app.schemas.sport import AttendanceInputList, MatchCreate, MatchUpdate, TrainingCreate, TrainingUpdate
from app.schemas.staff import GpsImportInput, InjuryCreate, InjuryFollowUp, InjuryPatch, LineupInput, StaffAbsenceInput, StatsInput
from app.services import medical, player_space, staff_analytics, staff_notifications, staff_ops, staff_reports, staff_space
from app.services.sport import match_read, training_read

router = APIRouter(prefix="/staff-space", tags=["Espace STAFF"])

PageNumber = Annotated[int, Query(ge=1)]
Days = Annotated[int, Query(ge=7, le=180)]


# ------------------------------------------------------------------ contexte et tableau de bord
@router.get("/me", summary="Profil, equipes affectees et permissions du membre du staff")
def me(ctx: Staff, db: DbSession) -> dict:
    return staff_space.context(db, ctx)


@router.get("/overview", summary="Tableau de bord STAFF (selon le profil)")
def overview(ctx: Staff, db: DbSession, team_id: UUID | None = None, season: str | None = None, days: Days = 30,
             date_from: date | None = None, date_to: date | None = None) -> dict:
    """``date_from`` / ``date_to`` (inclusives, ensemble) remplacent la fenetre glissante ``days`` pour les statistiques
    historiques ; la disponibilite et les absences restent celles d'aujourd'hui."""
    if (date_from is None) != (date_to is None) or (date_from and date_to and date_to < date_from):
        raise AppError(422, "invalid_period", "Période invalide : indiquer date_from et date_to, avec date_to postérieure ou égale.")
    return staff_analytics.overview(db, ctx, team_id, season, days, date_from, date_to)


@router.get("/assistant", summary="Perimetre du futur Coach Assistant (aucune reponse IA)")
def assistant(ctx: Staff, db: DbSession) -> dict:
    return build_staff_scope(db, ctx)


# ------------------------------------------------------------------ equipes, joueurs, calendrier
@router.get("/teams", summary="Equipes affectees")
def teams(ctx: Staff, db: DbSession) -> list[dict]:
    return staff_space.teams(db, ctx)


@router.get("/teams/{team_id}", summary="Fiche d'une equipe affectee")
def team(team_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return staff_space.team_detail(db, ctx, team_id)


@router.get("/players", summary="Joueurs des equipes affectees")
def players(
    ctx: Staff, db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    team_id: UUID | None = None,
    position: Annotated[str | None, Query(max_length=20)] = None,
    availability: Annotated[str | None, Query(pattern="^(available|limited|unavailable)$")] = None,
    sort: Annotated[str, Query(pattern="^(name|number|position|age|team|minutes|goals|availability)$")] = "number",
    order: Annotated[str, Query(pattern="^(asc|desc)$")] = "asc",
    page: PageNumber = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 12,
) -> dict:
    return staff_space.players(db, ctx, search, team_id, position, availability, sort, order, page, page_size)


@router.get("/players/{player_id}", summary="Fiche 360 d'un joueur (sections selon le profil)")
def player(player_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return staff_space.player_detail(db, ctx, player_id)


@router.get("/calendar", summary="Calendrier sportif des equipes affectees")
def calendar(ctx: Staff, db: DbSession, date_from: date | None = None, date_to: date | None = None, team_id: UUID | None = None) -> list[dict]:
    start = date_from or date.today().replace(day=1) - timedelta(days=7)
    end = date_to or start + timedelta(days=75)
    return staff_space.calendar(db, ctx, start, end, team_id)


# ------------------------------------------------------------------ matchs
@router.get("/matches", summary="Matchs des equipes affectees")
def matches(
    ctx: Staff, db: DbSession, team_id: UUID | None = None, status: MatchStatus | None = None, season: str | None = None,
    competition: str | None = None, date_from: date | None = None, date_to: date | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: PageNumber = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> dict:
    items = staff_space.team_matches(db, ctx.teams_filter(team_id), date_from, date_to, season, status)
    if competition:
        items = [m for m in items if m.competition == competition]
    if search:
        items = [m for m in items if search.strip().lower() in m.opponent.lower()]
    items = list(reversed(items))
    counts = {m.id: len(m.stats) for m in items}
    start = (page - 1) * page_size
    return {"items": [match_read(m, counts[m.id]).model_dump() for m in items[start:start + page_size]], "total": len(items),
            "page": page, "page_size": page_size, "can_create": ctx.can(Capability.MANAGE_MATCHES),
            "competitions": sorted({m.competition for m in staff_space.team_matches(db, ctx.team_ids) if m.competition})}


@router.post("/matches", status_code=201, summary="Creer un match (entraineur)")
def create_match(payload: MatchCreate, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.create_match(db, ctx, payload)


@router.get("/matches/{match_id}", summary="Fiche de match : composition, statistiques, effectif")
def match(match_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.match_detail(db, ctx, ctx.match(db, match_id))


@router.patch("/matches/{match_id}", summary="Modifier un match / saisir le score (entraineur)")
def update_match(match_id: UUID, payload: MatchUpdate, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.update_match(db, ctx, ctx.match(db, match_id), payload.model_dump(exclude_unset=True))


@router.put("/matches/{match_id}/lineup", summary="Composition : titulaires et remplacants (entraineur)")
def lineup(match_id: UUID, payload: LineupInput, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.save_lineup(db, ctx, ctx.match(db, match_id), payload.formation, payload.rows)


@router.put("/matches/{match_id}/stats", summary="Statistiques individuelles et temps de jeu")
def stats(match_id: UUID, payload: StatsInput, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.save_stats(db, ctx, ctx.match(db, match_id), payload.rows)


# ------------------------------------------------------------------ entrainements
@router.get("/trainings", summary="Seances des equipes affectees")
def trainings(
    ctx: Staff, db: DbSession, team_id: UUID | None = None, status: TrainingStatus | None = None, type: TrainingType | None = None,
    date_from: date | None = None, date_to: date | None = None, page: PageNumber = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> dict:
    items = staff_space.team_sessions(db, ctx.teams_filter(team_id), date_from, date_to)
    if status:
        items = [s for s in items if s.status == status]
    if type:
        items = [s for s in items if s.type == type]
    items = list(reversed(items))
    start = (page - 1) * page_size
    return {"items": [training_read(s).model_dump() for s in items[start:start + page_size]], "total": len(items), "page": page,
            "page_size": page_size, "can_create": ctx.can(Capability.MANAGE_TRAINING), "can_import": ctx.can(Capability.EDIT_PHYSICAL_DATA)}


@router.post("/trainings", status_code=201, summary="Planifier une seance")
def create_training(payload: TrainingCreate, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.create_training(db, ctx, payload)


@router.get("/trainings/gps-template.csv", summary="Modele CSV d'import GPS")
def gps_template(ctx: Staff, db: DbSession, session_id: UUID | None = None) -> Response:
    ctx.require(Capability.EDIT_PHYSICAL_DATA)
    roster = None
    if session_id:
        session = ctx.training(db, session_id, Capability.EDIT_PHYSICAL_DATA)
        roster = staff_space.team_players(db, [session.team_id])
    content = "﻿" + staff_ops.gps_template(roster=roster)
    return Response(content=content, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="modele-import-gps.csv"'})


@router.get("/trainings/{session_id}", summary="Fiche de seance : exercices, presences, donnees physiques")
def training(session_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.training_detail(db, ctx, ctx.training(db, session_id))


@router.patch("/trainings/{session_id}", summary="Modifier ou annuler une seance")
def update_training(session_id: UUID, payload: TrainingUpdate, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.update_training(db, ctx, ctx.training(db, session_id), payload.model_dump(exclude_unset=True))


@router.put("/trainings/{session_id}/attendance", summary="Presences (et donnees physiques si autorise)")
def attendance(session_id: UUID, payload: AttendanceInputList, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.save_attendance(db, ctx, ctx.training(db, session_id), payload.rows)


@router.post("/trainings/{session_id}/gps-import", summary="Import GPS CSV : previsualisation puis confirmation")
def gps_import(session_id: UUID, payload: GpsImportInput, ctx: Staff, db: DbSession) -> dict:
    return staff_ops.gps_import(db, ctx, ctx.training(db, session_id), payload.csv, payload.confirm)


# ------------------------------------------------------------------ analyses
@router.get("/statistics", summary="Statistiques individuelles et collectives")
def statistics(ctx: Staff, db: DbSession, team_id: UUID | None = None, season: str | None = None, competition: str | None = None,
               position: str | None = None, date_from: date | None = None, date_to: date | None = None) -> dict:
    return staff_analytics.statistics(db, ctx, team_id, season, competition, position, date_from, date_to)


@router.get("/performance/players/{player_id}", summary="Sept dimensions d'un joueur (periode recente vs precedente)")
def player_performance(player_id: UUID, ctx: Staff, db: DbSession, period_days: Annotated[int, Query(ge=14, le=180)] = 45) -> dict:
    player = ctx.player(db, player_id, Capability.VIEW_PERFORMANCE)
    return player_space.performance(db, player, period_days, player_space.visible_dimensions(ctx.capabilities))


@router.get("/performance/ipg", summary="Classement IPG des joueurs affectes (par poste)")
def ipg_ranking(ctx: Staff, db: DbSession, team_id: UUID | None = None, position_group: str | None = None,
                period_days: Annotated[int, Query(ge=14, le=180)] = 45) -> dict:
    return staff_analytics.ipg_ranking(db, ctx, team_id, position_group, period_days)


@router.get("/performance/compare", summary="Comparer 2 a 4 joueurs")
def compare(ctx: Staff, db: DbSession, player_ids: Annotated[list[UUID], Query(min_length=2, max_length=4)],
            date_from: date | None = None, date_to: date | None = None) -> dict:
    return staff_analytics.compare_players(db, ctx, player_ids, date_from, date_to)


@router.get("/performance/periods", summary="Comparer deux periodes (joueur ou collectif)")
def periods(ctx: Staff, db: DbSession, a_from: date, a_to: date, b_from: date, b_to: date, team_id: UUID | None = None,
            player_id: UUID | None = None) -> dict:
    return staff_analytics.compare_periods(db, ctx, a_from, a_to, b_from, b_to, team_id, player_id)


@router.get("/load", summary="Charge d'entrainement et donnees GPS")
def load(ctx: Staff, db: DbSession, team_id: UUID | None = None, days: Days = 28) -> dict:
    return staff_analytics.load_overview(db, ctx, team_id, days)


@router.get("/wellness", summary="Questionnaires de bien-etre de l'effectif")
def wellness_overview(ctx: Staff, db: DbSession, team_id: UUID | None = None, day: date | None = None, days: Days = 30) -> dict:
    return staff_analytics.wellness_overview(db, ctx, team_id, day, days)


@router.get("/recovery", summary="Etat de recuperation (regles transparentes)")
def recovery(ctx: Staff, db: DbSession, team_id: UUID | None = None) -> dict:
    return staff_analytics.recovery_overview(db, ctx, team_id)


@router.get("/alerts", summary="Alertes issues de regles documentees")
def alerts(ctx: Staff, db: DbSession, team_id: UUID | None = None) -> dict:
    return staff_analytics.alerts(db, ctx, team_id)


# ------------------------------------------------------------------ disponibilite et suivi medical
@router.get("/availability", summary="Disponibilite partageable de l'effectif")
def availability(ctx: Staff, db: DbSession, team_id: UUID | None = None) -> dict:
    ctx.require(Capability.VIEW_AVAILABILITY)
    team_ids = ctx.teams_filter(team_id)
    roster = staff_space.team_players(db, team_ids)
    avail = staff_space.availability_map(db, [p.id for p in roster])
    absences = list(db.scalars(select(PlayerAbsence).where(PlayerAbsence.player_id.in_([p.id for p in roster]))
                               .order_by(PlayerAbsence.start_date.desc()))) if roster else []
    names = {p.id: staff_space.full_name(p) for p in roster}
    return {
        "players": [staff_space.player_item(p, avail[p.id], ctx) for p in roster],
        "counts": staff_space.availability_counts(avail.values()),
        "absences": [{"id": a.id, "player_id": a.player_id, "player_name": names[a.player_id], "type": a.type,
                      "label": staff_space.ABSENCE_LABELS[a.type], "start_date": a.start_date, "end_date": a.end_date,
                      "note": None if a.type == AbsenceType.MEDICAL else a.note,
                      "editable": ctx.can(Capability.MANAGE_AVAILABILITY) and a.type != AbsenceType.MEDICAL,
                      "is_active": a.start_date <= date.today() and (a.end_date is None or a.end_date >= date.today())} for a in absences],
        "can_manage": ctx.can(Capability.MANAGE_AVAILABILITY),
        "can_medical": ctx.can(Capability.EDIT_MEDICAL),
    }


@router.post("/availability/absences", status_code=201, summary="Declarer une absence non medicale")
def create_absence(payload: StaffAbsenceInput, ctx: Staff, db: DbSession) -> dict:
    data = payload.model_dump(exclude_unset=True)
    for required in ("player_id", "type", "start_date"):
        if not data.get(required):
            raise AppError(422, "validation_error", f"Le champ {required} est obligatoire")
    return medical.save_absence(db, ctx, data)


@router.patch("/availability/absences/{absence_id}", summary="Modifier une absence non medicale")
def update_absence(absence_id: UUID, payload: StaffAbsenceInput, ctx: Staff, db: DbSession) -> dict:
    return medical.save_absence(db, ctx, payload.model_dump(exclude_unset=True, exclude={"player_id"}), absence_id)


@router.get("/medical/injuries", summary="Dossiers de blessures (profil medical)")
def injuries(ctx: Staff, db: DbSession, team_id: UUID | None = None, status: str | None = None, player_id: UUID | None = None) -> dict:
    return medical.list_injuries(db, ctx, team_id, status, player_id)


@router.post("/medical/injuries", status_code=201, summary="Enregistrer une blessure (profil medical)")
def create_injury(payload: InjuryCreate, ctx: Staff, db: DbSession) -> dict:
    return medical.create_injury(db, ctx, payload.model_dump())


@router.get("/medical/injuries/{injury_id}", summary="Dossier medical detaille (acces trace)")
def injury(injury_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return medical.get_injury(db, ctx, injury_id)


@router.patch("/medical/injuries/{injury_id}", summary="Modifier un dossier (profil medical)")
def update_injury(injury_id: UUID, payload: InjuryPatch, ctx: Staff, db: DbSession) -> dict:
    return medical.update_injury(db, ctx, injury_id, payload.model_dump(exclude_unset=True))


@router.post("/medical/injuries/{injury_id}/updates", status_code=201, summary="Ajouter une etape de suivi / decision de retour")
def injury_update(injury_id: UUID, payload: InjuryFollowUp, ctx: Staff, db: DbSession) -> dict:
    return medical.add_update(db, ctx, injury_id, payload.model_dump())


@router.get("/medical/audit", summary="Journal des acces aux donnees medicales")
def medical_audit(ctx: Staff, db: DbSession) -> list[dict]:
    return medical.audit(db, ctx)


# ------------------------------------------------------------------ notifications
@router.get("/notifications", summary="Notifications du membre du staff")
def notifications(ctx: Staff, db: DbSession, unread_only: bool = False) -> dict:
    return staff_notifications.listing(db, ctx, unread_only)


@router.post("/notifications/read-all", summary="Tout marquer comme lu")
def notifications_read_all(ctx: Staff, db: DbSession) -> dict:
    return {"updated": staff_notifications.mark_all_read(db, ctx.user)}


@router.post("/notifications/{notification_id}/read", summary="Marquer une notification comme lue")
def notification_read(notification_id: UUID, ctx: Staff, db: DbSession) -> dict:
    return staff_notifications.mark_read(db, ctx.user, notification_id)


# ------------------------------------------------------------------ rapports
def _file(result: tuple[bytes, str, str]) -> Response:
    content, filename, media_type = result
    return Response(content=content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


Kind = Annotated[str, Query(pattern="^(pdf|csv)$")]


@router.get("/reports/players/{player_id}", summary="Rapport individuel (PDF ou CSV)")
def report_player(player_id: UUID, ctx: Staff, db: DbSession, format: Kind = "pdf") -> Response:
    return _file(staff_reports.player_report(db, ctx, player_id, format))


@router.get("/reports/teams/{team_id}", summary="Rapport collectif (PDF ou CSV)")
def report_team(team_id: UUID, ctx: Staff, db: DbSession, format: Kind = "pdf") -> Response:
    return _file(staff_reports.team_report(db, ctx, team_id, format))


@router.get("/reports/matches/{match_id}", summary="Rapport de match (PDF ou CSV)")
def report_match(match_id: UUID, ctx: Staff, db: DbSession, format: Kind = "pdf") -> Response:
    return _file(staff_reports.match_report(db, ctx, match_id, format))


@router.get("/reports/trainings/{session_id}", summary="Rapport d'entrainement (PDF ou CSV)")
def report_training(session_id: UUID, ctx: Staff, db: DbSession, format: Kind = "pdf") -> Response:
    return _file(staff_reports.training_report(db, ctx, session_id, format))


@router.get("/reports/load", summary="Rapport de charge physique (PDF ou CSV)")
def report_load(ctx: Staff, db: DbSession, team_id: UUID | None = None, days: Days = 28, format: Kind = "pdf") -> Response:
    ctx.require(Capability.VIEW_LOAD)
    return _file(staff_reports.load_report(db, ctx, team_id, days, format))


@router.get("/reports/availability", summary="Rapport de disponibilite (PDF ou CSV)")
def report_availability(ctx: Staff, db: DbSession, team_id: UUID | None = None, format: Kind = "pdf") -> Response:
    return _file(staff_reports.availability_report(db, ctx, team_id, format))
