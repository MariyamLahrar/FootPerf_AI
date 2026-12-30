"""Espace STAFF : quatre profils, permissions, isolation entre equipes, confidentialite
medicale, formulaires, persistance, import CSV, rapports et interactions ADMIN / STAFF / PLAYER.

Tous les tests s'executent sur le schema isole de la base de test (fixture ``api``).
"""
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from app.auth.security import hash_password
from app.models.sport import (
    AttendanceStatus,
    Intensity,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    Position,
    StaffMember,
    StaffProfile,
    Team,
    TrainingAttendance,
    TrainingSession,
    TrainingStatus,
    TrainingType,
)
from app.models.user import User, UserRole
from app.permissions.scopes import PROFILE_CAPABILITIES
from tests.conftest import login

PASSWORD = "Staff-profile-42"
WELLNESS = {"sleep_hours": 7.5, "sleep_quality": 4, "fatigue": 2, "stress": 2, "mood": 4, "soreness": 1, "motivation": 5}


def _login(api, email: str, password: str = PASSWORD) -> dict:
    response = api.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def staff_world(api):
    """Equipe A (coach, prepa, analyste, medical) et equipe B (coach, medical uniquement)."""
    now = datetime.now(UTC)
    with api.session_factory() as db:
        team_a = Team(name="Equipe A", category="Senior", season="2026-2027", competition="Ligue test")
        team_b = Team(name="Equipe B", category="U19", season="2026-2027")
        db.add_all([team_a, team_b])
        db.flush()
        coach_user = db.query(User).filter_by(email="staff@example.com").one()
        users = {"coach": coach_user}
        for key in ("physical", "analyst", "medical"):
            users[key] = User(email=f"{key}@example.com", hashed_password=hash_password(PASSWORD), role=UserRole.STAFF)
        unlinked = User(email="unlinked@example.com", hashed_password=hash_password(PASSWORD), role=UserRole.STAFF)
        db.add_all([*users.values(), unlinked])
        db.flush()
        profiles = {"coach": (StaffProfile.COACH, [team_a, team_b]), "physical": (StaffProfile.PHYSICAL_TRAINER, [team_a]),
                    "analyst": (StaffProfile.PERFORMANCE_ANALYST, [team_a]), "medical": (StaffProfile.MEDICAL, [team_a, team_b])}
        for key, (profile, teams) in profiles.items():
            member = StaffMember(first_name=key.title(), last_name="Test", profile=profile, user_id=users[key].id)
            member.teams = teams
            db.add(member)
        player_user = db.query(User).filter_by(email="player@example.com").one()
        me = Player(first_name="Nadia", last_name="Joueuse", primary_position=Position.CM, team_id=team_a.id, user_id=player_user.id, jersey_number=8)
        mate = Player(first_name="Samir", last_name="Coequipier", primary_position=Position.ST, team_id=team_a.id, jersey_number=9)
        keeper = Player(first_name="Gardien", last_name="A", primary_position=Position.GK, team_id=team_a.id, jersey_number=1)
        rival = Player(first_name="Rival", last_name="B", primary_position=Position.CB, team_id=team_b.id, jersey_number=4)
        db.add_all([me, mate, keeper, rival])
        db.flush()
        played = Match(team_id=team_a.id, opponent="Adversaire", kickoff_at=now - timedelta(days=3), season="2026-2027",
                       competition="Ligue test", status=MatchStatus.PLAYED, goals_for=2, goals_against=1)
        match_b = Match(team_id=team_b.id, opponent="Autre", kickoff_at=now - timedelta(days=2), season="2026-2027",
                        status=MatchStatus.PLAYED, goals_for=0, goals_against=0)
        db.add_all([played, match_b])
        db.flush()
        db.add(MatchPlayerStat(match_id=played.id, player_id=me.id, is_starter=True, minutes=90, goals=1, shots=2,
                               shots_on_target=1, passes_attempted=40, passes_completed=32))
        past = TrainingSession(team_id=team_a.id, starts_at=now - timedelta(hours=20), duration_min=60, type=TrainingType.PHYSICAL,
                               intensity=Intensity.HIGH, status=TrainingStatus.COMPLETED)
        session_b = TrainingSession(team_id=team_b.id, starts_at=now - timedelta(days=1), duration_min=60, type=TrainingType.TECHNICAL,
                                    intensity=Intensity.LOW, status=TrainingStatus.COMPLETED)
        db.add_all([past, session_b])
        db.flush()
        past.attendance.append(TrainingAttendance(player_id=me.id, status=AttendanceStatus.PRESENT, minutes=60, distance_km=5.0, rpe=6))
        db.commit()
        ids = {k: str(v.id) for k, v in {"team_a": team_a, "team_b": team_b, "me": me, "mate": mate, "keeper": keeper, "rival": rival,
                                          "played": played, "match_b": match_b, "past": past, "session_b": session_b}.items()}
    headers = {"coach": login(api, "staff"), **{k: _login(api, f"{k}@example.com") for k in ("physical", "analyst", "medical")},
               "unlinked": _login(api, "unlinked@example.com"), "admin": login(api, "admin"), "player": login(api, "player")}
    return {"ids": ids, "h": headers}


