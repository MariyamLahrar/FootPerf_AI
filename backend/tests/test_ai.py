"""Integration IA (phase 12) : artefacts reels, variables, fuite temporelle, historiques insuffisants,
modeles indisponibles, permissions des six profils, confidentialite et recommandations.

Base de test uniquement (fixture ``api`` : schema isole de footperf_ai_test).
"""
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from app.ai import data, recommendations, runtime, service
from app.models.medical import Injury, InjuryContext, InjurySeverity
from app.models.player_space import WellnessEntry
from app.models.sport import (
    AttendanceStatus, Intensity, Match, MatchPlayerStat, MatchStatus, Player, TrainingAttendance, TrainingSession,
    TrainingStatus, TrainingType,
)
from app.permissions.scopes import ADMIN_AGGREGATE_CAPABILITIES, PROFILE_CAPABILITIES, StaffProfile
from tests.test_staff_space import staff_world  # noqa: F401  (fixture reutilisee)

SECRET = "SECRET-COMMENTAIRE-CONFIDENTIEL"
INJURY = "Entorse-confidentielle"


@pytest.fixture
def ai_world(api, staff_world):  # noqa: F811
    """Historique riche pour la joueuse « me » (equipe A) : 12 matchs, match a venir, 21 jours de suivi."""
    ids = staff_world["ids"]
    now = datetime.now(UTC)
    today = now.date()
    with api.session_factory() as db:
        me = db.get(Player, ids["me"])
        for i in range(12):
            m = Match(team_id=me.team_id, opponent=f"Adv {i}", kickoff_at=now - timedelta(days=200 - 15 * i), season="2026-2027",
                      competition="Ligue test", status=MatchStatus.PLAYED, goals_for=i % 3, goals_against=1)
            db.add(m)
            db.flush()
            db.add(MatchPlayerStat(match_id=m.id, player_id=me.id, is_starter=True, minutes=90, goals=i % 2, assists=1 if i % 4 == 0 else 0,
                                   shots=2, passes_attempted=50, passes_completed=43, dribbles_attempted=1, fouls=1))
        db.add(Match(team_id=me.team_id, opponent="Prochain", kickoff_at=now + timedelta(days=3), season="2026-2027",
                     competition="Ligue test", status=MatchStatus.SCHEDULED, is_home=True))
        # match « futur » marque joue par erreur : ne doit jamais entrer dans les historiques
        future = Match(team_id=me.team_id, opponent="Futur", kickoff_at=now + timedelta(days=10), season="2026-2027",
                       status=MatchStatus.PLAYED, goals_for=5, goals_against=0)
        db.add(future)
        db.flush()
        db.add(MatchPlayerStat(match_id=future.id, player_id=me.id, minutes=90, goals=5, shots=9, passes_attempted=10, passes_completed=1))
        for i in range(21, 0, -1):
            db.add(WellnessEntry(player_id=me.id, entry_date=today - timedelta(days=i), sleep_hours=8 + (0.5 if i % 3 == 0 else 0),
                                 sleep_quality=4, fatigue=2 if i % 2 else 3, stress=2, mood=4, soreness=2, motivation=4))
            s = TrainingSession(team_id=me.team_id, starts_at=now - timedelta(days=i, hours=2), duration_min=60, type=TrainingType.TECHNICAL,
                                intensity=Intensity.MEDIUM, status=TrainingStatus.COMPLETED)
            db.add(s)
            db.flush()
            s.attendance.append(TrainingAttendance(player_id=me.id, status=AttendanceStatus.PRESENT, minutes=60, rpe=5))
        # jour anormal + commentaire confidentiel + dossier medical : jamais lus par l'IA
        db.add(WellnessEntry(player_id=me.id, entry_date=today, sleep_hours=4.5, sleep_quality=1, fatigue=5, stress=2, mood=4,
                             soreness=4, motivation=2, comment=SECRET))
        db.add(WellnessEntry(player_id=me.id, entry_date=today + timedelta(days=1), sleep_hours=12, sleep_quality=5, fatigue=1,
                             stress=1, mood=5, soreness=1, motivation=5))
        db.add(Injury(player_id=me.id, injury_date=today - timedelta(days=30), injury_type=INJURY, body_area="cheville",
                      context=InjuryContext.TRAINING, severity=InjurySeverity.MINOR))
        db.commit()
    return staff_world


def _get(api, url, headers):
    response = api.get(url, headers=headers)
    return response.status_code, response.json()


