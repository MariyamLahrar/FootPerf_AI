"""Moteur KPI -> scores des 7 dimensions -> Indice de Performance Global (IPG).

Fonctions pures (aucun acces a la base) : elles recoivent des valeurs deja agregees et sont testees
unitairement. Methodologie complete, justification des seuils et exemple chiffre : docs/kpi-ipg.md.

Principes :
- chaque KPI note sur 100 indique sa methode : ``reference`` (centile dans un referentiel externe
  compatible, par role), ``team`` (centile dans l'effectif, meme periode), ``absolute`` (pourcentage
  deja borne 0-100), ``zone`` (zone documentee dans la litterature) ;
- un KPI sans volume minimal n'est pas note ; une dimension sans assez de KPI notes est « Non evaluee »
  (jamais 0) ; les seuils non valides sur la population du club sont marques experimentaux ;
- l'IPG est la moyenne ponderee des dimensions evaluees, ponderations renormalisees, publiee seulement
  si la couverture atteint le seuil minimal ; un IPG partiel est toujours signale comme tel.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from app.models.sport import Position

REFERENCES = json.loads((Path(__file__).parent / "references" / "ipg_references.json").read_text(encoding="utf-8"))

ROLE_OF: dict[Position, str] = {
    Position.GK: "GK",
    Position.CB: "DF", Position.LB: "DF", Position.RB: "DF",
    Position.DM: "MD", Position.CM: "MD", Position.AM: "MD",
    Position.LW: "FW", Position.RW: "FW", Position.ST: "FW",
}
ROLE_LABELS = {"GK": "Gardien", "DF": "Défenseur", "MD": "Milieu", "FW": "Attaquant"}

DIMENSIONS: list[tuple[str, str]] = [
    ("technical", "Technique"),
    ("tactical", "Tactique"),
    ("physical", "Physique"),
    ("physiological", "Charge physiologique"),
    ("wellbeing", "Bien-être et état mental"),
    ("medical", "État médical et disponibilité"),
    ("discipline", "Discipline"),
]
LABELS = dict(DIMENSIONS)
PERFORMANCE_DIMENSIONS = ("technical", "tactical", "physical")

# Ponderations PROVISOIRES (le cahier des charges ne fournit pas de valeurs chiffrees) : 60 % pour les
# trois dimensions de performance sur le terrain, 40 % pour la preparation et le comportement, repartis
# selon le role (justification : docs/kpi-ipg.md §4). Somme = 100 pour chaque role.
WEIGHTS: dict[str, dict[str, int]] = {
    "DF": {"technical": 15, "tactical": 25, "physical": 20, "physiological": 10, "wellbeing": 10, "medical": 10, "discipline": 10},
    "MD": {"technical": 25, "tactical": 20, "physical": 15, "physiological": 10, "wellbeing": 10, "medical": 10, "discipline": 10},
    "FW": {"technical": 25, "tactical": 15, "physical": 20, "physiological": 10, "wellbeing": 10, "medical": 10, "discipline": 10},
    "GK": {"technical": 15, "tactical": 15, "physical": 10, "physiological": 15, "wellbeing": 15, "medical": 15, "discipline": 15},
}

MIN_COVERAGE = 60.0  # % des ponderations du role disposant d'un score
MIN_PERFORMANCE_DIMENSIONS = 2  # au moins 2 des 3 dimensions de terrain evaluees
CONFIDENCE_LEVELS = [(90.0, "high", "Élevée"), (75.0, "medium", "Moyenne"), (MIN_COVERAGE, "low", "Faible")]

# Volumes minimaux avant de noter un KPI (en deca, la valeur est trop instable).
MIN_MINUTES = 180  # deux matchs complets pour les taux par 90 min
MIN_PASSES = 30
MIN_DUELS = 15
MIN_SESSIONS = 3
MIN_MATCHES = 2
MIN_WELLNESS = 3
MIN_TEAM_PEERS = 5  # joueurs de champ de l'effectif avec donnees physiques (centile interne)

# Zones de charge (litterature, non validees sur l'effectif : experimentales).
ACWR_OPTIMAL = (0.8, 1.3)  # Gabbett 2016
ACWR_ZERO = (0.4, 2.0)
MONOTONY_OPTIMAL = 1.5  # Foster 1998 : monotonie > 2 associee a un risque accru
MONOTONY_ZERO = 2.5


# ----------------------------------------------------------------------------- outils numeriques
def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def finite(value) -> bool:
    return value is not None and isinstance(value, (int, float)) and math.isfinite(value)


def percentile_from_quantiles(value: float, quantiles: dict[str, float]) -> float:
    """Centile approche (0-100) par interpolation lineaire entre les centiles 10/25/50/75/90 publies.

    Hors de [p10, p90], la pente du segment voisin est prolongee puis le resultat est borne a [0, 100] :
    une valeur aberrante ne peut pas produire un score hors bornes.
    """
    points = [(quantiles[f"p{p}"], float(p)) for p in (10, 25, 50, 75, 90)]
    xs = [x for x, _ in points]
    same = [y for x, y in points if x == value]
    if same:  # plateau (plusieurs centiles egaux, ex. 0 tir) : rang moyen
        return round(clamp(sum(same) / len(same)), 1)
    if value < xs[0]:
        width = xs[1] - xs[0]
        return round(clamp(10 - (xs[0] - value) / width * 15) if width > 0 else 0.0, 1)
    if value > xs[-1]:
        width = xs[-1] - xs[-2]
        return round(clamp(90 + (value - xs[-1]) / width * 15) if width > 0 else 100.0, 1)
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= value <= x1 and x1 > x0:
            return round(y0 + (value - x0) / (x1 - x0) * (y1 - y0), 1)
    return 50.0  # inaccessible (valeurs triees) ; garde-fou


def team_percentile(value: float, peers: list[float]) -> float | None:
    """Rang centile dans l'effectif (le joueur inclus) : (inferieurs + egaux / 2) / n x 100."""
    values = [p for p in peers if finite(p)]
    if len(values) < MIN_TEAM_PEERS:
        return None
    below = sum(1 for p in values if p < value)
    equal = sum(1 for p in values if p == value)
    return round(clamp((below + equal / 2) / len(values) * 100), 1)


