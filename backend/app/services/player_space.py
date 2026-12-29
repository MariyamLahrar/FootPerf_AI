"""Calculs de l'espace PLAYER. Toutes les fonctions recoivent le profil du joueur CONNECTE
(resolu cote serveur a partir du jeton) : aucune ne prend d'identifiant fourni par le client.

Les regles (dimensions, points forts, recommandations) sont explicites et documentees ici ;
aucune valeur manquante n'est remplacee par zero dans les ratios et aucune analyse IA n'est simulee.
"""
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from statistics import mean
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models.player_space import GoalMetric, GoalStatus, PlayerGoal, PlayerRpeReport, WellnessEntry
from app.models.sport import (
    POSITION_GROUPS,
    AttendanceStatus,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    PlayerAbsence,
    Position,
    TrainingAttendance,
    TrainingSession,
    TrainingStatus,
)
from app.models.user import User
from app.services import ipg, training_load, wellness
from app.services.sport import (
    STAT_FIELDS,
    absence_read,
    active_absences,
    aggregate_player_stats,
    derived_indicators,
    match_read,
    match_result,
    player_reads,
    ratio,
)

PRESENT = (AttendanceStatus.PRESENT, AttendanceStatus.LATE)
RPE_REPORT_WINDOW_DAYS = 7
STRENGTH_MIN = 75
IMPROVE_MAX = 50
TREND_THRESHOLD = 10  # variation relative en %

POSITION_FOCUS = {
    "Gardiens": ["minutes", "pass_accuracy", "duel_success", "matches"],
    "Défenseurs": ["duel_success", "defensive_actions_per90", "pass_accuracy", "tackles", "interceptions"],
    "Milieux": ["pass_accuracy", "assists", "dribble_success", "defensive_actions_per90", "xa"],
    "Attaquants": ["goals", "xg", "shot_accuracy", "conversion_rate", "assists"],
}


def now_utc() -> datetime:
    return datetime.now(UTC)


def day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, UTC)


def day_end(day: date) -> datetime:
    return datetime.combine(day, time.max, UTC)


# ======================================================================= identite
def current_player(db: Session, user: User) -> Player:
    player = db.scalar(
        select(Player).options(selectinload(Player.team)).where(Player.user_id == user.id)
    )
    if player is None or player.status != "active":
        raise AppError(
            404,
            "player_profile_missing",
            "Aucun profil sportif actif n'est associe a votre compte. Contactez l'administrateur.",
        )
    return player


def profile(db: Session, player: Player, user: User) -> dict:
    read = player_reads(db, [player])[0].model_dump()
    read["user_email"] = user.email
    read["position_group"] = POSITION_GROUPS[player.primary_position]
    read["team_season"] = player.team.season if player.team else None
    read["team_category"] = player.team.category if player.team else None
    read["editable_fields"] = ["photo", "birth_date", "nationality", "email"]
    return read


# ======================================================================= matchs
def _played_stats(db: Session, player: Player, season=None, competition=None, date_from=None, date_to=None) -> list[MatchPlayerStat]:
    statement = (
        select(MatchPlayerStat)
        .join(Match)
        .options(selectinload(MatchPlayerStat.match).selectinload(Match.team))
        .where(
            MatchPlayerStat.player_id == player.id,
            Match.status == MatchStatus.PLAYED,
            Match.archived_at.is_(None),
        )
    )
    if season:
        statement = statement.where(Match.season == season)
    if competition:
        statement = statement.where(Match.competition == competition)
    if date_from:
        statement = statement.where(Match.kickoff_at >= day_start(date_from))
    if date_to:
        statement = statement.where(Match.kickoff_at <= day_end(date_to))
    return list(db.scalars(statement.order_by(Match.kickoff_at)))


def _stat_values(stat: MatchPlayerStat) -> dict:
    return {field: getattr(stat, field) for field in (*STAT_FIELDS, "xg", "xa")}


def stat_line(stat: MatchPlayerStat) -> dict:
    match = stat.match
    values = _stat_values(stat)
    return {
        "match_id": match.id,
        "kickoff_at": match.kickoff_at,
        "opponent": match.opponent,
        "competition": match.competition,
        "season": match.season,
        "is_home": match.is_home,
        "team_name": match.team.name,
        "goals_for": match.goals_for,
        "goals_against": match.goals_against,
        "result": match_result(match),
        "is_starter": stat.is_starter,
        "position": stat.position,
        **values,
        "derived": derived_indicators(values),
    }


def _visible_match_filter(player: Player):
    """Matchs de l'equipe actuelle du joueur ou matchs auxquels il a participe."""
    participated = select(MatchPlayerStat.match_id).where(MatchPlayerStat.player_id == player.id)
    clauses = [Match.id.in_(participated)]
    if player.team_id:
        clauses.append(Match.team_id == player.team_id)
    return or_(*clauses)


def matches(db: Session, player: Player, scope: str = "all", competition=None, date_from=None, date_to=None) -> dict:
    statement = (
        select(Match)
        .options(selectinload(Match.team))
        .where(_visible_match_filter(player), Match.archived_at.is_(None))
    )
    if competition:
        statement = statement.where(Match.competition == competition)
    if date_from:
        statement = statement.where(Match.kickoff_at >= day_start(date_from))
    if date_to:
        statement = statement.where(Match.kickoff_at <= day_end(date_to))
    if scope == "upcoming":
        statement = statement.where(Match.status == MatchStatus.SCHEDULED, Match.kickoff_at >= now_utc())
    elif scope == "played":
        statement = statement.where(Match.status == MatchStatus.PLAYED)
    rows = list(db.scalars(statement.order_by(Match.kickoff_at)))
    mine = {
        stat.match_id: stat
        for stat in db.scalars(
            select(MatchPlayerStat).where(
                MatchPlayerStat.player_id == player.id, MatchPlayerStat.match_id.in_([m.id for m in rows])
            )
        )
    } if rows else {}
    items = []
    for match in rows:
        stat = mine.get(match.id)
        item = match_read(match).model_dump()
        item.pop("notes", None)
        item["participated"] = stat is not None
        item["my_stats"] = (
            {"minutes": stat.minutes, "is_starter": stat.is_starter, "goals": stat.goals,
             "assists": stat.assists, "yellow_cards": stat.yellow_cards, "red_cards": stat.red_cards}
            if stat else None
        )
        items.append(item)
    competitions = sorted({
        c for c in db.scalars(select(Match.competition).where(_visible_match_filter(player), Match.archived_at.is_(None)))
        if c
    })
    played = [i for i in items if i["participated"]]
    return {
        "items": items,
        "competitions": competitions,
        "summary": {
            "upcoming": sum(1 for i in items if i["status"] == "scheduled" and i["kickoff_at"] >= now_utc()),
            "participated": len(played),
            "wins": sum(1 for i in played if i["result"] == "W"),
            "draws": sum(1 for i in played if i["result"] == "D"),
            "losses": sum(1 for i in played if i["result"] == "L"),
            "minutes": sum(i["my_stats"]["minutes"] for i in played),
        },
    }


