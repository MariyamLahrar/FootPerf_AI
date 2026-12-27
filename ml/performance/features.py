"""Variables du modele de prediction de performance (phase 8, ML 1).

Principe anti-fuite : toute variable d'un match cible est calculee sur les matchs ANTERIEURS du
joueur (decalage d'un match dans l'ordre chronologique) ou est connue avant le coup d'envoi
(domicile, age, taille, poids, poste, forme des equipes sur leurs matchs precedents). Les
statistiques du match a predire (minutes, buts, passes, note...) ne sont jamais des entrees.

Sources : data/processed/wyscout/player_match_scores.csv (phase 6) et les evenements Wyscout bruts
(data/raw/wyscout/events.zip, deja telecharges) agreges par joueur et par match, mis en cache dans
data/processed/wyscout/player_match_events.csv (jamais versionne).
"""
from __future__ import annotations

import gc
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "wyscout"
PROCESSED = ROOT / "data" / "processed" / "wyscout"
EVENTS_CACHE = PROCESSED / "player_match_events.csv"

# Championnats seulement (meme perimetre que la base de la phase 6).
CLUB_EVENT_FILES = {"England": 364, "France": 412, "Germany": 426, "Italy": 524, "Spain": 795}
EVENT_COUNTS = ["passes", "passes_accurate", "shots", "assists", "take_ons", "duels", "duels_won",
                "interceptions", "fouls"]
WINDOW = 5
MIN_RATE_MINUTES = 90  # taux /90 et pourcentages calcules seulement si la fenetre totalise >= 90 min
TARGET = "playerank_score"
ROLES = ("DF", "MD", "FW")

# --------------------------------------------------------------------------- jeux de variables
# Variables dont la definition et l'unite existent dans FootPerf (MatchPlayerStat, Player, Match).
FOOTPERF_NUMERIC = [
    "prev_matches",            # nb de matchs de championnat anterieurs
    "minutes_last",            # min, match precedent
    "minutes_mean_prev3",      # min
    "minutes_mean_prev5",      # min
    "starter_rate_prev5",      # proportion 0-1
    "days_since_prev",         # jours
    "goals_prev5",             # nb (somme)
    "assists_prev5",           # nb (somme)
    "cards_prev5",             # nb de cartons jaunes + rouges (somme)
    "passes_p90_prev5",        # passes tentees / 90 min
    "pass_accuracy_prev5",     # % (passes reussies / tentees)
    "shots_p90_prev5",         # tirs / 90 min
    "dribbles_p90_prev5",      # dribbles tentes / 90 min (Wyscout take-ons)
    "fouls_p90_prev5",         # fautes commises / 90 min
    "age",                     # annees a la date du match
    "height",                  # cm
    "weight",                  # kg
    "form_prev5",              # points moyens de l'equipe sur ses 5 matchs precedents (0-3)
]
FOOTPERF_CATEGORICAL = ["role"]
FOOTPERF_BOOLEAN = ["is_home"]

# Variables supplementaires disponibles seulement dans le dataset (historique de notes PlayeRank,
# duels selon la definition Wyscout, adversaire, championnat, role PlayeRank).
FULL_EXTRA_NUMERIC = [
    "score_last", "score_mean_prev3", "score_mean_prev5", "score_mean_all", "score_std_prev5",
    "duels_p90_prev5", "duel_success_prev5", "interceptions_p90_prev5", "opponent_form_prev5",
]
FULL_EXTRA_CATEGORICAL = ["competition", "prev_role_cluster"]

FEATURE_SETS = {
    "full": {"numeric": FOOTPERF_NUMERIC + FULL_EXTRA_NUMERIC,
             "categorical": FOOTPERF_CATEGORICAL + FULL_EXTRA_CATEGORICAL,
             "boolean": FOOTPERF_BOOLEAN},
    "footperf": {"numeric": FOOTPERF_NUMERIC, "categorical": FOOTPERF_CATEGORICAL, "boolean": FOOTPERF_BOOLEAN},
}


def feature_columns(feature_set: str) -> list[str]:
    spec = FEATURE_SETS[feature_set]
    return spec["numeric"] + spec["boolean"] + spec["categorical"]


# --------------------------------------------------------------------------- evenements par match
def aggregate_events(force: bool = False) -> pd.DataFrame:
    """Comptages par (joueur, match) a partir des evenements bruts, un fichier a la fois."""
    if EVENTS_CACHE.exists() and not force:
        return pd.read_csv(EVENTS_CACHE)
    archive = zipfile.ZipFile(RAW / "events.zip")
    counts: dict[tuple[int, int], list[int]] = {}
    index = {name: i for i, name in enumerate(EVENT_COUNTS)}
    for name in CLUB_EVENT_FILES:
        events = json.loads(archive.read(f"events_{name}.json"))
        for e in events:
            if not e["playerId"]:
                continue
            key = (e["playerId"], e["matchId"])
            c = counts.setdefault(key, [0] * len(EVENT_COUNTS))
            tags = {t["id"] for t in e["tags"]}
            ev, sub = e["eventId"], e["subEventId"]
            if ev == 8:  # passe ; 1801 = reussie
                c[index["passes"]] += 1
                c[index["passes_accurate"]] += 1801 in tags
            if ev == 10 or sub in (33, 35):  # tir, coup franc ou penalty tire
                c[index["shots"]] += 1
            if 301 in tags:
                c[index["assists"]] += 1
            if ev == 1:  # duel ; 703 = gagne
                c[index["duels"]] += 1
                c[index["duels_won"]] += 703 in tags
                if sub == 11 and (503 in tags or 504 in tags):  # dribble offensif (take-on)
                    c[index["take_ons"]] += 1
            c[index["interceptions"]] += 1401 in tags
            c[index["fouls"]] += ev == 2
        del events
        gc.collect()
    df = pd.DataFrame([(p, m, *v) for (p, m), v in counts.items()], columns=["player_id", "match_id", *EVENT_COUNTS])
    df.to_csv(EVENTS_CACHE, index=False)
    return df


