"""Environnement Alembic avec garde-fous pour la base principale.

- ``alembic downgrade`` et ``alembic stamp`` sont refuses sur une base protegee (footperf_ai)
  sauf autorisation explicite et interactive (app.core.db_safety) ;
- chaque etape descendante est de nouveau controlee pendant l'execution (filet de securite) ;
- la base ciblee est toujours affichee avant toute operation.

Base de test : FOOTPERF_ENV_FILE=.env.test (voir docs/database-safety.md).
"""
import sys

from alembic import context
from sqlalchemy import create_engine, pool, text

from app.core.config import get_settings
from app.core.db_safety import (
    GUARD_SETTING,
    GUARD_VALUE,
    UnsafeDatabaseError,
    database_name,
    is_protected,
    require_destructive_authorization,
)
from app.models import User

config = context.config
target_metadata = User.metadata
DATABASE_URL = get_settings().database_url


def _command_name() -> str:
    cmd = getattr(config.cmd_opts, "cmd", None)
    return getattr(cmd[0], "__name__", "") if cmd else ""


def _check_command() -> bool:
    """Retourne True si une operation destructive a ete explicitement autorisee."""
    command = _command_name()
    print(f"[alembic] commande '{command or '?'}' sur la base '{database_name(DATABASE_URL)}'"
          f"{' (PRINCIPALE, protegee)' if is_protected(DATABASE_URL) else ''}", file=sys.stderr)
    if command in ("downgrade", "stamp"):
        try:
            return require_destructive_authorization(DATABASE_URL, f"alembic {command}")
        except UnsafeDatabaseError as exc:
            raise SystemExit(str(exc)) from None
    return False


AUTHORIZED = _check_command()


def _guard_step(ctx, step, heads, run_args) -> None:  # noqa: ARG001 - signature imposee par Alembic
    """Filet de securite : aucune etape descendante sur une base protegee sans autorisation."""
    if not step.is_upgrade and is_protected(DATABASE_URL) and not AUTHORIZED:
        raise SystemExit("Etape de migration descendante refusee sur la base principale.")


def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(DATABASE_URL, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        if AUTHORIZED:
            # Autorisation explicite : leve les triggers footperf_guard pour cette session seulement.
            connection.execute(text("SELECT set_config(:key, :value, false)"), {"key": GUARD_SETTING, "value": GUARD_VALUE})
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            on_version_apply=_guard_step,
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
