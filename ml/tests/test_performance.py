"""Tests cibles du modele ML 1 (variables, anti-fuite, pipeline, fonction de prediction).

Usage (racine) : ml/.venv/Scripts/python.exe -m pytest ml/tests -q
Les tests qui lisent data/processed ou ml/models sont ignores si ces fichiers (non versionnes) manquent.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.performance import features as F
from ml.performance import predict as P

HAS_DATA = (F.PROCESSED / "player_match_scores.csv").exists() and F.EVENTS_CACHE.exists()
HAS_MODEL = (P.MODELS_DIR / "performance_footperf.joblib").exists()
REPORTS = F.ROOT / "ml" / "reports" / "performance"


def synthetic_scores(n: int = 8) -> tuple[pd.DataFrame, pd.DataFrame]:
    start = datetime(2017, 8, 12)
    rows, events = [], []
    for i in range(n):
        rows.append(dict(match_id=100 + i, date=str(start + timedelta(days=7 * i)), competition_id=364, team_id=1, opponent_id=2 + i,
                         is_home=i % 2 == 0, player_id=7, role="MD", role_cluster="central MF", is_starter=True, minutes=90,
                         goals=int(i % 3 == 0), yellow_cards=0, red_cards=0, age=25.0, height=180.0, weight=75.0, foot="right",
                         form_prev5=1.5, opponent_form_prev5=1.2, playerank_score=0.01 * (i + 1), competition="Angleterre"))
        events.append(dict(player_id=7, match_id=100 + i, passes=40 + i, passes_accurate=32, shots=2, assists=0, take_ons=1,
                           duels=10, duels_won=5, interceptions=1, fouls=1))
    return pd.DataFrame(rows), pd.DataFrame(events)


# --------------------------------------------------------------------------- anti-fuite
def test_target_match_statistics_never_enter_its_features():
    scores, events = synthetic_scores()
    before = F.build_dataset(scores, events)
    changed_scores, changed_events = scores.copy(), events.copy()
    last = changed_scores.match_id.max()
    changed_scores.loc[changed_scores.match_id == last, ["minutes", "playerank_score", "goals"]] = [12, 0.9, 5]
    changed_events.loc[changed_events.match_id == last, ["passes", "shots"]] = [300, 20]
    after = F.build_dataset(changed_scores, changed_events)
    cols = [c for c in F.feature_columns("full") if c in before]
    row_b, row_a = before[before.match_id == last][cols], after[after.match_id == last][cols]
    pd.testing.assert_frame_equal(row_b.reset_index(drop=True), row_a.reset_index(drop=True))
    assert after.loc[after.match_id == last, F.TARGET].item() == pytest.approx(0.9)


def test_lagged_values_use_only_previous_matches():
    scores, events = synthetic_scores()
    df = F.build_dataset(scores, events)
    assert df.prev_matches.min() == 1  # le premier match du joueur est exclu
    third = df[df.match_id == 102].iloc[0]
    assert third.score_last == pytest.approx(0.02)
    assert third.score_mean_prev3 == pytest.approx(0.015)  # matchs 100 et 101
    assert third.passes_p90_prev5 == pytest.approx((40 + 41) / 2)
    assert third.days_since_prev == 7


def test_cards_are_counted_from_wyscout_card_minutes():
    scores, events = synthetic_scores(4)
    scores["yellow_cards"] = [0, 74, 0, 0]  # minute du carton dans la source
    scores["red_cards"] = [0, 0, 88, 0]
    df = F.build_dataset(scores, events)
    assert df[df.match_id == 103].iloc[0].cards_prev5 == 2


def test_rates_missing_below_minimum_minutes():
    scores, events = synthetic_scores(3)
    scores["minutes"] = 20
    df = F.build_dataset(scores, events)
    first = df[df.match_id == 101].iloc[0]  # 20 min dans la fenetre < 90
    assert math.isnan(first.passes_p90_prev5) and math.isnan(first.pass_accuracy_prev5)


def test_internal_folds_are_strictly_chronological():
    dates = pd.Series(pd.to_datetime("2017-08-01") + pd.to_timedelta(np.repeat(np.arange(200), 5), unit="D"))
    folds = F.internal_folds(dates)
    assert len(folds) == 3
    for tr, va in folds:
        assert dates.iloc[tr].max() < dates.iloc[va].min()  # aucune date de part et d'autre
        assert len(np.intersect1d(tr, va)) == 0
    assert dates.iloc[folds[-1][1]].max() == dates.max()


def test_preprocessing_is_fitted_on_training_rows_only():
    from ml.performance.train import preprocessor

    rng = np.random.default_rng(0)
    cols = F.feature_columns("footperf")
    frame = pd.DataFrame({c: rng.normal(size=60) for c in F.FEATURE_SETS["footperf"]["numeric"] + ["is_home"]})
    frame["role"] = "MD"
    frame.loc[40:, "age"] = 1000.0  # valeurs extremes reservees au "test"
    prep = preprocessor("footperf", scale=True, impute=True).fit(frame.iloc[:40][cols])
    imputer = prep.named_transformers_["num"].named_steps["impute"]
    assert imputer.statistics_[cols.index("age")] == pytest.approx(frame.iloc[:40].age.median())


# --------------------------------------------------------------------------- fonction de prediction
def _player(position: str = "CM") -> dict:
    return {"position": position, "birth_date": "1995-03-01", "height_cm": 180, "weight_kg": 75.0}


def _history(n: int, end: datetime = datetime(2026, 12, 1)) -> list[dict]:
    return [{"date": end - timedelta(days=7 * (n - i)), "minutes": 90, "is_starter": True, "goals": 0, "assists": 0,
             "yellow_cards": 0, "red_cards": 0, "passes_attempted": 45, "passes_completed": 38, "shots": 1,
             "dribbles_attempted": 2, "fouls": 1} for i in range(n)]


def test_features_ignore_matches_on_or_after_kickoff():
    kickoff = datetime(2026, 12, 8)
    future = _history(1, end=kickoff + timedelta(days=14))
    feats = P.footperf_features(_player(), _history(4) + future, {"date": kickoff, "is_home": True})
    assert feats["prev_matches"] == 4
    assert feats["days_since_prev"] == 14  # dernier match passe : 24/11


@pytest.mark.skipif(not HAS_MODEL, reason="modele non entraine (ml/models absent)")
def test_prediction_statuses_and_out_of_domain_cases():
    model = P.load_model("footperf")
    upcoming = {"date": datetime(2026, 12, 8), "is_home": True, "team_form_prev5": 1.6}
    gk = P.predict_next_match(model, _player("GK"), _history(5), upcoming)
    assert gk["status"] == "position_not_covered" and gk["prediction"] is None
    none = P.predict_next_match(model, _player(), [], upcoming)
    assert none["status"] == "insufficient_history" and none["prediction"] is None
    few = P.predict_next_match(model, _player(), _history(2), upcoming)
    assert few["status"] == "ok" and any("peu fiable" in w for w in few["warnings"])
    ok = P.predict_next_match(model, _player(), _history(6), upcoming)
    assert ok["status"] == "ok" and math.isfinite(ok["prediction"]) and not ok["imputed_inputs"]
    assert ok["scale"].startswith("PlayeRank")
    missing = P.predict_next_match(model, {"position": "ST"}, _history(6), {"date": datetime(2026, 12, 8), "is_home": False})
    assert missing["status"] == "ok" and {"age", "height", "weight", "form_prev5"} <= set(missing["imputed_inputs"])


@pytest.mark.skipif(not HAS_MODEL, reason="modele non entraine")
def test_full_variant_refused_for_operational_prediction():
    with pytest.raises(ValueError):
        P.predict_next_match(P.load_model("full"), _player(), _history(5), {"date": datetime(2026, 12, 8)})


@pytest.mark.skipif(not HAS_MODEL, reason="modele non entraine")
def test_model_card_documents_order_scale_and_versions():
    card = P.load_model("footperf")["card"]
    assert card["features_order"] == F.feature_columns("footperf")
    assert "IPG" in card["target"]["description"] and card["versions"]["scikit-learn"]
    saved = json.loads((REPORTS / "model_card_footperf.json").read_text(encoding="utf-8"))
    assert saved["features_order"] == card["features_order"]


# --------------------------------------------------------------------------- donnees reelles
@pytest.mark.skipif(not HAS_DATA, reason="donnees preparees absentes (data/processed non versionne)")
def test_operational_features_match_training_features_on_real_players():
    scores = pd.read_csv(F.PROCESSED / "player_match_scores.csv")
    events = pd.read_csv(F.EVENTS_CACHE)
    df = F.build_dataset(scores, events)
    club = scores[scores.competition_id.isin(F.CLUB_EVENT_FILES.values())].merge(events, on=["player_id", "match_id"], how="left")
    club[F.EVENT_COUNTS] = club[F.EVENT_COUNTS].fillna(0)
    club["date"] = pd.to_datetime(club["date"])
    sample = df.sample(150, random_state=1)
    compared = [c for c in F.FEATURE_SETS["footperf"]["numeric"] if c not in ("age", "height", "weight", "form_prev5")]
    # Les cartons Wyscout sont des minutes : FootPerf stocke des nombres (minute > 0 -> 1 carton).
    for _, row in sample.iterrows():
        past = club[(club.player_id == row.player_id) & (club.date < row.date)]
        history = [{"date": r.date, "minutes": r.minutes, "is_starter": r.is_starter, "goals": r.goals, "assists": r.assists,
                    "yellow_cards": int(r.yellow_cards > 0), "red_cards": int(r.red_cards > 0), "passes_attempted": r.passes,
                    "passes_completed": r.passes_accurate, "shots": r.shots, "dribbles_attempted": r.take_ons, "fouls": r.fouls}
                   for r in past.itertuples()]
        feats = P.footperf_features({"position": "CM"}, history, {"date": row.date, "is_home": row.is_home})
        for c in compared:
            a, b = feats[c], row[c]
            assert (math.isnan(a) and pd.isna(b)) or a == pytest.approx(b, rel=1e-9, abs=1e-9), (c, a, b)


@pytest.mark.skipif(not (HAS_DATA and HAS_MODEL), reason="donnees ou modele absents")
def test_saved_model_reproduces_reported_test_metrics():
    from sklearn.metrics import mean_absolute_error

    df = F.build_dataset()
    test = df[F.temporal_split(df) == "test"]
    metrics = json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))
    for variant in ("full", "footperf"):
        model = P.load_model(variant)
        mae = mean_absolute_error(test[F.TARGET], P.predict_frame(model, test))
        assert mae == pytest.approx(model["card"]["metrics_test"]["mae"], rel=1e-9)
    assert metrics["separation"]["test"] == len(test) == 8733
