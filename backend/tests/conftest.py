"""Configuration de test : valeurs isolees, jamais celles de production.

Les variables sont definies AVANT l'import de l'application, car la
configuration est lue au chargement des modules.

Les tests d'integration (fixture ``api``) utilisent la base PostgreSQL locale dans un schema
temporaire ``pytest_footperf`` cree puis supprime : les donnees reelles ne sont jamais touchees.
"""
import os
from pathlib import Path

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://footperf_app:test@localhost:5432/footperf_ai_test",
)
os.environ["JWT_SECRET_KEY"] = "test-secret-key-only-for-pytest-0123456789abcdef"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.auth.security import hash_password  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402

TEST_SCHEMA = "pytest_footperf"
PASSWORDS = {
    UserRole.ADMIN: "Admin-password-42",
    UserRole.STAFF: "Staff-password-42",
    UserRole.PLAYER: "Player-password-42",
}


def _integration_database_url() -> str | None:
    """URL PostgreSQL locale : variable PG_TEST_URL, sinon DATABASE_URL de backend/.env."""
    if os.environ.get("PG_TEST_URL"):
        return os.environ["PG_TEST_URL"]
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.exists():
        return None
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("DATABASE_URL="):
            return line.split("=", 1)[1].strip()
    return None


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def pg_engine():
    url = _integration_database_url()
    if not url or "CHANGE_ME" in url:
        pytest.skip("PostgreSQL local non configure")
    admin_engine = create_engine(url)
    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
            connection.execute(text(f"CREATE SCHEMA {TEST_SCHEMA}"))
    except Exception as exc:  # pragma: no cover - environnement sans PostgreSQL
        pytest.skip(f"PostgreSQL indisponible : {exc}")
    engine = create_engine(url, connect_args={"options": f"-csearch_path={TEST_SCHEMA}"})
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    with admin_engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
    admin_engine.dispose()


@pytest.fixture
def api(pg_engine):
    """Client API sur un schema PostgreSQL vide contenant un compte par role."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with pg_engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    session_factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)
    with session_factory() as db:
        db.add_all(
            [
                User(email=f"{role.value}@example.com", hashed_password=hash_password(password), role=role)
                for role, password in PASSWORDS.items()
            ]
        )
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            test_client.session_factory = session_factory
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def login(test_client: TestClient, role: str, password: str | None = None) -> dict[str, str]:
    response = test_client.post(
        "/api/auth/login",
        json={"email": f"{role}@example.com", "password": password or PASSWORDS[UserRole(role)]},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