def match_detail(db: Session, player: Player, match_id: UUID) -> dict:
    match = db.scalar(
        select(Match)
        .options(selectinload(Match.team), selectinload(Match.stats))
        .where(Match.id == match_id, _visible_match_filter(player), Match.archived_at.is_(None))
    )
    if match is None:  # inexistant ou non autorise : meme reponse, sans divulgation
        raise AppError(404, "not_found", "Match introuvable")
    item = match_read(match).model_dump()
    item.pop("notes", None)
    mine = next((stat for stat in match.stats if stat.player_id == player.id), None)
    team_totals = None
    if match.stats:
        sums = {field: sum(getattr(s, field) for s in match.stats) for field in
                ("shots", "shots_on_target", "passes_attempted", "passes_completed", "duels", "duels_won", "tackles", "interceptions", "fouls", "yellow_cards", "red_cards")}
        xg = [s.xg for s in match.stats if s.xg is not None]
        team_totals = {
            **sums,
            "players_used": len(match.stats),
            "xg": round(sum(xg), 2) if xg else None,
            "pass_accuracy": ratio(sums["passes_completed"], sums["passes_attempted"]),
            "duel_success": ratio(sums["duels_won"], sums["duels"]),
        }
    item["my_stats"] = stat_line(mine) if mine else None
    item["team_totals"] = team_totals
    return item


# ======================================================================= statistiques
def _period_average(lines: list[dict]) -> dict | None:
    if not lines:
        return None
    totals = defaultdict(float)
    xg_count = 0
    for line in lines:
        for field in STAT_FIELDS:
            totals[field] += line[field]
        if line["xg"] is not None:
            totals["xg"] += line["xg"]
            xg_count += 1
    count = len(lines)
    values = {field: totals[field] for field in STAT_FIELDS}
    values["xg"] = totals["xg"] if xg_count else None
    derived = derived_indicators(values)
    return {
        "matches": count,
        "minutes_per_match": round(totals["minutes"] / count, 1),
        "goals_per_match": round(totals["goals"] / count, 2),
        "assists_per_match": round(totals["assists"] / count, 2),
        "shots_per_match": round(totals["shots"] / count, 2),
        "xg_per_match": round(totals["xg"] / xg_count, 2) if xg_count else None,
        "pass_accuracy": derived["pass_accuracy"],
        "duel_success": derived["duel_success"],
        "dribble_success": derived["dribble_success"],
        "defensive_actions_per90": derived["defensive_actions_per90"],
    }


def _trend(recent: float | None, previous: float | None) -> str | None:
    if recent is None or previous is None:
        return None
    if previous == 0:
        return "up" if recent > 0 else "stable"
    change = (recent - previous) / abs(previous) * 100
    if change >= TREND_THRESHOLD:
        return "up"
    if change <= -TREND_THRESHOLD:
        return "down"
    return "stable"


def statistics(db: Session, player: Player, season=None, competition=None, date_from=None, date_to=None, window: int = 3) -> dict:
    rows = _played_stats(db, player, season, competition, date_from, date_to)
    lines = [stat_line(stat) for stat in rows]
    totals = aggregate_player_stats(rows).get(player.id)
    if totals:
        totals["shots_per90"] = round(totals["shots"] * 90 / totals["minutes"], 2) if totals["minutes"] else None
        totals["cards"] = totals["yellow_cards"] + totals["red_cards"]
    recent = lines[-window:]
    previous = lines[-2 * window:-window] if len(lines) > window else []
    recent_avg, previous_avg = _period_average(recent), _period_average(previous)
    comparison = None
    if recent_avg and previous_avg:
        comparison = {
            "window": window,
            "recent": recent_avg,
            "previous": previous_avg,
            "trends": {key: _trend(recent_avg[key], previous_avg[key]) for key in recent_avg if key != "matches"},
        }
    all_rows = _played_stats(db, player)
    group = POSITION_GROUPS[player.primary_position]
    return {
        "totals": totals,
        "matches": list(reversed(lines)),
        "comparison": comparison,
        "position_group": group,
        "focus": POSITION_FOCUS[group],
        "filters": {
            "seasons": sorted({s.match.season for s in all_rows}, reverse=True),
            "competitions": sorted({s.match.competition for s in all_rows if s.match.competition}),
        },
    }


# ======================================================================= entrainements
def _visible_sessions(db: Session, player: Player, date_from=None, date_to=None) -> list[TrainingSession]:
    attended = select(TrainingAttendance.session_id).where(TrainingAttendance.player_id == player.id)
    clauses = [TrainingSession.id.in_(attended)]
    if player.team_id:
        clauses.append(TrainingSession.team_id == player.team_id)
    statement = (
        select(TrainingSession)
        .options(selectinload(TrainingSession.team), selectinload(TrainingSession.attendance))
        .where(or_(*clauses), TrainingSession.archived_at.is_(None))
    )
    if date_from:
        statement = statement.where(TrainingSession.starts_at >= day_start(date_from))
    if date_to:
        statement = statement.where(TrainingSession.starts_at <= day_end(date_to))
    return list(db.scalars(statement.order_by(TrainingSession.starts_at)))


def _reports(db: Session, player: Player, session_ids: list[UUID]) -> dict[UUID, PlayerRpeReport]:
    if not session_ids:
        return {}
    return {
        report.session_id: report
        for report in db.scalars(
            select(PlayerRpeReport).where(
                PlayerRpeReport.player_id == player.id, PlayerRpeReport.session_id.in_(session_ids)
            )
        )
    }


def can_report_rpe(session: TrainingSession, attendance: TrainingAttendance | None, moment: datetime | None = None) -> tuple[bool, str | None]:
    """Regle : seance non annulee, commencee depuis moins de 7 jours, joueur non absent."""
    moment = moment or now_utc()
    if session.status == TrainingStatus.CANCELLED:
        return False, "Séance annulée"
    if session.starts_at > moment:
        return False, "Disponible après la séance"
    if session.starts_at < moment - timedelta(days=RPE_REPORT_WINDOW_DAYS):
        return False, f"Saisie possible pendant {RPE_REPORT_WINDOW_DAYS} jours après la séance"
    if attendance is not None and attendance.status not in PRESENT:
        return False, "Absence enregistrée par le staff"
    return True, None


def session_load(session: TrainingSession, attendance: TrainingAttendance | None, report: PlayerRpeReport | None) -> tuple[int | None, str | None]:
    """sRPE effectif : RPE officiel prioritaire, sinon RPE declare (minutes x RPE)."""
    if attendance is not None and attendance.status not in PRESENT:
        return None, None
    if attendance is not None and attendance.srpe is not None:
        return attendance.srpe, "official"
    if report is not None and session.status != TrainingStatus.CANCELLED:
        minutes = attendance.minutes if attendance is not None and attendance.minutes is not None else session.duration_min
        return report.rpe * minutes, "self"
    return None, None


