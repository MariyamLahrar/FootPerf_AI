"""Tests cibles de la phase 9 (anti-fuite TACKLE, validation par joueur, indicateurs de vigilance FootPerf).

Usage (racine) : ml/.venv/Scripts/python.exe -m pytest ml/tests/test_injury.py -q
"""
from __future__ import annotations

import importlib.util
import random
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.injury import soccermon_pain as S
from ml.injury import tackle as T
from ml.injury import vigilance as V

ROOT = T.ROOT
HAS_TACKLE = (T.DATA / "sessions.csv").exists()


def synthetic_sessions() -> pd.DataFrame:
    rows = []
    for p, onset in (("P1", 5), ("P2", None), ("P3", 4)):
        for t in range(1, 9):
            label = int(onset is not None and onset <= t <= onset + 1)
            rows.append(dict(player_id=p, session_index=t, label=label, injury_onset=bool(onset == t),
                             in_ongoing_episode=bool(onset is not None and t == onset + 1), sensor_missing=False,
                             total_distance_m=4000.0 + 100 * t, dist_running_high_m=300.0, sprints=5.0,
                             acwr=1.0 + 0.01 * t, past_noncontact_injuries=1, past_contact_injuries=0))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- TACKLE : anti-fuite
def test_session_t_measurements_never_enter_its_features():
    s = synthetic_sessions()
    before = T.build_dataset(s)
    changed = s.copy()
    mask = (changed.player_id == "P1") & (changed.session_index == 5)  # seance du debut d'episode
    changed.loc[mask, ["total_distance_m", "acwr", "sprints"]] = [10.0, 9.9, 0.0]
    after = T.build_dataset(changed)
    row = lambda d: d[(d.player_id == "P1") & (d.session_index == 5)][T.FEATURES].reset_index(drop=True)  # noqa: E731
    pd.testing.assert_frame_equal(row(before), row(after))
    assert row(before).acwr_prev.item() == pytest.approx(1.04)  # ACWR de la seance 4


def test_at_risk_rows_exclude_ongoing_episodes_and_first_session():
    df = T.build_dataset(synthetic_sessions())
    assert not ((df.player_id == "P1") & (df.session_index == 6)).any()  # episode en cours
    assert df.session_index.min() == 2  # aucune seance anterieure pour la premiere
    assert df.target.sum() == 2


def test_lopo_scores_of_a_player_do_not_depend_on_his_labels():
    df = T.build_dataset(synthetic_sessions())
    y = df.target.to_numpy().copy()
    base = T.lopo_scores(df, "logistic_alpha10", y)
    flipped = y.copy()
    p1 = (df.player_id == "P1").to_numpy()
    flipped[p1] = 1 - flipped[p1]
    flipped_scores = T.lopo_scores(df, "logistic_alpha10", flipped)
    np.testing.assert_allclose(base[p1], flipped_scores[p1])  # ses etiquettes ne servent jamais a le predire


def test_threshold_metrics_count_confusion_cells():
    m = T.threshold_metrics(np.array([0, 0, 1, 1]), np.array([0.1, 0.7, 0.8, 0.2]), 0.5)
    assert m["confusion"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}
    assert m["balanced_accuracy"] == pytest.approx(0.5)


@pytest.mark.skipif(not HAS_TACKLE, reason="donnees TACKLE preparees absentes")
def test_real_tackle_counts_and_no_extreme_acwr_before_onset():
    df = T.build_dataset()
    assert df.target.sum() == 9 and df.player_id.nunique() == 11
    assert df.loc[df.target == 1, "acwr_prev"].max() < 2  # aucun ACWR extreme avant un debut d'episode


# --------------------------------------------------------------------------- SoccerMon
def test_soccermon_previous_day_requires_consecutive_dates():
    f = pd.DataFrame({"player_id": ["A"] * 3, "team": "T", "date": ["2020-01-01", "2020-01-02", "2020-01-05"],
                      "acwr_prev": [1.0, 1.1, 1.2], "monotony_prev7": [1.0, 1.0, 1.0],
                      **{v: [0.5, -0.5, 1.0] for v in S.WELLNESS_VARS}})
    e = pd.DataFrame({"episode_id": [1, 2], "player_id": ["A", "A"], "start_date": ["2020-01-02", "2020-01-05"],
                      "end_date": ["2020-01-02", "2020-01-05"]})
    onset, _ = S.build(f, e)
    first, second = onset.sort_values("date").iloc[0], onset.sort_values("date").iloc[1]
    assert first["fatigue_z_veille"] == pytest.approx(0.5)  # veille = 01/01
    assert pd.isna(second["fatigue_z_veille"])  # 04/01 absent : pas de report du 02/01


