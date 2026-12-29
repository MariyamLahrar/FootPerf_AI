"""Attribution d'un profil de jeu a un joueur FootPerf (phase 10, integration en phase 12).

Methode explicite : les statistiques de match du joueur (champs de ``MatchPlayerStat``) sont agregees en
taux par 90 minutes, transformees par le pretraitement appris sur le poste, puis affectees au centroide
KMeans le plus proche (distance euclidienne dans l'espace normalise).

La distance au centroide n'est PAS une probabilite ni une confiance calibree : elle est seulement situee
par rapport aux distances des joueurs d'apprentissage du meme poste (rang empirique). Au-dela du 99e
centile, le joueur est signale comme eloigne des profils appris. Un profil decrit un style statistique
sur la periode, pas une evaluation du talent.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.profiling.features import MIN_MATCHES, MIN_MINUTES, ROLES

MODEL_PATH = Path(__file__).resolve().parents[2] / "ml" / "models" / "profiling_footperf.joblib"
ROLE_OF = {"CB": "DF", "LB": "DF", "RB": "DF", "DM": "MD", "CM": "MD", "AM": "MD", "LW": "FW", "RW": "FW", "ST": "FW"}
# Champs FootPerf requis -> variables du modele
REQUIRED_FIELDS = ("minutes", "goals", "assists", "shots", "passes_attempted", "passes_completed", "dribbles_attempted", "fouls")
RATE_SOURCES = {"passes_p90": "passes_attempted", "shots_p90": "shots", "goals_p90": "goals", "assists_p90": "assists",
                "take_ons_p90": "dribbles_attempted", "fouls_p90": "fouls"}


def load_model(path: Path | None = None) -> dict:
    return joblib.load(path or MODEL_PATH)


def aggregate(history: list[dict]) -> tuple[dict[str, float] | None, dict]:
    """Taux /90 et precision de passe a partir des matchs ; None si un champ requis manque (rien n'est invente)."""
    info: dict[str, Any] = {"matches": 0, "minutes": 0.0, "missing_fields": [], "invalid_records": 0}
    totals = dict.fromkeys(REQUIRED_FIELDS, 0.0)
    missing = set()
    for record in history:
        values = {}
        for field in REQUIRED_FIELDS:
            value = record.get(field)
            if value is None:
                missing.add(field)
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                missing.add(field)
                continue
            values[field] = number
        if any(v < 0 or not math.isfinite(v) for v in values.values()) or values.get("minutes", 0) > 130 or (
                values.get("passes_completed", 0) > values.get("passes_attempted", math.inf)):
            info["invalid_records"] += 1
            continue
        if values.get("minutes", 0) <= 0:
            continue  # match sans temps de jeu : ne compte ni comme match ni comme minutes
        info["matches"] += 1
        for field, number in values.items():
            totals[field] += number
    info["minutes"] = totals["minutes"]
    info["missing_fields"] = sorted(missing)
    if missing or totals["minutes"] <= 0:
        return None, info
    minutes = totals["minutes"]
    features = {name: totals[src] * 90 / minutes for name, src in RATE_SOURCES.items()}
    features["pass_accuracy"] = 100 * totals["passes_completed"] / totals["passes_attempted"] if totals["passes_attempted"] > 0 else math.nan
    return features, info


def assign_profile(model: dict, position: str | None, history: list[dict]) -> dict:
    card = model["card"]
    base: dict[str, Any] = {"model_version": card["model_version"], "profile": None, "profile_index": None, "role": None,
                            "distance": None, "distance_percentile": None, "warnings": [],
                            "note": "Profil statistique de style de jeu sur la periode, pas une evaluation du talent ; "
                                    "la distance n'est pas une probabilite."}
    pos = str(position or "").upper()
    if pos == "GK":
        return {**base, "status": "position_not_covered", "message": "Gardiens non couverts : aucun gardien dans les données d'apprentissage."}
    role = ROLE_OF.get(pos)
    if role not in ROLES:
        return {**base, "status": "position_unknown", "message": "Poste inconnu ou non renseigné : aucun profil attribué."}
    features, info = aggregate(history)
    base.update(role=role, matches=info["matches"], minutes=round(info["minutes"], 1))
    if info["missing_fields"]:
        return {**base, "status": "incompatible_data", "missing_fields": info["missing_fields"],
                "message": "Champs requis absents ou non numériques : aucune valeur n'est inventée."}
    if info["minutes"] < card["min_minutes"] or info["matches"] < card["min_matches"]:
        return {**base, "status": "insufficient_history",
                "message": f"Historique insuffisant : au moins {card['min_minutes']} minutes et {card['min_matches']} matchs joués "
                           f"(actuellement {round(info['minutes'])} min, {info['matches']} matchs)."}
    if features is None or any(math.isnan(v) for v in features.values()):
        return {**base, "status": "missing_values", "message": "Précision de passe incalculable (aucune passe tentée)."}
    if info["invalid_records"]:
        base["warnings"].append(f"{info['invalid_records']} match(s) ignore(s) : valeurs incoherentes.")

    m = model["models"][role]
    frame = pd.DataFrame([features], columns=card["features_order"])
    X = m["preprocessor"].transform(frame)
    centers = m["kmeans"].cluster_centers_
    index = int(m["kmeans"].predict(X)[0])
    distance = float(np.linalg.norm(X[0] - centers[index]))
    percentile = float(100 * np.searchsorted(m["train_distances"], distance, side="right") / len(m["train_distances"]))
    th = m["distance_thresholds"]
    status = "ok"
    if distance > th["p99"]:
        status = "atypical"
        base["warnings"].append("Joueur eloigne des profils appris (distance superieure a 99 % des joueurs d'apprentissage) : "
                                "profil le plus proche indique a titre indicatif.")
    elif distance > th["p95"]:
        base["warnings"].append("Profil peu marque : distance superieure a 95 % des joueurs d'apprentissage du poste.")
    return {**base, "status": status, "profile": m["names"][index], "profile_index": index, "distance": round(distance, 3),
            "distance_percentile": round(percentile, 1), "features": {k: round(v, 3) for k, v in features.items()},
            "message": "Profil attribué par le centroïde le plus proche."}
