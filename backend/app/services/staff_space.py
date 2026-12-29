"""Espace STAFF : equipes affectees, joueurs, disponibilite partageable, fiche 360.

Toutes les fonctions recoivent un ``StaffContext`` deja resolu : le perimetre (equipes
affectees) et les capacites (profil interne) sont appliques ici, cote serveur. Les calculs
individuels reutilisent ceux de l'espace PLAYER (``player_space``) pour garantir des valeurs
identiques dans les trois espaces.
"""
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from statistics import mean
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models.medical import Injury, InjuryStatus
from app.models.player_space import PlayerRpeReport, WellnessEntry
from app.models.sport import (
    POSITION_GROUPS,
    AbsenceType,
    AttendanceStatus,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    PlayerAbsence,
    RecordStatus,
    StaffMember,
    StaffStatus,
    Team,
    TrainingSession,
    TrainingStatus,
)
from app.permissions.scopes import PROFILE_LABELS, Capability
from app.permissions.staff_context import StaffContext
from app.services import player_space, training_load, wellness
from app.services.sport import active_absences, age_on, aggregate_player_stats, match_read, match_result, ratio, training_read

PRESENT = (AttendanceStatus.PRESENT, AttendanceStatus.LATE)

ABSENCE_LABELS = {
    AbsenceType.MEDICAL: "Raison médicale",
    AbsenceType.SUSPENSION: "Suspension",
    AbsenceType.AUTHORIZED: "Absence autorisée",
    AbsenceType.INTERNATIONAL: "Sélection",
    AbsenceType.PERSONAL: "Raison personnelle",
}

# Modules de la barre laterale et capacite requise (au moins une capacite de la liste).
MENU: dict[str, tuple[Capability, ...]] = {
    "overview": (Capability.VIEW_TEAM,),
    "teams": (Capability.VIEW_TEAM,),
    "players": (Capability.VIEW_TEAM,),
    "matches": (Capability.VIEW_TEAM,),
    "trainings": (Capability.VIEW_TEAM,),
    "calendar": (Capability.VIEW_TEAM,),
    "statistics": (Capability.VIEW_PERFORMANCE,),
    "performance": (Capability.VIEW_PERFORMANCE,),
    "comparison": (Capability.VIEW_PERFORMANCE,),
    "load": (Capability.VIEW_LOAD,),
    "fatigue": (Capability.VIEW_WELLNESS,),
    "wellness": (Capability.VIEW_WELLNESS,),
    "recovery": (Capability.VIEW_WELLNESS,),
    "injuries": (Capability.VIEW_MEDICAL,),
    "availability": (Capability.VIEW_AVAILABILITY,),
    "medical": (Capability.VIEW_MEDICAL,),
    "alerts": (Capability.VIEW_TEAM,),
    "notifications": (Capability.VIEW_TEAM,),
    "reports": (Capability.VIEW_REPORTS,),
    "assistant": (Capability.VIEW_TEAM,),
    "profile": (Capability.VIEW_TEAM,),
    "settings": (Capability.VIEW_TEAM,),
}


def now_utc() -> datetime:
    return datetime.now(UTC)


def day_start(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), UTC)


def day_end(day: date) -> datetime:
    return datetime.combine(day, datetime.max.time(), UTC)


def full_name(person) -> str:
    return f"{person.first_name} {person.last_name}"


# ======================================================================= contexte
def context(db: Session, ctx: StaffContext) -> dict:
    member = ctx.member
    teams = list(db.scalars(select(Team).where(Team.id.in_(ctx.team_ids)).order_by(Team.name))) if ctx.team_ids else []
    return {
        "user": {"id": ctx.user.id, "email": ctx.user.email, "first_name": ctx.user.first_name, "last_name": ctx.user.last_name},
        "member": {
            "id": member.id,
            "first_name": member.first_name,
            "last_name": member.last_name,
            "email": member.email,
            "phone": member.phone,
            "profile": member.profile,
            "profile_label": PROFILE_LABELS[member.profile],
            "responsibilities": member.responsibilities,
        },
        "teams": [{"id": t.id, "name": t.name, "category": t.category, "season": t.season, "logo": t.logo} for t in teams],
        "seasons": sorted({t.season for t in teams}, reverse=True),
        "capabilities": sorted(ctx.capabilities),
        "modules": [key for key, caps in MENU.items() if any(ctx.can(cap) for cap in caps)],
    }


