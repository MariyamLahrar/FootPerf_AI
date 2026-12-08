"""Gestion des comptes, mots de passe et sessions (PostgreSQL reel, schema isole)."""
from tests.conftest import login


def _create(api, headers, email="nouveau@example.com", role="staff"):
    response = api.post(
        "/api/users",
        json={"email": email, "first_name": "Nadia", "last_name": "Alami", "role": role},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_admin_creates_account_with_temporary_password_and_forced_change(api):
    admin = login(api, "admin")
    created = _create(api, admin)
    assert created["user"]["must_change_password"] is True
    temporary = created["temporary_password"]
    assert len(temporary) == 16

    login_response = api.post("/api/auth/login", json={"email": "nouveau@example.com", "password": temporary})
    assert login_response.status_code == 200
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}
    blocked = api.get("/api/dashboard/staff", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "password_change_required"

    weak = api.post("/api/auth/change-password", json={"current_password": temporary, "new_password": "court"}, headers=headers)
    assert weak.status_code == 422
    changed = api.post(
        "/api/auth/change-password",
        json={"current_password": temporary, "new_password": "Nouveau-mot-2026"},
        headers=headers,
    )
    assert changed.status_code == 200
    headers = {"Authorization": f"Bearer {changed.json()['access_token']}"}
    assert api.get("/api/dashboard/staff", headers=headers).status_code == 200


def test_duplicate_email_and_invalid_payload_are_rejected(api):
    admin = login(api, "admin")
    duplicate = api.post("/api/users", json={"email": "STAFF@example.com", "role": "staff"}, headers=admin)
    assert duplicate.status_code == 409
    invalid = api.post("/api/users", json={"email": "pas-un-email", "role": "coach"}, headers=admin)
    assert invalid.status_code == 422


def test_search_filters_and_pagination(api):
    admin = login(api, "admin")
    for index in range(12):
        _create(api, admin, email=f"joueur{index:02d}@example.com", role="player")
    page = api.get("/api/users", params={"role": "player", "page": 2, "page_size": 5}, headers=admin).json()
    assert page["total"] == 13 and len(page["items"]) == 5 and page["page"] == 2
    search = api.get("/api/users", params={"search": "joueur07"}, headers=admin).json()
    assert [user["email"] for user in search["items"]] == ["joueur07@example.com"]
    by_name = api.get("/api/users", params={"search": "nadia"}, headers=admin).json()
    assert by_name["total"] == 12


def test_deactivation_blocks_login_and_existing_tokens(api):
    admin = login(api, "admin")
    player_headers = login(api, "player")
    player_id = api.get("/api/auth/me", headers=player_headers).json()["id"]

    response = api.patch(f"/api/users/{player_id}", json={"is_active": False}, headers=admin)
    assert response.status_code == 200 and response.json()["is_active"] is False
    assert api.get("/api/auth/me", headers=player_headers).status_code == 401
    assert api.post("/api/auth/login", json={"email": "player@example.com", "password": "Player-password-42"}).status_code == 401
    inactive = api.get("/api/users", params={"status": "inactive"}, headers=admin).json()
    assert [user["email"] for user in inactive["items"]] == ["player@example.com"]

    api.patch(f"/api/users/{player_id}", json={"is_active": True}, headers=admin)
    assert api.get("/api/auth/me", headers=login(api, "player")).status_code == 200


def test_last_active_admin_is_protected(api):
    admin = login(api, "admin")
    admin_id = api.get("/api/auth/me", headers=admin).json()["id"]
    assert api.patch(f"/api/users/{admin_id}", json={"is_active": False}, headers=admin).status_code == 409
    assert api.patch(f"/api/users/{admin_id}", json={"role": "staff"}, headers=admin).status_code == 409

    second = _create(api, admin, email="admin2@example.com", role="admin")
    # Un autre administrateur actif existe : il peut etre retrograde, mais pas soi-meme.
    response = api.patch(f"/api/users/{second['user']['id']}", json={"role": "staff"}, headers=admin)
    assert response.status_code == 200 and response.json()["role"] == "staff"


def test_reset_password_revokes_sessions(api):
    admin = login(api, "admin")
    staff = login(api, "staff")
    refresh_cookie = api.cookies.get("footperf_refresh")
    staff_id = api.get("/api/auth/me", headers=staff).json()["id"]
    reset = api.post(f"/api/users/{staff_id}/reset-password", headers=admin)
    assert reset.status_code == 200
    api.cookies.set("footperf_refresh", refresh_cookie, path="/api/auth")
    assert api.post("/api/auth/refresh").status_code == 401
    assert api.post("/api/auth/login", json={"email": "staff@example.com", "password": "Staff-password-42"}).status_code == 401
    new_login = api.post("/api/auth/login", json={"email": "staff@example.com", "password": reset.json()["temporary_password"]})
    assert new_login.status_code == 200


def test_refresh_rotation_logout_and_reuse_detection(api):
    login(api, "player")
    first = api.cookies.get("footperf_refresh")
    assert first
    refreshed = api.post("/api/auth/refresh")
    assert refreshed.status_code == 200 and refreshed.json()["access_token"]
    second = api.cookies.get("footperf_refresh")
    assert second and second != first

    # Rejouer l'ancien jeton : detecte comme vol, toutes les sessions sont revoquees.
    api.cookies.clear()
    api.cookies.set("footperf_refresh", first, path="/api/auth")
    assert api.post("/api/auth/refresh").status_code == 401
    api.cookies.clear()
    api.cookies.set("footperf_refresh", second, path="/api/auth")
    assert api.post("/api/auth/refresh").status_code == 401

    login(api, "player")
    assert api.post("/api/auth/logout").status_code == 204
    assert api.post("/api/auth/refresh").status_code == 401


def test_profile_update_and_wrong_current_password(api):
    headers = login(api, "admin")
    response = api.patch("/api/auth/me", json={"first_name": "Mariyam", "last_name": "Lahrar"}, headers=headers)
    assert response.status_code == 200 and response.json()["first_name"] == "Mariyam"
    assert api.patch("/api/auth/me", json={"email": "staff@example.com"}, headers=headers).status_code == 409
    wrong = api.post(
        "/api/auth/change-password",
        json={"current_password": "Mauvais-mdp-1", "new_password": "Nouveau-mot-2026"},
        headers=headers,
    )
    assert wrong.status_code == 400


def test_non_admin_roles_cannot_manage_accounts(api):
    for role in ("staff", "player"):
        headers = login(api, role)
        assert api.get("/api/users", headers=headers).status_code == 403
        assert api.post("/api/users", json={"email": "x@example.com", "role": "admin"}, headers=headers).status_code == 403