def training_item(session: TrainingSession, player: Player, report: PlayerRpeReport | None, moment: datetime) -> dict:
    attendance = next((row for row in session.attendance if row.player_id == player.id), None)
    allowed, reason = can_report_rpe(session, attendance, moment)
    load, source = session_load(session, attendance, report)
    return {
        "id": session.id,
        "team_name": session.team.name,
        "starts_at": session.starts_at,
        "duration_min": session.duration_min,
        "type": session.type,
        "intensity": session.intensity,
        "objective": session.objective,
        "program": session.description,
        "location": session.location,
        "status": session.status,
        "attendance": None if attendance is None else {
            "status": attendance.status,
            "minutes": attendance.minutes,
            "distance_km": attendance.distance_km,
            "max_speed_kmh": attendance.max_speed_kmh,
            "sprints": attendance.sprints,
            "accelerations": attendance.accelerations,
            "avg_heart_rate": attendance.avg_heart_rate,
            "max_heart_rate": attendance.max_heart_rate,
            "rpe": attendance.rpe,
            "srpe": attendance.srpe,
        },
        "self_report": None if report is None else {
            "rpe": report.rpe,
            "comment": report.comment,
            "srpe": report.rpe * (attendance.minutes if attendance and attendance.minutes else session.duration_min),
            "updated_at": report.updated_at,
        },
        "load": load,
        "load_source": source,
        "can_report_rpe": allowed,
        "rpe_locked_reason": reason,
    }


def _load_items(db: Session, player: Player, since: date | None = None) -> list[tuple[date, float]]:
    sessions = _visible_sessions(db, player, date_from=since)
    reports = _reports(db, player, [s.id for s in sessions])
    items = []
    for session in sessions:
        attendance = next((row for row in session.attendance if row.player_id == player.id), None)
        load, _ = session_load(session, attendance, reports.get(session.id))
        if load is not None:
            items.append((session.starts_at.date(), load))
    return items


def trainings(db: Session, player: Player, date_from=None, date_to=None) -> dict:
    moment = now_utc()
    today = date.today()
    sessions = _visible_sessions(db, player, date_from, date_to)
    reports = _reports(db, player, [s.id for s in sessions])
    items = [training_item(session, player, reports.get(session.id), moment) for session in sessions]
    past = [i for i in items if i["starts_at"] <= moment and i["status"] != "cancelled"]
    recorded = [i for i in past if i["attendance"] is not None]
    present = [i for i in recorded if i["attendance"]["status"] in ("present", "late")]
    load_items = _load_items(db, player, since=today - timedelta(days=70))

    def avg(field: str) -> float | None:
        values = [i["attendance"][field] for i in present if i["attendance"][field] is not None]
        return round(mean(values), 1) if values else None

    return {
        "items": items,
        "summary": {
            "upcoming": sum(1 for i in items if i["starts_at"] > moment and i["status"] == "planned"),
            "completed": len(present),
            "attendance_rate": ratio(len(present), len(recorded)),
            "avg_distance_km": avg("distance_km"),
            "top_speed_kmh": max((i["attendance"]["max_speed_kmh"] for i in present if i["attendance"]["max_speed_kmh"]), default=None),
            "avg_rpe": avg("rpe"),
            "pending_rpe": sum(1 for i in items if i["can_report_rpe"] and i["self_report"] is None),
            **training_load.load_summary(load_items, today),
        },
        "weekly_load": training_load.weekly_series(load_items, today),
        "rules": training_load.LOAD_RULES,
    }


def report_rpe(db: Session, player: Player, session_id: UUID, rpe: int, comment: str | None) -> dict:
    sessions = {s.id: s for s in _visible_sessions(db, player)}
    session = sessions.get(session_id)
    if session is None:
        raise AppError(404, "not_found", "Seance introuvable")
    attendance = next((row for row in session.attendance if row.player_id == player.id), None)
    allowed, reason = can_report_rpe(session, attendance)
    if not allowed:
        raise AppError(422, "validation_error", f"Saisie du RPE impossible : {reason}")
    report = db.scalar(
        select(PlayerRpeReport).where(PlayerRpeReport.session_id == session_id, PlayerRpeReport.player_id == player.id)
    )
    if report is None:
        report = PlayerRpeReport(session_id=session_id, player_id=player.id, rpe=rpe, comment=comment)
        db.add(report)
    else:
        report.rpe, report.comment = rpe, comment
    db.commit()
    db.refresh(report)
    return training_item(session, player, report, now_utc())


# ======================================================================= bien-etre
def _wellness_entries(db: Session, player: Player, since: date | None = None) -> list[WellnessEntry]:
    # jamais de questionnaire date dans le futur (aucune voie d'ecriture ne le permet ; borne de securite)
    statement = select(WellnessEntry).where(WellnessEntry.player_id == player.id, WellnessEntry.entry_date <= date.today())
    if since:
        statement = statement.where(WellnessEntry.entry_date >= since)
    return list(db.scalars(statement.order_by(WellnessEntry.entry_date)))


def wellness_overview(db: Session, player: Player, days: int = 30) -> dict:
    today = date.today()
    since = today - timedelta(days=days - 1)
    history = _wellness_entries(db, player, since=since - timedelta(days=28))
    entries = [e for e in history if e.entry_date >= since]
    today_entry = next((e for e in entries if e.entry_date == today), None)
    last7 = [e for e in entries if e.entry_date > today - timedelta(days=7)]
    fields = ("score", "sleep_hours", "sleep_quality", "fatigue", "stress", "mood", "soreness", "motivation")
    return {
        "today": today,
        "today_entry": wellness.entry_read(today_entry, history) if today_entry else None,
        "entries": [wellness.entry_read(e, history) for e in reversed(entries)],
        "averages_7d": {field: wellness.average(last7, field) for field in fields},
        "averages_period": {field: wellness.average(entries, field) for field in fields},
        "completed_days": len(entries),
        "period_days": days,
        "streak": wellness.streak(entries, today),
        "rules": wellness.WELLNESS_RULES,
    }


def save_today_wellness(db: Session, player: Player, data: dict) -> dict:
    """Une reponse par jour ; seule celle du jour peut etre creee ou modifiee."""
    today = date.today()
    entry = db.scalar(select(WellnessEntry).where(WellnessEntry.player_id == player.id, WellnessEntry.entry_date == today))
    created = entry is None
    if created:
        entry = WellnessEntry(player_id=player.id, entry_date=today, **data)
        db.add(entry)
    else:
        for field, value in data.items():
            setattr(entry, field, value)
    db.commit()
    db.refresh(entry)
    history = _wellness_entries(db, player, since=today - timedelta(days=28))
    return {"created": created, "entry": wellness.entry_read(entry, history)}


