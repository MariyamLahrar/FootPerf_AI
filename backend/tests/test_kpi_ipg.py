"""KPI, 7 dimensions et IPG : formules, bornes, ponderations, donnees manquantes, permissions.

Les tests unitaires n'utilisent aucune base ; les tests d'integration utilisent le schema isole de la
base de test (fixtures ``api`` et ``staff_world``).
"""
from datetime import date, timedelta

import pytest

from app.models.sport import AbsenceType, Player, PlayerAbsence, Position
from app.services import ipg
from tests.test_staff_space import staff_world  # noqa: F401  (fixture partagee)

QUANTILES = {"p10": 10.0, "p25": 20.0, "p50": 30.0, "p75": 40.0, "p90": 50.0}

# Exemple de reference documente dans docs/kpi-ipg.md §6 (milieu, 6 matchs, 12 seances).
EXAMPLE = dict(
    minutes=540, passes_attempted=300, passes_completed=246, dribbles_attempted=9, shots=6, duels=60, duels_won=33,
    team_minutes_possible=630, top_speed=29.4, distance_mean=5.6, sprints_mean=11, physical_sessions=8,
    team_distance=[4.8, 5.0, 5.2, 5.6, 5.9, 6.1], team_sprints=[6, 8, 9, 11, 12, 14], acwr=1.42, monotony=1.3,
    wellness_avg=18.5, wellness_count=12, availability_rate=93.3, active=True, sessions=12, present=11, punctual=10,
    matches=6, clean_matches=5,
)


def _dims(raw: dict, position: Position = Position.CM) -> dict[str, dict]:
    return {d["key"]: d for d in ipg.score_dimensions(raw, position)}


# ------------------------------------------------------------------ outils numeriques
def test_percentile_interpolation_and_bounds():
    assert ipg.percentile_from_quantiles(30.0, QUANTILES) == 50.0
    assert ipg.percentile_from_quantiles(35.0, QUANTILES) == 62.5  # milieu de [p50, p75]
    assert ipg.percentile_from_quantiles(15.0, QUANTILES) == 17.5
    assert ipg.percentile_from_quantiles(5.0, QUANTILES) == 2.5  # pente prolongee sous p10
    # valeurs aberrantes : toujours bornees a [0, 100]
    assert ipg.percentile_from_quantiles(-1e9, QUANTILES) == 0.0
    assert ipg.percentile_from_quantiles(1e9, QUANTILES) == 100.0


def test_percentile_plateau_uses_mean_rank():
    plateau = {"p10": 0.0, "p25": 0.0, "p50": 0.0, "p75": 1.0, "p90": 2.0}
    assert ipg.percentile_from_quantiles(0.0, plateau) == pytest.approx((10 + 25 + 50) / 3, abs=0.1)
    assert ipg.percentile_from_quantiles(-0.5, plateau) == 0.0  # largeur nulle : pas de division par zero


def test_team_percentile_requires_enough_peers():
    assert ipg.team_percentile(5.0, [4.0, 5.0, 6.0]) is None  # moins de MIN_TEAM_PEERS
    assert ipg.team_percentile(5.0, [3.0, 4.0, 5.0, 6.0, 7.0]) == 50.0
    assert ipg.team_percentile(7.0, [3.0, 4.0, 5.0, 6.0, 7.0]) == 90.0
    assert ipg.team_percentile(5.0, [5.0, 5.0, 5.0, 5.0, 5.0]) == 50.0  # egalite parfaite


def test_load_zones_are_bounded():
    assert ipg.acwr_score(1.0) == 100.0
    assert ipg.acwr_score(0.8) == 100.0 and ipg.acwr_score(1.3) == 100.0
    assert ipg.acwr_score(0.6) == 50.0
    assert ipg.acwr_score(1.65) == 50.0
    assert ipg.acwr_score(0.0) == 0.0 and ipg.acwr_score(25.0) == 0.0
    assert ipg.monotony_score(1.0) == 100.0 and ipg.monotony_score(2.0) == 50.0 and ipg.monotony_score(9.0) == 0.0


def test_division_by_zero_returns_none():
    assert ipg.pct(5, 0) is None and ipg.pct(5, None) is None and ipg.pct(None, 10) is None
    assert ipg.per90(3, 0) is None and ipg.per90(3, -10) is None
    assert ipg.pct(150, 100) == 100.0  # incoherence de saisie bornee


# ------------------------------------------------------------------ dimensions
def test_reference_example_dimensions():
    dims = _dims(EXAMPLE)
    assert all(d["status"] == "evaluated" for d in dims.values())
    assert dims["tactical"]["score"] == 70.3  # (55 + 85,7) / 2
    assert dims["wellbeing"]["score"] == 67.5  # (18,5 - 5) / 20 x 100
    assert dims["medical"]["score"] == 93.3
    assert dims["discipline"]["score"] == 88.6  # (91,7 + 90,9 + 83,3) / 3
    assert dims["physiological"]["score"] == 91.5  # (82,9 + 100) / 2
    physical = {k["key"]: k for k in dims["physical"]["kpis"]}
    assert physical["avg_distance"]["score"] == 58.3  # (3 inferieurs + 1 egal / 2) / 6
    for d in dims.values():
        assert 0 <= d["score"] <= 100
        assert all(k["score"] is None or 0 <= k["score"] <= 100 for k in d["kpis"])


