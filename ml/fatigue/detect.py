"""Detection d'ecarts inhabituels de recuperation et de charge pour FootPerf (phase 11, integration phase 12).

Methode retenue (voir docs/ml/ml4-detection-fatigue.md) : pour chaque variable, ecart robuste a la
reference **individuelle passee** (mediane et MAD des 28 jours precedents, au moins 7 reponses) ;
score = norme euclidienne des ecarts ; seuils = quantiles 95 % et 99 % des scores SoccerMon 2020.
Aucun modele entraine sur les echelles SoccerMon n'est transfere : seuls des ecarts sans unite le sont.

Ce resultat signale un **ecart statistique a l'habitude du joueur**, pas un etat de fatigue
physiologique : aucun diagnostic, aucune probabilite de blessure, aucune decision de retour au jeu.

Entrees (champs FootPerf) :
- ``sessions`` : seances effectuees, ``date``, ``rpe`` (0-10), ``minutes`` ; sRPE = RPE x minutes
  (TrainingAttendance.rpe / PlayerRpeReport.rpe et minutes effectuees, comme training_load) ;
- ``wellness`` : questionnaires WellnessEntry (``entry_date``, ``sleep_hours``, ``sleep_quality``,
  ``fatigue``, ``stress``, ``mood``, ``soreness``) ;
- ``scale`` : ``"footperf"`` (echelles 1-5 au sens documente dans app/services/wellness.py) ou
  ``"unknown"`` (echelles au sens non documente, par exemple SoccerMon : ecarts non interpretes).
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

import numpy as np

from ml.fatigue.features import FLOORS, MIN_HISTORY, MIN_LOAD_HISTORY, WINDOW_DAYS, robust_z
from ml.injury.vigilance import MONOTONY_HIGH, _day, acwr_zone, load_indicators, wellness_score

# Seuils appris sur SoccerMon 2020 (ml/reports/fatigue/detector_config.json, verifies par les tests).
THRESHOLD_UNUSUAL = 5.07   # p95 de la norme des ecarts
THRESHOLD_MARKED = 6.66    # p99
CONTRIBUTING_Z = 2.0
MIN_RECOVERY_VARS = 4      # ecarts de recuperation calculables minimaux (sur 6)
INCOMPATIBLE_SHARE = 0.2   # part de questionnaires hors echelle FootPerf au-dela de laquelle on refuse
METHOD_VERSION = "fatigue-anomaly-1.0.0"

# variable FootPerf -> (variable SoccerMon du calibrage, libelle, sens defavorable sur l'echelle FootPerf)
RECOVERY = {
    "fatigue": ("fatigue", "Fatigue", +1),
    "mood": ("mood", "Humeur", -1),
    "sleep_hours": ("sleep_duration_h", "Duree de sommeil", -1),
    "sleep_quality": ("sleep_quality", "Qualite du sommeil", -1),
    "soreness": ("soreness", "Douleurs musculaires", +1),
    "stress": ("stress", "Stress", +1),
}
FOOTPERF_RANGES = {"sleep_hours": (0, 14), **{k: (1, 5) for k in ("fatigue", "mood", "sleep_quality", "soreness", "stress")}}
DISCLAIMER = ("Ecart statistique par rapport aux habitudes du joueur, sans valeur medicale : ce n'est ni un diagnostic "
              "de fatigue, ni une probabilite de blessure, ni une decision de retour au jeu. A interpreter par le staff.")


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _describe(key: str, z: float, sign: int | None) -> str:
    label = RECOVERY[key][1] if key in RECOVERY else "Charge de la veille (sRPE)"
    if abs(z) < CONTRIBUTING_Z:
        return f"{label} : proche de l'habitude (z = {z:+.1f})."
    if sign is None:
        return f"{label} : ecart inhabituel (z = {z:+.1f}), sens non interprete (echelle non documentee)."
    higher = "plus eleve" if z > 0 else "plus bas"
    tone = "" if key == "load" else (" (defavorable)" if z * sign > 0 else " (favorable)")
    return f"{label} : {higher} que d'habitude (z = {z:+.1f}){tone}."


def detect_fatigue_anomaly(sessions: list[dict], wellness: list[dict], as_of: Any, scale: str = "footperf") -> dict:
    """Ecarts inhabituels du joueur au jour ``as_of`` (questionnaire de ce jour ; charge jusqu'a la veille).

    Les donnees posterieures a ``as_of`` sont toujours exclues.
    """
    if scale not in ("footperf", "unknown"):
        raise ValueError("scale doit valoir 'footperf' ou 'unknown'")
    today = _day(as_of)
    yesterday = today - timedelta(days=1)
    res: dict[str, Any] = {
        "kind": "fatigue_anomaly", "method": METHOD_VERSION, "medical": False, "probability": None,
        "as_of": today.isoformat(), "scale": scale, "status": None, "level": None, "score": None,
        "thresholds": {"unusual": THRESHOLD_UNUSUAL, "marked": THRESHOLD_MARKED}, "factors": [], "load_context": {},
        "missing": [], "invalid_inputs": [], "warnings": [], "disclaimer": DISCLAIMER,
    }

    # ---- seances (aucune donnee posterieure ; la seance du jour n'entre pas : questionnaire du matin)
    daily: dict[date, float] = defaultdict(float)
    future = 0
    for i, s in enumerate(sessions or []):
        try:
            day = _day(s["date"])
        except (KeyError, TypeError, ValueError):
            res["invalid_inputs"].append(f"seance {i} : date invalide")
            continue
        if day >= today:
            future += day > today
            continue
        rpe, minutes = _finite(s.get("rpe")), _finite(s.get("minutes"))
        if rpe is None or minutes is None or not (0 <= rpe <= 10) or not (0 <= minutes <= 300):
            res["invalid_inputs"].append(f"seance du {day} : RPE ou minutes manquants ou aberrants (ignoree)")
            continue
        daily[day] += rpe * minutes

    # ---- questionnaires
    entries: dict[date, dict] = {}
    out_of_scale = 0
    for i, w in enumerate(wellness or []):
        try:
            day = _day(w["entry_date"])
        except (KeyError, TypeError, ValueError):
            res["invalid_inputs"].append(f"questionnaire {i} : date invalide")
            continue
        if day > today:
            future += 1
            continue
        values, bad = {}, False
        for key in RECOVERY:
            v = _finite(w.get(key))
            if v is not None and scale == "footperf":
                low, high = FOOTPERF_RANGES[key]
                if not (low <= v <= high):
                    bad, v = True, None
            values[key] = v
        if bad:
            out_of_scale += 1
            res["invalid_inputs"].append(f"questionnaire du {day} : valeur hors de l'echelle FootPerf (ignoree)")
        if day in entries:
            res["warnings"].append(f"Plusieurs questionnaires le {day} : le dernier est utilise.")
        entries[day] = values
    if future:
        res["warnings"].append(f"{future} donnee(s) posterieure(s) au {today} exclue(s) du calcul.")
    n_entries = len(entries) + 0
    if scale == "footperf" and n_entries and out_of_scale / n_entries > INCOMPATIBLE_SHARE:
        res.update(status="incompatible_scale", message=(
            f"{out_of_scale} questionnaire(s) sur {n_entries} hors des echelles FootPerf (1-5, sommeil 0-14 h) : "
            "donnees probablement issues d'une autre echelle. Relancer avec scale='unknown' pour des ecarts non interpretes."))
        return res

    # ---- contexte de charge (regles identiques au backend, reutilisees de la phase 9)
    loads = sorted(daily.items())
    if loads:
        ind = load_indicators(loads, yesterday)
        zone, zone_label = acwr_zone(ind["acwr"])
        res["load_context"] = {**ind, "acwr_zone": zone, "acwr_zone_label": zone_label,
                               "monotony_high": ind["monotony"] is not None and ind["monotony"] > MONOTONY_HIGH,
                               "computed_until": yesterday.isoformat()}
        last = max(d for d, _ in loads)
        res["load_context"]["days_since_last_session"] = (today - last).days
        if (today - last).days > 7:
            res["warnings"].append("Aucune seance depuis plus de 7 jours : l'absence d'entrainement n'est pas traitee comme une anomalie.")
    else:
        res["missing"].append("sessions")

    # ---- ecarts individuels
    current = entries.get(today)
    if current is None:
        res["missing"].append("wellness_today")
    zs: dict[str, float] = {}
    references: dict[str, tuple[float, float]] = {}
    if current is not None:
        window_start = today - timedelta(days=WINDOW_DAYS)
        past = [v for d, v in entries.items() if window_start <= d < today]
        for key, (sm_name, _, _) in RECOVERY.items():
            if current[key] is None:
                res["missing"].append(key)
                continue
            r = robust_z(current[key], [p[key] for p in past if p[key] is not None], FLOORS[sm_name], MIN_HISTORY)
            if r is None:
                res["missing"].append(f"{key}_history")
                continue
            zs[key], references[key] = r[0], (r[1], r[2])
    # charge de la veille face aux jours d'entrainement precedents (log sRPE)
    if daily.get(yesterday, 0) > 0:
        past_days = [math.log1p(l) for d, l in loads if yesterday - timedelta(days=WINDOW_DAYS) <= d < yesterday and l > 0]
        r = robust_z(math.log1p(daily[yesterday]), past_days, FLOORS["load"], MIN_LOAD_HISTORY)
        if r is None:
            res["missing"].append("load_history")
        else:
            zs["load"], references["load"] = r[0], (math.expm1(r[1]), r[2])
    else:
        zs["load"], references["load"] = 0.0, (0.0, FLOORS["load"])  # pas de seance la veille : pas d'ecart de charge

    n_recovery = sum(k in zs for k in RECOVERY)
    if current is None:
        res.update(status="no_wellness_today", message="Pas de questionnaire ce jour : écarts de récupération non calculés.")
        return res
    if n_recovery < MIN_RECOVERY_VARS:
        res.update(status="insufficient_history", message=(
            f"Historique individuel insuffisant (au moins {MIN_HISTORY} reponses sur {WINDOW_DAYS} jours pour "
            f"{MIN_RECOVERY_VARS} variables) : aucun ecart calcule."))
        return res
    if "load_history" in res["missing"]:
        res["warnings"].append("Historique de charge insuffisant : la charge de la veille n'entre pas dans le score.")
    if n_recovery < len(RECOVERY):
        res["warnings"].append("Score calcule sans certaines variables : il est moins comparable aux seuils.")

    score = float(np.sqrt(sum(z * z for z in zs.values())))
    total = sum(z * z for z in zs.values()) or 1.0
    for key, z in sorted(zs.items(), key=lambda kv: -abs(kv[1])):
        sign = None if scale == "unknown" else (RECOVERY[key][2] if key in RECOVERY else 0)
        value = daily.get(yesterday, 0.0) if key == "load" else current[key]
        res["factors"].append({
            "variable": key, "value": round(value, 2), "reference_median": round(references[key][0], 2),
            "z": round(z, 2), "contribution": round(z * z / total, 3), "contributing": abs(z) >= CONTRIBUTING_Z,
            "direction": None if sign is None or key == "load" else ("defavorable" if z * sign > 0 else "favorable" if z else "neutre"),
            "explanation": _describe(key, z, sign),
        })
    res["score"] = round(score, 2)
    if scale == "footperf" and current and all(current[k] is not None for k in ("sleep_quality", "mood", "fatigue", "stress", "soreness")):
        res["wellness_score"] = wellness_score(current)  # meme formule que le backend (5-25)

    contributing = [f for f in res["factors"] if f["contributing"]]
    if score >= THRESHOLD_UNUSUAL:
        level = "ecart_marque" if score >= THRESHOLD_MARKED else "ecart_inhabituel"
        if scale == "footperf" and contributing and all(f["direction"] == "favorable" for f in contributing):
            level = "ecart_favorable"
    else:
        level = "habituel"
    res["level"] = level
    res["status"] = "ok"
    res["message"] = {
        "habituel": "Valeurs proches des habitudes du joueur.",
        "ecart_inhabituel": "Ecart inhabituel aux habitudes du joueur : a verifier avec lui.",
        "ecart_marque": "Ecart marque aux habitudes du joueur : a verifier avec lui et le staff.",
        "ecart_favorable": "Écart inhabituel, mais dans un sens favorable (meilleure récupération que d'habitude).",
    }[level]
    return res