# ======================================================================= recuperation
def _absence_days(db: Session, player: Player, start: date, end: date) -> int:
    absences = db.scalars(
        select(PlayerAbsence).where(
            PlayerAbsence.player_id == player.id,
            PlayerAbsence.start_date <= end,
            (PlayerAbsence.end_date.is_(None)) | (PlayerAbsence.end_date >= start),
        )
    )
    days = set()
    for absence in absences:
        cursor = max(start, absence.start_date)
        last = min(end, absence.end_date or end)
        while cursor <= last:
            days.add(cursor)
            cursor += timedelta(days=1)
    return len(days)


def _direction(recent: float | None, previous: float | None, higher_is_better: bool) -> dict:
    trend = _trend(recent, previous)
    meaning = None
    if trend in ("up", "down"):
        improving = (trend == "up") == higher_is_better
        meaning = "better" if improving else "worse"
    elif trend == "stable":
        meaning = "stable"
    return {"recent": recent, "previous": previous, "trend": trend, "meaning": meaning}


def recovery(db: Session, player: Player) -> dict:
    today = date.today()
    history = _wellness_entries(db, player, since=today - timedelta(days=58))
    entries = [e for e in history if e.entry_date > today - timedelta(days=30)]
    by_day = {e.entry_date: e for e in entries}
    load_items = _load_items(db, player, since=today - timedelta(days=60))
    loads = training_load.daily_loads(load_items)
    series = []
    for offset in range(29, -1, -1):
        day = today - timedelta(days=offset)
        entry = by_day.get(day)
        series.append({
            "date": day,
            "sleep_hours": entry.sleep_hours if entry else None,
            "sleep_quality": entry.sleep_quality if entry else None,
            "fatigue": entry.fatigue if entry else None,
            "soreness": entry.soreness if entry else None,
            "stress": entry.stress if entry else None,
            "score": wellness.wellness_score(entry) if entry else None,
            "load": round(loads[day]) if day in loads else None,
        })
    last7 = [e for e in entries if e.entry_date > today - timedelta(days=7)]
    prev7 = [e for e in history if today - timedelta(days=14) < e.entry_date <= today - timedelta(days=7)]
    trends = {
        "score": _direction(wellness.average(last7, "score"), wellness.average(prev7, "score"), True),
        "sleep_hours": _direction(wellness.average(last7, "sleep_hours"), wellness.average(prev7, "sleep_hours"), True),
        "sleep_quality": _direction(wellness.average(last7, "sleep_quality"), wellness.average(prev7, "sleep_quality"), True),
        "fatigue": _direction(wellness.average(last7, "fatigue"), wellness.average(prev7, "fatigue"), False),
        "soreness": _direction(wellness.average(last7, "soreness"), wellness.average(prev7, "soreness"), False),
        "stress": _direction(wellness.average(last7, "stress"), wellness.average(prev7, "stress"), False),
    }
    load = training_load.load_summary(load_items, today)
    absence = active_absences(db, [player.id]).get(player.id)
    return {
        "series": series,
        "trends": trends,
        "load": load,
        "availability": {
            "status": "unavailable" if absence else "available",
            "absence": absence_read(absence).model_dump() if absence else None,
        },
        "messages": _recovery_messages(entries, last7, load, today),
        "latest": wellness.entry_read(entries[-1], history) if entries else None,
        "rules": wellness.WELLNESS_RULES + training_load.LOAD_RULES,
        "disclaimer": "Indicateurs déclaratifs et descriptifs : ils ne constituent pas un diagnostic médical "
        "et ne prédisent pas de blessure.",
    }


def _recovery_messages(entries: list[WellnessEntry], last7: list[WellnessEntry], load: dict, today: date) -> list[dict]:
    """Messages informatifs issus de regles explicites (aucune donnee = aucun message)."""
    messages = []
    staff = "Parlez-en au staff médical ou au préparateur physique."
    latest = entries[-1] if entries else None
    if latest and latest.entry_date >= today - timedelta(days=1):
        if latest.soreness >= wellness.HIGH:
            messages.append({"level": "attention", "title": "Douleurs musculaires déclarées élevées",
                             "message": f"Vous avez indiqué {latest.soreness}/5. {staff}", "rule": "Douleurs ≥ 4/5 lors de la dernière réponse"})
        if latest.fatigue >= wellness.HIGH:
            messages.append({"level": "attention", "title": "Fatigue déclarée élevée",
                             "message": f"Vous avez indiqué {latest.fatigue}/5. {staff}", "rule": "Fatigue ≥ 4/5 lors de la dernière réponse"})
    recent = sorted(entries, key=lambda e: e.entry_date)[-3:]
    if len(recent) == 3 and all(e.fatigue >= wellness.HIGH for e in recent):
        messages.append({"level": "attention", "title": "Fatigue élevée sur trois réponses consécutives",
                         "message": f"Votre fatigue reste élevée. {staff}", "rule": "Fatigue ≥ 4/5 sur les 3 dernières réponses"})
    sleep = wellness.average(last7, "sleep_hours")
    if sleep is not None and sleep < 7:
        messages.append({"level": "info", "title": "Sommeil moyen inférieur à 7 h cette semaine",
                         "message": f"Moyenne de {sleep} h sur 7 jours. Le sommeil participe à la récupération ; le staff peut vous conseiller.",
                         "rule": "Moyenne de sommeil < 7 h sur 7 jours"})
    if load.get("acwr_zone") == "high":
        messages.append({"level": "attention", "title": "Hausse marquée de la charge récente",
                         "message": f"ACWR de {load['acwr']}. Échangez avec le préparateur physique sur la planification.",
                         "rule": "ACWR > 1,5"})
    if not entries:
        messages.append({"level": "info", "title": "Aucun questionnaire récent",
                         "message": "Complétez le questionnaire de bien-être pour suivre votre récupération.", "rule": "Aucune réponse sur 30 jours"})
    return messages


# ======================================================================= performances (7 dimensions)
def _team_played(db: Session, player: Player, start: date, end: date) -> int:
    if not player.team_id:
        return 0
    return len(list(db.scalars(select(Match.id).where(
        Match.team_id == player.team_id, Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None),
        Match.kickoff_at >= day_start(start), Match.kickoff_at <= day_end(end),
    ))))


