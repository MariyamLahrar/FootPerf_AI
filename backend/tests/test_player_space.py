"""Espace PLAYER : donnees personnelles, regles metier, securite et separation entre joueurs."""
from datetime import UTC, date, datetime, timedelta

import pytest

from app.auth.security import hash_password
from app.models.player_space import WellnessEntry
from app.models.sport import (
    AttendanceStatus,
    Intensity,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    Position,
    Team,
    TrainingAttendance,
    TrainingSession,
    TrainingStatus,
    TrainingType,
)
from app.models.user import User, UserRole
from app.services import training_load, wellness
from tests.conftest import login

OTHER_PASSWORD = "Other-player-42"


@pytest.fixture
def world(api):
    """Deux equipes ; player@ (equipe A) et other@ (equipe B), un match et des seances."""
    now = datetime.now(UTC)
    with api.session_factory() as db:
        player_user = db.query(User).filter_by(email="player@example.com").one()
        other_user = User(email="other@example.com", hashed_password=hash_password(OTHER_PASSWORD), role=UserRole.PLAYER)
        db.add(other_user)
        team_a = Team(name="Equipe A", category="Senior", season="2026-2027")
        team_b = Team(name="Equipe B", category="U19", season="2026-2027")
        db.add_all([team_a, team_b])
        db.flush()
        me = Player(first_name="Nadia", last_name="Moi", primary_position=Position.CM, team_id=team_a.id, user_id=player_user.id, jersey_number=8)
        mate = Player(first_name="Coequipier", last_name="Secret", primary_position=Position.ST, team_id=team_a.id, jersey_number=9)
        other = Player(first_name="Autre", last_name="Joueur", primary_position=Position.CB, team_id=team_b.id, user_id=other_user.id)
        db.add_all([me, mate, other])
        db.flush()
        match_a = Match(team_id=team_a.id, opponent="Adversaire A", kickoff_at=now - timedelta(days=3), season="2026-2027",
                        competition="Coupe test", status=MatchStatus.PLAYED, goals_for=2, goals_against=1)
        match_b = Match(team_id=team_b.id, opponent="Adversaire B", kickoff_at=now - timedelta(days=2), season="2026-2027",
                        status=MatchStatus.PLAYED, goals_for=0, goals_against=0)
        upcoming = Match(team_id=team_a.id, opponent="Prochain", kickoff_at=now + timedelta(days=3), season="2026-2027")
        db.add_all([match_a, match_b, upcoming])
        db.flush()
        db.add_all([
            MatchPlayerStat(match_id=match_a.id, player_id=me.id, is_starter=True, minutes=90, goals=1, assists=1, shots=3,
                            shots_on_target=2, passes_attempted=40, passes_completed=34, duels=10, duels_won=6),
            MatchPlayerStat(match_id=match_a.id, player_id=mate.id, is_starter=True, minutes=90, goals=1, shots=5,
                            shots_on_target=3, passes_attempted=20, passes_completed=15, xg=0.8),
            MatchPlayerStat(match_id=match_b.id, player_id=other.id, is_starter=True, minutes=90, passes_attempted=30, passes_completed=20),
        ])
        past = TrainingSession(team_id=team_a.id, starts_at=now - timedelta(days=1), duration_min=60, type=TrainingType.PHYSICAL,
                               intensity=Intensity.HIGH, status=TrainingStatus.COMPLETED)
        absent = TrainingSession(team_id=team_a.id, starts_at=now - timedelta(days=2), duration_min=75, type=TrainingType.TACTICAL,
                                 intensity=Intensity.MEDIUM, status=TrainingStatus.COMPLETED)
        future = TrainingSession(team_id=team_a.id, starts_at=now + timedelta(hours=20), duration_min=90, type=TrainingType.TECHNICAL,
                                 intensity=Intensity.MEDIUM)
        foreign = TrainingSession(team_id=team_b.id, starts_at=now - timedelta(days=1), duration_min=60, type=TrainingType.TECHNICAL,
                                  intensity=Intensity.LOW, status=TrainingStatus.COMPLETED)
        db.add_all([past, absent, future, foreign])
        db.flush()
        past.attendance.append(TrainingAttendance(player_id=me.id, status=AttendanceStatus.PRESENT, distance_km=5.2, max_speed_kmh=30.1))
        absent.attendance.append(TrainingAttendance(player_id=me.id, status=AttendanceStatus.ABSENT))
        db.commit()
        ids = {"match_a": match_a.id, "match_b": match_b.id, "past": past.id, "absent": absent.id, "future": future.id,
               "foreign": foreign.id, "me": me.id, "other": other.id}
    return {"ids": {k: str(v) for k, v in ids.items()}, "headers": login(api, "player"),
            "other": _login_other(api)}