# ======================================================================= disponibilite partageable
def availability_map(db: Session, player_ids: Iterable[UUID], on: date | None = None) -> dict[UUID, dict]:
    """Disponibilite partageable : jamais de detail medical (seulement la categorie et les dates).

    - ``unavailable`` : absence en cours (le motif medical est affiche « Raison médicale ») ;
    - ``limited`` : blessure au stade « reprise de l'entrainement » (decision du staff medical) ;
    - ``available`` sinon.
    """
    ids = list(player_ids)
    on = on or date.today()
    absences = active_absences(db, ids, on)
    returning = set(
        db.scalars(
            select(Injury.player_id).where(Injury.player_id.in_(ids), Injury.status == InjuryStatus.RETURN_TO_TRAINING)
        )
    ) if ids else set()
    result = {}
    for player_id in ids:
        absence = absences.get(player_id)
        if player_id in returning:
            result[player_id] = {"status": "limited", "reason": "medical", "label": "En reprise",
                                 "since": absence.start_date if absence else None, "until": absence.end_date if absence else None}
        elif absence is not None:
            result[player_id] = {"status": "unavailable", "reason": absence.type, "label": ABSENCE_LABELS[absence.type],
                                 "since": absence.start_date, "until": absence.end_date}
        else:
            result[player_id] = {"status": "available", "reason": None, "label": "Disponible", "since": None, "until": None}
    return result


def availability_counts(values: Iterable[dict]) -> dict:
    counter = Counter(v["status"] for v in values)
    return {"available": counter["available"], "limited": counter["limited"], "unavailable": counter["unavailable"]}


# ======================================================================= requetes de perimetre
def team_players(db: Session, team_ids: Iterable[UUID]) -> list[Player]:
    ids = list(team_ids)
    if not ids:
        return []
    return list(db.scalars(
        select(Player).options(selectinload(Player.team))
        .where(Player.team_id.in_(ids), Player.status == RecordStatus.ACTIVE)
        .order_by(Player.jersey_number.nulls_last(), Player.last_name)
    ))


def team_matches(db: Session, team_ids: Iterable[UUID], date_from: date | None = None, date_to: date | None = None,
                 season: str | None = None, status: MatchStatus | None = None) -> list[Match]:
    ids = list(team_ids)
    if not ids:
        return []
    statement = select(Match).options(selectinload(Match.team)).where(Match.team_id.in_(ids), Match.archived_at.is_(None))
    if date_from:
        statement = statement.where(Match.kickoff_at >= day_start(date_from))
    if date_to:
        statement = statement.where(Match.kickoff_at <= day_end(date_to))
    if season:
        statement = statement.where(Match.season == season)
    if status:
        statement = statement.where(Match.status == status)
    return list(db.scalars(statement.order_by(Match.kickoff_at)))


def team_sessions(db: Session, team_ids: Iterable[UUID], date_from: date | None = None, date_to: date | None = None) -> list[TrainingSession]:
    ids = list(team_ids)
    if not ids:
        return []
    statement = (
        select(TrainingSession)
        .options(selectinload(TrainingSession.team), selectinload(TrainingSession.attendance))
        .where(TrainingSession.team_id.in_(ids), TrainingSession.archived_at.is_(None))
    )
    if date_from:
        statement = statement.where(TrainingSession.starts_at >= day_start(date_from))
    if date_to:
        statement = statement.where(TrainingSession.starts_at <= day_end(date_to))
    return list(db.scalars(statement.order_by(TrainingSession.starts_at)))


