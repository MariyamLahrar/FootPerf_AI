"""Configuration de test : valeurs isolees, jamais celles de production.

Les variables sont definies AVANT l'import de l'application, car la
configuration est lue au chargement des modules.
"""
import os

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://footperf_app:test@localhost:5432/footperf_ai_test",
)
os.environ["JWT_SECRET_KEY"] = "test-secret-key-only-for-pytest-0123456789abcdef"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
