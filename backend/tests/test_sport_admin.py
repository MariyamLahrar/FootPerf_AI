"""Modules ADMIN : equipes, staff, joueurs, matchs, entrainements, disponibilite, rapports."""
from datetime import UTC, date, datetime, timedelta

import pytest

from app.permissions.scopes import Capability, accessible_team_ids, capabilities_of, require_team_capability
from app.core.errors import AppError
from app.models.user import User
from tests.conftest import login


@pytest.fixture
def admin(api):
    return login(api, "admin")


def _team(api, admin, name="Equipe A", season="2026-2027"):
    response = api.post(
        "/api/teams",
        json={"name": name, "category": "Senior", "season": season, "competition": "Botola Pro"},
        headers=admin,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _player(api, admin, team_id=None, number=None, **extra):
    payload = {"first_name": "Yassine", "last_name": f"Joueur{number or ''}", "primary_position": "CM",
               "team_id": team_id, "jersey_number": number, "birth_date": "2000-05-01", **extra}
    response = api.post("/api/players", json=payload, headers=admin)
    assert response.status_code == 201, response.text
    return response.json()


def _played_match(api, admin, team_id, days_ago=3, goals_for=2, goals_against=1):
    response = api.post(
        "/api/matches",
        json={
            "team_id": team_id, "opponent": "Raja Club", "season": "2026-2027",
            "kickoff_at": (datetime.now(UTC) - timedelta(days=days_ago)).isoformat(),
            "status": "played", "goals_for": goals_for, "goals_against": goals_against,
        },
        headers=admin,
    )
    assert response.status_code == 201, response.text
    return response.json()


# ------------------------------------------------------------------ equipes
def test_team_crud_uniqueness_and_archive(api, admin):
    team = _team(api, admin)
    assert team["status"] == "active" and team["players_count"] == 0
    assert api.post("/api/teams", json={"name": "equipe a", "category": "Senior", "season": "2026-2027"}, headers=admin).status_code == 409
    assert api.post("/api/teams", json={"name": "B", "category": "Senior", "season": "2026-2028"}, headers=admin).status_code == 422

    updated = api.patch(f"/api/teams/{team['id']}", json={"description": "Equipe premiere"}, headers=admin).json()
    assert updated["description"] == "Equipe premiere"
    archived = api.patch(f"/api/teams/{team['id']}", json={"status": "archived"}, headers=admin).json()
    assert archived["status"] == "archived"
    listed = api.get("/api/teams", params={"status": "active"}, headers=admin).json()
    assert listed == []
    filters = api.get("/api/teams/filters", headers=admin).json()
    assert filters["seasons"] == ["2026-2027"]


def test_team_roster_and_staff_assignment_with_detail(api, admin):
    team = _team(api, admin)
    players = [_player(api, admin, number=n) for n in (7, 10)]
    staff = api.post("/api/staff", json={"first_name": "Walid", "last_name": "R", "profile": "coach"}, headers=admin).json()

    assert api.put(f"/api/teams/{team['id']}/players", json={"ids": [p["id"] for p in players]}, headers=admin).status_code == 200
    assert api.put(f"/api/teams/{team['id']}/staff", json={"ids": [staff["id"]]}, headers=admin).status_code == 200
    detail = api.get(f"/api/teams/{team['id']}", headers=admin).json()
    assert detail["team"]["players_count"] == 2 and detail["team"]["staff_count"] == 1
    assert {p["jersey_number"] for p in detail["players"]} == {7, 10}
    assert detail["staff"][0]["teams"][0]["name"] == "Equipe A"

    # Numero en double refuse lors de l'affectation
    clash = _player(api, admin, number=7)
    response = api.put(f"/api/teams/{team['id']}/players", json={"ids": [players[0]["id"], clash["id"]]}, headers=admin)
    assert response.status_code == 409


# ------------------------------------------------------------------ staff
def test_staff_crud_account_link_filters_and_archive(api, admin):
    team_a, team_b = _team(api, admin), _team(api, admin, name="Equipe B")
    staff_user_id = api.get("/api/users", params={"role": "staff"}, headers=admin).json()["items"][0]["id"]
    player_user_id = api.get("/api/users", params={"role": "player"}, headers=admin).json()["items"][0]["id"]

    wrong_role = api.post("/api/staff", json={"first_name": "A", "last_name": "B", "profile": "medical", "user_id": player_user_id}, headers=admin)
    assert wrong_role.status_code == 422
    member = api.post(
        "/api/staff",
        json={"first_name": "Salma", "last_name": "Idrissi", "profile": "medical", "user_id": staff_user_id,
              "team_ids": [team_a["id"], team_b["id"]], "responsibilities": "Suivi medical", "phone": "+212 600 000 000"},
        headers=admin,
    )
    assert member.status_code == 201, member.text
    member = member.json()
    assert member["user_email"] == "staff@example.com" and len(member["teams"]) == 2

    duplicate_link = api.post("/api/staff", json={"first_name": "X", "last_name": "Y", "profile": "coach", "user_id": staff_user_id}, headers=admin)
    assert duplicate_link.status_code == 409
    assert len(api.get("/api/staff", params={"profile": "medical"}, headers=admin).json()) == 1
    assert len(api.get("/api/staff", params={"team_id": team_b["id"]}, headers=admin).json()) == 1
    assert api.get("/api/users", params={"role": "staff", "unlinked": True}, headers=admin).json()["total"] == 0

    updated = api.patch(f"/api/staff/{member['id']}", json={"team_ids": [team_a["id"]], "responsibilities": "Prevention"}, headers=admin).json()
    assert [t["name"] for t in updated["teams"]] == ["Equipe A"] and updated["responsibilities"] == "Prevention"
    archived = api.patch(f"/api/staff/{member['id']}", json={"status": "archived"}, headers=admin).json()
    assert archived["status"] == "archived" and archived["teams"] == []


def test_staff_business_permissions(api, admin):
    team_a, team_b = _team(api, admin), _team(api, admin, name="Equipe B")
    staff_user_id = api.get("/api/users", params={"role": "staff"}, headers=admin).json()["items"][0]["id"]
    api.post("/api/staff", json={"first_name": "P", "last_name": "T", "profile": "physical_trainer",
                                 "user_id": staff_user_id, "team_ids": [team_a["id"]]}, headers=admin)
    with api.session_factory() as db:
        user = db.get(User, __import__("uuid").UUID(staff_user_id))
        assert accessible_team_ids(db, user) == {__import__("uuid").UUID(team_a["id"])}
        caps = capabilities_of(db, user)
        assert Capability.EDIT_PHYSICAL_DATA in caps and Capability.VIEW_MEDICAL not in caps
        require_team_capability(db, user, __import__("uuid").UUID(team_a["id"]), Capability.MANAGE_TRAINING)
        with pytest.raises(AppError):
            require_team_capability(db, user, __import__("uuid").UUID(team_b["id"]), Capability.MANAGE_TRAINING)
        with pytest.raises(AppError):
            require_team_capability(db, user, __import__("uuid").UUID(team_a["id"]), Capability.EDIT_MEDICAL)
        admin_user = db.query(User).filter_by(email="admin@example.com").one()
        assert Capability.VIEW_MEDICAL not in capabilities_of(db, admin_user)
        assert accessible_team_ids(db, admin_user) is None


# ------------------------------------------------------------------ joueurs
def test_player_crud_validation_link_and_filters(api, admin):
    team = _team(api, admin)
    player_user_id = api.get("/api/users", params={"role": "player"}, headers=admin).json()["items"][0]["id"]
    player = _player(api, admin, team_id=team["id"], number=9, user_id=player_user_id, nationality="Maroc",
                     secondary_position="AM", strong_foot="left", height_cm=178, weight_kg=72.5, primary_position="ST")
    assert player["team_name"] == "Equipe A" and player["user_email"] == "player@example.com"
    assert player["availability"]["status"] == "available" and player["age"] >= 25

    invalid = [
        {"first_name": "A", "last_name": "B", "primary_position": "XX"},
        {"first_name": "A", "last_name": "B", "primary_position": "CM", "secondary_position": "CM"},
        {"first_name": "A", "last_name": "B", "primary_position": "CM", "height_cm": 300},
        {"first_name": "A", "last_name": "B", "primary_position": "CM", "birth_date": "2024-01-01"},
    ]
    for payload in invalid:
        assert api.post("/api/players", json=payload, headers=admin).status_code == 422
    assert api.post("/api/players", json={"first_name": "A", "last_name": "B", "primary_position": "CM",
                                          "team_id": team["id"], "jersey_number": 9}, headers=admin).status_code == 409

    _player(api, admin, team_id=team["id"], number=4, primary_position="CB")
    page = api.get("/api/players", params={"team_id": team["id"], "position": "ST"}, headers=admin).json()
    assert page["total"] == 1 and page["items"][0]["jersey_number"] == 9
    assert api.get("/api/players", params={"search": "maroc"}, headers=admin).json()["total"] == 1

    moved = api.patch(f"/api/players/{player['id']}", json={"jersey_number": 11, "weight_kg": 74}, headers=admin).json()
    assert moved["jersey_number"] == 11 and moved["weight_kg"] == 74
    archived = api.patch(f"/api/players/{player['id']}", json={"status": "archived"}, headers=admin).json()
    assert archived["status"] == "archived" and archived["team_id"] is None
    assert api.get("/api/players", headers=admin).json()["total"] == 1
    assert api.get("/api/players", params={"status": "archived"}, headers=admin).json()["total"] == 1


def test_player_csv_import_is_all_or_nothing(api, admin):
    _team(api, admin, name="U19")
    bad = "first_name;last_name;primary_position;team;jersey_number\nAli;Benali;ST;U19;9\nOmar;Zaki;XX;U19;10\n"
    result = api.post("/api/players/import", json={"content": bad}, headers=admin).json()
    assert result["created"] == 0 and result["errors"][0]["line"] == 3
    assert api.get("/api/players", headers=admin).json()["total"] == 0

    good = "﻿first_name,last_name,primary_position,team,jersey_number,weight_kg\nAli,Benali,st,U19,9,70\nOmar,Zaki,GK,,1,\n"
    result = api.post("/api/players/import", json={"content": good}, headers=admin).json()
    assert result == {"created": 2, "errors": []}
    unknown = api.post("/api/players/import", json={"content": "nom;prenom\nA;B\n"}, headers=admin)
    assert unknown.status_code == 422


# ------------------------------------------------------------------ matchs
def test_match_crud_stats_validation_and_derived_indicators(api, admin):
    team = _team(api, admin)
    p1, p2 = _player(api, admin, team_id=team["id"], number=9), _player(api, admin, team_id=team["id"], number=8)
    outsider = _player(api, admin)

    assert api.post("/api/matches", json={"team_id": team["id"], "opponent": "WAC", "season": "2026-2027",
                                          "kickoff_at": datetime.now(UTC).isoformat(), "status": "played"}, headers=admin).status_code == 422
    match = _played_match(api, admin, team["id"])
    assert match["result"] == "W"

    row = {"player_id": p1["id"], "is_starter": True, "minutes": 90, "goals": 2, "assists": 0, "shots": 5,
           "shots_on_target": 3, "passes_attempted": 40, "passes_completed": 32, "duels": 10, "duels_won": 6, "xg": 1.4}
    too_many_goals = api.put(f"/api/matches/{match['id']}/stats", json={"rows": [row, {**row, "player_id": p2["id"], "goals": 1}]}, headers=admin)
    assert too_many_goals.status_code == 422
    inconsistent = api.put(f"/api/matches/{match['id']}/stats", json={"rows": [{**row, "shots_on_target": 9}]}, headers=admin)
    assert inconsistent.status_code == 422
    foreign = api.put(f"/api/matches/{match['id']}/stats", json={"rows": [{**row, "player_id": outsider["id"]}]}, headers=admin)
    assert foreign.status_code == 422

    saved = api.put(f"/api/matches/{match['id']}/stats", json={"rows": [row, {"player_id": p2["id"], "minutes": 25, "assists": 1}]}, headers=admin)
    assert saved.status_code == 200, saved.text
    detail = api.get(f"/api/matches/{match['id']}", headers=admin).json()
    scorer = next(s for s in detail["stats"] if s["player_id"] == p1["id"])
    assert scorer["derived"]["pass_accuracy"] == 80.0 and scorer["derived"]["shot_accuracy"] == 60.0
    assert scorer["derived"]["goals_per90"] == 2.0 and scorer["derived"]["duel_success"] == 60.0
    sub = next(s for s in detail["stats"] if s["player_id"] == p2["id"])
    assert sub["derived"]["pass_accuracy"] is None  # aucune passe saisie : pas d'indicateur invente
    assert detail["totals"]["goals"] == 2 and detail["participants"] == 2

    updated = api.patch(f"/api/matches/{match['id']}", json={"goals_against": 3}, headers=admin).json()
    assert updated["result"] == "L"
    archived = api.post(f"/api/matches/{match['id']}/archive", headers=admin).json()
    assert archived["archived_at"] is not None
    assert api.get("/api/matches", headers=admin).json()["total"] == 0
    player_detail = api.get(f"/api/players/{p1['id']}", headers=admin).json()
    assert player_detail["matches"] == []  # match archive exclu


def test_scheduled_match_rejects_score_and_stats(api, admin):
    team = _team(api, admin)
    player = _player(api, admin, team_id=team["id"], number=5)
    future = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    assert api.post("/api/matches", json={"team_id": team["id"], "opponent": "FUS", "season": "2026-2027",
                                          "kickoff_at": future, "goals_for": 1, "goals_against": 0}, headers=admin).status_code == 422
    match = api.post("/api/matches", json={"team_id": team["id"], "opponent": "FUS", "season": "2026-2027", "kickoff_at": future}, headers=admin).json()
    lineup = api.put(f"/api/matches/{match['id']}/stats", json={"rows": [{"player_id": player["id"], "is_starter": True}]}, headers=admin)
    assert lineup.status_code == 200  # composition sans statistiques autorisee
    stats = api.put(f"/api/matches/{match['id']}/stats", json={"rows": [{"player_id": player["id"], "minutes": 90}]}, headers=admin)
    assert stats.status_code == 422


# ------------------------------------------------------------------ entrainements
def test_training_attendance_physical_data_and_srpe(api, admin):
    team = _team(api, admin)
    p1, p2 = _player(api, admin, team_id=team["id"], number=2), _player(api, admin, team_id=team["id"], number=3)
    session = api.post(
        "/api/trainings",
        json={"team_id": team["id"], "starts_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
              "duration_min": 90, "type": "physical", "intensity": "high", "objective": "Puissance"},
        headers=admin,
    ).json()
    absent_with_data = api.put(f"/api/trainings/{session['id']}/attendance",
                               json={"rows": [{"player_id": p1["id"], "status": "absent", "rpe": 5}]}, headers=admin)
    assert absent_with_data.status_code == 422
    too_long = api.put(f"/api/trainings/{session['id']}/attendance",
                       json={"rows": [{"player_id": p1["id"], "status": "present", "minutes": 120}]}, headers=admin)
    assert too_long.status_code == 422

    saved = api.put(
        f"/api/trainings/{session['id']}/attendance",
        json={"rows": [
            {"player_id": p1["id"], "status": "present", "rpe": 7, "distance_km": 6.2, "max_speed_kmh": 31.5, "sprints": 14, "accelerations": 30},
            {"player_id": p2["id"], "status": "excused"},
        ]},
        headers=admin,
    )
    assert saved.status_code == 200, saved.text
    detail = saved.json()
    row = next(r for r in detail["attendance"] if r["player_id"] == p1["id"])
    assert row["srpe"] == 630  # 7 x 90 minutes
    assert detail["summary"]["attendance_rate"] == 50.0 and detail["summary"]["total_load"] == 630

    cancel = api.patch(f"/api/trainings/{session['id']}", json={"status": "cancelled"}, headers=admin)
    assert cancel.status_code == 409
    completed = api.patch(f"/api/trainings/{session['id']}", json={"status": "completed"}, headers=admin).json()
    assert completed["status"] == "completed" and completed["total_load"] == 630
    calendar = api.get("/api/trainings", params={"date_from": date.today().isoformat()}, headers=admin).json()
    assert calendar["total"] == 0
    perf = api.get("/api/performance/players", params={"team_id": team["id"]}, headers=admin).json()
    trained = next(r for r in perf["players"] if r["player_id"] == p1["id"])
    assert trained["training_load"] == 630 and trained["top_speed_kmh"] == 31.5


# ------------------------------------------------------------------ disponibilite
def test_availability_and_medical_confidentiality(api, admin):
    team = _team(api, admin)
    p1, p2 = _player(api, admin, team_id=team["id"], number=1), _player(api, admin, team_id=team["id"], number=6)
    medical = api.post("/api/availability/absences", json={"player_id": p1["id"], "type": "medical", "start_date": date.today().isoformat()}, headers=admin)
    assert medical.status_code == 403

    with api.session_factory() as db:  # absence medicale saisie hors interface ADMIN (futur staff medical)
        from app.models.sport import PlayerAbsence
        db.add(PlayerAbsence(player_id=__import__("uuid").UUID(p1["id"]), type="medical",
                             start_date=date.today() - timedelta(days=2), note="Diagnostic confidentiel"))
        db.commit()
    suspension = api.post(
        "/api/availability/absences",
        json={"player_id": p2["id"], "type": "suspension", "start_date": date.today().isoformat(),
              "end_date": (date.today() + timedelta(days=7)).isoformat(), "note": "Carton rouge"},
        headers=admin,
    )
    assert suspension.status_code == 201

    summary = api.get("/api/availability/summary", params={"team_id": team["id"]}, headers=admin).json()
    assert summary["available"] == 0 and summary["availability_rate"] == 0.0
    assert summary["by_reason"]["medical"] == 1 and summary["by_reason"]["suspension"] == 1
    absences = api.get("/api/availability/absences", headers=admin).json()
    medical_row = next(a for a in absences if a["type"] == "medical")
    assert medical_row["note"] is None and medical_row["confidential"] is True
    assert "Diagnostic" not in api.get(f"/api/players/{p1['id']}", headers=admin).text
    assert api.patch(f"/api/availability/absences/{medical_row['id']}", json={"end_date": date.today().isoformat()}, headers=admin).status_code == 403

    ended = api.patch(f"/api/availability/absences/{suspension.json()['id']}",
                      json={"end_date": (date.today() - timedelta(days=0)).isoformat()}, headers=admin).json()
    assert ended["is_active"] is True  # la fin incluse aujourd'hui
    unavailable = api.get("/api/players", params={"availability": "unavailable"}, headers=admin).json()
    assert unavailable["total"] == 2


# ------------------------------------------------------------------ dashboard & rapports
def test_dashboard_kpis_charts_and_filters(api, admin):
    team_a, team_b = _team(api, admin), _team(api, admin, name="Equipe B", season="2025-2026")
    _player(api, admin, team_id=team_a["id"], number=1, primary_position="GK")
    _player(api, admin, team_id=team_b["id"], number=9, primary_position="ST")
    _played_match(api, admin, team_a["id"])
    api.post("/api/matches", json={"team_id": team_a["id"], "opponent": "MAS", "season": "2026-2027",
                                   "kickoff_at": (datetime.now(UTC) + timedelta(days=4)).isoformat()}, headers=admin)
    api.post("/api/trainings", json={"team_id": team_a["id"], "starts_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
                                     "duration_min": 75, "type": "tactical", "intensity": "medium"}, headers=admin)

    dashboard = api.get("/api/dashboard/admin", headers=admin).json()
    kpis = dashboard["kpis"]
    assert kpis["players"] == 2 and kpis["teams"] == 2 and kpis["matches"] == 2 and kpis["trainings"] == 1
    assert kpis["availability_rate"] == 100.0 and kpis["unavailable_players"] == 0 and kpis["active_accounts"] == 3
    assert {"label": "Gardiens", "value": 1} in dashboard["charts"]["positions"]
    assert dashboard["charts"]["results"][0]["result"] == "W"
    assert len(dashboard["upcoming_matches"]) == 1 and len(dashboard["upcoming_trainings"]) == 1
    assert dashboard["recent_activity"][0]["actor"] == "admin@example.com"
    assert set(dashboard["filters"]["seasons"]) == {"2026-2027", "2025-2026"}

    filtered = api.get("/api/dashboard/admin", params={"team_id": team_b["id"]}, headers=admin).json()["kpis"]
    assert filtered["players"] == 1 and filtered["matches"] == 0 and filtered["teams"] == 1
    by_season = api.get("/api/dashboard/admin", params={"season": "2026-2027"}, headers=admin).json()["kpis"]
    assert by_season["teams"] == 1 and by_season["players"] == 1
    future = api.get("/api/dashboard/admin", params={"date_from": date.today().isoformat()}, headers=admin).json()["kpis"]
    assert future["matches"] == 1


def test_dashboard_control_centre_aggregates(api, admin):
    """Agregats du centre de pilotage ADMIN : comptes, activite mensuelle, connexions, points d'attention."""
    team = _team(api, admin)
    _player(api, admin, number=7)  # joueur sans equipe -> point d'attention
    _played_match(api, admin, team["id"])
    login(api, "staff")

    dashboard = api.get("/api/dashboard/admin", headers=admin).json()
    accounts = {row["role"]: row["value"] for row in dashboard["charts"]["accounts"]}
    assert accounts == {"admin": 1, "staff": 1, "player": 1}
    monthly = dashboard["charts"]["monthly"]
    assert sum(row["matches"] for row in monthly) == 1 and all(len(row["month"]) == 7 for row in monthly)
    logins = {row["email"] for row in dashboard["recent_logins"]}
    assert {"admin@example.com", "staff@example.com"} <= logins
    assert all("hashed_password" not in row for row in dashboard["recent_logins"])
    titles = [item["title"] for item in dashboard["attention"]]
    assert "1 joueur(s) sans équipe" in titles
    assert any("sans staff" in title for title in titles)


def test_reports_csv_and_pdf(api, admin):
    team = _team(api, admin, name="Équipe Réserve")
    player = _player(api, admin, team_id=team["id"], number=10)
    match = _played_match(api, admin, team["id"])
    api.put(f"/api/matches/{match['id']}/stats", json={"rows": [{"player_id": player["id"], "minutes": 90, "goals": 1, "shots": 2}]}, headers=admin)

    players_csv = api.get("/api/reports/players.csv", headers=admin)
    assert players_csv.status_code == 200 and players_csv.headers["content-type"].startswith("text/csv")
    assert "Équipe Réserve" in players_csv.text and players_csv.text.startswith("﻿nom;prenom")
    assert api.get("/api/reports/teams.csv", headers=admin).text.count("\n") == 2
    stats_csv = api.get("/api/reports/match-stats.csv", params={"team_id": team["id"]}, headers=admin)
    assert "Raja Club" in stats_csv.text
    pdf = api.get(f"/api/reports/teams/{team['id']}.pdf", headers=admin)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-1.4") and pdf.content.rstrip().endswith(b"%%EOF")
    assert "R\xe9serve".encode("latin-1") in pdf.content


def test_admin_endpoints_are_forbidden_for_staff_and_player(api, admin):
    team = _team(api, admin)
    endpoints = [
        ("get", "/api/teams"), ("post", "/api/teams"), ("get", f"/api/teams/{team['id']}"),
        ("get", "/api/staff"), ("post", "/api/staff"), ("get", "/api/players"), ("post", "/api/players/import"),
        ("get", "/api/matches"), ("post", "/api/matches"), ("get", "/api/trainings"), ("post", "/api/trainings"),
        ("get", "/api/performance/players"), ("get", "/api/availability/summary"), ("get", "/api/availability/absences"),
        ("get", "/api/reports/players.csv"), ("get", f"/api/reports/teams/{team['id']}.pdf"), ("get", "/api/dashboard/admin"),
    ]
    for role in ("staff", "player"):
        headers = login(api, role)
        for method, path in endpoints:
            response = getattr(api, method)(path, headers=headers, **({"json": {}} if method == "post" else {}))
            assert response.status_code == 403, (role, method, path, response.status_code)
    for method, path in endpoints[:3]:
        assert getattr(api, method)(path).status_code == 401