def _login_other(api) -> dict:
    response = api.post("/api/auth/login", json={"email": "other@example.com", "password": OTHER_PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


WELLNESS = {"sleep_hours": 7.5, "sleep_quality": 4, "fatigue": 2, "stress": 2, "mood": 4, "soreness": 1, "motivation": 5}


# ------------------------------------------------------------------ regles pures
def test_wellness_score_and_zones():
    entry = WellnessEntry(entry_date=date.today(), **WELLNESS)
    assert wellness.wellness_score(entry) == 4 + 4 + 4 + 4 + 5
    worst = WellnessEntry(entry_date=date.today(), sleep_hours=4, sleep_quality=1, fatigue=5, stress=5, mood=1, soreness=5, motivation=1)
    assert wellness.wellness_score(worst) == 5
    assert wellness.score_zone(21) == "good" and wellness.score_zone(15) == "watch" and wellness.score_zone(14) == "alert"
    assert set(wellness.entry_flags(worst)) == {"fatigue", "soreness", "stress", "sleep", "mood"}


def test_load_summary_acwr_and_minimum_history():
    today = date(2026, 12, 11)
    assert training_load.load_summary([(today, 400)], today)["acwr"] is None  # historique insuffisant
    items = [(today - timedelta(days=d), 300) for d in (1, 8, 15, 22)] + [(today, 300)]
    summary = training_load.load_summary(items, today)
    assert summary["acute_load"] == 600
    assert summary["chronic_load"] == 375
    assert summary["acwr"] == 1.6 and summary["acwr_zone"] == "high"


# ------------------------------------------------------------------ securite
def test_player_without_profile_gets_clear_error(api):
    response = api.get("/api/player/me/profile", headers=login(api, "player"))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "player_profile_missing"


def test_player_routes_require_player_role(api):
    for role in ("admin", "staff"):
        assert api.get("/api/player/me/dashboard", headers=login(api, role)).status_code == 403
    assert api.get("/api/player/me/dashboard").status_code == 401


def test_player_cannot_reach_admin_or_staff_routes(world, api):
    headers = world["headers"]
    for path in ("/api/players", "/api/teams", "/api/users", "/api/matches", "/api/dashboard/admin", "/api/dashboard/staff",
                 f"/api/players/{world['ids']['other']}", "/api/availability/absences", "/api/reports/players.csv"):
        assert api.get(path, headers=headers).status_code == 403, path
    assert api.put(f"/api/matches/{world['ids']['match_a']}/stats", json={"rows": []}, headers=headers).status_code == 403


def test_profile_only_personal_fields_are_editable(world, api):
    headers = world["headers"]
    profile = api.get("/api/player/me/profile", headers=headers).json()
    assert profile["first_name"] == "Nadia" and profile["team_name"] == "Equipe A"
    ok = api.patch("/api/player/me/profile", json={"nationality": "Maroc"}, headers=headers)
    assert ok.status_code == 200 and ok.json()["nationality"] == "Maroc"
    for forbidden in ({"jersey_number": 99}, {"team_id": world["ids"]["other"]}, {"primary_position": "ST"}, {"role": "admin"}):
        assert api.patch("/api/player/me/profile", json=forbidden, headers=headers).status_code == 422
    assert api.patch("/api/player/me/profile", json={"birth_date": "2024-01-01"}, headers=headers).status_code == 422
    me = api.get("/api/auth/me", headers=headers).json()
    assert me["role"] == "player"


# ------------------------------------------------------------------ matchs et statistiques
def test_statistics_are_personal_and_derived(world, api):
    data = api.get("/api/player/me/statistics", headers=world["headers"]).json()
    totals = data["totals"]
    assert totals["matches"] == 1 and totals["goals"] == 1 and totals["assists"] == 1
    assert totals["pass_accuracy"] == 85.0 and totals["duel_success"] == 60.0
    assert totals["xg"] is None  # valeur manquante non remplacee par zero
    assert totals["dribble_success"] is None
    assert data["position_group"] == "Milieux"
    filtered = api.get("/api/player/me/statistics", params={"competition": "Inexistante"}, headers=world["headers"]).json()
    assert filtered["totals"] is None and filtered["matches"] == []
    assert api.get("/api/player/me/statistics", params={"date_from": "2026-12-10", "date_to": "2026-12-01"},
                   headers=world["headers"]).status_code == 422


def test_match_detail_shows_only_own_individual_stats(world, api):
    response = api.get(f"/api/player/me/matches/{world['ids']['match_a']}", headers=world["headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["my_stats"]["goals"] == 1 and body["team_totals"]["shots"] == 8
    assert "Secret" not in response.text  # aucune statistique nominative d'un coequipier
    listing = api.get("/api/player/me/matches", headers=world["headers"]).json()
    assert {m["opponent"] for m in listing["items"]} == {"Adversaire A", "Prochain"}
    upcoming = api.get("/api/player/me/matches", params={"scope": "upcoming"}, headers=world["headers"]).json()
    assert [m["opponent"] for m in upcoming["items"]] == ["Prochain"]


def test_other_team_match_is_hidden(world, api):
    assert api.get(f"/api/player/me/matches/{world['ids']['match_b']}", headers=world["headers"]).status_code == 404
    assert api.get(f"/api/player/me/matches/{world['ids']['match_a']}", headers=world["other"]).status_code == 404


# ------------------------------------------------------------------ entrainements et RPE
def test_rpe_report_rules_and_srpe(world, api):
    headers, ids = world["headers"], world["ids"]
    saved = api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 7}, headers=headers)
    assert saved.status_code == 200
    assert saved.json()["self_report"]["srpe"] == 7 * 60 and saved.json()["load"] == 420
    assert saved.json()["load_source"] == "self"
    assert saved.json()["attendance"]["distance_km"] == 5.2  # donnees officielles intactes
    updated = api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 6}, headers=headers)
    assert updated.json()["self_report"]["rpe"] == 6
    assert api.put(f"/api/player/me/trainings/{ids['future']}/rpe", json={"rpe": 5}, headers=headers).status_code == 422
    assert api.put(f"/api/player/me/trainings/{ids['absent']}/rpe", json={"rpe": 5}, headers=headers).status_code == 422
    assert api.put(f"/api/player/me/trainings/{ids['foreign']}/rpe", json={"rpe": 5}, headers=headers).status_code == 404
    assert api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 11}, headers=headers).status_code == 422
    listing = api.get("/api/player/me/trainings", headers=headers).json()
    assert len(listing["items"]) == 3 and listing["summary"]["upcoming"] == 1
    assert listing["summary"]["attendance_rate"] == 50.0


