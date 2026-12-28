"""Tests cibles de la detection d'ecarts de fatigue (phase 11)."""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.fatigue import detect, features
from ml.fatigue.detect import detect_fatigue_anomaly
from ml.fatigue.evaluate import RATE, RobustZ, fit_detector, scores
from ml.fatigue.features import FLOORS, ROOT, Z_FEATURES, robust_z

DATA_OK = (features.SOCCERMON / "wellness_daily.csv").exists()
TODAY = date(2026, 12, 1)


def history(days: int = 28, sleep=8.0, fatigue=None, train=True):
    """Joueur stable : reponses habituelles legerement variables, seance chaque jour."""
    wellness, sessions = [], []
    for i in range(days, 0, -1):
        d = TODAY - timedelta(days=i)
        wellness.append({"entry_date": d, "sleep_hours": sleep + (0.5 if i % 3 == 0 else 0), "sleep_quality": 4,
                         "fatigue": fatigue or (2 if i % 2 else 3), "stress": 2, "mood": 4, "soreness": 2, "motivation": 4})
        if train:
            sessions.append({"date": d, "rpe": 5 + (i % 2), "minutes": 75})
    return sessions, wellness


def today_entry(**overrides):
    entry = {"entry_date": TODAY, "sleep_hours": 8.0, "sleep_quality": 4, "fatigue": 2, "stress": 2, "mood": 4, "soreness": 2}
    entry.update(overrides)
    return entry


def test_robust_z_floor_history_and_clip():
    assert robust_z(3, [3] * 6, 0.5) is None                       # moins de 7 reponses
    z, median, scale = robust_z(4, [3] * 10, 0.5)                    # MAD nulle : plancher
    assert (z, median, scale) == (2.0, 3.0, 0.5)
    assert robust_z(100, [3] * 10, 0.5)[0] == features.Z_CLIP       # valeur aberrante bornee
    assert robust_z(4, [3, None, float("nan")] * 4, 0.5) is None    # valeurs manquantes ignorees (4 valides)


def test_features_use_only_past_observations():
    days = pd.date_range("2021-01-01", periods=40, freq="D")
    rng = np.random.default_rng(0)
    w = pd.DataFrame({"date": days, **{v: rng.integers(2, 5, 40).astype(float) for v in features.RECOVERY_VARS + ("readiness",)}})
    s = pd.DataFrame({"date": days, "srpe": rng.integers(200, 700, 40).astype(float)})
    base = features._player_features(w, s, 28, 7)
    w2, s2 = w.copy(), s.copy()
    w2.loc[30:, list(features.RECOVERY_VARS)] = 5.0                  # futur modifie
    s2.loc[30:, "srpe"] = 2000.0
    changed = features._player_features(w2, s2, 28, 7)
    cols = list(features.MODEL_FEATURES)
    pd.testing.assert_frame_equal(base.loc[:29, cols], changed.loc[:29, cols])
    # la charge du jour t n'entre pas dans les variables du jour t (questionnaire du matin)
    s3 = s.copy(); s3.loc[35, "srpe"] = 5000.0
    assert features._player_features(w, s3, 28, 7).loc[35, cols].equals(base.loc[35, cols])


def test_thresholds_match_saved_configuration():
    config = json.loads((ROOT / "ml" / "reports" / "fatigue" / "detector_config.json").read_text(encoding="utf-8"))
    assert detect.THRESHOLD_UNUSUAL == config["seuil_ecart_inhabituel_p95"]
    assert detect.THRESHOLD_MARKED == config["seuil_ecart_marque_p99"]
    assert config["fenetre_jours"] == features.WINDOW_DAYS and config["planchers"] == FLOORS


def test_threshold_fitted_on_training_scores_only():
    rng = np.random.default_rng(1)
    X_train = rng.normal(size=(2000, len(features.MODEL_FEATURES)))
    model, thr = fit_detector("robust_z", X_train)
    assert thr == pytest.approx(np.quantile(RobustZ().score(X_train), 1 - RATE))
    assert np.mean(scores(model, "robust_z", X_train) > thr) == pytest.approx(RATE, abs=0.002)