def test_missing_data_gives_not_evaluated_never_zero():
    dims = _dims({})
    for d in dims.values():
        assert d["status"] == "not_evaluated" and d["score"] is None
    assert ipg.compute_ipg(list(dims.values()), Position.CM)["value"] is None


def test_minimum_volumes_block_unstable_kpis():
    raw = {**EXAMPLE, "minutes": 90, "passes_attempted": 12, "duels": 4}
    dims = _dims(raw)
    assert dims["technical"]["status"] == "not_evaluated"  # 90 min < 180, 12 passes < 30
    assert {k["key"]: k["score"] for k in dims["tactical"]["kpis"]}["duel_success"] is None  # 4 duels < 15


def test_outliers_cannot_escape_bounds():
    raw = {**EXAMPLE, "passes_completed": 10_000, "top_speed": 300.0, "acwr": 40.0, "monotony": 50.0, "wellness_avg": 99}
    for d in _dims(raw).values():
        assert d["score"] is None or 0 <= d["score"] <= 100


def test_position_changes_reference():
    fw, df = _dims(EXAMPLE, Position.ST), _dims(EXAMPLE, Position.CB)
    assert fw["technical"]["score"] != df["technical"]["score"]  # centiles du role
    keeper = _dims(EXAMPLE, Position.GK)
    assert keeper["technical"]["status"] == keeper["tactical"]["status"] == keeper["physical"]["status"] == "not_evaluated"


# ------------------------------------------------------------------ IPG
def test_weights_sum_to_100_for_every_role():
    for role, weights in ipg.WEIGHTS.items():
        assert sum(weights.values()) == 100, role
        assert set(weights) == {k for k, _ in ipg.DIMENSIONS}


def test_reference_example_ipg_is_reproducible():
    result = ipg.compute_ipg(list(_dims(EXAMPLE).values()), Position.CM)
    assert result["status"] == "complete" and result["coverage"] == 100 and result["confidence"] == "high"
    assert result["value"] == 72.0  # (52x25 + 70,3x20 + 72,2x15 + 91,5x10 + 67,5x10 + 93,3x10 + 88,6x10) / 100


def test_missing_dimension_renormalises_weights_and_flags_partial():
    dims = _dims({**EXAMPLE, "wellness_count": 0, "acwr": None, "monotony": None})
    result = ipg.compute_ipg(list(dims.values()), Position.CM)
    kept = [d for d in dims.values() if d["status"] == "evaluated"]
    weights = ipg.WEIGHTS["MD"]
    expected = round(sum(d["score"] * weights[d["key"]] for d in kept) / sum(weights[d["key"]] for d in kept), 1)
    assert result["value"] == expected
    assert result["status"] == "partial" and result["coverage"] == 80 and result["confidence"] == "medium"
    assert sum(c["effective_weight"] for c in result["contributions"]) == pytest.approx(100, abs=0.2)
    assert {m["key"] for m in result["missing"]} == {"wellbeing", "physiological"}


def test_insufficient_coverage_or_field_dimensions_blocks_ipg():
    only_support = {k: v for k, v in EXAMPLE.items() if k not in ("minutes", "duels", "passes_attempted", "top_speed",
                                                                     "physical_sessions", "team_minutes_possible")}
    result = ipg.compute_ipg(list(_dims(only_support).values()), Position.CM)
    assert result["value"] is None and result["status"] == "not_computed"
    keeper = ipg.compute_ipg(list(_dims(EXAMPLE, Position.GK).values()), Position.GK)
    assert keeper["value"] is None and "gardiens" in keeper["message"]


def test_restricted_dimensions_are_removed_from_score_and_details():
    dims = ipg.restrict(ipg.score_dimensions(EXAMPLE, Position.CM), {"technical", "tactical", "physical", "discipline", "medical"})
    hidden = {d["key"]: d for d in dims if d["status"] == "restricted"}
    assert set(hidden) == {"wellbeing", "physiological"}
    assert all(d["score"] is None and d["kpis"] == [] for d in hidden.values())
    result = ipg.compute_ipg(dims, Position.CM)
    assert {m["key"] for m in result["missing"]} >= {"wellbeing", "physiological"}
    assert all(c["key"] not in hidden for c in result["contributions"])


# ------------------------------------------------------------------ API et permissions
def test_player_performance_exposes_ipg_structure(api, staff_world):  # noqa: F811
    data = api.get("/api/player/me/performance", headers=staff_world["h"]["player"]).json()
    assert len(data["dimensions"]) == 7 and data["role"] == "MD"
    assert {d["status"] for d in data["dimensions"]} <= {"evaluated", "not_evaluated"}
    assert all(d["score"] is None for d in data["dimensions"] if d["status"] == "not_evaluated")
    result = data["ipg"]
    assert result["status"] == "not_computed" and result["value"] is None  # un seul match : couverture insuffisante
    assert len(result["history"]) == 6 and result["weights"] == ipg.WEIGHTS["MD"]
    assert data["dimensions"][0]["kpis"][0]["method"] == "reference"


