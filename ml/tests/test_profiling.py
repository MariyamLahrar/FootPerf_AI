"""Tests cibles de la phase 10 (pretraitement, affectation explicite, fonction FootPerf).

Usage (racine) : ml/.venv/Scripts/python.exe -m pytest ml/tests/test_profiling.py -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.profiling import assign as A
from ml.profiling import evaluate as E
from ml.profiling import features as F
from ml.profiling import train as T

HAS_DATA = F.PROFILES.exists()
HAS_MODEL = A.MODEL_PATH.exists()


def _history(n: int = 12, minutes: float = 90, **overrides) -> list[dict]:
    base = {"minutes": minutes, "goals": 0, "assists": 0, "shots": 1, "passes_attempted": 45, "passes_completed": 38,
            "dribbles_attempted": 1, "fouls": 1}
    return [{**base, **overrides} for _ in range(n)]


def test_preprocessor_is_fitted_on_given_rows_only():
    rng = np.random.default_rng(0)
    cols = F.feature_columns("footperf")
    train = pd.DataFrame(rng.uniform(0.1, 3, size=(50, len(cols))), columns=cols)
    test = train.copy() * 100  # valeurs extremes jamais vues
    pre = F.preprocessor("footperf").fit(train)
    clip = pre.named_steps["clip"]
    assert np.all(pre.named_steps["columns"].transform(test) <= np.maximum(clip.upper_, 1e9))
    clipped = clip.transform(pre.named_steps["columns"].transform(test))
    assert np.allclose(clipped.max(axis=0), clip.upper_)  # bornes apprises sur l'apprentissage


def test_nearest_centroid_matches_kmeans_predict():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(200, 4))
    from sklearn.cluster import KMeans
    km = KMeans(3, n_init=5, random_state=0).fit(X)
    np.testing.assert_array_equal(E.nearest_centroid(X, km.cluster_centers_), km.predict(X))


def test_name_checks_detect_swapped_clusters():
    means = pd.DataFrame({"passes_p90": [30, 40, 50], "assists_p90": [0.0, 0.2, 0.1], "pass_accuracy": [80, 78, 88]})
    T.check_names("DF", means)
    with pytest.raises(AssertionError):
        T.check_names("DF", means.iloc[[2, 1, 0]].reset_index(drop=True))


@pytest.mark.skipif(not HAS_DATA, reason="profils Wyscout prepares absents")
def test_profiles_volume_and_no_identifier_in_features():
    df = F.load_profiles()
    assert len(df) == 1487 and df.minutes.min() >= 900
    for variant in F.FEATURE_SETS:
        assert not {"player_id", "competition_id", "role"} & set(F.feature_columns(variant))


@pytest.mark.skipif(not HAS_MODEL, reason="modele non entraine")
def test_out_of_domain_statuses():
    model = A.load_model()
    assert A.assign_profile(model, "GK", _history())["status"] == "position_not_covered"
    assert A.assign_profile(model, None, _history())["status"] == "position_unknown"
    assert A.assign_profile(model, "CM", _history(n=5))["status"] == "insufficient_history"
    assert A.assign_profile(model, "CM", _history(n=12, minutes=60))["status"] == "insufficient_history"  # 720 min
    broken = _history()
    del broken[3]["fouls"]
    out = A.assign_profile(model, "CM", broken)
    assert out["status"] == "incompatible_data" and out["missing_fields"] == ["fouls"] and out["profile"] is None
    assert A.assign_profile(model, "CM", _history(passes_attempted=0, passes_completed=0))["status"] == "missing_values"


@pytest.mark.skipif(not HAS_MODEL, reason="modele non entraine")
def test_assignment_output_and_atypical_player():
    model = A.load_model()
    ok = A.assign_profile(model, "ST", _history(shots=3, goals=1))
    assert ok["status"] in ("ok", "atypical") and ok["profile"] in T.PROFILE_NAMES["FW"]
    assert "probability" not in ok and 0 <= ok["distance_percentile"] <= 100
    extreme = A.assign_profile(model, "CB", _history(shots=12, goals=6, dribbles_attempted=15, fouls=9, passes_attempted=150,
                                                    passes_completed=60))
    assert extreme["status"] == "atypical" and extreme["warnings"]
    bad = _history() + [{"minutes": 500, "goals": 0, "assists": 0, "shots": 0, "passes_attempted": 1, "passes_completed": 1,
                         "dribbles_attempted": 0, "fouls": 0}]
    assert any("incoherentes" in w for w in A.assign_profile(model, "CM", bad)["warnings"])


@pytest.mark.skipif(not (HAS_MODEL and HAS_DATA), reason="donnees ou modele absents")
def test_footperf_path_reproduces_training_clusters_on_real_profiles():
    model = A.load_model()
    df = F.load_profiles()
    cols = F.feature_columns("footperf")
    for role in F.ROLES:
        part = df[df.role == role].reset_index(drop=True)
        m = model["models"][role]
        expected = m["kmeans"].predict(m["preprocessor"].transform(part[cols]))
        sample = part.sample(40, random_state=2)
        position = {"DF": "CB", "MD": "CM", "FW": "ST"}[role]
        for i, row in sample.iterrows():
            n = int(row.matches)
            record = {"minutes": row.minutes / n, "goals": row.goals / n, "assists": row.assists / n, "shots": row.shots / n,
                      "passes_attempted": row.passes / n, "passes_completed": row.passes_accurate / n,
                      "dribbles_attempted": row.take_ons / n, "fouls": row.fouls / n}
            out = A.assign_profile(model, position, [record] * n)
            assert out["profile_index"] == expected[i], (role, i)
