"""Variables et pretraitement du profilage des joueurs (phase 10, ML 3).

Source : data/processed/wyscout/player_season_profiles.csv (phase 6) : une ligne = un joueur dans un
championnat 2017/18, au moins 900 minutes (environ 10 matchs complets), taux par 90 minutes.
Aucune autre population n'est melangee.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
PROFILES = ROOT / "data" / "processed" / "wyscout" / "player_season_profiles.csv"
ROLES = ("DF", "MD", "FW")
MIN_MINUTES = 900
MIN_MATCHES = 10

# Variables retenues apres controle des redondances (Spearman > 0,8 retirees : passes reussies /90,
# dribbles reussis /90, duels gagnes /90, degagements /90).
FULL_RATES = ["passes_p90", "key_passes_p90", "crosses_p90", "shots_p90", "goals_p90", "assists_p90",
              "take_ons_p90", "duels_p90", "air_duels_p90", "interceptions_p90", "fouls_p90"]
FULL_PERCENTS = ["pass_accuracy", "duel_success"]
# Variante FootPerf : definitions presentes dans MatchPlayerStat et compatibles (cf. phase 7 : duels et
# interceptions Wyscout ne sont pas comparables aux saisies FootPerf).
FOOTPERF_RATES = ["passes_p90", "shots_p90", "goals_p90", "assists_p90", "take_ons_p90", "fouls_p90"]
FOOTPERF_PERCENTS = ["pass_accuracy"]
FEATURE_SETS = {"full": (FULL_RATES, FULL_PERCENTS), "footperf": (FOOTPERF_RATES, FOOTPERF_PERCENTS)}
LABELS = {"passes_p90": "Passes /90", "key_passes_p90": "Passes clés /90", "crosses_p90": "Centres /90",
          "shots_p90": "Tirs /90", "goals_p90": "Buts /90", "assists_p90": "Passes déc. /90",
          "take_ons_p90": "Dribbles /90", "duels_p90": "Duels /90", "air_duels_p90": "Duels aériens /90",
          "interceptions_p90": "Interceptions /90", "fouls_p90": "Fautes /90", "pass_accuracy": "Précision passe %",
          "duel_success": "Duels gagnés %"}


def feature_columns(variant: str) -> list[str]:
    rates, percents = FEATURE_SETS[variant]
    return rates + percents


class QuantileClipper(BaseEstimator, TransformerMixin):
    """Borne chaque variable aux quantiles appris sur l'apprentissage (valeurs aberrantes)."""

    def __init__(self, low: float = 0.005, high: float = 0.995):
        self.low = low
        self.high = high

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lower_ = np.nanquantile(X, self.low, axis=0)
        self.upper_ = np.nanquantile(X, self.high, axis=0)
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=float), self.lower_, self.upper_)


def preprocessor(variant: str) -> Pipeline:
    """log1p sur les taux /90 (distributions asymetriques), bornage, puis standardisation."""
    rates, percents = FEATURE_SETS[variant]
    columns = ColumnTransformer([("rates", FunctionTransformer(np.log1p, feature_names_out="one-to-one"), rates),
                                 ("percents", "passthrough", percents)], verbose_feature_names_out=False)
    return Pipeline([("columns", columns), ("clip", QuantileClipper()), ("scale", StandardScaler())])


def load_profiles() -> pd.DataFrame:
    df = pd.read_csv(PROFILES)
    df = df[(df.minutes >= MIN_MINUTES) & (df.matches >= MIN_MATCHES) & df.role.isin(ROLES)].reset_index(drop=True)
    cols = sorted(set(feature_columns("full")))
    if df[cols].isna().any().any():
        raise ValueError("valeurs manquantes inattendues dans les profils")
    return df
