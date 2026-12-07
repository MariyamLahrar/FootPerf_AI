"""Provisionne le role applicatif et la base locale avec une saisie interactive."""
from getpass import getpass

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from app.core.config import BACKEND_DIR, get_settings


def _save_database_url(database_url: str) -> None:
    env_path = BACKEND_DIR / ".env"
    lines = env_path.read_text(encoding="utf-8").splitlines()
    updated = False
    for index, line in enumerate(lines):
        if line.lstrip().startswith("DATABASE_URL="):
            lines[index] = f"DATABASE_URL={database_url}"
            updated = True
            break
    if not updated:
        raise SystemExit("DATABASE_URL introuvable dans backend/.env; aucune modification effectuee.")
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    database_url = make_url(get_settings().database_url)
    if not database_url.database or not database_url.username:
        raise SystemExit("DATABASE_URL doit preciser une base et un utilisateur applicatif.")

    if database_url.password in (None, "", "CHANGE_ME"):
        app_password = getpass(
            "Choisissez le mot de passe footperf_app (16 caracteres minimum, saisie masquee) : "
        )
        confirmation = getpass("Confirmez le mot de passe footperf_app : ")
        if len(app_password) < 16 or app_password != confirmation:
            raise SystemExit("Mot de passe trop court ou confirmation incorrecte; .env inchange.")
        database_url = database_url.set(password=app_password)
        _save_database_url(database_url.render_as_string(hide_password=False))

    superuser = input("Utilisateur administrateur PostgreSQL [postgres] : ").strip() or "postgres"
    superuser_password = getpass("Mot de passe PostgreSQL (saisie locale, non affichee) : ")
    connection_options = {
        "host": database_url.host or "localhost",
        "port": database_url.port or 5432,
        "dbname": "postgres",
        "user": superuser,
        "password": superuser_password,
        "connect_timeout": 5,
    }

    with psycopg.connect(**connection_options, autocommit=True) as connection:
        role_exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s",
            (database_url.username,),
        ).fetchone() is not None
        role_statement = sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
            sql.Identifier(database_url.username),
            sql.Literal(database_url.password),
        )
        if not role_exists:
            role_statement = sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {}").format(
                sql.Identifier(database_url.username),
                sql.Literal(database_url.password),
            )
        connection.execute(role_statement)

        database_exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (database_url.database,),
        ).fetchone() is not None
        if not database_exists:
            connection.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(database_url.database),
                    sql.Identifier(database_url.username),
                )
            )

    print(f"Role applicatif: {'mis a jour' if role_exists else 'cree'}.")
    print(f"Base {database_url.database}: {'deja presente' if database_exists else 'creee'}.")
    print("Les mots de passe n'ont pas ete affiches.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