def acwr_score(acwr: float) -> float:
    low, high = ACWR_OPTIMAL
    zero_low, zero_high = ACWR_ZERO
    if low <= acwr <= high:
        return 100.0
    if acwr < low:
        return round(clamp((acwr - zero_low) / (low - zero_low) * 100), 1)
    return round(clamp((zero_high - acwr) / (zero_high - high) * 100), 1)


def monotony_score(monotony: float) -> float:
    if monotony <= MONOTONY_OPTIMAL:
        return 100.0
    return round(clamp((MONOTONY_ZERO - monotony) / (MONOTONY_ZERO - MONOTONY_OPTIMAL) * 100), 1)


def per90(value: float | None, minutes: float | None) -> float | None:
    if not finite(value) or not minutes or minutes <= 0:
        return None
    return round(value * 90 / minutes, 2)


def pct(part: float | None, whole: float | None) -> float | None:
    if not finite(part) or not whole or whole <= 0:
        return None
    return round(clamp(100 * part / whole), 1)


# ----------------------------------------------------------------------------- KPI et dimensions
def _kpi(key: str, label: str, value, unit: str, score, method: str, rule: str, experimental: bool = False) -> dict:
    return {"key": key, "label": label, "value": value, "unit": unit,
            "score": score if finite(score) else None, "method": method, "rule": rule, "experimental": experimental}


def _reference_kpi(key: str, label: str, value, unit: str, role: str, enough: bool, volume_rule: str) -> dict:
    ref = REFERENCES["wyscout_roles"].get(role, {}).get("kpis", {}).get(key)
    if ref is None:
        return _kpi(key, label, value, unit, None, "reference", f"Aucun référentiel pour le rôle {ROLE_LABELS.get(role, role)}")
    rule = (f"Centile parmi les {ROLE_LABELS[role].lower()}s du référentiel Wyscout 2017/18 "
            f"(médiane {ref['p50']:g} {unit}).".replace("  ", " "))
    if not enough or not finite(value):
        return _kpi(key, label, value, unit, None, "reference", f"Non noté : {volume_rule}.", True)
    return _kpi(key, label, value, unit, percentile_from_quantiles(value, ref), "reference", rule, True)


