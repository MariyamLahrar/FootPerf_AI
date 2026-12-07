import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.security import create_access_token, get_access_token_subject, hash_password
from app.core.database import Base, get_db
from app.main import app
from app.models.user import User, UserRole


@pytest.fixture
def auth_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    with testing_session() as db:
        db.add_all(
            [
                User(
                    email="admin@example.com",
                    hashed_password=hash_password("FootPerf-admin-42!"),
                    role=UserRole.ADMIN,
                ),
                User(
                    email="staff@example.com",
                    hashed_password=hash_password("FootPerf-staff-42!"),
                    role=UserRole.STAFF,
                ),
                User(
                    email="player@example.com",
                    hashed_password=hash_password("FootPerf-player-42!"),
                    role=UserRole.PLAYER,
                ),
            ]
        )
        db.commit()

    def override_get_db():
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_password_hash_and_access_token_round_trip():
    password = "FootPerf-test-42!"
    hashed = hash_password(password)

    assert hashed != password
    assert get_access_token_subject(create_access_token("user-id")) == "user-id"


def test_login_and_current_user_use_database_role(auth_client):
    login_response = auth_client.post(
        "/api/auth/login",
        json={"email": "PLAYER@example.com", "password": "FootPerf-player-42!"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    current_user = auth_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert current_user.status_code == 200
    assert current_user.json()["email"] == "player@example.com"
    assert current_user.json()["role"] == "player"


def test_login_rejects_incorrect_password(auth_client):
    response = auth_client.post(
        "/api/auth/login",
        json={"email": "player@example.com", "password": "Incorrect-42!"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_protected_endpoint_requires_a_bearer_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_invalid_access_token_is_rejected():
    from app.core.errors import AppError

    with pytest.raises(AppError) as error:
        get_access_token_subject("invalid.token.value")
    assert error.value.code == "unauthorized"


def test_each_role_can_only_open_its_own_dashboard(auth_client):
    role_paths = {
        "admin": ("/api/dashboard/admin", "FootPerf-admin-42!"),
        "staff": ("/api/dashboard/staff", "FootPerf-staff-42!"),
        "player": ("/api/dashboard/player", "FootPerf-player-42!"),
    }
    for role, (allowed_path, password) in role_paths.items():
        login = auth_client.post(
            "/api/auth/login",
            json={"email": f"{role}@example.com", "password": password},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        assert auth_client.get(allowed_path, headers=headers).status_code == 200
        for other_role in set(role_paths) - {role}:
            response = auth_client.get(
                f"/api/dashboard/{other_role}",
                headers=headers,
            )
            assert response.status_code == 403
            assert response.json()["error"]["code"] == "forbidden"

        if role == "admin":
            summary = auth_client.get(allowed_path, headers=headers).json()
            assert summary["kpis"] == {
                "total_users": 3,
                "admins": 1,
                "staff": 1,
                "players": 1,
                "active_users": 3,
            }
            assert len(summary["recent_users"]) == 3
        else:
            summary = auth_client.get(allowed_path, headers=headers).json()
            assert summary["kpis"] == {}
            assert summary["empty_message"]


def _headers(client, role: str) -> dict[str, str]:
    login = client.post(
        "/api/auth/login",
        json={"email": f"{role}@example.com", "password": f"FootPerf-{role}-42!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_admin_lists_users_with_role_filter(auth_client):
    headers = _headers(auth_client, "admin")
    all_users = auth_client.get("/api/users", headers=headers)
    assert all_users.status_code == 200
    assert len(all_users.json()) == 3
    assert all("hashed_password" not in user for user in all_users.json())

    players = auth_client.get("/api/users", params={"role": "player"}, headers=headers)
    assert [user["email"] for user in players.json()] == ["player@example.com"]


def test_staff_and_player_cannot_list_users(auth_client):
    for role in ("staff", "player"):
        response = auth_client.get("/api/users", headers=_headers(auth_client, role))
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "forbidden"


def test_demo_account_emails_pass_login_validation():
    from app.cli.seed_demo_users import DEMO_ACCOUNTS
    from app.schemas.auth import LoginRequest

    for email in DEMO_ACCOUNTS.values():
        assert LoginRequest(email=email, password="Demo-password-42").email == email