# ------------------------------------------------------------------ artefacts et variables
def test_real_artifacts_load_once_with_matching_versions():
    perf = runtime.get("performance")
    assert perf["card"]["variant"] == "footperf" and perf is runtime.get("performance")
    assert set(runtime.get("profiling")["models"]) == {"DF", "MD", "FW"}
    assert runtime.get("fatigue")["config"]["seuil_ecart_inhabituel_p95"] == 5.07
    status = runtime.status()
    assert all(m["present"] for m in status["modules"].values()) and status["versions"]["scikit-learn"] == "1.10.0"
    assert "performance_full" not in json.dumps(status)


def test_missing_artifact_gives_unavailable_module_without_result(api, ai_world, monkeypatch):
    monkeypatch.setitem(runtime.ARTIFACTS, "profiling", runtime.MODELS_DIR / "absent_pour_test.joblib")
    monkeypatch.setattr(runtime, "_cache", {k: v for k, v in runtime._cache.items() if k != "profiling"})
    monkeypatch.setattr(runtime, "_errors", {})
    code, body = _get(api, "/api/ai/me", ai_world["h"]["player"])
    assert code == 200
    prof = body["modules"]["profile"]
    assert prof["status"] == "model_unavailable" and prof["available"] is False and prof["data"] == {}
    assert body["modules"]["fatigue"]["status"] == "ok"  # les autres modules restent servis
    assert not any(r["id"] == "profil" for r in body["recommendations"]["items"])
    assert "absent_pour_test.joblib" in prof["message"]


def test_artifact_outside_repository_is_refused(monkeypatch, tmp_path):
    fake = tmp_path / "profiling_footperf.joblib"
    fake.write_bytes(b"not a model")
    monkeypatch.setitem(runtime.ARTIFACTS, "profiling", fake)
    monkeypatch.setattr(runtime, "_cache", {})
    monkeypatch.setattr(runtime, "_errors", {})
    with pytest.raises(runtime.ModelUnavailable, match="refusé"):
        runtime.get("profiling")


def test_field_mapping_matches_ml_functions(api, ai_world):
    runtime.ensure_ml_path()
    from ml.fatigue.detect import RECOVERY
    from ml.profiling.assign import REQUIRED_FIELDS

    perf_card = runtime.get("performance")["card"]
    with api.session_factory() as db:
        me = db.get(Player, ai_world["ids"]["me"])
        history = data.match_history(db, me, before=datetime.now(UTC))
        wellness = data.wellness_records(db, me, date.today())
        sessions = data.session_records(db, me, date.today())
    assert set(REQUIRED_FIELDS) <= set(history[0])
    assert {"date", "minutes", "is_starter", "goals", "assists", "yellow_cards", "red_cards", "passes_attempted", "passes_completed",
            "shots", "dribbles_attempted", "fouls"} <= set(history[0])
    assert set(wellness[0]) == {"entry_date", *RECOVERY}  # ni commentaire ni motivation
    assert set(sessions[0]) == {"date", "rpe", "minutes"}
    assert "comment" not in json.dumps(wellness, default=str)
    assert perf_card["features_order"][-1] == "role"


def test_no_temporal_leakage(api, ai_world):
    with api.session_factory() as db:
        me = db.get(Player, ai_world["ids"]["me"])
        now = datetime.now(UTC)
        history = data.match_history(db, me, before=now + timedelta(days=3))
        assert len(history) == 13 and all(h["date"] < data.naive_utc(now + timedelta(days=3)) for h in history)  # 12 + match de staff_world
        assert all(w["entry_date"] <= date.today() for w in data.wellness_records(db, me, date.today()))
        insights = service.player_insights(db, me, None)
    perf = insights["modules"]["performance"]
    assert perf["status"] == "ok" and perf["data"]["history"]["previous_matches"] == 13
    assert perf["data"]["inputs"]["goals_prev5"] < 5  # le match « futur » (5 buts) n'est pas utilise
    fat = insights["modules"]["fatigue"]
    assert fat["data"]["evaluated_date"] == date.today().isoformat()
    assert fat["data"]["level"] == "ecart_marque"  # le questionnaire de demain (favorable) est ignore


