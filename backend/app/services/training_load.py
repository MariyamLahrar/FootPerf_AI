"""Charge d'entrainement (indicateurs de suivi, pas de prediction de blessure).

- sRPE d'une seance = RPE x minutes (minutes effectuees si saisies, sinon duree de la seance).
  Le RPE officiel (staff) est prioritaire ; a defaut, le RPE declare par le joueur est utilise.
- Charge aigue = somme des 7 derniers jours ; charge chronique = moyenne hebdomadaire des
  28 derniers jours (somme / 4).
- ACWR = charge aigue / charge chronique, calcule seulement avec au moins 3 seances
  chargees sur 28 jours.
- Monotonie = moyenne / ecart-type des charges journalieres sur 7 jours ; contrainte = charge
  hebdomadaire x monotonie.

Zones ACWR (references courantes de la litterature, indicatives) : < 0,8 sous-charge,
0,8 a 1,3 zone habituelle, 1,3 a 1,5 vigilance, > 1,5 hausse marquee.
"""
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, pstdev

ACWR_MIN_SESSIONS = 3

LOAD_RULES = [
    "sRPE = RPE × minutes de la séance (RPE officiel du staff, sinon votre RPE déclaré).",
    "Charge aiguë = total des 7 derniers jours ; charge chronique = moyenne hebdomadaire sur 28 jours.",
    "ACWR = aiguë / chronique (au moins 3 séances chargées sur 28 jours).",
    "Zones ACWR indicatives : < 0,8 sous-charge ; 0,8-1,3 habituelle ; 1,3-1,5 vigilance ; > 1,5 hausse marquée.",
    "Ces indicateurs décrivent la charge : ils ne prédisent pas de blessure.",
]


def acwr_zone(value: float | None) -> str | None:
    if value is None:
        return None
    if value < 0.8:
        return "low"
    if value <= 1.3:
        return "optimal"
    if value <= 1.5:
        return "watch"
    return "high"


def daily_loads(items: list[tuple[date, float]]) -> dict[date, float]:
    loads: dict[date, float] = defaultdict(float)
    for day, load in items:
        loads[day] += load
    return loads


def load_summary(items: list[tuple[date, float]], today: date) -> dict:
    """``items`` : (jour, sRPE) des seances chargees du joueur."""
    loads = daily_loads(items)
    acute_days = [today - timedelta(days=i) for i in range(7)]
    chronic_start = today - timedelta(days=27)
    acute = sum(loads.get(day, 0) for day in acute_days)
    chronic_sessions = [load for day, load in items if chronic_start <= day <= today]
    chronic = sum(chronic_sessions) / 4
    acwr = round(acute / chronic, 2) if chronic and len(chronic_sessions) >= ACWR_MIN_SESSIONS else None
    week = [loads.get(day, 0) for day in acute_days]
    deviation = pstdev(week)
    monotony = round(mean(week) / deviation, 2) if acute and deviation else None
    return {
        "acute_load": round(acute),
        "chronic_load": round(chronic) if chronic_sessions else None,
        "acwr": acwr,
        "acwr_zone": acwr_zone(acwr),
        "monotony": monotony,
        "strain": round(acute * monotony) if monotony is not None else None,
        "sessions_28d": len(chronic_sessions),
    }


def weekly_series(items: list[tuple[date, float]], today: date, weeks: int = 8) -> list[dict]:
    """Charge totale par semaine (lundi), des ``weeks`` dernieres semaines."""
    monday = today - timedelta(days=today.weekday())
    starts = [monday - timedelta(weeks=i) for i in range(weeks - 1, -1, -1)]
    totals = {start: 0.0 for start in starts}
    counts = {start: 0 for start in starts}
    for day, load in items:
        start = day - timedelta(days=day.weekday())
        if start in totals:
            totals[start] += load
            counts[start] += 1
    return [{"week": start, "load": round(totals[start]), "sessions": counts[start]} for start in starts]