def test_marked_unfavourable_deviation_is_explained():
    sessions, wellness = history()
    out = detect_fatigue_anomaly(sessions, wellness + [today_entry(fatigue=5, sleep_hours=5.0, sleep_quality=2, soreness=4)], TODAY)
    assert out["status"] == "ok" and out["level"] == "ecart_marque"
    assert out["probability"] is None and out["medical"] is False
    top = {f["variable"]: f for f in out["factors"] if f["contributing"]}
    assert {"fatigue", "sleep_hours", "sleep_quality", "soreness"} <= set(top)
    assert all(f["direction"] == "defavorable" for f in top.values())
    assert abs(sum(f["contribution"] for f in out["factors"]) - 1) < 0.01
    assert out["load_context"]["computed_until"] == (TODAY - timedelta(days=1)).isoformat()


def test_usual_favourable_and_unknown_scale():
    sessions, wellness = history()
    assert detect_fatigue_anomaly(sessions, wellness + [today_entry()], TODAY)["level"] == "habituel"
    good = today_entry(sleep_hours=11.0, sleep_quality=5, fatigue=1, soreness=1, stress=1, mood=5)
    assert detect_fatigue_anomaly(sessions, wellness + [good], TODAY)["level"] == "ecart_favorable"
    unknown = detect_fatigue_anomaly(sessions, wellness + [good], TODAY, scale="unknown")
    assert unknown["level"] in ("ecart_inhabituel", "ecart_marque")
    assert all(f["direction"] is None for f in unknown["factors"])


def test_out_of_domain_statuses():
    sessions, wellness = history()
    assert detect_fatigue_anomaly(sessions, wellness[:-1], TODAY)["status"] == "no_wellness_today"
    assert detect_fatigue_anomaly(sessions, wellness[-5:] + [today_entry()], TODAY)["status"] == "insufficient_history"
    soccermon_like = [dict(w, sleep_quality=7, fatigue=8) for w in wellness] + [today_entry(fatigue=9)]
    assert detect_fatigue_anomaly(sessions, soccermon_like, TODAY)["status"] == "incompatible_scale"
    with pytest.raises(ValueError):
        detect_fatigue_anomaly(sessions, wellness, TODAY, scale="soccermon")
    missing = detect_fatigue_anomaly(sessions, wellness + [today_entry(stress=None)], TODAY)
    assert missing["status"] == "ok" and "stress" in missing["missing"] and missing["warnings"]


def test_future_excluded_outliers_and_no_training():
    sessions, wellness = history()
    base = detect_fatigue_anomaly(sessions, wellness + [today_entry()], TODAY)
    future = [{"date": TODAY + timedelta(days=1), "rpe": 10, "minutes": 200},
              {"date": TODAY, "rpe": 10, "minutes": 200},             # seance du jour : apres le questionnaire
              {"date": TODAY - timedelta(days=3), "rpe": 15, "minutes": 60}]  # aberrante
    noisy = detect_fatigue_anomaly(sessions + future, wellness + [today_entry(), today_entry(entry_date=TODAY + timedelta(days=2), fatigue=5)], TODAY)
    assert noisy["score"] == base["score"] and noisy["factors"] == base["factors"]
    assert any("posterieure" in w for w in noisy["warnings"]) and noisy["invalid_inputs"]
    rest_s, rest_w = history(train=False)
    rest = detect_fatigue_anomaly(rest_s, rest_w + [today_entry()], TODAY)
    assert rest["status"] == "ok" and "sessions" in rest["missing"]
    assert next(f for f in rest["factors"] if f["variable"] == "load")["z"] == 0.0


@pytest.mark.skipif(not DATA_OK, reason="donnees SoccerMon preparees absentes")
def test_footperf_function_reproduces_pipeline_on_real_days():
    data = features.build_features()
    data = data[data.complete].sample(60, random_state=3)
    wellness, sessions = features.load_soccermon()
    for row in data.itertuples():
        w = wellness[wellness.player_id == row.player_id]
        s = sessions[sessions.player_id == row.player_id]
        out = detect_fatigue_anomaly(
            [{"date": x.date, "rpe": x.rpe, "minutes": x.duration} for x in s.itertuples()],
            [{"entry_date": x.date, "sleep_hours": x.sleep_duration_h, "sleep_quality": x.sleep_quality, "fatigue": x.fatigue,
              "stress": x.stress, "mood": x.mood, "soreness": x.soreness} for x in w.itertuples()],
            row.date, scale="unknown")
        expected = np.sqrt(sum(getattr(row, c) ** 2 for c in Z_FEATURES))
        assert out["score"] == pytest.approx(expected, abs=0.011)