def test_insufficient_history_and_uncovered_positions(api, ai_world):
    with api.session_factory() as db:
        mate = db.get(Player, ai_world["ids"]["mate"])
        keeper = db.get(Player, ai_world["ids"]["keeper"])
        # tous les modules (capacites des agregats ADMIN) : test des statuts, pas des permissions
        mate_out = service.player_insights(db, mate, ADMIN_AGGREGATE_CAPABILITIES)["modules"]
        keeper_out = service.player_insights(db, keeper, ADMIN_AGGREGATE_CAPABILITIES)["modules"]
    assert mate_out["profile"]["status"] == "insufficient_history" and mate_out["profile"]["data"].get("profile") is None
    assert mate_out["performance"]["status"] == "insufficient_history" and "prediction" not in mate_out["performance"]["data"]
    assert mate_out["fatigue"]["status"] == "no_wellness_today" and mate_out["fatigue"]["data"].get("score") is None
    assert keeper_out["profile"]["status"] == "position_not_covered"
    assert keeper_out["performance"]["status"] == "position_not_covered"


# ------------------------------------------------------------------ permissions (six profils)
EXPECTED = {
    "player": {"performance", "profile", "vigilance", "fatigue"},
    "coach": {"performance", "profile", "vigilance", "fatigue"},
    "physical": {"performance", "profile", "vigilance", "fatigue"},
    "analyst": {"performance", "profile"},
    "medical": {"vigilance", "fatigue"},
    "admin": {"performance", "profile"},  # bien-etre individuel refuse a l'ADMIN (matrice documentee)
}


def _insights(api, world, who, player="me"):
    pid = world["ids"][player]
    url = {"player": "/api/ai/me", "admin": f"/api/ai/admin/players/{pid}"}.get(who, f"/api/ai/staff/players/{pid}")
    return _get(api, url, world["h"][who])


@pytest.mark.parametrize("who", list(EXPECTED))
def test_modules_by_profile_and_confidentiality(api, ai_world, who):
    code, body = _insights(api, ai_world, who)
    assert code == 200, body
    assert set(body["modules"]) == EXPECTED[who]
    text = json.dumps(body, ensure_ascii=False)
    assert SECRET not in text and INJURY not in text and "cheville" not in text  # commentaires et dossiers medicaux
    assert "probability" not in text or all(m["data"].get("probability") is None for m in body["modules"].values())
    caps = PROFILE_CAPABILITIES.get({"coach": StaffProfile.COACH, "physical": StaffProfile.PHYSICAL_TRAINER,
                                     "analyst": StaffProfile.PERFORMANCE_ANALYST, "medical": StaffProfile.MEDICAL}.get(who))
    for rec in body["recommendations"]["items"]:
        assert {"category", "priority", "priority_reason", "title", "description", "triggers", "sources", "computed_at"} <= set(rec)
        if caps is not None:
            assert all(recommendations.SOURCE_CAPABILITIES[s] in caps for s in rec["sources"])
    if who == "analyst":  # aucune trace indirecte du bien-etre ou de la charge
        assert "sommeil" not in text.lower() and "fatigue" not in set(body["modules"]) and "wellness" not in text
    if who == "medical":
        assert "prediction" not in text and "ipg" not in text
    if who == "admin":  # ni douleurs, ni fatigue, ni sommeil declares, meme dans les recommandations
        lowered = text.lower()
        assert "douleur" not in lowered and "sommeil" not in lowered and "soreness" not in lowered and "questionnaire" not in lowered


def test_scope_isolation_and_role_checks(api, ai_world):
    ids, h = ai_world["ids"], ai_world["h"]
    assert _get(api, f"/api/ai/staff/players/{ids['rival']}", h["physical"])[0] == 403  # equipe non affectee
    assert _get(api, f"/api/ai/staff/players/{ids['rival']}", h["coach"])[0] == 200    # equipe B affectee
    assert _get(api, f"/api/ai/staff/players/{ids['me']}", h["unlinked"])[0] == 403    # aucun profil staff actif
    assert _get(api, f"/api/ai/staff/players/{ids['me']}", h["player"])[0] == 403      # PLAYER : pas d'acces staff
    assert _get(api, f"/api/ai/admin/players/{ids['me']}", h["coach"])[0] == 403
    assert _get(api, "/api/ai/me", h["coach"])[0] == 403
    assert _get(api, "/api/ai/admin/overview", h["player"])[0] == 403
    assert api.get("/api/ai/me").status_code == 401
    code, body = _get(api, "/api/ai/staff/overview", h["physical"])
    assert code == 200 and {r["player"]["id"] for r in body["players"]} <= {ids["me"], ids["mate"], ids["keeper"]}
    assert _get(api, f"/api/ai/staff/overview?team_id={ids['team_b']}", h["physical"])[0] == 403
    code, body = _get(api, "/api/ai/staff/overview", h["analyst"])
    assert code == 200 and body["modules"] == ["profile"] and all(r["fatigue_level"] is None for r in body["players"])