def _dimension(key: str, kpis: list[dict], rule: str, experimental: bool) -> dict:
    scored = [k["score"] for k in kpis if k["score"] is not None]
    required = max(1, math.ceil(len(kpis) / 2))
    evaluated = len(scored) >= required
    return {
        "key": key, "label": LABELS[key],
        "status": "evaluated" if evaluated else "not_evaluated",
        "score": round(sum(scored) / len(scored), 1) if evaluated else None,
        "kpis": kpis,
        "kpis_scored": len(scored), "kpis_required": required, "kpis_total": len(kpis),
        "rule": rule if evaluated else f"Non évaluée : {len(scored)} KPI noté(s) sur {required} requis. {rule}",
        "experimental": experimental,
    }


def score_dimensions(raw: dict, position: Position | None) -> list[dict]:
    """Calcule les 7 dimensions a partir de valeurs agregees sur la periode (voir docs/kpi-ipg.md §2)."""
    role = ROLE_OF.get(position) if position else None
    outfield = role in ("DF", "MD", "FW")
    minutes = raw.get("minutes") or 0
    enough_minutes = minutes >= MIN_MINUTES
    minutes_rule = f"au moins {MIN_MINUTES} minutes jouées sur la période"

    # 1. Technique : centiles par role (referentiel externe, memes definitions que FootPerf)
    if outfield:
        technical = [
            _reference_kpi("pass_accuracy", "Précision des passes", pct(raw.get("passes_completed"), raw.get("passes_attempted")),
                           "%", role, (raw.get("passes_attempted") or 0) >= MIN_PASSES, f"au moins {MIN_PASSES} passes tentées"),
            _reference_kpi("passes_p90", "Passes tentées par 90 min", per90(raw.get("passes_attempted"), minutes), "", role,
                           enough_minutes, minutes_rule),
            _reference_kpi("dribbles_p90", "Dribbles tentés par 90 min", per90(raw.get("dribbles_attempted"), minutes), "", role,
                           enough_minutes, minutes_rule),
            _reference_kpi("shots_p90", "Tirs par 90 min", per90(raw.get("shots"), minutes), "", role, enough_minutes, minutes_rule),
        ]
    else:
        technical = []
    tech = _dimension("technical", technical,
                      "Moyenne des centiles des KPI techniques dans le référentiel du rôle (expérimental : population externe)."
                      if outfield else "Aucun référentiel technique pour les gardiens.", True)

    # 2. Tactique : pourcentages bornes (definitions FootPerf, pas de referentiel externe compatible)
    duels = raw.get("duels") or 0
    tactical = [
        _kpi("duel_success", "Duels gagnés", pct(raw.get("duels_won"), duels) if duels >= MIN_DUELS else None, "%",
             pct(raw.get("duels_won"), duels) if duels >= MIN_DUELS else None, "absolute",
             f"Pourcentage de duels gagnés (au moins {MIN_DUELS} duels)."),
        _kpi("minutes_share", "Part des minutes possibles", pct(minutes, raw.get("team_minutes_possible")), "%",
             pct(minutes, raw.get("team_minutes_possible")), "absolute",
             "Minutes jouées / (matchs joués par l'équipe × 90) : confiance de l'entraîneur dans le rôle tactique."),
    ] if outfield else []
    tact = _dimension("tactical", tactical,
                      "Moyenne des pourcentages : duels gagnés et part des minutes possibles." if outfield
                      else "Aucun indicateur tactique propre aux gardiens dans le schéma.", False)

    # 3. Physique : vitesse vs referentiel SkillCorner par poste, volumes vs effectif (meme periode)
    physical = []
    if outfield:
        speed_ref = REFERENCES["skillcorner_psv99"].get(position.value if position else "")
        speed = raw.get("top_speed")
        physical.append(_kpi("top_speed", "Vitesse maximale", speed, "km/h",
                             percentile_from_quantiles(speed, speed_ref) if speed_ref and finite(speed) and speed > 0 else None,
                             "reference", f"Centile de la vitesse de pointe (PSV-99) des {speed_ref['group']} SkillCorner 2024/25 "
                             f"(médiane {speed_ref['p50']:g} km/h)." if speed_ref else "Aucun référentiel de vitesse.", True))
        sessions_ok = (raw.get("physical_sessions") or 0) >= MIN_SESSIONS
        for key, label, unit, peers in (("distance", "Distance moyenne par séance", "km", raw.get("team_distance") or []),
                                        ("sprints", "Sprints moyens par séance", "", raw.get("team_sprints") or [])):
            value = raw.get(f"{key}_mean")
            score = team_percentile(value, peers) if sessions_ok and finite(value) else None
            physical.append(_kpi(f"avg_{key}", label, value, unit, score, "team",
                                 f"Centile dans l'effectif (joueurs de champ, même période, ≥ {MIN_SESSIONS} séances, "
                                 f"≥ {MIN_TEAM_PEERS} joueurs).", True))
    phys = _dimension("physical", physical,
                      "Moyenne des centiles : vitesse (référentiel externe par poste) et volumes (effectif)." if outfield
                      else "Aucun référentiel physique pour les gardiens.", True)

    # 4. Charge physiologique : zones de la litterature
    acwr, monotony = raw.get("acwr"), raw.get("monotony")
    physio = _dimension("physiological", [
        _kpi("acwr", "ACWR (aiguë / chronique)", acwr, "", acwr_score(acwr) if finite(acwr) else None, "zone",
             f"100 entre {ACWR_OPTIMAL[0]} et {ACWR_OPTIMAL[1]}, 0 à {ACWR_ZERO[0]} et à {ACWR_ZERO[1]} (Gabbett 2016).", True),
        _kpi("monotony", "Monotonie (7 jours)", monotony, "", monotony_score(monotony) if finite(monotony) else None, "zone",
             f"100 jusqu'à {MONOTONY_OPTIMAL}, 0 à {MONOTONY_ZERO} (Foster 1998).", True),
    ], "Gestion de la charge : écart aux zones de référence (ce n'est pas une mesure de performance).", True)

    # 5. Bien-etre : echelle FootPerf documentee (5-25)
    wellness_avg, wellness_count = raw.get("wellness_avg"), raw.get("wellness_count") or 0
    well_score = round(clamp((wellness_avg - 5) / 20 * 100), 1) if finite(wellness_avg) and wellness_count >= MIN_WELLNESS else None
    well = _dimension("wellbeing", [
        _kpi("wellness_score", "Score de bien-être moyen (5-25)", wellness_avg, "/25", well_score, "absolute",
             f"(score − 5) / 20 × 100, au moins {MIN_WELLNESS} questionnaires."),
    ], "Score déclaratif ramené sur 100.", False)

    # 6. Disponibilite : toutes absences confondues (le motif n'est jamais utilise)
    availability = raw.get("availability_rate") if raw.get("active") else None
    med = _dimension("medical", [
        _kpi("availability_rate", "Taux de disponibilité", availability, "%", availability, "absolute",
             "Jours sans absence enregistrée / jours de la période, tous motifs confondus."),
    ], "Disponibilité sur la période ; aucun motif ni détail médical n'entre dans le calcul.", False)

    # 7. Discipline
    sessions, present, punctual = raw.get("sessions") or 0, raw.get("present") or 0, raw.get("punctual") or 0
    matches, clean = raw.get("matches") or 0, raw.get("clean_matches") or 0
    attendance = pct(present, sessions) if sessions >= MIN_SESSIONS else None
    punctuality = pct(punctual, present) if present >= MIN_SESSIONS else None
    card_free = pct(clean, matches) if matches >= MIN_MATCHES else None
    disc = _dimension("discipline", [
        _kpi("training_attendance", "Présence aux entraînements", attendance, "%", attendance, "absolute",
             f"Présences / séances (au moins {MIN_SESSIONS} séances)."),
        _kpi("punctuality", "Ponctualité", punctuality, "%", punctuality, "absolute",
             f"Présences sans retard / présences (au moins {MIN_SESSIONS})."),
        _kpi("card_free", "Matchs sans carton", card_free, "%", card_free, "absolute",
             f"Matchs sans carton / matchs joués (au moins {MIN_MATCHES})."),
    ], "Moyenne des pourcentages de présence, ponctualité et matchs sans carton.", False)
    return [tech, tact, phys, physio, well, med, disc]


