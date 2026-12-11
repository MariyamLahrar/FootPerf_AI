"""Garde-fous applicatifs autour de la base PostgreSQL principale.

Regles (voir docs/database-safety.md et CLAUDE.md) :
- la base principale (``footperf_ai`` et toute base listee dans PROTECTED_DATABASES) ne doit
  jamais etre utilisee par les tests ;
- une base de test doit porter un nom se terminant par ``_test`` ;
- toute operation destructive sur une base protegee exige une autorisation explicite et
  interactive du proprietaire du projet (variable d'environnement + confirmation au clavier).

Ces controles s'ajoutent aux protections installees dans PostgreSQL (permissions, triggers
d'evenement du schema ``footperf_guard``) : ils ne les remplacent pas.
"""
from __future__ import annotations

import os
import sys

from sqlalchemy.engine import URL, make_url

MAIN_DATABASE = "footperf_ai"
TEST_SUFFIX = "_test"
AUTHORIZATION_ENV = "FOOTPERF_DESTRUCTIVE_AUTHORIZATION"
# Valeur de session reconnue par les triggers PostgreSQL du schema footperf_guard.
GUARD_SETTING = "footperf.allow_destructive"
GUARD_VALUE = "authorized-by-owner"


class UnsafeDatabaseError(RuntimeError):
    """Operation refusee : elle viserait une base protegee."""


def _url(value: str | URL) -> URL:
    return value if isinstance(value, URL) else make_url(value)


def database_name(url: str | URL) -> str:
    return (_url(url).database or "").strip()


def protected_databases() -> set[str]:
    extra = {name.strip() for name in os.environ.get("PROTECTED_DATABASES", "").split(",") if name.strip()}
    return {MAIN_DATABASE} | extra


def is_protected(url: str | URL) -> bool:
    return database_name(url).lower() in {name.lower() for name in protected_databases()}


def is_test_database(url: str | URL) -> bool:
    name = database_name(url).lower()
    return name.endswith(TEST_SUFFIX) and not is_protected(url)


def assert_test_database(url: str | URL, context: str) -> str:
    """Refuse de continuer si l'URL ne designe pas une base de test. Retourne le nom de la base."""
    name = database_name(url)
    if is_protected(url):
        raise UnsafeDatabaseError(
            f"{context} : refuse, la base cible '{name}' est la base PRINCIPALE. "
            "Les tests doivent utiliser footperf_ai_test (backend/.env.test)."
        )
    if not is_test_database(url):
        raise UnsafeDatabaseError(
            f"{context} : refuse, la base cible '{name}' n'est pas une base de test (suffixe '{TEST_SUFFIX}' requis)."
        )
    return name


def require_destructive_authorization(url: str | URL, action: str) -> bool:
    """Autorise une operation destructive.

    Base non protegee : autorise (retourne False, aucun contournement des triggers necessaire).
    Base protegee : exige FOOTPERF_DESTRUCTIVE_AUTHORIZATION=<nom de la base> ET une saisie
    interactive du nom de la base. Retourne True si l'autorisation est accordee, sinon leve
    UnsafeDatabaseError. Un processus non interactif (agent, CI) ne peut donc jamais l'obtenir.
    """
    if not is_protected(url):
        return False
    name = database_name(url)
    refusal = (
        f"Operation destructive refusee sur la base principale '{name}' : {action}. "
        "Elle exige l'autorisation explicite du proprietaire du projet, une sauvegarde verifiee "
        "(scripts/db/backup.ps1) et une execution manuelle (voir docs/database-safety.md)."
    )
    if os.environ.get(AUTHORIZATION_ENV) != name or not sys.stdin.isatty():
        raise UnsafeDatabaseError(refusal)
    print(f"ATTENTION : operation destructive sur la base principale '{name}' : {action}")
    typed = input(f"Tapez le nom de la base ({name}) pour confirmer, ou Entree pour annuler : ").strip()
    if typed != name:
        raise UnsafeDatabaseError(refusal)
    return True