# --------------------------------------------------------------------------- variables decalees
def _rolling_sum(g: pd.core.groupby.SeriesGroupBy) -> pd.Series:
    return g.transform(lambda s: s.shift(1).rolling(WINDOW, min_periods=1).sum())


def build_dataset(scores: pd.DataFrame | None = None, events: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ligne par (joueur, match de championnat) avec au moins un match anterieur."""
    if scores is None:
        scores = pd.read_csv(PROCESSED / "player_match_scores.csv")
    if events is None:
        events = aggregate_events()
    df = scores[scores.competition_id.isin(CLUB_EVENT_FILES.values())].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.merge(events, on=["player_id", "match_id"], how="left")
    # Un joueur sans evenement sur un match (entre en fin de match) a des comptages nuls.
    df[EVENT_COUNTS] = df[EVENT_COUNTS].fillna(0)
    df = df.sort_values(["player_id", "date", "match_id"]).reset_index(drop=True)
    g = df.groupby("player_id", sort=False)

    out = df[["match_id", "date", "competition", "player_id", "team_id", "opponent_id", "is_home", "role",
              "age", "height", "weight", "form_prev5", "opponent_form_prev5", TARGET]].copy()
    out["prev_matches"] = g.cumcount()
    out["minutes_last"] = g.minutes.shift(1)
    for k in (3, 5):
        out[f"minutes_mean_prev{k}"] = g.minutes.transform(lambda s, k=k: s.shift(1).rolling(k, min_periods=1).mean())
    out["starter_rate_prev5"] = g.is_starter.transform(lambda s: s.astype(float).shift(1).rolling(WINDOW, min_periods=1).mean())
    out["days_since_prev"] = g.date.diff().dt.days
    out["goals_prev5"] = _rolling_sum(g.goals)
    out["assists_prev5"] = _rolling_sum(g.assists)
    # Dans les compositions Wyscout, yellowCards / redCards contiennent la MINUTE du carton (0 = aucun),
    # pas un nombre : on compte donc un carton par valeur > 0.
    df["cards"] = (df.yellow_cards > 0).astype(int) + (df.red_cards > 0).astype(int)
    out["cards_prev5"] = _rolling_sum(df.groupby("player_id", sort=False).cards)

    sums = {c: _rolling_sum(g[c]) for c in ["minutes", *EVENT_COUNTS]}
    enough = sums["minutes"] >= MIN_RATE_MINUTES  # taux instables sur quelques minutes : valeur manquante
    minutes = sums["minutes"].where(enough)
    for col, name in [("passes", "passes_p90_prev5"), ("shots", "shots_p90_prev5"), ("take_ons", "dribbles_p90_prev5"),
                      ("fouls", "fouls_p90_prev5"), ("duels", "duels_p90_prev5"), ("interceptions", "interceptions_p90_prev5")]:
        out[name] = sums[col] * 90 / minutes
    out["pass_accuracy_prev5"] = 100 * sums["passes_accurate"] / sums["passes"].where(enough & (sums["passes"] > 0))
    out["duel_success_prev5"] = 100 * sums["duels_won"] / sums["duels"].where(enough & (sums["duels"] > 0))

    score = g[TARGET]
    out["score_last"] = score.shift(1)
    for k in (3, 5):
        out[f"score_mean_prev{k}"] = score.transform(lambda s, k=k: s.shift(1).rolling(k, min_periods=1).mean())
    out["score_mean_all"] = score.transform(lambda s: s.shift(1).expanding().mean())
    out["score_std_prev5"] = score.transform(lambda s: s.shift(1).rolling(WINDOW, min_periods=2).std())
    out["prev_role_cluster"] = g.role_cluster.shift(1)

    out = out[out.prev_matches >= 1].copy()
    out["is_home"] = out["is_home"].astype(float)
    return out.reset_index(drop=True)


def temporal_split(df: pd.DataFrame, base: pd.DataFrame | None = None) -> pd.Series:
    """Reprend exactement la separation de la phase 6 (colonne split de performance_prediction_base)."""
    if base is None:
        base = pd.read_csv(PROCESSED / "performance_prediction_base.csv", usecols=["match_id", "player_id", "split"])
    split = df[["match_id", "player_id"]].merge(base, on=["match_id", "player_id"], how="left")["split"]
    if split.isna().any():
        raise ValueError(f"{int(split.isna().sum())} lignes absentes de la base de la phase 6")
    return split.set_axis(df.index)


def internal_folds(dates: pd.Series, n_folds: int = 3, first_share: float = 0.5) -> list[tuple[np.ndarray, np.ndarray]]:
    """Validation temporelle a fenetre croissante, decoupee par DATE (jamais une meme date de part et d'autre).

    Les dates d'apprentissage sont reparties en ``n_folds`` blocs successifs apres une premiere
    portion ``first_share`` : pli k = apprentissage sur les dates < borne_k, validation sur [borne_k, borne_k+1).
    """
    unique = np.sort(dates.unique())
    bounds = np.quantile(np.arange(len(unique)), np.linspace(first_share, 1, n_folds + 1)).astype(int)
    folds = []
    for k in range(n_folds):
        start, stop = unique[bounds[k]], unique[min(bounds[k + 1], len(unique) - 1)]
        train_idx = np.flatnonzero(dates.values < start)
        last = k == n_folds - 1
        val_mask = (dates.values >= start) & ((dates.values <= stop) if last else (dates.values < stop))
        folds.append((train_idx, np.flatnonzero(val_mask)))
    return folds
