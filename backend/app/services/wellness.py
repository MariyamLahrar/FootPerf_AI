"""Regles du questionnaire de bien-etre (documentees, sans valeur de diagnostic medical).

Echelles (1 a 5), dans leur sens naturel pour le joueur :
- qualite du sommeil : 1 tres mauvaise -> 5 excellente
- fatigue            : 1 tres faible   -> 5 tres elevee
- stress             : 1 tres faible   -> 5 tres eleve
- humeur             : 1 tres mauvaise -> 5 excellente
- douleurs muscul.   : 1 aucune        -> 5 tres fortes
- motivation         : 1 tres faible   -> 5 tres elevee (suivie, hors score)

Score de bien-etre (cahier des charges : 5 a 25, plus eleve = meilleur etat) :
    score = qualite_sommeil + humeur + (6 - fatigue) + (6 - stress) + (6 - douleurs)

Zones : 20-25 « bon », 15-19 « vigilance », 5-14 « attention ».
z-score individuel : (score du jour - moyenne des 28 jours precedents) / ecart-type, calcule
seulement avec au moins 7 reponses anterieures ; z <= -1 signale une baisse inhabituelle.
"""
from collections.abc import Sequence
from datetime import date, timedelta
from statistics import mean, pstdev

from app.models.player_space import WellnessEntry

GOOD_MIN = 20
WATCH_MIN = 15
Z_MIN_HISTORY = 7
Z_ALERT = -1.0
HIGH = 4  # seuil « eleve » pour fatigue, stress et douleurs
SHORT_SLEEP_HOURS = 6.0

WELLNESS_RULES = [
    "Score = qualité du sommeil + humeur + (6 − fatigue) + (6 − stress) + (6 − douleurs), de 5 à 25.",
    "Zones : 20 à 25 bon état, 15 à 19 vigilance, 5 à 14 attention.",
    "Fatigue, stress ou douleurs à 4 ou 5 sur 5 : valeur déclarée élevée.",
    "Sommeil de moins de 6 h ou qualité à 1-2 sur 5 : récupération à surveiller.",
    "z-score : écart du score du jour par rapport à vos 28 derniers jours (au moins 7 réponses) ; z ≤ −1 = baisse inhabituelle.",
]


def wellness_score(entry: WellnessEntry) -> int:
    return entry.sleep_quality + entry.mood + (6 - entry.fatigue) + (6 - entry.stress) + (6 - entry.soreness)


def score_zone(score: float | None) -> str | None:
    if score is None:
        return None
    if score >= GOOD_MIN:
        return "good"
    if score >= WATCH_MIN:
        return "watch"
    return "alert"


def z_score(entry: WellnessEntry, history: Sequence[WellnessEntry]) -> float | None:
    """Ecart du score par rapport aux 28 jours precedant la reponse."""
    window_start = entry.entry_date - timedelta(days=28)
    previous = [wellness_score(e) for e in history if window_start <= e.entry_date < entry.entry_date]
    if len(previous) < Z_MIN_HISTORY:
        return None
    deviation = pstdev(previous)
    if deviation == 0:
        return 0.0
    return round((wellness_score(entry) - mean(previous)) / deviation, 2)


def entry_flags(entry: WellnessEntry) -> list[str]:
    """Valeurs declarees qui meritent l'attention (regles ci-dessus)."""
    flags = []
    if entry.fatigue >= HIGH:
        flags.append("fatigue")
    if entry.soreness >= HIGH:
        flags.append("soreness")
    if entry.stress >= HIGH:
        flags.append("stress")
    if entry.sleep_hours < SHORT_SLEEP_HOURS or entry.sleep_quality <= 2:
        flags.append("sleep")
    if entry.mood <= 2:
        flags.append("mood")
    return flags


def entry_read(entry: WellnessEntry, history: Sequence[WellnessEntry] = ()) -> dict:
    score = wellness_score(entry)
    return {
        "id": entry.id,
        "entry_date": entry.entry_date,
        "sleep_hours": entry.sleep_hours,
        "sleep_quality": entry.sleep_quality,
        "fatigue": entry.fatigue,
        "stress": entry.stress,
        "mood": entry.mood,
        "soreness": entry.soreness,
        "motivation": entry.motivation,
        "comment": entry.comment,
        "score": score,
        "zone": score_zone(score),
        "z_score": z_score(entry, history) if history else None,
        "flags": entry_flags(entry),
        "updated_at": entry.updated_at,
    }


def average(entries: Sequence[WellnessEntry], field: str) -> float | None:
    values = [wellness_score(e) if field == "score" else getattr(e, field) for e in entries]
    return round(mean(values), 1) if values else None


def streak(entries: Sequence[WellnessEntry], today: date) -> int:
    """Jours consecutifs completes jusqu'a aujourd'hui (ou hier si aujourd'hui manque)."""
    days = {e.entry_date for e in entries}
    cursor = today if today in days else today - timedelta(days=1)
    count = 0
    while cursor in days:
        count += 1
        cursor -= timedelta(days=1)
    return count
