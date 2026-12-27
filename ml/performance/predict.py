"""Prediction reutilisable de la note de performance du prochain match (phase 8, integree en phase 12).

Deux points d'entree :
- ``predict_frame(model, frame)`` : DataFrame deja au format des variables d'entrainement (recherche).
- ``predict_next_match(model, player, history, upcoming)`` : donnees operationnelles FootPerf
  (champs de ``MatchPlayerStat``, ``Player`` et ``Match``). Utilise la variante ``footperf``, la seule
  dont toutes les variables existent dans FootPerf.

Aucune valeur n'est fabriquee : une entree absente reste manquante (NaN). Le pipeline, ajuste sur
l'apprentissage, impute alors par la mediane d'apprentissage ; ces entrees sont listees dans
``imputed_inputs``. Les cas hors du domaine du modele (gardien, aucun match anterieur) ne recoivent
pas de prediction.

La sortie est sur l'echelle PlayeRank (note continue sans unite, centree pres de 0). Ce n'est pas
l'IPG FootPerf et elle ne doit pas etre affichee comme un score sur 100.
"""
from __future__ import annotations

import math
from datetime import date, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.performance.features import FEATURE_SETS, MIN_RATE_MINUTES, ROLES, WINDOW, feature_columns

MODELS_DIR = Path(__file__).resolve().parents[2] / "ml" / "models"
ROLE_OF = {"CB": "DF", "LB": "DF", "RB": "DF", "DM": "MD", "CM": "MD", "AM": "MD", "LW": "FW", "RW": "FW", "ST": "FW"}
MIN_PREVIOUS_MATCHES = 1
RECOMMENDED_PREVIOUS_MATCHES = 3


def load_model(variant: str = "footperf", path: Path | None = None) -> dict:
    bundle = joblib.load(path or MODELS_DIR / f"performance_{variant}.joblib")
    if bundle["card"]["features_order"] != feature_columns(bundle["card"]["variant"]):
        raise ValueError("ordre des variables du modele incompatible avec features.py")
    return bundle


def predict_frame(model: dict, frame: pd.DataFrame) -> np.ndarray:
    cols = model["card"]["features_order"]
    missing = [c for c in cols if c not in frame.columns]
    if missing:
        raise ValueError(f"variables manquantes : {missing}")
    return model["pipeline"].predict(frame[cols])


# --------------------------------------------------------------------------- donnees FootPerf
def _as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    return datetime.fromisoformat(str(value))


def _num(record: dict, key: str) -> float:
    value = record.get(key)
    return float(value) if value is not None else 0.0


def _optional(value: Any) -> float:
    if value is None:
        return math.nan
    value = float(value)
    return value if math.isfinite(value) else math.nan


def footperf_features(player: dict, history: list[dict], upcoming: dict) -> dict[str, float | str]:
    """Variables de la variante ``footperf`` a partir de donnees FootPerf, avec les memes regles qu'a l'entrainement.

    player : ``position`` (code FootPerf), ``birth_date``, ``height_cm``, ``weight_kg``.
    history : matchs de championnat joues avant le match cible, champs de ``MatchPlayerStat`` + ``date``.
    upcoming : ``date``, ``is_home`` et ``team_form_prev5`` (points moyens sur les 5 matchs precedents, optionnel).
    Les matchs posterieurs ou egaux a la date cible sont ignores (aucune fuite).
    """
    kickoff = _as_datetime(upcoming["date"])
    past = sorted((h for h in history if _as_datetime(h["date"]) < kickoff), key=lambda h: _as_datetime(h["date"]))
    last = past[-WINDOW:]
    minutes = [_num(h, "minutes") for h in last]
    window_minutes = sum(minutes)
    enough = window_minutes >= MIN_RATE_MINUTES

    def rate(key: str) -> float:
        return sum(_num(h, key) for h in last) * 90 / window_minutes if enough else math.nan

    passes = sum(_num(h, "passes_attempted") for h in last)
    birth = player.get("birth_date")
    features: dict[str, float | str] = {
        "prev_matches": float(len(past)),
        "minutes_last": minutes[-1] if minutes else math.nan,
        "minutes_mean_prev3": float(np.mean(minutes[-3:])) if minutes else math.nan,
        "minutes_mean_prev5": float(np.mean(minutes)) if minutes else math.nan,
        "starter_rate_prev5": float(np.mean([bool(h.get("is_starter")) for h in last])) if last else math.nan,
        "days_since_prev": float((kickoff - _as_datetime(past[-1]["date"])).days) if past else math.nan,
        "goals_prev5": sum(_num(h, "goals") for h in last),
        "assists_prev5": sum(_num(h, "assists") for h in last),
        "cards_prev5": sum(_num(h, "yellow_cards") + _num(h, "red_cards") for h in last),
        "passes_p90_prev5": rate("passes_attempted"),
        "pass_accuracy_prev5": 100 * sum(_num(h, "passes_completed") for h in last) / passes if enough and passes > 0 else math.nan,
        "shots_p90_prev5": rate("shots"),
        "dribbles_p90_prev5": rate("dribbles_attempted"),
        "fouls_p90_prev5": rate("fouls"),
        "age": round((kickoff - _as_datetime(birth)).days / 365.25, 1) if birth else math.nan,
        "height": _optional(player.get("height_cm")),
        "weight": _optional(player.get("weight_kg")),
        "form_prev5": _optional(upcoming.get("team_form_prev5")),
        "is_home": float(bool(upcoming.get("is_home"))),
        "role": ROLE_OF.get(str(player.get("position") or ""), ""),
    }
    return features


def predict_next_match(model: dict, player: dict, history: list[dict], upcoming: dict) -> dict:
    """Prediction de la note PlayeRank du prochain match, avec statut et avertissements explicites."""
    card = model["card"]
    if card["variant"] != "footperf":
        raise ValueError("predict_next_match exige la variante 'footperf' (variables disponibles dans FootPerf)")
    base = {"model_version": card["model_version"], "variant": card["variant"], "scale": "PlayeRank (pas l'IPG)",
            "prediction": None, "warnings": [], "imputed_inputs": []}
    position = str(player.get("position") or "")
    if position == "GK":
        return {**base, "status": "position_not_covered", "message": "Gardiens non couverts : aucun gardien dans les donnees d'apprentissage."}
    if ROLE_OF.get(position) not in ROLES:
        return {**base, "status": "position_not_covered", "message": "Poste inconnu ou non renseigne."}
    features = footperf_features(player, history, upcoming)
    if features["prev_matches"] < MIN_PREVIOUS_MATCHES:
        return {**base, "status": "insufficient_history", "message": "Aucun match anterieur : historique insuffisant pour predire."}
    numeric = FEATURE_SETS["footperf"]["numeric"]
    imputed = [c for c in numeric if isinstance(features[c], float) and math.isnan(features[c])]
    warnings = []
    if features["prev_matches"] < RECOMMENDED_PREVIOUS_MATCHES:
        warnings.append(f"Moins de {RECOMMENDED_PREVIOUS_MATCHES} matchs anterieurs : prediction peu fiable.")
    if imputed:
        warnings.append("Entrees manquantes remplacees par la mediane d'apprentissage : " + ", ".join(imputed))
    frame = pd.DataFrame([features], columns=card["features_order"])
    value = float(predict_frame(model, frame)[0])
    return {**base, "status": "ok", "prediction": round(value, 5), "warnings": warnings, "imputed_inputs": imputed,
            "features": {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in features.items()},
            "reference": {"test_mae": card["metrics_test"]["mae"], "train_target": card["target"]["scale"]}}