def _dimensions(db: Session, player: Player, start: date, end: date) -> list[dict]:
    stats_rows = _played_stats(db, player, date_from=start, date_to=end)
    totals = aggregate_player_stats(stats_rows).get(player.id)
    sessions = [s for s in _visible_sessions(db, player, start, end) if s.status != TrainingStatus.CANCELLED]
    reports = _reports(db, player, [s.id for s in sessions])
    attendances = [a for s in sessions for a in s.attendance if a.player_id == player.id]
    present = [a for a in attendances if a.status in PRESENT]
    wellness_rows = _wellness_entries(db, player, since=start)
    wellness_rows = [e for e in wellness_rows if e.entry_date <= end]
    period_days = (end - start).days + 1
    team_played = _team_played(db, player, start, end)

    def avg(field):
        values = [getattr(a, field) for a in present if getattr(a, field) is not None]
        return round(mean(values), 1) if values else None

    load_items = []
    for session in sessions:
        attendance = next((a for a in session.attendance if a.player_id == player.id), None)
        load, _ = session_load(session, attendance, reports.get(session.id))
        if load is not None:
            load_items.append((session.starts_at.date(), load))
    load = training_load.load_summary(load_items, end)
    weeks = max(1, period_days / 7)
    cards = (totals["yellow_cards"] + totals["red_cards"]) if totals else None
    clean_matches = sum(1 for s in stats_rows if s.yellow_cards == 0 and s.red_cards == 0)
    wellness_avg = wellness.average(wellness_rows, "score")
    absence_days = _absence_days(db, player, start, end)

    def indicator(key, label, value, unit=""):
        return {"key": key, "label": label, "value": value, "unit": unit}

    technical = [
        indicator("pass_accuracy", "Précision des passes", totals and totals["pass_accuracy"], "%"),
        indicator("dribble_success", "Dribbles réussis", totals and totals["dribble_success"], "%"),
        indicator("shot_accuracy", "Tirs cadrés", totals and totals["shot_accuracy"], "%"),
        indicator("xg_per90", "xG par 90 min", totals and totals.get("xg_per90")),
        indicator("xa_per90", "xA par 90 min", totals and totals.get("xa_per90")),
    ]
    minutes_share = ratio(totals["minutes"], team_played * 90) if totals and team_played else None
    tactical = [
        indicator("duel_success", "Duels gagnés", totals and totals["duel_success"], "%"),
        indicator("minutes_share", "Temps de jeu (part des minutes possibles)", minutes_share, "%"),
        indicator("defensive_actions_per90", "Actions défensives par 90 min", totals and totals["defensive_actions_per90"]),
        indicator("contributions_per90", "Buts + passes décisives par 90 min",
                  round((totals["goals"] + totals["assists"]) * 90 / totals["minutes"], 2) if totals and totals["minutes"] else None),
    ]
    physical = [
        indicator("avg_distance_km", "Distance moyenne par séance", avg("distance_km"), "km"),
        indicator("top_speed_kmh", "Vitesse maximale", max((a.max_speed_kmh for a in present if a.max_speed_kmh), default=None), "km/h"),
        indicator("avg_sprints", "Sprints par séance", avg("sprints")),
        indicator("avg_accelerations", "Accélérations par séance", avg("accelerations")),
        indicator("avg_heart_rate", "Fréquence cardiaque moyenne", avg("avg_heart_rate"), "bpm"),
    ]
    physiological = [
        indicator("weekly_load", "Charge hebdomadaire moyenne", round(sum(l for _, l in load_items) / weeks) if load_items else None, "UA"),
        indicator("acute_load", "Charge des 7 derniers jours", load["acute_load"] if load_items else None, "UA"),
        indicator("acwr", "ACWR (aiguë / chronique)", load["acwr"]),
        indicator("monotony", "Monotonie (7 jours)", load["monotony"]),
    ]
    wellbeing = [
        indicator("wellness_score", "Score de bien-être moyen (5-25)", wellness_avg),
        indicator("sleep_hours", "Sommeil moyen", wellness.average(wellness_rows, "sleep_hours"), "h"),
        indicator("fatigue", "Fatigue moyenne (1-5)", wellness.average(wellness_rows, "fatigue")),
        indicator("stress", "Stress moyen (1-5)", wellness.average(wellness_rows, "stress")),
        indicator("questionnaires", "Questionnaires complétés", len(wellness_rows) or None),
    ]
    availability_rate = ratio(period_days - absence_days, period_days)
    medical = [
        indicator("availability_rate", "Taux de disponibilité", availability_rate, "%"),
        indicator("unavailable_days", "Jours d'indisponibilité", absence_days),
    ]
    punctual = [a for a in present if a.status == AttendanceStatus.PRESENT]
    discipline = [
        indicator("training_attendance", "Présence aux entraînements", ratio(len(present), len(attendances)), "%"),
        indicator("punctuality", "Ponctualité (présences sans retard)", ratio(len(punctual), len(present)), "%"),
        indicator("card_free", "Matchs sans carton", ratio(clean_matches, len(stats_rows)), "%"),
        indicator("cards", "Cartons reçus", cards),
        indicator("fouls_per90", "Fautes par 90 min", round(totals["fouls"] * 90 / totals["minutes"], 2) if totals and totals["minutes"] else None),
    ]

    with_physical = [a for a in present if a.distance_km is not None or a.sprints is not None]
    team_distance, team_sprints = _team_physical(db, player, start, end)
    raw = {
        "minutes": totals["minutes"] if totals else 0,
        "passes_attempted": totals["passes_attempted"] if totals else 0,
        "passes_completed": totals["passes_completed"] if totals else 0,
        "dribbles_attempted": totals["dribbles_attempted"] if totals else 0,
        "shots": totals["shots"] if totals else 0,
        "duels": totals["duels"] if totals else 0,
        "duels_won": totals["duels_won"] if totals else 0,
        "team_minutes_possible": team_played * 90,
        "top_speed": max((a.max_speed_kmh for a in present if a.max_speed_kmh), default=None),
        "distance_mean": avg("distance_km"), "sprints_mean": avg("sprints"),
        "physical_sessions": len(with_physical), "team_distance": team_distance, "team_sprints": team_sprints,
        "acwr": load["acwr"], "monotony": load["monotony"],
        "wellness_avg": wellness_avg, "wellness_count": len(wellness_rows),
        "availability_rate": availability_rate,
        "active": bool(attendances or stats_rows or wellness_rows or absence_days),
        "sessions": len(attendances), "present": len(present), "punctual": len(punctual),
        "matches": len(stats_rows), "clean_matches": clean_matches,
    }
    displayed = {"technical": technical, "tactical": tactical, "physical": physical, "physiological": physiological,
                 "wellbeing": wellbeing, "medical": medical, "discipline": discipline}
    dimensions = ipg.score_dimensions(raw, player.primary_position)
    for dimension in dimensions:
        dimension["indicators"] = displayed[dimension["key"]]
        dimension["score_rule"] = dimension["rule"]
    return dimensions