def restrict(dimensions: list[dict], visible: set[str] | None) -> list[dict]:
    """Masque les dimensions que le profil ne peut pas consulter (score ET KPI retires)."""
    if visible is None:
        return dimensions
    out = []
    for d in dimensions:
        if d["key"] in visible:
            out.append(d)
        else:
            out.append({**d, "status": "restricted", "score": None, "kpis": [], "kpis_scored": 0,
                        "rule": "Dimension non accessible avec votre profil."})
    return out


def compute_ipg(dimensions: list[dict], position: Position | None) -> dict:
    """IPG = somme(w_i x s_i) / somme(w_i) sur les dimensions evaluees ; couverture = somme(w_i evaluees)."""
    role = ROLE_OF.get(position) if position else None
    if role is None:
        return {"status": "not_computed", "value": None, "coverage": 0.0, "confidence": None, "confidence_label": None,
                "role": None, "weights": {}, "contributions": [], "missing": [d["label"] for d in dimensions],
                "message": "IPG non calculé : poste du joueur inconnu."}
    weights = WEIGHTS[role]
    evaluated = [d for d in dimensions if d["status"] == "evaluated" and d["score"] is not None]
    total = sum(weights[d["key"]] for d in evaluated)
    coverage = round(total, 1)
    performance = sum(1 for d in evaluated if d["key"] in PERFORMANCE_DIMENSIONS)
    contributions = [{"key": d["key"], "label": d["label"], "score": d["score"], "weight": weights[d["key"]],
                      "effective_weight": round(weights[d["key"]] / total * 100, 1) if total else 0.0,
                      "contribution": round(d["score"] * weights[d["key"]] / total, 1) if total else 0.0}
                     for d in evaluated]
    missing = [{"key": d["key"], "label": d["label"], "status": d["status"], "weight": weights[d["key"]]}
               for d in dimensions if d not in evaluated]
    base = {"role": role, "role_label": ROLE_LABELS[role], "weights": weights, "coverage": coverage,
            "contributions": contributions, "missing": missing, "performance_dimensions": performance,
            "min_coverage": MIN_COVERAGE, "min_performance_dimensions": MIN_PERFORMANCE_DIMENSIONS}
    if coverage < MIN_COVERAGE or performance < MIN_PERFORMANCE_DIMENSIONS:
        reason = (f"couverture {coverage:g} % < {MIN_COVERAGE:g} %" if coverage < MIN_COVERAGE
                  else f"{performance} dimension(s) de terrain évaluée(s) sur {MIN_PERFORMANCE_DIMENSIONS} requises")
        if role == "GK":
            reason += " ; aucun référentiel de performance pour les gardiens"
        return {**base, "status": "not_computed", "value": None, "confidence": None, "confidence_label": None,
                "message": f"IPG non calculé : {reason}."}
    value = round(sum(d["score"] * weights[d["key"]] for d in evaluated) / total, 1)
    confidence = next((code, label) for threshold, code, label in CONFIDENCE_LEVELS if coverage >= threshold)
    status = "complete" if coverage >= 100 else "partial"
    message = ("IPG complet : les 7 dimensions sont évaluées." if status == "complete" else
               f"IPG partiel : calculé sur {len(evaluated)} dimension(s) représentant {coverage:g} % des pondérations, "
               "pondérations renormalisées.")
    return {**base, "status": status, "value": value, "confidence": confidence[0], "confidence_label": confidence[1],
            "message": message}