# ------------------------------------------------------------------ profils et permissions
def test_permission_matrix_is_documented():
    doc = (Path(__file__).resolve().parents[2] / "docs" / "staff-permissions.md").read_text(encoding="utf-8")
    for profile, capabilities in PROFILE_CAPABILITIES.items():
        line = next(line for line in doc.splitlines() if line.startswith(f"| `{profile.value}`"))
        documented = set(re.findall(r"`([a-z_]+)`", line)) - {profile.value}
        assert documented == {c.value for c in capabilities}, profile


def test_staff_space_requires_staff_role_and_active_profile(api, staff_world):
    h = staff_world["h"]
    assert api.get("/api/staff-space/me", headers=h["admin"]).status_code == 403
    assert api.get("/api/staff-space/me", headers=h["player"]).status_code == 403
    response = api.get("/api/staff-space/me", headers=h["unlinked"])
    assert response.status_code == 403 and response.json()["error"]["code"] == "staff_profile_missing"
    assert api.get("/api/staff-space/me").status_code == 401


def test_menu_adapts_to_each_profile(api, staff_world):
    h = staff_world["h"]
    modules = {k: set(api.get("/api/staff-space/me", headers=h[k]).json()["modules"]) for k in ("coach", "physical", "analyst", "medical")}
    assert "medical" in modules["medical"] and "medical" not in modules["coach"]
    assert "load" in modules["physical"] and "load" not in modules["analyst"]
    assert "statistics" in modules["analyst"] and "statistics" not in modules["medical"]
    assert "wellness" not in modules["analyst"]
    me = api.get("/api/staff-space/me", headers=h["physical"]).json()
    assert me["member"]["profile_label"] == "Préparateur physique" and [t["name"] for t in me["teams"]] == ["Equipe A"]