def test_rpe_flow_updates_pending_count_load_and_recommendations(world, api):
    """Parcours « Renseigner » : seance en attente -> saisie -> compteur, charge et rappels recalcules."""
    headers, ids = world["headers"], world["ids"]

    def pending_reminders():
        rules = api.get("/api/player/me/recommendations", headers=headers).json()["items"]
        ai = api.get("/api/ai/me", headers=headers).json()["recommendations"]
        return ([r["id"] for r in rules if r["id"] == "rpe-pending"]
                + [r["id"] for r in ai["rules"] if r["id"] == "rpe-pending"])

    before = api.get("/api/player/me/trainings", headers=headers).json()
    target = next(i for i in before["items"] if i["id"] == ids["past"])
    assert before["summary"]["pending_rpe"] == 1 and target["can_report_rpe"] and target["self_report"] is None
    assert target["load"] is None and pending_reminders()
    assert api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 0}, headers=headers).status_code == 422
    assert api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 7.5}, headers=headers).status_code == 422
    # un autre joueur ne peut ni voir ni renseigner cette seance
    assert api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 5}, headers=world["other"]).status_code == 404
    assert api.put(f"/api/player/me/trainings/{ids['past']}/rpe", json={"rpe": 8}, headers=headers).status_code == 200
    after = api.get("/api/player/me/trainings", headers=headers).json()
    target = next(i for i in after["items"] if i["id"] == ids["past"])
    assert after["summary"]["pending_rpe"] == 0 and target["load"] == 8 * 60 and target["load_source"] == "self"
    assert pending_reminders() == []


