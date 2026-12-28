"""Extraction des donnees FootPerf pour les modules IA (lecture seule, aucune ecriture).

Chaque fonction lit uniquement les tables SQLAlchemy existantes et s'arrete a la date de calcul :
aucune donnee future n'est transmise aux modeles. Les champs renvoyes sont exactement ceux attendus
par les fonctions ``ml.*`` (verifies par les tests).
"""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.player_space import PlayerRpeReport, WellnessEntry
from app.models.sport import Match, MatchPlayerStat, MatchStatus, Player, TrainingStatus
from app.services.player_space import PRESENT, _visible_sessions

MATCH_FIELDS = ("minutes", "goals", "assists", "shots", "passes_attempted", "passes_completed", "dribbles_attempted",
                "fouls", "yellow_cards", "red_cards", "is_starter")
WELLNESS_FIELDS = ("sleep_hours", "sleep_quality", "fatigue", "stress", "mood", "soreness")
PROFILE_PERIOD_DAYS = 365
TEAM_FORM_MATCHES = 5


def end_of_day(day: date) -> datetime:
    return datetime.combine(day, time.max, tzinfo=UTC)


def naive_utc(moment: datetime) -> datetime:
    """Les fonctions ``ml.*`` comparent des dates sans fuseau : tout est ramene en UTC sans fuseau."""
    return moment.astimezone(UTC).replace(tzinfo=None) if moment.tzinfo else moment


def player_info(player: Player) -> dict:
    return {"position": player.primary_position.value if player.primary_position else None,
            "birth_date": player.birth_date, "height_cm": player.height_cm, "weight_kg": player.weight_kg}


def match_history(db: Session, player: Player, before: datetime, since: datetime | None = None) -> list[dict]:
    """Matchs joues par le joueur strictement avant ``before`` (statistiques de MatchPlayerStat)."""
    statement = (
        select(MatchPlayerStat)
        .join(Match)
        .options(selectinload(MatchPlayerStat.match))
        .where(MatchPlayerStat.player_id == player.id, Match.status == MatchStatus.PLAYED,
               Match.archived_at.is_(None), Match.kickoff_at < before)
        .order_by(Match.kickoff_at)
    )
    if since is not None:
        statement = statement.where(Match.kickoff_at >= since)
    return [{"date": naive_utc(stat.match.kickoff_at), **{f: getattr(stat, f) for f in MATCH_FIELDS}} for stat in db.scalars(statement)]


def next_match(db: Session, player: Player, moment: datetime) -> Match | None:
    if player.team_id is None:
        return None
    return db.scalar(select(Match).where(
        Match.team_id == player.team_id, Match.status == MatchStatus.SCHEDULED, Match.archived_at.is_(None),
        Match.kickoff_at >= moment,
    ).order_by(Match.kickoff_at).limit(1))


def team_form(db: Session, team_id, before: datetime) -> tuple[float | None, int]:
    """Points moyens (3 / 1 / 0) sur les 5 derniers matchs joues avant ``before`` ; None si aucun score."""
    matches = list(db.scalars(select(Match).where(
        Match.team_id == team_id, Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None),
        Match.kickoff_at < before, Match.goals_for.is_not(None), Match.goals_against.is_not(None),
    ).order_by(Match.kickoff_at.desc()).limit(TEAM_FORM_MATCHES)))
    if not matches:
        return None, 0
    points = [3 if m.goals_for > m.goals_against else 1 if m.goals_for == m.goals_against else 0 for m in matches]
    return round(sum(points) / len(points), 3), len(points)


def session_records(db: Session, player: Player, until: date, days: int = 60) -> list[dict]:
    """Seances effectuees : ``date``, ``rpe``, ``minutes`` (RPE officiel prioritaire, sinon RPE declare).

    Meme regle que ``player_space.session_load`` (sRPE = RPE x minutes), mais RPE et minutes restent
    separes, comme l'attendent ``assess_load_vigilance`` et ``detect_fatigue_anomaly``.
    """
    sessions = [s for s in _visible_sessions(db, player, date_from=until - timedelta(days=days), date_to=until)
                if s.starts_at.date() <= until]
    reports = {r.session_id: r for r in db.scalars(select(PlayerRpeReport).where(
        PlayerRpeReport.player_id == player.id, PlayerRpeReport.session_id.in_([s.id for s in sessions])))} if sessions else {}
    records = []
    for session in sessions:
        attendance = next((a for a in session.attendance if a.player_id == player.id), None)
        if attendance is not None and attendance.status not in PRESENT:
            continue
        if attendance is not None and attendance.srpe is not None:
            minutes = attendance.minutes if attendance.minutes is not None else session.duration_min
            records.append({"date": session.starts_at.date(), "rpe": attendance.rpe, "minutes": minutes})
            continue
        report = reports.get(session.id)
        if report is not None and session.status != TrainingStatus.CANCELLED:
            minutes = attendance.minutes if attendance is not None and attendance.minutes is not None else session.duration_min
            records.append({"date": session.starts_at.date(), "rpe": report.rpe, "minutes": minutes})
    return records


def wellness_records(db: Session, player: Player, until: date, days: int = 60) -> list[dict]:
    """Questionnaires ``WellnessEntry`` (echelles numeriques uniquement : ni commentaire ni motivation)."""
    entries = db.scalars(select(WellnessEntry).where(
        WellnessEntry.player_id == player.id, WellnessEntry.entry_date >= until - timedelta(days=days),
        WellnessEntry.entry_date <= until).order_by(WellnessEntry.entry_date))
    return [{"entry_date": e.entry_date, **{f: getattr(e, f) for f in WELLNESS_FIELDS}} for e in entries]
