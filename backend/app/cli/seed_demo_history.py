"""Historique de demonstration enrichi (etape 14) : saison fictive complete pour la base de TEST uniquement.

Usage (depuis backend/) :
    $env:FOOTPERF_ENV_FILE=".env.test"; ..\\.venv\\Scripts\\python.exe -m app.cli.seed_demo_history

Refuse de s'executer si l'environnement n'est pas ``test`` ou si la base ne se termine pas par ``_test`` :
la base principale ``footperf_ai`` n'est jamais enrichie par ce script (CLAUDE.md).

Ajouts uniquement (aucune modification ni suppression), idempotents (marqueur dans ``Match.notes``) :
- matchs joues depuis le 1er juillet (samedi pour les Seniors, dimanche pour les U19), adversaires
  « (fictif) », sans chevaucher les matchs deja presents ;
- statistiques individuelles avec des profils contrastes et reproductibles (graine fixe) : progression,
  baisse, regularite, irregularite, createur, finisseur ; plusieurs joueurs depassent 10 matchs et 900 minutes ;
- seances mardi et jeudi avec presences, RPE officiel et donnees GPS ;
- questionnaires manquants jusqu'a aujourd'hui, dont deux situations de vigilance (douleurs ou fatigue elevees).

Toutes les donnees sont fictives (``is_demo``) : elles illustrent les fonctionnalites et ne servent a aucune
evaluation scientifique des modeles.
"""
from __future__ import annotations

import random
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.player_space import WellnessEntry
from app.models.sport import (AttendanceStatus, Intensity, Match, MatchPlayerStat, MatchStatus, Player, Position, RecordStatus, Team,
                              TrainingAttendance, TrainingSession, TrainingStatus, TrainingType)

SEED = 1414
MARKER = "[Démo] historique de saison (étape 14)"
SEASON = "2026-2027"
OPPONENTS = ["AS Atlas (fictif)", "Olympique Rif (fictif)", "US Océan (fictif)", "Racing Oasis (fictif)", "Stade Sahara (fictif)",
             "FC Médina (fictif)", "Étoile du Sud (fictif)", "CS Littoral (fictif)", "AS Cèdres (fictif)", "Union Plaine (fictif)"]
GROUP = {Position.GK: "GK", Position.CB: "DF", Position.LB: "DF", Position.RB: "DF", Position.DM: "MD", Position.CM: "MD",
         Position.AM: "MD", Position.LW: "FW", Position.RW: "FW", Position.ST: "FW"}
SLOTS = {"GK": 1, "DF": 4, "MD": 3, "FW": 3}
# profils contrastes, attribues de facon deterministe par rang (numero de maillot)
TRENDS = ["progression", "baisse", "regulier", "irregulier", "createur", "finisseur", "stable"]


class NotATestDatabase(SystemExit):
    pass


def _guard() -> None:
    settings = get_settings()
    name = settings.database_url.rsplit("/", 1)[-1].split("?")[0]
    if settings.environment != "test" or not name.endswith("_test"):
        raise NotATestDatabase(f"Refus : environnement « {settings.environment} », base « {name} ». Ce script n'enrichit que la base de test "
                               "(FOOTPERF_ENV_FILE=.env.test).")


def _profile_factor(trend: str, t: float, rng: random.Random) -> float:
    """Multiplicateur de performance au moment t (0 = debut de saison, 1 = aujourd'hui)."""
    base = {"progression": 0.8 + 0.45 * t, "baisse": 1.2 - 0.45 * t}.get(trend, 1.0)
    noise = {"regulier": 0.03, "irregulier": 0.3}.get(trend, 0.12)
    return max(0.4, base + rng.gauss(0, noise))


