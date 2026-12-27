"""Indicateurs de vigilance charge / recuperation pour FootPerf (phase 9, integration en phase 12).

Ce module NE PREDIT PAS de blessure. Le prototype TACKLE (ml/injury/tackle.py) n'est pas valide
(9 episodes, variables absentes de FootPerf) : aucune probabilite n'est renvoyee. A la place, la fonction
calcule des indicateurs descriptifs, avec les memes regles que le backend (app/services/training_load.py et
app/services/wellness.py), clairement distincts d'une evaluation medicale :

- ACWR sRPE (7 j / moyenne hebdomadaire sur 28 j, au moins 3 seances chargees) et ses zones ;
- monotonie de Foster sur 7 jours ;
- score de bien-etre (5 a 25), z-score individuel sur 28 jours (au moins 7 reponses anterieures) ;
- fatigue ou douleurs declarees elevees, sommeil court ou de mauvaise qualite.

Aucun diagnostic, aucune decision medicale automatique, aucune recommandation de retour au jeu. Les
antecedents de blessure (donnees medicales confidentielles) ne sont pas utilises.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import mean, pstdev
from typing import Any

# Regles identiques au backend (training_load.py, wellness.py).
ACWR_MIN_SESSIONS = 3
MONOTONY_HIGH = 2.0  # Foster 1998
WELLNESS_Z_HISTORY = 7
WELLNESS_Z_ALERT = -1.0
WELLNESS_HIGH = 4
SHORT_SLEEP_HOURS = 6.0
MIN_HISTORY_DAYS = 21  # en dessous, l'ACWR repose sur moins de 3 semaines : signale

SESSION_FIELDS = {"date", "rpe", "minutes", "distance_km", "sprints"}
WELLNESS_FIELDS = {"entry_date", "sleep_hours", "sleep_quality", "fatigue", "stress", "mood", "soreness", "motivation"}
DISCLAIMER = ("Indicateurs de suivi de la charge et de la recuperation, sans valeur medicale : ils ne predisent pas "
              "de blessure et ne remplacent pas l'avis du staff medical.")
MODEL_STATUS = {"status": "not_validated", "probability": None,
                "reason": "Prototype TACKLE non valide : 9 episodes seulement, variables (zones de vitesse, frappes, "
                          "ACWR du fournisseur) absentes de FootPerf. Aucune probabilite de blessure n'est calculee."}


def _day(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _number(value: Any, low: float, high: float) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if low <= number <= high else None


def acwr_zone(value: float | None) -> tuple[str | None, str | None]:
    """Memes bornes que training_load.acwr_zone : < 0,8 ; <= 1,3 ; <= 1,5 ; au-dela."""
    if value is None:
        return None, None
    if value < 0.8:
        return "low", "sous-charge"
    if value <= 1.3:
        return "optimal", "zone habituelle"
    if value <= 1.5:
        return "watch", "vigilance"
    return "high", "hausse marquee"


def load_indicators(loads: list[tuple[date, float]], today: date) -> dict:
    """Meme calcul que training_load.load_summary (charge aigue, chronique, ACWR, monotonie)."""
    daily: dict[date, float] = defaultdict(float)
    for day, load in loads:
        daily[day] += load
    acute_days = [today - timedelta(days=i) for i in range(7)]
    chronic_start = today - timedelta(days=27)
    acute = sum(daily.get(d, 0) for d in acute_days)
    chronic_sessions = [load for day, load in loads if chronic_start <= day <= today]
    chronic = sum(chronic_sessions) / 4
    acwr = round(acute / chronic, 2) if chronic and len(chronic_sessions) >= ACWR_MIN_SESSIONS else None
    week = [daily.get(d, 0) for d in acute_days]
    deviation = pstdev(week)
    monotony = round(mean(week) / deviation, 2) if acute and deviation else None
    return {"acute_load": round(acute), "chronic_load": round(chronic) if chronic_sessions else None, "acwr": acwr,
            "monotony": monotony, "sessions_28d": len(chronic_sessions)}


def wellness_score(entry: dict) -> int:
    return int(entry["sleep_quality"] + entry["mood"] + (6 - entry["fatigue"]) + (6 - entry["stress"]) + (6 - entry["soreness"]))


def assess_load_vigilance(sessions: list[dict], wellness: list[dict], as_of: Any) -> dict:
    """Indicateurs de vigilance d'un joueur au jour ``as_of`` (donnees du jour incluses, jamais posterieures).

    sessions : seances effectuees (``date``, ``rpe`` 0-10, ``minutes``) ; sRPE = RPE x minutes.
    wellness : questionnaires (``entry_date`` et echelles 1-5 de ``WellnessEntry``).
    """
    today = _day(as_of)
    result: dict[str, Any] = {"kind": "vigilance_indicators", "medical": False, "as_of": today.isoformat(),
                              "model": dict(MODEL_STATUS), "disclaimer": DISCLAIMER, "indicators": [], "flags": [],
                              "missing": [], "invalid_inputs": [], "ignored_fields": [], "warnings": []}
    ignored = set()
    loads: list[tuple[date, float]] = []
    first_day = None
    for i, s in enumerate(sessions or []):
        ignored |= set(s) - SESSION_FIELDS
        try:
            day = _day(s["date"])
        except (KeyError, ValueError, TypeError):
            result["invalid_inputs"].append(f"seance {i} : date invalide")
            continue
        if day > today:
            continue  # aucune donnee posterieure
        rpe, minutes = _number(s.get("rpe"), 0, 10), _number(s.get("minutes"), 0, 300)
        if rpe is None or minutes is None:
            result["invalid_inputs"].append(f"seance du {day} : RPE ou minutes manquants ou hors bornes")
            continue
        loads.append((day, rpe * minutes))
        first_day = min(first_day or day, day)

    entries = []
    for i, w in enumerate(wellness or []):
        ignored |= set(w) - WELLNESS_FIELDS
        try:
            day = _day(w["entry_date"])
            values = {k: _number(w.get(k), 1, 5) for k in ("sleep_quality", "fatigue", "stress", "mood", "soreness")}
        except (KeyError, ValueError, TypeError):
            result["invalid_inputs"].append(f"questionnaire {i} : date invalide")
            continue
        if day > today:
            continue
        if any(v is None for v in values.values()):
            result["invalid_inputs"].append(f"questionnaire du {day} : echelle manquante ou hors 1-5")
            continue
        entries.append({"day": day, "sleep_hours": _number(w.get("sleep_hours"), 0, 14), **values})
    entries.sort(key=lambda e: e["day"])
    result["ignored_fields"] = sorted(ignored)
    if ignored:
        result["warnings"].append("Champs non utilises (non definis dans FootPerf ou non pertinents) : " + ", ".join(sorted(ignored)))

    if not loads and not entries:
        result.update(status="no_data", level=None, message="Aucune seance chargee ni questionnaire : aucun indicateur exploitable.")
        return result

    # ---- charge
    load = load_indicators(loads, today) if loads else None
    if load and load["acwr"] is not None:
        key, label = acwr_zone(load["acwr"])
        result["indicators"].append({"key": "acwr", "label": "ACWR (sRPE, 7 j / 28 j)", "value": load["acwr"], "zone": key,
                                     "zone_label": label, "rule": "< 0,8 sous-charge ; 0,8-1,3 habituelle ; 1,3-1,5 vigilance ; > 1,5 hausse marquee"})
        if key in ("watch", "high"):
            result["flags"].append({"key": "acwr", "severity": "attention" if key == "high" else "vigilance",
                                    "message": f"Charge recente en hausse (ACWR {load['acwr']})."})
        if first_day and (today - first_day).days < MIN_HISTORY_DAYS:
            result["warnings"].append("Historique de charge inferieur a 3 semaines : ACWR peu fiable.")
    else:
        result["missing"].append("acwr")
    if load and load["monotony"] is not None:
        result["indicators"].append({"key": "monotony", "label": "Monotonie (7 j)", "value": load["monotony"],
                                     "zone": "high" if load["monotony"] > MONOTONY_HIGH else "normal", "rule": "> 2 : charge peu variee (Foster)"})
        if load["monotony"] > MONOTONY_HIGH:
            result["flags"].append({"key": "monotony", "severity": "vigilance", "message": f"Charge peu variee (monotonie {load['monotony']})."})
    else:
        result["missing"].append("monotony")

    # ---- recuperation
    latest = entries[-1] if entries and entries[-1]["day"] == today else None
    if latest is None:
        result["missing"].append("wellness_today")
    else:
        score = wellness_score(latest)
        past = [wellness_score(e) for e in entries[:-1] if today - timedelta(days=28) <= e["day"] < today]
        z = None
        if len(past) >= WELLNESS_Z_HISTORY and pstdev(past) > 0:
            z = round((score - mean(past)) / pstdev(past), 2)
        result["indicators"].append({"key": "wellness_score", "label": "Score de bien-etre (5-25)", "value": score, "z": z,
                                     "rule": "z <= -1 : baisse inhabituelle (au moins 7 reponses sur 28 jours)"})
        if z is None:
            result["missing"].append("wellness_z")
        elif z <= WELLNESS_Z_ALERT:
            result["flags"].append({"key": "wellness_z", "severity": "vigilance", "message": f"Bien-etre inhabituellement bas (z = {z})."})
        for key, label in (("fatigue", "Fatigue"), ("soreness", "Douleurs musculaires")):
            if latest[key] >= WELLNESS_HIGH:
                result["flags"].append({"key": key, "severity": "vigilance", "message": f"{label} : valeur declaree elevee ({int(latest[key])}/5)."})
        if (latest["sleep_hours"] is not None and latest["sleep_hours"] < SHORT_SLEEP_HOURS) or latest["sleep_quality"] <= 2:
            result["flags"].append({"key": "sleep", "severity": "vigilance", "message": "Sommeil court ou de mauvaise qualite."})

    if load is None or load["acwr"] is None:
        result["status"] = "insufficient_history"
        result["message"] = "Historique de charge insuffisant (au moins 3 seances chargees sur 28 jours) : indicateurs partiels."
    else:
        result["status"] = "ok"
        result["message"] = "Indicateurs calcules."
    severities = [f["severity"] for f in result["flags"]]
    result["level"] = "attention" if "attention" in severities or severities.count("vigilance") >= 2 else (
        "vigilance" if severities else "normal")
    return result