def test_admin_status_and_aggregates(api, ai_world):
    code, body = _get(api, "/api/ai/admin/overview", ai_world["h"]["admin"])
    assert code == 200 and body["players_analysed"] == 4
    assert body["fatigue_levels"] == {"ecart_marque": 1}
    assert "Nadia" not in json.dumps(body)  # agregats sans liste nominative
    # profils regroupes par groupe de postes du modele : memes effectifs que la liste a plat
    grouped = [n for group in body["profile_groups"].values() for n in group.values()]
    assert sum(grouped) == sum(body["profiles"].values()) and set(body["profile_groups"]) <= {"DF", "MD", "FW"}
    code, status = _get(api, "/api/ai/admin/status", ai_world["h"]["admin"])
    assert code == 200 and status["modules"]["performance"]["artifact"].endswith("performance_footperf.joblib")


# ------------------------------------------------------------------ recommandations
def test_recommendations_are_merged_justified_and_not_duplicated(api, ai_world):
    # les rappels existants lisent la derniere reponse sans borne de date : on retire la reponse future
    # artificielle du jeu de donnees (impossible a saisir dans l'application) pour tester leur fusion
    with api.session_factory() as db:
        db.query(WellnessEntry).filter(WellnessEntry.entry_date > date.today()).delete()
        db.commit()
    code, body = _insights(api, ai_world, "player")
    assert code == 200
    fat = body["modules"]["fatigue"]
    assert fat["data"]["level"] == "ecart_marque" and fat["data"]["probability"] is None
    assert {f["variable"] for f in fat["data"]["factors"] if f["contributing"]} >= {"sleep_hours", "sleep_quality", "fatigue", "soreness"}
    recs = {r["id"]: r for r in body["recommendations"]["items"]}
    assert len(recs) == len(body["recommendations"]["items"])  # un seul par theme
    assert recs["sommeil"]["priority"] == "haute" and recs["fatigue"]["priority"] == "haute"
    assert any(t.startswith("Règle") for t in recs["fatigue"]["triggers"]) and len(recs["fatigue"]["triggers"]) >= 2
    rule_ids = {r["id"] for r in body["recommendations"]["rules"]}
    assert not {"fatigue-high", "soreness-high"} & rule_ids  # rappels absorbes, pas de doublon
    assert {"fatigue-high", "soreness-high"} <= set(body["recommendations"]["absorbed_rules"])
    assert body["modules"]["profile"]["status"] == "ok" and recs["profil"]["priority"] == "info"
    # poste enregistre transmis a cote du profil K-Means ; le nom du profil n'est jamais presente comme le poste
    prof = body["modules"]["profile"]["data"]
    assert prof["position"] and prof["role"] in {"DF", "MD", "FW"}
    assert recs["profil"]["title"].startswith("Profil statistique le plus proche")
    assert "ne remplace pas" in recs["profil"]["description"]
    assert "fatigue" not in {r["id"] for r in body["recommendations"]["items"] if r["priority"] == "info"}
    assert all("diagnostic" not in r["description"].lower() for r in recs.values())
    assert body["modules"]["performance"]["data"]["prediction"] is not None
    assert "PlayeRank" in " ".join(body["modules"]["performance"]["limits"])


def test_favourable_deviation_with_high_value_is_not_an_alert():
    """Valeur elevee (regle) mais meilleure que d'habitude : recommandation d'information, pas d'alerte."""
    at = datetime.now(UTC).isoformat()
    vig = {"available": True, "data": {"flags": [{"key": "fatigue", "message": "Fatigue : valeur declaree elevee (4/5)."}], "indicators": []}}
    fat = {"available": True, "data": {"level": "ecart_favorable", "evaluated_today": True, "factors": [
        {"variable": "fatigue", "z": -2.0, "contributing": True, "direction": "favorable", "explanation": "Fatigue : plus bas que d'habitude"}]}}
    out = recommendations.build({"computed_at": at, "modules": {"vigilance": vig, "fatigue": fat}}, [], None, "player")
    assert [(r["id"], r["priority"]) for r in out["items"]] == [("fatigue", "info")]