def played_stats(db: Session, team_ids: Iterable[UUID], date_from: date | None = None, date_to: date | None = None,
                 season: str | None = None, competition: str | None = None) -> list[MatchPlayerStat]:
    ids = list(team_ids)
    if not ids:
        return []
    statement = (
        select(MatchPlayerStat).join(Match)
        .options(selectinload(MatchPlayerStat.match).selectinload(Match.team), selectinload(MatchPlayerStat.player))
        .where(Match.team_id.in_(ids), Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None))
    )
    if date_from:
        statement = statement.where(Match.kickoff_at >= day_start(date_from))
    if date_to:
        statement = statement.where(Match.kickoff_at <= day_end(date_to))
    if season:
        statement = statement.where(Match.season == season)
    if competition:
        statement = statement.where(Match.competition == competition)
    return list(db.scalars(statement.order_by(Match.kickoff_at)))


def load_items_by_player(db: Session, sessions: list[TrainingSession]) -> dict[UUID, list[tuple[date, float]]]:
    """sRPE par joueur et par seance (RPE officiel prioritaire, sinon RPE declare par le joueur)."""
    ids = [s.id for s in sessions if s.status != TrainingStatus.CANCELLED]
    reports: dict[tuple[UUID, UUID], PlayerRpeReport] = {}
    if ids:
        for report in db.scalars(select(PlayerRpeReport).where(PlayerRpeReport.session_id.in_(ids))):
            reports[(report.session_id, report.player_id)] = report
    items: dict[UUID, list[tuple[date, float]]] = defaultdict(list)
    for session in sessions:
        if session.status == TrainingStatus.CANCELLED:
            continue
        players = {row.player_id for row in session.attendance} | {pid for (sid, pid) in reports if sid == session.id}
        for player_id in players:
            attendance = next((row for row in session.attendance if row.player_id == player_id), None)
            load, _ = player_space.session_load(session, attendance, reports.get((session.id, player_id)))
            if load is not None:
                items[player_id].append((session.starts_at.date(), load))
    return items


def wellness_by_player(db: Session, player_ids: Iterable[UUID], since: date) -> dict[UUID, list[WellnessEntry]]:
    ids = list(player_ids)
    result: dict[UUID, list[WellnessEntry]] = defaultdict(list)
    if not ids:
        return result
    for entry in db.scalars(
        select(WellnessEntry).where(WellnessEntry.player_id.in_(ids), WellnessEntry.entry_date >= since,
                                   WellnessEntry.entry_date <= date.today()).order_by(WellnessEntry.entry_date)
    ):
        result[entry.player_id].append(entry)
    return result


# ======================================================================= serialisation joueur
def player_item(player: Player, availability: dict, ctx: StaffContext, stats: dict | None = None,
                last_wellness: WellnessEntry | None = None) -> dict:
    item = {
        "id": player.id,
        "first_name": player.first_name,
        "last_name": player.last_name,
        "photo": player.photo,
        "jersey_number": player.jersey_number,
        "primary_position": player.primary_position,
        "secondary_position": player.secondary_position,
        "position_group": POSITION_GROUPS[player.primary_position],
        "team_id": player.team_id,
        "team_name": player.team.name if player.team else None,
        "age": age_on(player.birth_date),
        "nationality": player.nationality,
        "strong_foot": player.strong_foot,
        "height_cm": player.height_cm,
        "weight_kg": player.weight_kg,
        "sport_status": player.sport_status,
        "availability": availability,
        "stats": None,
        "wellness": None,
    }
    if ctx.can(Capability.VIEW_PERFORMANCE):
        stats = stats or {}
        item["stats"] = {key: stats.get(key) for key in ("matches", "starts", "minutes", "goals", "assists", "pass_accuracy")}
        for key in ("matches", "starts", "minutes", "goals", "assists"):
            item["stats"][key] = item["stats"][key] or 0
    if ctx.can(Capability.VIEW_WELLNESS) and last_wellness is not None:
        score = wellness.wellness_score(last_wellness)
        item["wellness"] = {"date": last_wellness.entry_date, "score": score, "zone": wellness.score_zone(score),
                            "fatigue": last_wellness.fatigue}
    return item


