"""Configuration de test : valeurs isolees, jamais celles de production.

Les variables sont definies AVANT l'import de l'application, car la configuration est lue au
chargement des modules.

Les tests d'integration utilisent EXCLUSIVEMENT la base de test ``footperf_ai_test``
(DATABASE_URL de backend/.env.test, ou TEST_DATABASE_URL), dans un schema temporaire
``pytest_footperf`` cree puis supprime. La session de tests s'arrete immediatement si l'URL
designe la base principale ou une base sans suffixe ``_test``.
"""
import os
from pathlib import Path

from app.core.db_safety import UnsafeDatabaseError, assert_test_database

TEST_ENV_FILE = Path(__file__).resolve().parents[1] / ".env.test"


def _test_database_url() -> str | None:
    if os.environ.get("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    if not TEST_ENV_FILE.exists():
        return None
    for line in TEST_ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("DATABASE_URL="):
            return line.split("=", 1)[1].strip()
    return None


TEST_DATABASE_URL = _test_database_url()
if TEST_DATABASE_URL:
    try:
        assert_test_database(TEST_DATABASE_URL, "pytest")
    except UnsafeDatabaseError as exc:
        raise SystemExit(str(exc)) from None

os.environ["ENVIRONMENT"] = "test"
# Sans base de test configuree, une URL factice (non joignable) : les tests d'integration sont ignores.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "postgresql+psycopg://nobody:nobody@localhost:1/footperf_unconfigured_test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-only-for-pytest-0123456789abcdef"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ.pop("FOOTPERF_ENV_FILE", None)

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




@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def pg_engine():
    url = TEST_DATABASE_URL
    if not url or "CHANGE_ME" in url:
        pytest.skip("Base de test non configuree (backend/.env.test)")
    assert_test_database(url, "pytest")  # double controle avant tout DROP / TRUNCATE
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