def methodology() -> dict:
    return {
        "weights": WEIGHTS,
        "min_coverage": MIN_COVERAGE,
        "min_performance_dimensions": MIN_PERFORMANCE_DIMENSIONS,
        "confidence_levels": [{"min_coverage": t, "code": c, "label": lbl} for t, c, lbl in CONFIDENCE_LEVELS],
        "volumes": {"min_minutes": MIN_MINUTES, "min_passes": MIN_PASSES, "min_duels": MIN_DUELS, "min_sessions": MIN_SESSIONS,
                    "min_matches": MIN_MATCHES, "min_wellness": MIN_WELLNESS, "min_team_peers": MIN_TEAM_PEERS},
        "zones": {"acwr_optimal": ACWR_OPTIMAL, "acwr_zero": ACWR_ZERO, "monotony_optimal": MONOTONY_OPTIMAL,
                  "monotony_zero": MONOTONY_ZERO},
        "references": REFERENCES["sources"],
        "formula": "IPG = Σ(w_i × s_i) / Σ(w_i), sommes sur les dimensions évaluées ; couverture = Σ(w_i évaluées) (en %).",
        "provisional_weights": True,
        "disclaimer": "Pondérations provisoires et seuils expérimentaux : à valider par le staff sur les données du club.",
    }
