"""Historique de demonstration (etape 14) : le generateur refuse toute base autre que la base de test.

Aucune connexion n'est ouverte : les parametres sont simules (la base principale n'est jamais visee).
"""
import pytest

from app.cli import seed_demo_history as history


class _Settings:
    def __init__(self, environment, url):
        self.environment, self.database_url = environment, url


@pytest.mark.parametrize("environment,url", [
    ("development", "postgresql+psycopg://user@localhost:5432/footperf_ai"),
    ("test", "postgresql+psycopg://user@localhost:5432/footperf_ai"),
    ("production", "postgresql+psycopg://user@localhost:5432/footperf_ai_test"),
])
def test_history_generator_refuses_any_non_test_database(monkeypatch, environment, url):
    monkeypatch.setattr(history, "get_settings", lambda: _Settings(environment, url))
    monkeypatch.setattr(history, "SessionLocal", lambda: pytest.fail("aucune connexion ne doit etre ouverte"))
    with pytest.raises(SystemExit, match="Refus"):
        history.seed()