def _team_physical(db: Session, player: Player, start: date, end: date) -> tuple[list[float], list[float]]:
    """Moyennes par joueur de champ de l'effectif (distance, sprints) : base du centile interne.

    Seuls les joueurs avec au moins ``ipg.MIN_SESSIONS`` seances mesurees sont retenus ; seules des
    moyennes anonymes sont renvoyees.
    """
    if not player.team_id:
        return [], []
    rows = db.execute(
        select(TrainingAttendance.player_id, TrainingAttendance.distance_km, TrainingAttendance.sprints)
        .join(TrainingSession, TrainingSession.id == TrainingAttendance.session_id)
        .join(Player, Player.id == TrainingAttendance.player_id)
        .where(
            TrainingSession.team_id == player.team_id, TrainingSession.archived_at.is_(None),
            TrainingSession.status != TrainingStatus.CANCELLED,
            TrainingSession.starts_at >= day_start(start), TrainingSession.starts_at <= day_end(end),
            TrainingAttendance.status.in_(PRESENT), Player.primary_position != Position.GK,
        )
    ).all()
    by_player: dict[UUID, dict[str, list[float]]] = defaultdict(lambda: {"distance": [], "sprints": []})
    for player_id, distance, sprints in rows:
        if distance is not None:
            by_player[player_id]["distance"].append(distance)
        if sprints is not None:
            by_player[player_id]["sprints"].append(sprints)

    def means(key: str) -> list[float]:
        return [round(mean(v[key]), 2) for v in by_player.values() if len(v[key]) >= ipg.MIN_SESSIONS]

    return means("distance"), means("sprints")


def _has_data(dimension: dict) -> bool:
    if dimension["status"] == "restricted":
        return False
    return dimension["status"] == "evaluated" or any(
        i["value"] is not None and i["key"] not in ("availability_rate", "unavailable_days") for i in dimension["indicators"]
    )


ALL_DIMENSIONS = frozenset(key for key, _ in ipg.DIMENSIONS)
IPG_HISTORY_WINDOWS = 6
IPG_HISTORY_DAYS = 30


def visible_dimensions(capabilities) -> frozenset[str]:
    """Dimensions consultables par un profil STAFF / ADMIN (le joueur voit tout ce qui le concerne).

    La charge exige ``view_load``, le bien-etre ``view_wellness``, la disponibilite ``view_availability`` ;
    une dimension masquee est aussi exclue de l'IPG, pour qu'il ne permette pas de la deduire.
    """
    from app.permissions.scopes import Capability

    visible = {"technical", "tactical", "physical", "discipline"}
    if Capability.VIEW_LOAD in capabilities:
        visible.add("physiological")
    if Capability.VIEW_WELLNESS in capabilities:
        visible.add("wellbeing")
    if Capability.VIEW_AVAILABILITY in capabilities:
        visible.add("medical")
    return frozenset(visible)


def player_ipg(db: Session, player: Player, start: date, end: date, visible: frozenset[str] | None = None) -> tuple[list[dict], dict]:
    dimensions = ipg.restrict(_dimensions(db, player, start, end), visible)
    result = ipg.compute_ipg(dimensions, player.primary_position)
    if visible is not None and visible != ALL_DIMENSIONS and result["value"] is not None:
        result["message"] += " Calculé uniquement sur les dimensions accessibles à votre profil."
    return dimensions, result


def ipg_ranking(db: Session, players: list[Player], start: date, end: date, visible: frozenset[str] | None) -> list[dict]:
    """Classement IPG d'une liste de joueurs deja autorises (ordre : IPG decroissant, non calcules a la fin)."""
    rows = []
    for player in players:
        dimensions, result = player_ipg(db, player, start, end, visible)
        rows.append({
            "player_id": player.id, "name": f"{player.first_name} {player.last_name}", "photo": player.photo,
            "jersey_number": player.jersey_number, "team_name": player.team.name if player.team else None,
            "position": player.primary_position, "position_group": POSITION_GROUPS[player.primary_position],
            "role": result["role"], "ipg": result["value"], "status": result["status"], "coverage": result["coverage"],
            "confidence": result["confidence"], "confidence_label": result["confidence_label"],
            "dimensions": {d["key"]: d["score"] for d in dimensions},
            "dimension_status": {d["key"]: d["status"] for d in dimensions},
        })
    rows.sort(key=lambda r: (r["ipg"] is None, -(r["ipg"] or 0), r["name"]))
    for rank, row in enumerate((r for r in rows if r["ipg"] is not None), start=1):
        row["rank"] = rank
    group_means: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        if row["ipg"] is not None:
            group_means[row["position_group"]].append(row["ipg"])
    for row in rows:
        values = group_means.get(row["position_group"], [])
        row.setdefault("rank", None)
        # moyenne de groupe publiee seulement a partir de 3 joueurs (sinon elle revelerait un individu)
        row["position_group_mean"] = round(mean(values), 1) if len(values) >= 3 else None
    return rows


def ipg_history(db: Session, player: Player, end: date, visible: frozenset[str] | None = None,
                windows: int = IPG_HISTORY_WINDOWS, days: int = IPG_HISTORY_DAYS) -> list[dict]:
    """IPG sur des fenetres glissantes consecutives de ``days`` jours (la plus ancienne en premier)."""
    history = []
    for index in range(windows - 1, -1, -1):
        window_end = end - timedelta(days=index * days)
        window_start = window_end - timedelta(days=days - 1)
        dimensions, result = player_ipg(db, player, window_start, window_end, visible)
        history.append({"start": window_start, "end": window_end, "value": result["value"], "status": result["status"],
                        "coverage": result["coverage"], "confidence": result["confidence"],
                        "dimensions": {d["key"]: d["score"] for d in dimensions}})
    return history


def _best_performances(db: Session, player: Player) -> list[dict]:
    best = []
    rows = _played_stats(db, player)
    if rows:
        top_goals = max(rows, key=lambda r: (r.goals, r.assists))
        if top_goals.goals or top_goals.assists:
            best.append({"label": "Meilleur match offensif", "value": f"{top_goals.goals} but(s), {top_goals.assists} passe(s) déc.",
                         "date": top_goals.match.kickoff_at, "context": f"vs {top_goals.match.opponent}"})
        passing = [r for r in rows if r.passes_attempted >= 15]
        if passing:
            top = max(passing, key=lambda r: r.passes_completed / r.passes_attempted)
            best.append({"label": "Meilleure précision de passe", "value": f"{ratio(top.passes_completed, top.passes_attempted)} %",
                         "date": top.match.kickoff_at, "context": f"{top.passes_completed}/{top.passes_attempted} vs {top.match.opponent}"})
        duels = max(rows, key=lambda r: r.duels_won)
        if duels.duels_won:
            best.append({"label": "Plus de duels gagnés", "value": str(duels.duels_won), "date": duels.match.kickoff_at,
                         "context": f"vs {duels.match.opponent}"})
    attendance = list(db.scalars(
        select(TrainingAttendance).join(TrainingSession).options(selectinload(TrainingAttendance.session))
        .where(TrainingAttendance.player_id == player.id, TrainingSession.archived_at.is_(None))
    ))
    with_distance = [a for a in attendance if a.distance_km]
    if with_distance:
        top = max(with_distance, key=lambda a: a.distance_km)
        best.append({"label": "Plus grande distance en séance", "value": f"{top.distance_km} km", "date": top.session.starts_at, "context": "Entraînement"})
    with_speed = [a for a in attendance if a.max_speed_kmh]
    if with_speed:
        top = max(with_speed, key=lambda a: a.max_speed_kmh)
        best.append({"label": "Vitesse maximale", "value": f"{top.max_speed_kmh} km/h", "date": top.session.starts_at, "context": "Entraînement"})
    entries = _wellness_entries(db, player)
    if entries:
        top = max(entries, key=wellness.wellness_score)
        best.append({"label": "Meilleur score de bien-être", "value": f"{wellness.wellness_score(top)}/25",
                     "date": day_start(top.entry_date), "context": "Questionnaire"})
    return best