# --------------------------------------------------------------------------- vigilance FootPerf
def _backend_training_load():
    path = ROOT / "backend" / "app" / "services" / "training_load.py"
    spec = importlib.util.spec_from_file_location("training_load_backend", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sessions(n: int, today: date, rpe: int = 6) -> list[dict]:
    return [{"date": today - timedelta(days=2 * i), "rpe": rpe, "minutes": 80} for i in range(n)]


def _wellness(n: int, today: date, **today_values) -> list[dict]:
    base = {"sleep_hours": 8, "sleep_quality": 4, "fatigue": 2, "stress": 2, "mood": 4, "soreness": 2}
    entries = [{"entry_date": today - timedelta(days=i), **base, "fatigue": 2 + (i % 2)} for i in range(1, n + 1)]
    return entries + [{"entry_date": today, **base, **today_values}]


def test_load_indicators_match_backend_rules():
    backend = _backend_training_load()
    rng = random.Random(1)
    today = date(2026, 12, 20)
    for _ in range(30):
        items = [(today - timedelta(days=rng.randint(0, 40)), float(rng.randint(100, 900))) for _ in range(rng.randint(0, 25))]
        ours, ref = V.load_indicators(items, today), backend.load_summary(items, today)
        for key in ("acute_load", "chronic_load", "acwr", "monotony", "sessions_28d"):
            assert ours[key] == ref[key], key
        assert V.acwr_zone(ours["acwr"])[0] == backend.acwr_zone(ref["acwr"])


def test_no_data_and_model_never_returns_a_probability():
    out = V.assess_load_vigilance([], [], date(2026, 12, 20))
    assert out["status"] == "no_data" and out["level"] is None
    assert out["model"]["status"] == "not_validated" and out["model"]["probability"] is None and out["medical"] is False


def test_insufficient_history_and_future_data_ignored():
    today = date(2026, 12, 20)
    future = [{"date": today + timedelta(days=3), "rpe": 10, "minutes": 120}]
    out = V.assess_load_vigilance(_sessions(2, today) + future, [], today)
    assert out["status"] == "insufficient_history" and "acwr" in out["missing"]


def test_invalid_and_incompatible_inputs_are_reported_not_used():
    today = date(2026, 12, 20)
    sessions = _sessions(8, today) + [{"date": today, "rpe": 14, "minutes": 60, "kicks_total": 30, "tii": 0.8}]
    out = V.assess_load_vigilance(sessions, [], today)
    assert any("hors bornes" in m for m in out["invalid_inputs"])
    assert out["ignored_fields"] == ["kicks_total", "tii"]


def test_flags_and_levels():
    today = date(2026, 12, 20)
    # 14 seances tous les 2 jours = 26 jours d'historique (ACWR stable proche de 1,14)
    calm = V.assess_load_vigilance(_sessions(14, today), _wellness(10, today), today)
    assert calm["status"] == "ok" and calm["level"] == "normal" and not calm["warnings"]
    short = V.assess_load_vigilance(_sessions(10, today), [], today)  # 18 jours seulement
    assert any("3 semaines" in w for w in short["warnings"])
    # charge aigue multipliee : ACWR > 1,5 -> attention ; fatigue et douleurs elevees
    spike = [{"date": today - timedelta(days=i), "rpe": 9, "minutes": 100} for i in range(5)]
    hard = V.assess_load_vigilance(_sessions(14, today, rpe=3) + spike, _wellness(10, today, fatigue=5, soreness=4), today)
    keys = {f["key"] for f in hard["flags"]}
    assert {"acwr", "fatigue", "soreness"} <= keys and hard["level"] == "attention"
    assert "probabilit" not in str(hard["flags"]).lower()