def test_staff_dimensions_follow_profile_capabilities(api, staff_world):  # noqa: F811
    h, ids = staff_world["h"], staff_world["ids"]
    analyst = api.get(f"/api/staff-space/performance/players/{ids['me']}", headers=h["analyst"]).json()
    status = {d["key"]: d["status"] for d in analyst["dimensions"]}
    assert status["wellbeing"] == status["physiological"] == "restricted"
    hidden = [d for d in analyst["dimensions"] if d["status"] == "restricted"]
    assert all(d["indicators"] == [] and d["kpis"] == [] and d["score"] is None for d in hidden)
    assert all(w["wellness"] is None and w["load"] == 0 for w in analyst["weekly_series"])
    sheet = api.get(f"/api/staff-space/players/{ids['me']}", headers=h["analyst"]).json()["performance"]
    assert {d["key"]: d["status"] for d in sheet["dimensions"]}["wellbeing"] == "restricted"  # fiche 360 aussi
    coach = api.get(f"/api/staff-space/performance/players/{ids['me']}", headers=h["coach"]).json()
    assert {d["key"]: d["status"] for d in coach["dimensions"]}["wellbeing"] != "restricted"
    assert api.get(f"/api/staff-space/performance/players/{ids['me']}", headers=h["medical"]).status_code == 403
    assert api.get(f"/api/staff-space/performance/players/{ids['rival']}", headers=h["physical"]).status_code == 403


def test_staff_ipg_ranking_is_scoped_to_assigned_teams(api, staff_world):  # noqa: F811
    h, ids = staff_world["h"], staff_world["ids"]
    physical = api.get("/api/staff-space/performance/ipg", headers=h["physical"]).json()
    assert {p["player_id"] for p in physical["players"]} == {ids["me"], ids["mate"], ids["keeper"]}
    assert api.get(f"/api/staff-space/performance/ipg?team_id={ids['team_b']}", headers=h["physical"]).status_code == 403
    coach = api.get("/api/staff-space/performance/ipg", headers=h["coach"]).json()
    assert ids["rival"] in {p["player_id"] for p in coach["players"]}
    keepers = api.get("/api/staff-space/performance/ipg?position_group=Gardiens", headers=h["coach"]).json()["players"]
    assert [p["player_id"] for p in keepers] == [ids["keeper"]] and keepers[0]["ipg"] is None
    assert keepers[0]["position_group_mean"] is None  # jamais de moyenne de groupe sous 3 joueurs
    analyst = api.get("/api/staff-space/performance/ipg", headers=h["analyst"]).json()
    assert all(p["dimension_status"]["wellbeing"] == "restricted" for p in analyst["players"])
    assert api.get("/api/staff-space/performance/ipg", headers=h["medical"]).status_code == 403
    assert api.get("/api/staff-space/performance/ipg", headers=h["player"]).status_code == 403


def test_admin_ipg_endpoints_and_role_isolation(api, staff_world):  # noqa: F811
    h, ids = staff_world["h"], staff_world["ids"]
    ranking = api.get("/api/performance/ipg", headers=h["admin"])
    assert ranking.status_code == 200 and len(ranking.json()["players"]) == 4
    detail = api.get(f"/api/performance/players/{ids['me']}", headers=h["admin"]).json()
    # bien-etre individuel refusé à l'ADMIN (docs/staff-permissions.md) : dimension masquee, IPG renormalise
    assert {d["key"]: d["status"] for d in detail["dimensions"]}["wellbeing"] == "restricted"
    assert api.get("/api/performance/ipg/methodology", headers=h["admin"]).json()["provisional_weights"] is True
    for role in ("coach", "player"):
        assert api.get("/api/performance/ipg", headers=h[role]).status_code == 403
        assert api.get(f"/api/performance/players/{ids['me']}", headers=h[role]).status_code == 403


def test_scores_do_not_leak_medical_details(api, staff_world):  # noqa: F811
    h, ids = staff_world["h"], staff_world["ids"]
    with api.session_factory() as db:
        player = db.get(Player, ids["me"])
        db.add(PlayerAbsence(player_id=player.id, type=AbsenceType.MEDICAL, start_date=date.today() - timedelta(days=4),
                             end_date=date.today() - timedelta(days=2), note="Entorse cheville droite"))
        db.commit()
    for role in ("analyst", "coach"):
        response = api.get(f"/api/staff-space/performance/players/{ids['me']}", headers=h[role])
        text = response.text.lower()
        assert "entorse" not in text and "cheville" not in text and '"type":"medical"' not in text.replace(" ", "")
        medical = {d["key"]: d for d in response.json()["dimensions"]}["medical"]
        assert {i["key"] for i in medical["indicators"]} == {"availability_rate", "unavailable_days"}
    own = api.get("/api/player/me/performance", headers=h["player"]).json()
    medical = {d["key"]: d for d in own["dimensions"]}["medical"]
    assert {i["key"]: i["value"] for i in medical["indicators"]}["unavailable_days"] == 3