def test_future_dated_wellness_row_is_never_counted(world, api):
    """Aucune voie d'ecriture ne permet une date future ; une telle ligne ne compterait pas comme questionnaire du jour."""
    with api.session_factory() as db:
        db.add(WellnessEntry(player_id=world["ids"]["me"], entry_date=date.today() + timedelta(days=2), sleep_hours=8,
                             sleep_quality=5, fatigue=1, stress=1, mood=5, soreness=1, motivation=5))
        db.commit()
    overview = api.get("/api/player/me/wellness", headers=world["headers"]).json()
    assert overview["today_entry"] is None and overview["completed_days"] == 0
    assert api.get("/api/player/me/dashboard", headers=world["headers"]).json()["wellness_today"] is False
    rules = api.get("/api/player/me/recommendations", headers=world["headers"]).json()["items"]
    assert any(r["id"] == "wellness-today" for r in rules)


# ------------------------------------------------------------------ bien-etre et recuperation
def test_wellness_daily_upsert_validation_and_isolation(world, api):
    headers = world["headers"]
    first = api.put("/api/player/me/wellness/today", json=WELLNESS, headers=headers)
    assert first.status_code == 200 and first.json()["created"] is True
    assert first.json()["entry"]["score"] == 21 and first.json()["entry"]["zone"] == "good"
    second = api.put("/api/player/me/wellness/today", json={**WELLNESS, "fatigue": 5, "comment": "  Jambes lourdes "}, headers=headers)
    assert second.json()["created"] is False and second.json()["entry"]["fatigue"] == 5
    assert second.json()["entry"]["comment"] == "Jambes lourdes"
    for invalid in ({**WELLNESS, "fatigue": 6}, {**WELLNESS, "sleep_hours": 20}, {**WELLNESS, "entry_date": "2026-01-01"}, {"fatigue": 3}):
        assert api.put("/api/player/me/wellness/today", json=invalid, headers=headers).status_code == 422
    overview = api.get("/api/player/me/wellness", headers=headers).json()
    assert overview["today_entry"]["fatigue"] == 5 and overview["completed_days"] == 1
    assert api.get("/api/player/me/wellness", headers=world["other"]).json()["completed_days"] == 0
    recovery = api.get("/api/player/me/recovery", headers=headers).json()
    assert len(recovery["series"]) == 30
    assert any(m["title"].startswith("Fatigue") for m in recovery["messages"])
    assert "diagnostic" in recovery["disclaimer"]


def test_performance_dimensions_are_explicit(world, api):
    data = api.get("/api/player/me/performance", headers=world["headers"]).json()
    dims = {d["key"]: d for d in data["dimensions"]}
    assert len(dims) == 7
    # un seul match (90 min < 180) : seule la precision de passe est notable -> technique non evaluee
    assert dims["technical"]["status"] == "not_evaluated" and dims["technical"]["score"] is None
    assert dims["physical"]["score"] is None
    assert data["ipg"]["available"] is False and data["ipg"]["status"] == "not_computed"
    other = api.get("/api/player/me/performance", headers=world["other"]).json()
    assert {d["key"]: d for d in other["dimensions"]}["wellbeing"]["score"] is None