def _stat(match: Match, player: Player, minutes: int, starter: bool, trend: str, t: float, rng: random.Random) -> MatchPlayerStat:
    g = GROUP.get(player.primary_position, "MD")
    f = _profile_factor(trend, t, rng) * minutes / 90
    shots_rate = {"GK": 0, "DF": 0.5, "MD": 1.4, "FW": 2.8}[g] * (1.5 if trend == "finisseur" else 1)
    shots = max(0, round(rng.gauss(shots_rate * f, 0.8))) if g != "GK" else 0
    on_target = min(shots, max(0, round(shots * rng.uniform(0.3, 0.6))))
    goals = min(on_target, sum(1 for _ in range(on_target) if rng.random() < (0.38 if trend == "finisseur" else 0.28)))
    passes = max(0, round(rng.gauss({"GK": 28, "DF": 45, "MD": 55, "FW": 25}[g] * minutes / 90, 5)))
    accuracy = min(0.95, max(0.55, {"GK": 0.72, "DF": 0.83, "MD": 0.85, "FW": 0.74}[g] * (0.94 + 0.08 * _profile_factor(trend, t, rng))))
    xa = round(max(0.0, rng.gauss({"GK": 0, "DF": 0.05, "MD": 0.15, "FW": 0.12}[g] * f * (2.2 if trend == "createur" else 1), 0.05)), 2)
    assists = 1 if rng.random() < min(0.8, xa * 1.4) else 0
    dribbles = max(0, round(rng.gauss({"GK": 0, "DF": 0.8, "MD": 2.0, "FW": 3.5}[g] * f, 0.8)))
    duels = max(0, round(rng.gauss({"GK": 2, "DF": 11, "MD": 9, "FW": 8}[g] * minutes / 90, 2)))
    return MatchPlayerStat(
        match_id=match.id, player_id=player.id, is_starter=starter, position=player.primary_position, minutes=minutes,
        goals=goals, assists=assists, shots=shots, shots_on_target=on_target, passes_attempted=passes,
        passes_completed=round(passes * accuracy), dribbles_attempted=dribbles,
        dribbles_completed=min(dribbles, round(dribbles * rng.uniform(0.4, 0.75))), duels=duels,
        duels_won=min(duels, round(duels * min(0.8, max(0.3, rng.gauss(0.52 * min(1.3, _profile_factor(trend, t, rng)), 0.06))))),
        tackles=max(0, round(rng.gauss({"GK": 0, "DF": 2.6, "MD": 1.8, "FW": 0.6}[g] * minutes / 90, 0.8))),
        interceptions=max(0, round(rng.gauss({"GK": 0.3, "DF": 1.9, "MD": 1.2, "FW": 0.3}[g] * minutes / 90, 0.6))),
        fouls=max(0, round(rng.gauss(1.0 * minutes / 90, 0.7))), yellow_cards=1 if rng.random() < 0.07 else 0, red_cards=0,
        xg=round(max(0.0, shots * rng.uniform(0.07, 0.16)), 2) if g != "GK" else 0.0, xa=xa,
    )


def _lineup(roster: list[Player], rng: random.Random, rotation: int) -> tuple[list[Player], list[Player]]:
    by_group: dict[str, list[Player]] = {k: [] for k in SLOTS}
    for p in roster:
        by_group[GROUP.get(p.primary_position, "MD")].append(p)
    starters, bench = [], []
    for g, n in SLOTS.items():
        group = by_group[g]
        if len(group) > n and rotation % 3 == 2:  # rotation : un remplacant habituel debute un match sur trois
            group = group[1:] + group[:1]
        starters += group[:n]
        bench += group[n:]
    rng.shuffle(bench)
    return starters, bench[:3]


def _ensure_load_spike(db, today: date) -> int:
    """Situation de vigilance de demonstration : charge des 7 derniers jours nettement superieure a
    l'habitude pour le 4e joueur de chaque equipe. Ne modifie que les seances creees par ce script."""
    changed = 0
    for team in db.scalars(select(Team).where(Team.is_demo.is_(True))):
        roster = sorted(db.scalars(select(Player).where(Player.team_id == team.id, Player.status == RecordStatus.ACTIVE)),
                        key=lambda p: (p.jersey_number or 99))
        if len(roster) <= 3:
            continue
        spike = roster[3]
        sessions = db.scalars(select(TrainingSession).where(TrainingSession.team_id == team.id,
                                                            TrainingSession.objective == f"{MARKER} séance",
                                                            TrainingSession.starts_at >= datetime.combine(today - timedelta(days=27), time(0), tzinfo=UTC)))
        for session in sessions:
            recent = (today - session.starts_at.date()).days <= 6
            for a in session.attendance:
                if a.player_id == spike.id and a.status == AttendanceStatus.PRESENT:
                    target = (10, 120) if recent else (4, 60)
                    if (a.rpe, a.minutes) != target:
                        a.rpe, a.minutes = target
                        changed += 1
    return changed


