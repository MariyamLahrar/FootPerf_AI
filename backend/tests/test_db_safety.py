"""Garde-fous de la base principale.

Les verifications de refus utilisent des URL pointant vers un port injoignable (localhost:1) :
meme si un garde-fou etait defaillant, aucune base reelle ne pourrait etre modifiee.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.core import db_safety
from app.core.db_safety import UnsafeDatabaseError, assert_test_database, is_protected, require_destructive_authorization

BACKEND = Path(__file__).resolve().parents[1]
FAKE_MAIN = "postgresql+psycopg://nobody:nobody@localhost:1/footperf_ai"
FAKE_TEST = "postgresql+psycopg://nobody:nobody@localhost:1/footperf_ai_test"


def test_main_database_is_protected():
    assert is_protected(FAKE_MAIN)
    assert not is_protected(FAKE_TEST)


def test_extra_protected_databases(monkeypatch):
    monkeypatch.setenv("PROTECTED_DATABASES", "autre_base")
    assert is_protected("postgresql+psycopg://u:p@localhost/autre_base")


@pytest.mark.parametrize("url", [FAKE_MAIN, "postgresql+psycopg://u:p@localhost/footperf_dev", "postgresql+psycopg://u:p@localhost/postgres"])
def test_tests_refuse_non_test_databases(url):
    with pytest.raises(UnsafeDatabaseError):
        assert_test_database(url, "test")


def test_test_database_accepted():
    assert assert_test_database(FAKE_TEST, "test") == "footperf_ai_test"


def test_destructive_operation_refused_without_authorization(monkeypatch):
    monkeypatch.delenv(db_safety.AUTHORIZATION_ENV, raising=False)
    with pytest.raises(UnsafeDatabaseError):
        require_destructive_authorization(FAKE_MAIN, "test")


def test_destructive_operation_refused_when_not_interactive(monkeypatch):
    """Meme avec la variable d'autorisation, un processus non interactif est refuse."""
    monkeypatch.setenv(db_safety.AUTHORIZATION_ENV, "footperf_ai")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    with pytest.raises(UnsafeDatabaseError):
        require_destructive_authorization(FAKE_MAIN, "test")


def test_destructive_operation_allowed_on_test_database():
    assert require_destructive_authorization(FAKE_TEST, "test") is False


def _run(args: list[str], database_url: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": database_url, "JWT_SECRET_KEY": "x" * 40, "ENVIRONMENT": "development",
           "PYTHONIOENCODING": "utf-8"}
    env.pop(db_safety.AUTHORIZATION_ENV, None)
    env.pop("FOOTPERF_ENV_FILE", None)
    return subprocess.run([sys.executable, *args], cwd=BACKEND, env=env, capture_output=True, text=True,
                          timeout=120, stdin=subprocess.DEVNULL)


@pytest.mark.parametrize("command", [["downgrade", "-1"], ["downgrade", "base"], ["stamp", "base"]])
def test_alembic_destructive_commands_refused_on_main(command):
    result = _run(["-m", "alembic", *command], FAKE_MAIN)
    assert result.returncode != 0
    assert "refusee sur la base principale" in result.stderr + result.stdout


def test_destructive_seed_refused_on_main():
    result = _run(["-m", "app.cli.seed_demo_data", "--reset"], FAKE_MAIN)
    assert result.returncode != 0
    assert "refusee sur la base principale" in result.stderr + result.stdout


def test_pytest_refuses_main_database():
    env = {**os.environ, "TEST_DATABASE_URL": FAKE_MAIN, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_core.py"], cwd=BACKEND, env=env,
                            capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert result.returncode != 0
    assert "base PRINCIPALE" in result.stderr + result.stdout


def test_test_backend_refuses_main_database():
    env = {**os.environ, "DATABASE_URL": FAKE_MAIN, "ENVIRONMENT": "test", "JWT_SECRET_KEY": "x" * 40, "PYTHONIOENCODING": "utf-8"}
    env.pop("FOOTPERF_ENV_FILE", None)
    result = subprocess.run([sys.executable, "-c", "import app.main"], cwd=BACKEND, env=env, capture_output=True,
                            text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert result.returncode != 0
    assert "base PRINCIPALE" in result.stderr