# ------------------------------------------------------------------ objectifs, notifications, assistant
def test_goals_progress_and_ownership(world, api):
    headers = world["headers"]
    api.put("/api/player/me/wellness/today", json=WELLNESS, headers=headers)
    deadline = (date.today() + timedelta(days=10)).isoformat()
    created = api.post("/api/player/me/goals", json={"title": "Un questionnaire", "category": "wellness", "metric": "wellness_streak",
                                                     "target_value": 1, "deadline": deadline}, headers=headers)
    assert created.status_code == 201
    goals = api.get("/api/player/me/goals", headers=headers).json()
    assert goals[0]["status"] == "achieved" and goals[0]["progress"] == 100.0
    goal_id = goals[0]["id"]
    assert api.patch(f"/api/player/me/goals/{goal_id}", json={"status": "archived"}, headers=world["other"]).status_code == 404
    assert api.patch(f"/api/player/me/goals/{goal_id}", json={"status": "achieved"}, headers=headers).status_code == 422
    assert api.post("/api/player/me/goals", json={"title": "Passes", "category": "technical", "metric": "pass_accuracy",
                                                  "target_value": 120, "deadline": deadline}, headers=headers).status_code == 422
    archived = api.patch(f"/api/player/me/goals/{goal_id}", json={"status": "archived"}, headers=headers)
    assert archived.json()["status"] == "archived"
    assert api.get("/api/player/me/goals", headers=world["other"]).json() == []


def test_notifications_dedup_read_and_isolation(world, api):
    headers = world["headers"]
    first = api.get("/api/player/me/notifications", headers=headers).json()
    kinds = {n["kind"] for n in first["items"]}
    assert {"match", "training", "wellness", "stats"} <= kinds
    again = api.get("/api/player/me/notifications", headers=headers).json()
    assert again["total"] == first["total"]  # aucune notification en double
    target = first["items"][0]["id"]
    assert api.post(f"/api/player/me/notifications/{target}/read", headers=world["other"]).status_code == 404
    assert api.post(f"/api/player/me/notifications/{target}/read", headers=headers).json()["read_at"] is not None
    assert api.post("/api/player/me/notifications/read-all", headers=headers).json()["updated"] == first["unread"] - 1
    assert api.get("/api/player/me/notifications", headers=headers).json()["unread"] == 0
    other = api.get("/api/player/me/notifications", headers=world["other"]).json()
    assert all(n["link"] != f"/player/matchs/{world['ids']['match_a']}" for n in other["items"])


def test_dashboard_and_recommendations(world, api):
    data = api.get("/api/player/me/dashboard", headers=world["headers"]).json()
    assert data["profile"]["last_name"] == "Moi"
    assert data["kpis"]["goals"] == 1 and data["kpis"]["ipg"] is None
    assert data["next_match"]["opponent"] == "Prochain"
    assert data["wellness_today"] is False
    recs = api.get("/api/player/me/recommendations", headers=world["headers"]).json()
    assert recs["ai"]["available"] is False
    assert all(r["source"] == "rules" and r["rule"] for r in recs["items"])
    assert any(r["id"] == "wellness-today" for r in recs["items"])


def test_assistant_context_is_limited_to_connected_player(world, api):
    from app.chatbot.player_context import build_player_context

    with api.session_factory() as db:
        user = db.query(User).filter_by(email="player@example.com").one()
        context = build_player_context(db, user)
    text = str(context)
    assert context["player_id"] == world["ids"]["me"]
    assert "Secret" not in text and "Autre" not in text
    assert api.get("/api/player/me/assistant", headers=world["headers"]).json()["available"] is True