def performance(db: Session, player: Player, period_days: int = 45, visible: frozenset[str] | None = None) -> dict:
    """Sept dimensions, IPG et evolution. ``visible`` : dimensions autorisees (None = le joueur lui-meme)."""
    today = date.today()
    recent_start = today - timedelta(days=period_days - 1)
    previous_end = recent_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=period_days - 1)
    recent, ipg_now = player_ipg(db, player, recent_start, today, visible)
    previous_dims, ipg_before = player_ipg(db, player, previous_start, previous_end, visible)
    previous = {d["key"]: d for d in previous_dims}
    shown = visible or ALL_DIMENSIONS

    strengths, improvements, trends = [], [], []
    for dimension in recent:
        before = previous[dimension["key"]]
        dimension["previous_score"] = before["score"]
        dimension["available"] = _has_data(dimension)
        if dimension["status"] == "restricted":
            dimension["indicators"] = []
            continue
        before_values = {i["key"]: i["value"] for i in before["indicators"]}
        for item in dimension["indicators"]:
            item["previous"] = before_values.get(item["key"])
            item["trend"] = _trend(item["value"], item["previous"])
        if dimension["score"] is not None:
            if dimension["score"] >= STRENGTH_MIN:
                strengths.append({"dimension": dimension["label"], "score": dimension["score"],
                                  "rule": f"Score de dimension ≥ {STRENGTH_MIN}/100"})
            elif dimension["score"] < IMPROVE_MAX:
                improvements.append({"dimension": dimension["label"], "score": dimension["score"],
                                     "rule": f"Score de dimension < {IMPROVE_MAX}/100"})
        for item in dimension["indicators"]:
            if item["trend"] in ("up", "down") and item["key"] not in ("unavailable_days", "questionnaires", "cards"):
                trends.append({"dimension": dimension["label"], "indicator": item["label"], "trend": item["trend"],
                               "value": item["value"], "previous": item["previous"], "unit": item["unit"]})

    rows = _played_stats(db, player)
    match_series = [
        {"date": r.match.kickoff_at, "opponent": r.match.opponent, "minutes": r.minutes,
         "pass_accuracy": ratio(r.passes_completed, r.passes_attempted), "duel_success": ratio(r.duels_won, r.duels),
         "contributions": r.goals + r.assists, "xg": r.xg}
        for r in rows
    ]
    load_items = _load_items(db, player, since=today - timedelta(days=84)) if "physiological" in shown else []
    entries = _wellness_entries(db, player, since=today - timedelta(days=83)) if "wellbeing" in shown else []
    weekly = training_load.weekly_series(load_items, today, weeks=12)
    for week in weekly:
        scores = [wellness.wellness_score(e) for e in entries if week["week"] <= e.entry_date < week["week"] + timedelta(days=7)]
        week["wellness"] = round(mean(scores), 1) if scores else None
    best = [b for b in _best_performances(db, player) if "wellbeing" in shown or b["context"] != "Questionnaire"]
    ipg_now.update(
        available=ipg_now["value"] is not None,
        previous_value=ipg_before["value"],
        previous_status=ipg_before["status"],
        history=ipg_history(db, player, today, visible),
        history_window_days=IPG_HISTORY_DAYS,
        provisional_weights=True,
        disclaimer="Pondérations provisoires et seuils expérimentaux, à valider par le staff. "
                   "Indicateur d'aide à l'analyse, sans valeur médicale.",
    )
    return {
        "period_days": period_days,
        "periods": {"recent": [recent_start, today], "previous": [previous_start, previous_end]},
        "position": player.primary_position,
        "role": ipg.ROLE_OF.get(player.primary_position),
        "dimensions": recent,
        "strengths": strengths,
        "improvements": improvements,
        "trends": trends,
        "best": best,
        "match_series": match_series,
        "weekly_series": weekly,
        "rules": [
            f"Point fort : score de dimension ≥ {STRENGTH_MIN}/100 ; axe d'amélioration : < {IMPROVE_MAX}/100.",
            f"Tendance : variation d'au moins {TREND_THRESHOLD} % entre la période récente et la précédente ({period_days} jours chacune).",
            "Une dimension sans données suffisantes est « Non évaluée » ; aucune valeur manquante n'est remplacée par zéro.",
            f"IPG publié si la couverture des pondérations atteint {ipg.MIN_COVERAGE:g} % et si au moins "
            f"{ipg.MIN_PERFORMANCE_DIMENSIONS} dimensions de terrain sont évaluées.",
        ],
        "ipg": ipg_now,
    }


# ======================================================================= objectifs
METRIC_UNITS = {
    GoalMetric.PASS_ACCURACY: "%", GoalMetric.GOALS: "buts", GoalMetric.ASSISTS: "passes déc.",
    GoalMetric.MINUTES: "min", GoalMetric.TRAINING_ATTENDANCE: "%", GoalMetric.SLEEP_HOURS: "h",
    GoalMetric.WELLNESS_SCORE: "/25", GoalMetric.WELLNESS_STREAK: "questionnaires", GoalMetric.MANUAL: "",
}


def goal_current_value(db: Session, player: Player, goal: PlayerGoal) -> float | None:
    end = min(date.today(), goal.deadline)
    start = goal.start_date
    metric = goal.metric
    if metric == GoalMetric.MANUAL:
        return goal.manual_value
    if metric in (GoalMetric.PASS_ACCURACY, GoalMetric.GOALS, GoalMetric.ASSISTS, GoalMetric.MINUTES):
        rows = _played_stats(db, player, date_from=start, date_to=end)
        if not rows:
            return None if metric == GoalMetric.PASS_ACCURACY else 0
        if metric == GoalMetric.PASS_ACCURACY:
            return ratio(sum(r.passes_completed for r in rows), sum(r.passes_attempted for r in rows))
        return sum(getattr(r, metric.value) for r in rows)
    if metric == GoalMetric.TRAINING_ATTENDANCE:
        attendance = [a for s in _visible_sessions(db, player, start, end) for a in s.attendance if a.player_id == player.id]
        return ratio(sum(1 for a in attendance if a.status in PRESENT), len(attendance))
    entries = [e for e in _wellness_entries(db, player, since=start) if e.entry_date <= end]
    if metric == GoalMetric.WELLNESS_STREAK:
        return len(entries)
    if not entries:
        return None
    return wellness.average(entries, "score" if metric == GoalMetric.WELLNESS_SCORE else "sleep_hours")