def test_team_isolation(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    assert api.get(f"/api/staff-space/teams/{ids['team_b']}", headers=h["physical"]).status_code == 403
    assert api.get(f"/api/staff-space/players/{ids['rival']}", headers=h["physical"]).status_code == 403
    assert api.get(f"/api/staff-space/matches/{ids['match_b']}", headers=h["physical"]).status_code == 403
    assert api.get(f"/api/staff-space/trainings/{ids['session_b']}", headers=h["physical"]).status_code == 403
    assert api.get("/api/staff-space/players", params={"team_id": ids["team_b"]}, headers=h["physical"]).status_code == 403
    names = {p["last_name"] for p in api.get("/api/staff-space/players", headers=h["physical"]).json()["items"]}
    assert names == {"Joueuse", "Coequipier", "A"}
    coach_names = {p["last_name"] for p in api.get("/api/staff-space/players", params={"page_size": 50}, headers=h["coach"]).json()["items"]}
    assert "B" in coach_names
    teams = api.get("/api/staff-space/teams", headers=h["coach"]).json()
    assert {t["name"] for t in teams} == {"Equipe A", "Equipe B"}


def test_admin_assignment_changes_staff_scope(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    staff = api.get("/api/staff", headers=h["admin"]).json()
    physical = next(m for m in staff if m["profile"] == "physical_trainer")
    api.patch(f"/api/staff/{physical['id']}", json={"team_ids": [ids["team_a"], ids["team_b"]]}, headers=h["admin"]).raise_for_status()
    assert api.get(f"/api/staff-space/teams/{ids['team_b']}", headers=h["physical"]).status_code == 200


def test_players_list_filters_sort_and_pagination(api, staff_world):
    h = staff_world["h"]
    page = api.get("/api/staff-space/players", params={"sort": "name", "page_size": 2}, headers=h["coach"]).json()
    assert page["total"] == 4 and len(page["items"]) == 2 and page["items"][0]["last_name"] == "A"
    gk = api.get("/api/staff-space/players", params={"position": "Gardiens"}, headers=h["coach"]).json()
    assert [p["primary_position"] for p in gk["items"]] == ["GK"]
    found = api.get("/api/staff-space/players", params={"search": "nadia"}, headers=h["coach"]).json()["items"]
    assert len(found) == 1 and found[0]["stats"]["goals"] == 1
    medical_view = api.get("/api/staff-space/players", headers=h["medical"]).json()["items"]
    assert all(p["stats"] is None for p in medical_view)  # le medical ne voit pas les statistiques


def test_player_360_sections_depend_on_profile(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    analyst = api.get(f"/api/staff-space/players/{ids['me']}", headers=h["analyst"]).json()
    assert "performance" in analyst["sections"] and "wellness" not in analyst and "medical" not in analyst
    assert len(analyst["performance"]["dimensions"]) == 7 and analyst["performance"]["ipg"]["value"] is None
    medical = api.get(f"/api/staff-space/players/{ids['me']}", headers=h["medical"]).json()
    assert "medical" in medical and "statistics" not in medical
    coach = api.get(f"/api/staff-space/players/{ids['me']}", headers=h["coach"]).json()
    assert "medical" not in coach and "wellness" in coach


# ------------------------------------------------------------------ matchs et compositions
def test_coach_manages_match_lineup_and_analyst_stats(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    kickoff = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    created = api.post("/api/staff-space/matches", json={"team_id": ids["team_a"], "opponent": "Nouveau FC", "kickoff_at": kickoff,
                                                          "season": "2026-2027"}, headers=h["coach"])
    assert created.status_code == 201
    assert api.post("/api/staff-space/matches", json={"team_id": ids["team_a"], "opponent": "Interdit", "kickoff_at": kickoff,
                                                       "season": "2026-2027"}, headers=h["analyst"]).status_code == 403
    lineup = {"formation": "4-3-3", "rows": [
        {"player_id": ids["keeper"], "is_starter": True, "position": "GK", "lineup_slot": 0},
        {"player_id": ids["me"], "is_starter": True, "position": "CM", "lineup_slot": 6},
        {"player_id": ids["mate"], "is_starter": False}]}
    detail = api.put(f"/api/staff-space/matches/{ids['played']}/lineup", json=lineup, headers=h["coach"])
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["formation"] == "4-3-3" and len(body["stats"]) == 3
    kept = next(s for s in body["stats"] if s["player_id"] == ids["me"])
    assert kept["goals"] == 1 and kept["lineup_slot"] == 6  # statistiques conservees
    bad = {**lineup, "rows": [{**lineup["rows"][0]}, {**lineup["rows"][1], "lineup_slot": 0}]}
    assert api.put(f"/api/staff-space/matches/{ids['played']}/lineup", json=bad, headers=h["coach"]).status_code == 422
    assert api.put(f"/api/staff-space/matches/{ids['played']}/lineup", json=lineup, headers=h["analyst"]).status_code == 403
    rival = {**lineup, "rows": [*lineup["rows"], {"player_id": ids["rival"], "is_starter": False}]}
    assert api.put(f"/api/staff-space/matches/{ids['played']}/lineup", json=rival, headers=h["coach"]).status_code == 422

    stats = {"rows": [{"player_id": ids["mate"], "minutes": 25, "goals": 1, "shots": 2, "shots_on_target": 1,
                       "passes_attempted": 10, "passes_completed": 8}]}
    saved = api.put(f"/api/staff-space/matches/{ids['played']}/stats", json=stats, headers=h["analyst"])
    assert saved.status_code == 200, saved.text
    too_many = {"rows": [{**stats["rows"][0], "goals": 2, "shots": 3}]}
    assert api.put(f"/api/staff-space/matches/{ids['played']}/stats", json=too_many, headers=h["analyst"]).status_code == 422
    assert api.put(f"/api/staff-space/matches/{ids['played']}/stats", json=stats, headers=h["physical"]).status_code == 403
    # Visible dans l'ADMIN (meme table) et dans le profil du joueur
    admin = api.get(f"/api/matches/{ids['played']}", headers=h["admin"]).json()
    assert next(s for s in admin["stats"] if s["player_id"] == ids["mate"])["goals"] == 1
    player_stats = api.get("/api/player/me/statistics", headers=h["player"]).json()
    assert player_stats["totals"]["goals"] == 1


# ------------------------------------------------------------------ entrainements et GPS
def test_trainings_attendance_and_physical_permissions(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    start = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    payload = {"team_id": ids["team_a"], "starts_at": start, "duration_min": 75, "type": "tactical", "intensity": "medium",
               "objective": "Pressing", "exercises": [{"name": "Rondo 5c2", "duration_min": 15, "intensity": "medium"}]}
    created = api.post("/api/staff-space/trainings", json=payload, headers=h["physical"])
    assert created.status_code == 201 and created.json()["exercises"][0]["name"] == "Rondo 5c2"
    assert api.post("/api/staff-space/trainings", json=payload, headers=h["analyst"]).status_code == 403
    assert any(i["id"] == created.json()["id"] for i in api.get("/api/player/me/trainings", headers=h["player"]).json()["items"])
    cancelled = api.patch(f"/api/staff-space/trainings/{created.json()['id']}", json={"status": "cancelled"}, headers=h["coach"])
    assert cancelled.json()["status"] == "cancelled"

    rows = {"rows": [{"player_id": ids["me"], "status": "present", "minutes": 60, "distance_km": 9.9, "rpe": 9}]}
    coach = api.put(f"/api/staff-space/trainings/{ids['past']}/attendance", json=rows, headers=h["coach"]).json()
    me = next(p for p in coach["players"] if p["id"] == ids["me"])
    assert me["attendance"]["distance_km"] == 5.0 and me["attendance"]["rpe"] == 6  # pas de droit physique : conserve
    physical = api.put(f"/api/staff-space/trainings/{ids['past']}/attendance", json=rows, headers=h["physical"]).json()
    me = next(p for p in physical["players"] if p["id"] == ids["me"])
    assert me["attendance"]["distance_km"] == 9.9 and me["attendance"]["srpe"] == 540
    assert api.put(f"/api/staff-space/trainings/{ids['past']}/attendance", json=rows, headers=h["analyst"]).status_code == 403


def test_gps_csv_import_preview_and_confirm(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    template = api.get("/api/staff-space/trainings/gps-template.csv", params={"session_id": ids["past"]}, headers=h["physical"])
    assert template.status_code == 200 and "distance_km" in template.text
    csv_text = ("numero;joueur;statut;minutes;distance_km;vitesse_max_kmh;sprints;accelerations;rpe;fc_moyenne;fc_max\n"
                "8;;present;60;6,2;31;12;20;7;150;185\n"
                "9;;present;55;6400;30;10;15;6;;\n"
                "77;;present;50;5;28;8;10;5;;\n"
                "8;;present;60;6;30;10;15;6;;\n"
                ";Gardien A;present;60;3,1;22;2;5;4;;\n")
    url = f"/api/staff-space/trainings/{ids['past']}/gps-import"
    preview = api.post(url, json={"csv": csv_text}, headers=h["physical"]).json()
    states = [row["state"] for row in preview["rows"]]
    assert states == ["update", "invalid", "invalid", "duplicate", "ok"] and preview["applied"] is False
    assert "unité attendue km" in preview["rows"][1]["errors"][0]
    assert api.post(url, json={"csv": csv_text}, headers=h["analyst"]).status_code == 403
    assert api.post(url, json={"csv": csv_text}, headers=h["coach"]).status_code == 403
    applied = api.post(url, json={"csv": csv_text, "confirm": True}, headers=h["physical"]).json()
    assert applied["applied"] and applied["summary"]["valid"] == 2
    players = {p["last_name"]: p for p in applied["session"]["players"]}
    assert players["Joueuse"]["attendance"]["distance_km"] == 6.2 and players["A"]["attendance"]["distance_km"] == 3.1
    assert players["Coequipier"]["attendance"] is None  # ligne invalide ignoree


# ------------------------------------------------------------------ bien-etre et confidentialite
def test_wellness_visible_by_profile_and_comments_restricted(api, staff_world):
    h = staff_world["h"]
    api.put("/api/player/me/wellness/today", json={**WELLNESS, "comment": "Douleur au genou"}, headers=h["player"]).raise_for_status()
    coach = api.get("/api/staff-space/wellness", headers=h["coach"]).json()
    entry = next(p for p in coach["players"] if p["name"] == "Nadia Joueuse")["entry"]
    assert entry["score"] == 21 and entry["comment"] is None and coach["comments_visible"] is False
    physical = api.get("/api/staff-space/wellness", headers=h["physical"]).json()
    assert next(p for p in physical["players"] if p["name"] == "Nadia Joueuse")["entry"]["comment"] == "Douleur au genou"
    assert api.get("/api/staff-space/wellness", headers=h["analyst"]).status_code == 403
    assert physical["response_rate"] == pytest.approx(33.3, abs=0.1) and len(physical["series"]) == 30
    # Le staff ne peut pas modifier la reponse du joueur
    assert api.put("/api/player/me/wellness/today", json=WELLNESS, headers=h["coach"]).status_code == 403
    recovery = api.get("/api/staff-space/recovery", headers=h["medical"]).json()
    assert {p["name"] for p in recovery["players"]} >= {"Nadia Joueuse"}


# ------------------------------------------------------------------ suivi medical
def test_medical_record_confidentiality_and_availability_flow(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    injury = {"player_id": ids["mate"], "injury_date": (date.today() - timedelta(days=2)).isoformat(), "injury_type": "Musculaire",
              "body_area": "Ischio-jambiers", "side": "left", "context": "training", "severity": "moderate",
              "expected_return_date": (date.today() + timedelta(days=10)).isoformat(), "confidential_notes": "Observation confidentielle"}
    assert api.post("/api/staff-space/medical/injuries", json=injury, headers=h["coach"]).status_code == 403
    created = api.post("/api/staff-space/medical/injuries", json=injury, headers=h["medical"])
    assert created.status_code == 201, created.text
    record = created.json()
    assert record["confidential_notes"] == "Observation confidentielle" and record["updates"][0]["stage"] == "injured"
    for key in ("coach", "physical", "analyst"):
        assert api.get("/api/staff-space/medical/injuries", headers=h[key]).status_code == 403
        assert api.get(f"/api/staff-space/medical/injuries/{record['id']}", headers=h[key]).status_code == 403
    # Information partageable seulement
    coach_view = api.get("/api/staff-space/availability", headers=h["coach"]).json()
    mate = next(p for p in coach_view["players"] if p["id"] == ids["mate"])
    assert mate["availability"]["status"] == "unavailable" and mate["availability"]["label"] == "Raison médicale"
    assert "Ischio" not in str(coach_view) and "confidentielle" not in str(coach_view)
    admin_absences = api.get("/api/availability/absences", headers=h["admin"]).json()
    assert all(a["note"] is None for a in admin_absences if a["type"] == "medical")
    assert "Ischio" not in str(api.get(f"/api/players/{ids['mate']}", headers=h["admin"]).json())
    # Reprise puis retour a la competition decides par le personnel habilite
    follow = {"update_date": date.today().isoformat(), "stage": "rehab", "return_decision": "cleared_training"}
    assert api.post(f"/api/staff-space/medical/injuries/{record['id']}/updates", json=follow, headers=h["medical"]).status_code == 422
    follow["decided_by"] = "Dr Test"
    updated = api.post(f"/api/staff-space/medical/injuries/{record['id']}/updates", json=follow, headers=h["medical"]).json()
    assert updated["status"] == "return_to_training"
    limited = api.get("/api/staff-space/players", params={"search": "samir"}, headers=h["coach"]).json()["items"][0]
    assert limited["availability"]["status"] == "limited"
    fit = {"update_date": date.today().isoformat(), "stage": "return_to_training", "return_decision": "cleared_match", "decided_by": "Dr Test"}
    final = api.post(f"/api/staff-space/medical/injuries/{record['id']}/updates", json=fit, headers=h["medical"]).json()
    assert final["status"] == "fit" and final["actual_return_date"] == date.today().isoformat()
    available = api.get("/api/staff-space/players", params={"search": "samir"}, headers=h["coach"]).json()["items"][0]
    assert available["availability"]["status"] == "available"
    audit = api.get("/api/staff-space/medical/audit", headers=h["medical"]).json()
    assert {"create", "view", "update"} <= {a["action"] for a in audit}
    assert api.get("/api/staff-space/medical/audit", headers=h["coach"]).status_code == 403


def test_non_medical_absence_by_coach_only(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    payload = {"player_id": ids["me"], "type": "suspension", "start_date": date.today().isoformat(),
               "end_date": (date.today() + timedelta(days=3)).isoformat(), "note": "Carton rouge"}
    assert api.post("/api/staff-space/availability/absences", json=payload, headers=h["analyst"]).status_code == 403
    assert api.post("/api/staff-space/availability/absences", json={**payload, "type": "medical"}, headers=h["coach"]).status_code == 422
    created = api.post("/api/staff-space/availability/absences", json=payload, headers=h["coach"])
    assert created.status_code == 201
    profile = api.get("/api/player/me/profile", headers=h["player"]).json()
    assert profile["availability"]["status"] == "unavailable"


# ------------------------------------------------------------------ analyses, alertes, tableau de bord
def test_analytics_endpoints_and_charts_data(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    stats = api.get("/api/staff-space/statistics", headers=h["analyst"]).json()
    assert stats["team"]["played"] == 1 and stats["matches"][0]["pass_accuracy"] == 80.0
    assert stats["players"][0]["name"] == "Nadia Joueuse" and stats["by_position"][0]["group"] == "Milieux"
    assert api.get("/api/staff-space/statistics", headers=h["medical"]).status_code == 403
    compare = api.get("/api/staff-space/performance/compare", params={"player_ids": [ids["me"], ids["mate"]]}, headers=h["analyst"])
    assert compare.status_code == 200 and len(compare.json()["players"][0]["dimensions"]) == 7
    assert api.get("/api/staff-space/performance/compare", params={"player_ids": [ids["me"], ids["rival"]]},
                   headers=h["analyst"]).status_code == 403
    today = date.today()
    periods = api.get("/api/staff-space/performance/periods", params={"a_from": (today - timedelta(days=60)).isoformat(),
                      "a_to": (today - timedelta(days=30)).isoformat(), "b_from": (today - timedelta(days=29)).isoformat(),
                      "b_to": today.isoformat()}, headers=h["analyst"]).json()
    assert next(r for r in periods["rows"] if r["key"] == "goals")["b"] == 1
    load = api.get("/api/staff-space/load", params={"days": 14}, headers=h["physical"]).json()
    assert len(load["daily"]) == 14 and len(load["heatmap"]["days"]) == 14
    assert api.get("/api/staff-space/load", headers=h["analyst"]).status_code == 403
    for key in ("coach", "physical", "analyst", "medical"):
        overview = api.get("/api/staff-space/overview", headers=h[key])
        assert overview.status_code == 200, (key, overview.text)
    assert "wellness" not in api.get("/api/staff-space/overview", headers=h["analyst"]).json()
    assert "performance" not in api.get("/api/staff-space/overview", headers=h["medical"]).json()
    alerts = api.get("/api/staff-space/alerts", headers=h["physical"]).json()
    assert alerts["rules"] and all(a["category"] != "medical" for a in alerts["items"])
    calendar = api.get("/api/staff-space/calendar", params={"date_from": (today - timedelta(days=7)).isoformat(),
                       "date_to": (today + timedelta(days=7)).isoformat()}, headers=h["physical"]).json()
    assert {e["kind"] for e in calendar} == {"match", "training"}
    assistant = api.get("/api/staff-space/assistant", headers=h["analyst"]).json()
    assert assistant["status"] == "connected" and "medical" in {f["key"] for f in assistant["forbidden"]}


def test_notifications_dedup_and_read(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    kickoff = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    api.post("/api/staff-space/matches", json={"team_id": ids["team_a"], "opponent": "Bientot FC", "kickoff_at": kickoff,
                                                "season": "2026-2027"}, headers=h["coach"]).raise_for_status()
    first = api.get("/api/staff-space/notifications", headers=h["physical"]).json()
    second = api.get("/api/staff-space/notifications", headers=h["physical"]).json()
    assert first["total"] == second["total"] >= 1 and any("Bientot FC" in n["title"] for n in first["items"])
    item = first["items"][0]
    assert api.post(f"/api/staff-space/notifications/{item['id']}/read", headers=h["physical"]).json()["read_at"]
    assert api.post(f"/api/staff-space/notifications/{item['id']}/read", headers=h["coach"]).status_code == 404
    assert api.post("/api/staff-space/notifications/read-all", headers=h["physical"]).status_code == 200
    assert api.get("/api/staff-space/notifications", params={"unread_only": True}, headers=h["physical"]).json()["unread"] == 0


# ------------------------------------------------------------------ rapports
def test_reports_respect_permissions(api, staff_world):
    ids, h = staff_world["ids"], staff_world["h"]
    for path in (f"players/{ids['me']}", f"teams/{ids['team_a']}", f"matches/{ids['played']}", f"trainings/{ids['past']}", "load", "availability"):
        response = api.get(f"/api/staff-space/reports/{path}", params={"format": "pdf"}, headers=h["physical"])
        assert response.status_code == 200 and response.content.startswith(b"%PDF"), path
        csv_response = api.get(f"/api/staff-space/reports/{path}", params={"format": "csv"}, headers=h["physical"])
        assert csv_response.status_code == 200 and "attachment" in csv_response.headers["content-disposition"], path
    assert api.get("/api/staff-space/reports/load", headers=h["analyst"]).status_code == 403
    assert api.get(f"/api/staff-space/reports/teams/{ids['team_b']}", headers=h["physical"]).status_code == 403
    training_csv = api.get(f"/api/staff-space/reports/trainings/{ids['past']}", params={"format": "csv"}, headers=h["analyst"]).text
    assert "distance_km" not in training_csv  # pas de donnees physiques sans view_load


def test_admin_accounts_show_staff_sub_role_and_teams(api, staff_world):
    """Etape 15 : la liste et la fiche des comptes distinguent les sous-roles STAFF et leurs equipes."""
    h = staff_world["h"]
    items = api.get("/api/users", params={"role": "staff", "page_size": 100}, headers=h["admin"]).json()["items"]
    by_email = {u["email"]: u for u in items}
    assert by_email["medical@example.com"]["staff_profile"] == "medical"
    assert by_email["medical@example.com"]["staff_profile_label"] == "Staff médical"
    assert by_email["unlinked@example.com"]["staff_profile"] is None and by_email["unlinked@example.com"]["staff_teams"] == []
    detail = api.get(f"/api/users/{by_email['medical@example.com']['id']}", headers=h["admin"]).json()
    assert detail["staff_member_id"] and detail["staff_teams"] == by_email["medical@example.com"]["staff_teams"]
    assert api.get("/api/users", headers=h["coach"]).status_code == 403  # gestion des comptes : ADMIN seulement
    # un compte STAFF sans profil n'accede a aucune donnee d'equipe (refus par defaut)
    assert api.get("/api/staff-space/me", headers=h["unlinked"]).status_code == 403


def test_overview_statistics_follow_period_team_and_season(api, staff_world):
    """Tests manuels du 30/12 : bilan, buts, precision et resultats doivent suivre la periode ; la disponibilite reste actuelle."""
    ids, h = staff_world["ids"], staff_world["h"]
    now = datetime.now(UTC)
    with api.session_factory() as db:
        old = Match(team_id=ids["team_a"], opponent="Ancien FC", kickoff_at=now - timedelta(days=40), season="2026-2027",
                    status=MatchStatus.PLAYED, goals_for=3, goals_against=0)
        planned = Match(team_id=ids["team_a"], opponent="Sans score", kickoff_at=now - timedelta(days=1), season="2026-2027",
                        status=MatchStatus.SCHEDULED)
        cancelled = Match(team_id=ids["team_a"], opponent="Annule", kickoff_at=now - timedelta(days=1), season="2026-2027",
                          status=MatchStatus.CANCELLED)
        other_season = Match(team_id=ids["team_a"], opponent="Saison passee", kickoff_at=now - timedelta(days=4), season="2025-2026",
                             status=MatchStatus.PLAYED, goals_for=1, goals_against=1)
        db.add_all([old, planned, cancelled, other_season])
        db.flush()
        db.add(MatchPlayerStat(match_id=old.id, player_id=ids["me"], is_starter=True, minutes=90, goals=3, shots=4,
                               shots_on_target=3, passes_attempted=50, passes_completed=45))
        db.commit()

    def get(**params):
        response = api.get("/api/staff-space/overview", params={"season": "2026-2027", **params}, headers=h["coach"])
        assert response.status_code == 200, response.text
        return response.json()

    week, two_months = get(days=7), get(days=60)
    assert week["performance"]["team"]["played"] == 1 and week["performance"]["team"]["goals_for"] == 2
    assert two_months["performance"]["team"]["played"] == 2 and two_months["performance"]["team"]["goals_for"] == 5
    assert "Ancien FC" not in {r["opponent"] for r in week["recent_results"]}
    assert "Ancien FC" in {r["opponent"] for r in two_months["recent_results"]}
    assert "Saison passee" not in {r["opponent"] for r in two_months["recent_results"]}  # filtre saison conserve
    # joues + planifies = matchs de la periode, annules exclus
    k = week["kpis"]
    assert k["matches"] == k["matches_played"] + k["matches_planned"] and k["matches_planned"] == 1
    # situation actuelle : identique quelle que soit la periode
    for key in ("players", "available", "limited", "unavailable"):
        assert week["kpis"][key] == two_months["kpis"][key]
    assert week["period"]["days"] == 7 and not week["period"]["custom"]
    # periode personnalisee : bornes exactes
    start, end = (date.today() - timedelta(days=45)).isoformat(), (date.today() - timedelta(days=35)).isoformat()
    custom = get(date_from=start, date_to=end)
    assert custom["period"]["custom"] and custom["performance"]["team"]["played"] == 1
    assert [r["opponent"] for r in custom["recent_results"]] == ["Ancien FC"]
    # periode sans donnees : aucun match, aucune valeur inventee
    empty = get(date_from=(date.today() - timedelta(days=200)).isoformat(), date_to=(date.today() - timedelta(days=190)).isoformat())
    assert empty["performance"]["team"]["played"] == 0 and empty["recent_results"] == []
    assert empty["performance"]["team"]["pass_accuracy"] is None
    # filtre equipe
    team_b = get(days=7, team_id=ids["team_b"])
    assert [r["opponent"] for r in team_b["recent_results"]] == ["Autre"] and team_b["performance"]["team"]["played"] == 0
    # periode invalide refusee
    assert api.get("/api/staff-space/overview", params={"date_from": start}, headers=h["coach"]).status_code == 422
    assert api.get("/api/staff-space/overview", params={"date_from": end, "date_to": start}, headers=h["coach"]).status_code == 422