def seed() -> str:
    _guard()
    rng = random.Random(SEED)
    today = date.today()
    start = date(today.year if today.month >= 7 else today.year - 1, 7, 1)
    added = {"matches": 0, "stats": 0, "sessions": 0, "attendances": 0, "wellness": 0}
    with SessionLocal() as db:
        if db.scalar(select(Match.id).where(Match.notes == MARKER).limit(1)):
            changed = _ensure_load_spike(db, today)
            db.commit()
            return f"Historique de démonstration déjà présent ; situation de charge élevée vérifiée ({changed} présence(s) ajustée(s))."
        teams = list(db.scalars(select(Team).where(Team.is_demo.is_(True)).order_by(Team.name)))
        if not teams:
            return "Aucune équipe de démonstration : lancez d'abord app.cli.seed_demo_data sur la base de test."
        for team in teams:
            roster = sorted(db.scalars(select(Player).where(Player.team_id == team.id, Player.status == RecordStatus.ACTIVE)),
                            key=lambda p: (p.jersey_number or 99))
            trends = {p.id: TRENDS[i % len(TRENDS)] for i, p in enumerate(roster)}
            existing = {m.kickoff_at.date() for m in db.scalars(select(Match).where(Match.team_id == team.id))}
            weekday = 5 if "Seniors" in team.name else 6  # samedi / dimanche
            day, index = start, 0
            while day.weekday() != weekday:
                day += timedelta(days=1)
            season_days = (today - start).days or 1
            while day < today - timedelta(days=1):
                if not any(abs((day - d).days) <= 2 for d in existing):
                    t = (day - start).days / season_days
                    kickoff = datetime.combine(day, time(15 if weekday == 5 else 13, 0), tzinfo=UTC)
                    match = Match(team_id=team.id, opponent=OPPONENTS[index % len(OPPONENTS)], kickoff_at=kickoff, season=SEASON,
                                  competition=team.competition or "Championnat (fictif)", is_home=index % 2 == 0, status=MatchStatus.PLAYED,
                                  formation="4-3-3", notes=MARKER, is_demo=True)
                    db.add(match)
                    db.flush()
                    starters, subs = _lineup(roster, rng, index)
                    stats = []
                    for p in starters:
                        minutes = 90 if rng.random() < 0.8 else rng.choice([60, 70, 75])
                        stats.append(_stat(match, p, minutes, True, trends[p.id], t, rng))
                    for p in subs:
                        stats.append(_stat(match, p, rng.choice([15, 20, 25, 30]), False, trends[p.id], t, rng))
                    db.add_all(stats)
                    match.goals_for = sum(s.goals for s in stats)
                    match.goals_against = max(0, round(rng.gauss(1.2, 0.9)))
                    added["matches"] += 1
                    added["stats"] += len(stats)
                    index += 1
                day += timedelta(days=7)
            # seances mardi / jeudi, uniquement les jours sans seance de l'equipe
            session_days = {s.starts_at.date() for s in db.scalars(select(TrainingSession).where(TrainingSession.team_id == team.id))}
            day = start
            while day < today:
                if day.weekday() in (1, 3) and day not in session_days:
                    session = TrainingSession(team_id=team.id, starts_at=datetime.combine(day, time(17, 30), tzinfo=UTC), duration_min=75,
                                              type=TrainingType.TECHNICAL if day.weekday() == 1 else TrainingType.PHYSICAL,
                                              intensity=Intensity.MEDIUM if day.weekday() == 1 else Intensity.HIGH,
                                              objective=f"{MARKER} séance", status=TrainingStatus.COMPLETED, is_demo=True)
                    db.add(session)
                    db.flush()
                    for p in roster:
                        if rng.random() < 0.06:
                            session.attendance.append(TrainingAttendance(player_id=p.id, status=AttendanceStatus.ABSENT))
                            continue
                        gk = GROUP.get(p.primary_position) == "GK"
                        rpe = min(10, max(2, round(rng.gauss(5.5 if day.weekday() == 1 else 7, 1))))
                        minutes = 75
                        session.attendance.append(TrainingAttendance(
                            player_id=p.id, status=AttendanceStatus.PRESENT, minutes=minutes, rpe=rpe,
                            distance_km=round(rng.uniform(3.2, 4.4) if gk else rng.uniform(5.0, 7.4), 2),
                            max_speed_kmh=round(rng.uniform(23, 27) if gk else rng.uniform(27, 33.5), 1),
                            sprints=rng.randint(1, 5) if gk else rng.randint(8, 26), accelerations=rng.randint(10, 40),
                            avg_heart_rate=rng.randint(132, 158), max_heart_rate=rng.randint(176, 196)))
                        added["attendances"] += 1
                    added["sessions"] += 1
                day += timedelta(days=1)
            # questionnaires manquants jusqu'a aujourd'hui ; deux situations de vigilance aujourd'hui
            for i, p in enumerate(roster):
                have = set(db.scalars(select(WellnessEntry.entry_date).where(WellnessEntry.player_id == p.id,
                                                                             WellnessEntry.entry_date >= today - timedelta(days=13))))
                for back in range(13, -1, -1):
                    d = today - timedelta(days=back)
                    if d in have or rng.random() < 0.1:
                        continue
                    sore = 4 if (i == 1 and back <= 1) else rng.choice([1, 2, 2, 3])
                    fatigue = 5 if (i == 2 and back == 0) else rng.choice([2, 2, 3])
                    db.add(WellnessEntry(player_id=p.id, entry_date=d, sleep_hours=round(rng.uniform(6.5, 8.8), 1) if not (i == 2 and back == 0) else 5.0,
                                         sleep_quality=rng.choice([3, 4, 4, 5]), fatigue=fatigue, stress=rng.choice([1, 2, 2, 3]),
                                         mood=rng.choice([3, 4, 4, 5]), soreness=sore, motivation=rng.choice([3, 4, 5]), is_demo=True))
                    added["wellness"] += 1
        db.flush()
        added["load_spike"] = _ensure_load_spike(db, today)  # charge recente elevee (situation de vigilance)
        db.commit()
    return f"Historique de démonstration ajouté (base de test) : {added}"


def main() -> int:
    print(seed())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