def players(db: Session, ctx: StaffContext, search: str | None = None, team_id: UUID | None = None,
            position: str | None = None, availability: str | None = None, sort: str = "number",
            order: str = "asc", page: int = 1, page_size: int = 12) -> dict:
    team_ids = ctx.teams_filter(team_id)
    roster = team_players(db, team_ids)
    if search:
        term = search.strip().lower()
        roster = [p for p in roster if term in full_name(p).lower() or term == str(p.jersey_number)]
    if position:
        roster = [p for p in roster if p.primary_position == position or POSITION_GROUPS[p.primary_position] == position]
    avail = availability_map(db, [p.id for p in roster])
    if availability:
        roster = [p for p in roster if avail[p.id]["status"] == availability]
    stats = aggregate_player_stats(played_stats(db, team_ids)) if ctx.can(Capability.VIEW_PERFORMANCE) else {}
    last = {}
    if ctx.can(Capability.VIEW_WELLNESS):
        for player_id, entries in wellness_by_player(db, [p.id for p in roster], date.today() - timedelta(days=7)).items():
            last[player_id] = entries[-1]
    items = [player_item(p, avail[p.id], ctx, stats.get(p.id), last.get(p.id)) for p in roster]
    keys = {
        "name": lambda i: (i["last_name"].lower(), i["first_name"].lower()),
        "number": lambda i: (i["jersey_number"] is None, i["jersey_number"] or 0),
        "position": lambda i: (list(POSITION_GROUPS).index(i["primary_position"]), i["last_name"]),
        "age": lambda i: (i["age"] is None, i["age"] or 0),
        "team": lambda i: (i["team_name"] or "", i["jersey_number"] or 0),
        "minutes": lambda i: ((i["stats"] or {}).get("minutes") or 0),
        "goals": lambda i: ((i["stats"] or {}).get("goals") or 0),
        "availability": lambda i: ["available", "limited", "unavailable"].index(i["availability"]["status"]),
    }
    items.sort(key=keys.get(sort, keys["number"]), reverse=order == "desc")
    total = len(items)
    start = (page - 1) * page_size
    return {
        "items": items[start:start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "summary": availability_counts(avail[p.id] for p in roster),
    }


# ======================================================================= equipes
def _staff_of(db: Session, team_ids: Iterable[UUID]) -> dict[UUID, list[dict]]:
    result: dict[UUID, list[dict]] = defaultdict(list)
    ids = list(team_ids)
    if not ids:
        return result
    members = db.scalars(select(StaffMember).options(selectinload(StaffMember.teams)).where(StaffMember.status == StaffStatus.ACTIVE))
    for member in members:
        for team in member.teams:
            if team.id in ids:
                result[team.id].append({"id": member.id, "name": full_name(member), "profile": member.profile,
                                        "profile_label": PROFILE_LABELS[member.profile]})
    return result


def _event(kind: str, obj) -> dict:
    if kind == "match":
        return {"kind": "match", "id": obj.id, "team_id": obj.team_id, "team_name": obj.team.name,
                "title": f"{'vs' if obj.is_home else '@'} {obj.opponent}", "starts_at": obj.kickoff_at,
                "status": obj.status, "competition": obj.competition, "venue": obj.venue,
                "result": match_result(obj), "score": None if obj.goals_for is None else f"{obj.goals_for}-{obj.goals_against}"}
    return {"kind": "training", "id": obj.id, "team_id": obj.team_id, "team_name": obj.team.name,
            "title": obj.objective or "Séance d'entraînement", "starts_at": obj.starts_at, "status": obj.status,
            "type": obj.type, "intensity": obj.intensity, "duration_min": obj.duration_min, "location": obj.location}


def teams(db: Session, ctx: StaffContext) -> list[dict]:
    if not ctx.team_ids:
        return []
    team_list = list(db.scalars(select(Team).where(Team.id.in_(ctx.team_ids)).order_by(Team.name)))
    roster = team_players(db, ctx.team_ids)
    avail = availability_map(db, [p.id for p in roster])
    staff = _staff_of(db, ctx.team_ids)
    moment = now_utc()
    upcoming_matches = [m for m in team_matches(db, ctx.team_ids, date_from=date.today()) if m.status == MatchStatus.SCHEDULED and m.kickoff_at >= moment]
    upcoming_sessions = [s for s in team_sessions(db, ctx.team_ids, date_from=date.today()) if s.status == TrainingStatus.PLANNED and s.starts_at >= moment]
    played = [m for m in team_matches(db, ctx.team_ids, status=MatchStatus.PLAYED)]
    result = []
    for team in team_list:
        players_of = [p for p in roster if p.team_id == team.id]
        results = [match_result(m) for m in played if m.team_id == team.id]
        result.append({
            "id": team.id, "name": team.name, "logo": team.logo, "category": team.category, "season": team.season,
            "competition": team.competition, "description": team.description,
            "players_count": len(players_of),
            "staff": staff.get(team.id, []),
            "availability": availability_counts(avail[p.id] for p in players_of),
            "record": {"played": len(results), "wins": results.count("W"), "draws": results.count("D"), "losses": results.count("L")},
            "next_matches": [_event("match", m) for m in upcoming_matches if m.team_id == team.id][:2],
            "next_trainings": [_event("training", s) for s in upcoming_sessions if s.team_id == team.id][:2],
        })
    return result


def team_detail(db: Session, ctx: StaffContext, team_id: UUID) -> dict:
    ctx.require_team(team_id)
    team = db.get(Team, team_id)
    summary = next(t for t in teams(db, ctx) if t["id"] == team_id)
    roster = team_players(db, [team_id])
    avail = availability_map(db, [p.id for p in roster])
    can_perf = ctx.can(Capability.VIEW_PERFORMANCE)
    rows = played_stats(db, [team_id])
    stats = aggregate_player_stats(rows) if can_perf else {}
    matches = team_matches(db, [team_id])
    sessions = team_sessions(db, [team_id])
    counts = Counter(row.match_id for row in rows)
    performance = None
    if can_perf:
        played = [m for m in matches if m.status == MatchStatus.PLAYED]
        team_totals = aggregate_player_stats([_as_team(r) for r in rows]).get(team_id, {})
        top = sorted(((pid, s) for pid, s in stats.items()), key=lambda x: (-(x[1]["goals"] + x[1]["assists"]), -x[1]["minutes"]))[:5]
        names = {p.id: full_name(p) for p in roster} | {r.player_id: full_name(r.player) for r in rows}
        performance = {
            "goals_for": sum(m.goals_for or 0 for m in played),
            "goals_against": sum(m.goals_against or 0 for m in played),
            "pass_accuracy": team_totals.get("pass_accuracy"),
            "duel_success": team_totals.get("duel_success"),
            "shot_accuracy": team_totals.get("shot_accuracy"),
            "series": [{"match_id": m.id, "date": m.kickoff_at, "opponent": m.opponent, "goals_for": m.goals_for,
                        "goals_against": m.goals_against, "result": match_result(m)} for m in played],
            "top_contributors": [{"player_id": pid, "name": names.get(pid, "—"), "goals": s["goals"], "assists": s["assists"],
                                  "minutes": s["minutes"]} for pid, s in top],
        }
    return {
        **summary,
        "roster": [player_item(p, avail[p.id], ctx, stats.get(p.id)) for p in roster],
        "positions": dict(Counter(POSITION_GROUPS[p.primary_position] for p in roster)),
        "matches": [match_read(m, counts.get(m.id, 0)).model_dump() for m in reversed(matches)],
        "trainings": [training_read(s).model_dump() for s in reversed(sessions)],
        "calendar": sorted([_event("match", m) for m in matches] + [_event("training", s) for s in sessions], key=lambda e: e["starts_at"]),
        "performance": performance,
        "team": {"id": team.id, "name": team.name},
    }


class _TeamRow:
    """Adaptateur : agrege les lignes individuelles d'une equipe comme un seul « joueur »."""

    def __init__(self, row: MatchPlayerStat):
        self._row = row
        self.player_id = row.match.team_id
        self.is_starter = False

    def __getattr__(self, name):
        return getattr(self._row, name)


def _as_team(row: MatchPlayerStat) -> _TeamRow:
    return _TeamRow(row)


# ======================================================================= calendrier
def calendar(db: Session, ctx: StaffContext, date_from: date, date_to: date, team_id: UUID | None = None) -> list[dict]:
    team_ids = ctx.teams_filter(team_id)
    events = [_event("match", m) for m in team_matches(db, team_ids, date_from, date_to)]
    events += [_event("training", s) for s in team_sessions(db, team_ids, date_from, date_to)]
    return sorted(events, key=lambda e: e["starts_at"])


# ======================================================================= fiche 360 du joueur
def _strip_comments(entries: list[dict]) -> list[dict]:
    return [{**e, "comment": None} for e in entries]


def player_detail(db: Session, ctx: StaffContext, player_id: UUID) -> dict:
    """Fiche joueur : chaque section n'est presente que si le profil y a droit."""
    player = ctx.player(db, player_id)
    avail = availability_map(db, [player.id])[player.id]
    absences = list(db.scalars(select(PlayerAbsence).where(PlayerAbsence.player_id == player.id).order_by(PlayerAbsence.start_date.desc())))
    result: dict = {
        "player": player_item(player, avail, ctx),
        "profile": {
            "birth_date": player.birth_date, "joined_at": player.joined_at,
            "team_season": player.team.season if player.team else None,
            "team_category": player.team.category if player.team else None,
        },
        "availability": avail,
        "absences": [{"id": a.id, "type": a.type, "label": ABSENCE_LABELS[a.type], "start_date": a.start_date,
                      "end_date": a.end_date, "note": None if a.type == AbsenceType.MEDICAL else a.note} for a in absences],
        "sections": [],
    }
    if ctx.can(Capability.VIEW_PERFORMANCE):
        result["statistics"] = player_space.statistics(db, player)
        result["performance"] = player_space.performance(db, player, visible=player_space.visible_dimensions(ctx.capabilities))
        result["sections"] += ["statistics", "performance", "matches"]
    training = player_space.trainings(db, player)
    if not ctx.can(Capability.VIEW_LOAD):
        for item in training["items"]:
            if item["attendance"]:
                item["attendance"] = {"status": item["attendance"]["status"], "minutes": item["attendance"]["minutes"]}
            item["self_report"] = None
            item["load"] = item["load_source"] = None
        training["summary"] = {k: training["summary"][k] for k in ("upcoming", "completed", "attendance_rate")}
        training["weekly_load"] = []
    elif not ctx.can(Capability.VIEW_WELLNESS_COMMENTS):
        for item in training["items"]:
            if item["self_report"]:
                item["self_report"]["comment"] = None
    result["trainings"] = training
    result["sections"].append("trainings")
    if ctx.can(Capability.VIEW_WELLNESS):
        overview = player_space.wellness_overview(db, player, days=30)
        if not ctx.can(Capability.VIEW_WELLNESS_COMMENTS):
            overview["entries"] = _strip_comments(overview["entries"])
            if overview["today_entry"]:
                overview["today_entry"]["comment"] = None
        recovery = player_space.recovery(db, player)
        result["wellness"] = overview
        result["recovery"] = {k: recovery[k] for k in ("series", "trends", "load", "rules", "disclaimer")}
        result["sections"] += ["wellness", "recovery"]
    if ctx.can(Capability.VIEW_MEDICAL):
        from app.services import medical  # import local : le module medical depend de ce module

        result["medical"] = medical.player_injuries(db, ctx, player)
        result["sections"].append("medical")
    return result


def require_any(ctx: StaffContext, *capabilities: Capability) -> None:
    if not any(ctx.can(cap) for cap in capabilities):
        raise AppError(403, "forbidden", "Votre profil ne permet pas cette action")


def mean_or_none(values: Iterable[float | None], digits: int = 1) -> float | None:
    present = [v for v in values if v is not None]
    return round(mean(present), digits) if present else None