def goal_read(db: Session, player: Player, goal: PlayerGoal) -> dict:
    current = goal_current_value(db, player, goal)
    progress = min(100.0, round(current / goal.target_value * 100, 1)) if current is not None and goal.target_value else None
    return {
        "id": goal.id,
        "title": goal.title,
        "category": goal.category,
        "metric": goal.metric,
        "unit": METRIC_UNITS[goal.metric],
        "target_value": goal.target_value,
        "manual_value": goal.manual_value,
        "current_value": current,
        "progress": progress,
        "start_date": goal.start_date,
        "deadline": goal.deadline,
        "days_left": (goal.deadline - date.today()).days,
        "status": goal.status,
        "achieved_at": goal.achieved_at,
        "is_demo": goal.is_demo,
    }


def refresh_goals(db: Session, player: Player) -> list[dict]:
    """Recalcule la progression ; un objectif actif atteint passe a « atteint »."""
    goals = list(db.scalars(select(PlayerGoal).where(PlayerGoal.player_id == player.id).order_by(PlayerGoal.deadline)))
    reads = []
    changed = False
    for goal in goals:
        read = goal_read(db, player, goal)
        if goal.status == GoalStatus.ACTIVE and read["progress"] is not None and read["progress"] >= 100:
            goal.status = GoalStatus.ACHIEVED
            goal.achieved_at = now_utc()
            read.update(status=goal.status, achieved_at=goal.achieved_at)
            changed = True
        reads.append(read)
    if changed:
        db.commit()
    return reads


# ======================================================================= recommandations
def recommendations(db: Session, player: Player) -> list[dict]:
    """Recommandations a base de regles (jamais medicales ni programmes d'entrainement)."""
    today = date.today()
    moment = now_utc()
    recs = []

    def add(key, priority, title, message, rule, link=None):
        recs.append({"id": key, "priority": priority, "title": title, "message": message, "rule": rule, "link": link, "source": "rules"})

    entries = _wellness_entries(db, player, since=today - timedelta(days=13))
    if not any(e.entry_date == today for e in entries):
        add("wellness-today", "action", "Complétez votre questionnaire de bien-être",
            "Votre réponse du jour aide le staff à suivre votre récupération.", "Aucun questionnaire enregistré aujourd'hui",
            "/player/bien-etre")
    latest = entries[-1] if entries else None
    if latest and latest.entry_date >= today - timedelta(days=1):
        if latest.fatigue >= wellness.HIGH:
            add("fatigue-high", "attention", "Fatigue élevée déclarée",
                "Discutez de votre fatigue avec le préparateur physique avant les prochaines séances.",
                "Fatigue ≥ 4/5 lors de la dernière réponse", "/player/recuperation")
        if latest.soreness >= wellness.HIGH:
            add("soreness-high", "attention", "Douleurs musculaires importantes",
                "Signalez ces douleurs au staff médical : il est seul habilité à évaluer la situation.",
                "Douleurs ≥ 4/5 lors de la dernière réponse", "/player/recuperation")
    last7 = [e for e in entries if e.entry_date > today - timedelta(days=7)]
    sleep = wellness.average(last7, "sleep_hours")
    if sleep is not None and sleep < 7:
        add("sleep", "info", "Régularité du sommeil",
            f"Votre sommeil moyen est de {sleep} h sur 7 jours. Le staff peut vous accompagner sur ce point.",
            "Moyenne de sommeil < 7 h sur 7 jours", "/player/recuperation")

    sessions = _visible_sessions(db, player, date_from=today - timedelta(days=RPE_REPORT_WINDOW_DAYS), date_to=today + timedelta(days=2))
    reports = _reports(db, player, [s.id for s in sessions])
    pending = [s for s in sessions if can_report_rpe(s, next((a for a in s.attendance if a.player_id == player.id), None), moment)[0] and s.id not in reports]
    if pending:
        add("rpe-pending", "action", f"Renseignez votre RPE ({len(pending)} séance(s))",
            "Indiquez l'effort perçu de vos dernières séances pour calculer votre charge (sRPE).",
            f"Séance passée depuis moins de {RPE_REPORT_WINDOW_DAYS} jours sans RPE déclaré", "/player/entrainements")
    upcoming = [s for s in sessions if s.starts_at > moment and s.status == TrainingStatus.PLANNED]
    if upcoming:
        nxt = upcoming[0]
        add(f"training-{nxt.id}", "info", "Prochain entraînement",
            f"Séance le {nxt.starts_at:%d/%m à %H:%M} ({nxt.duration_min} min){' : ' + nxt.objective if nxt.objective else ''}.",
            "Séance planifiée dans les 48 heures", "/player/entrainements")
    if player.team_id:
        next_match = db.scalar(select(Match).where(
            Match.team_id == player.team_id, Match.status == MatchStatus.SCHEDULED, Match.archived_at.is_(None),
            Match.kickoff_at >= moment, Match.kickoff_at <= moment + timedelta(days=7),
        ).order_by(Match.kickoff_at).limit(1))
        if next_match:
            add(f"match-{next_match.id}", "info", "Match cette semaine",
                f"{'Domicile' if next_match.is_home else 'Extérieur'} contre {next_match.opponent} le {next_match.kickoff_at:%d/%m à %H:%M}.",
                "Match programmé dans les 7 jours", f"/player/matchs/{next_match.id}")
    load = training_load.load_summary(_load_items(db, player, since=today - timedelta(days=28)), today)
    if load["acwr_zone"] == "high":
        add("acwr-high", "attention", "Charge récente en forte hausse",
            "Échangez avec le préparateur physique sur la planification de vos prochaines séances.", "ACWR > 1,5", "/player/recuperation")
    for goal in refresh_goals(db, player):
        if goal["status"] == "active" and 0 <= goal["days_left"] <= 14:
            add(f"goal-{goal['id']}", "info", f"Objectif : {goal['title']}",
                f"Échéance dans {goal['days_left']} jour(s), progression {goal['progress'] if goal['progress'] is not None else '—'} %.",
                "Objectif actif dont l'échéance est dans 14 jours ou moins", "/player/objectifs")
    order = {"attention": 0, "action": 1, "info": 2}
    return sorted(recs, key=lambda r: order[r["priority"]])
