"""Installation unique (superutilisateur) de l'isolation des tests et des garde-fous PostgreSQL.

Usage (depuis backend/, saisie LOCALE du mot de passe superutilisateur, jamais affiche) :
    ..\\.venv\\Scripts\\python.exe -m app.cli.setup_db_safety

Operations, toutes idempotentes et NON destructives :
 1. role ``footperf_test`` (LOGIN, CREATEDB pour les bases temporaires de verification,
    ni superutilisateur ni CREATEROLE) et base ``footperf_ai_test`` dont il est proprietaire ;
 2. fichier ``backend/.env.test`` (ignore par Git) : connexion de test, cle JWT de test, CORS du
    frontend de test (port 5174), identifiants de demo dans ``backend/.env.test.demo`` ;
 3. base principale : proprietaire transfere a ``postgres`` (footperf_app ne peut plus faire
    DROP DATABASE ni DROP SCHEMA public), CONNECT retire a PUBLIC donc au role de test,
    droits explicites conserves pour footperf_app ;
 4. garde-fous ``backend/sql/footperf_guard.sql`` installes sur la base principale ;
 5. auto-test des garde-fous sur une base jetable ``footperf_guard_selftest`` (jamais la base
    principale), puis suppression de cette base jetable ;
 6. rapport sans secret dans ``backups/db_safety_setup_report.json``.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from app.core.config import BACKEND_DIR, get_settings
from app.core.db_safety import MAIN_DATABASE, is_protected

TEST_ROLE = "footperf_test"
TEST_DATABASE = "footperf_ai_test"
SELFTEST_DATABASE = "footperf_guard_selftest"
GUARD_SQL = BACKEND_DIR / "sql" / "footperf_guard.sql"
TEST_ENV = BACKEND_DIR / ".env.test"
REPORT = BACKEND_DIR.parent / "backups" / "db_safety_setup_report.json"


def _read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    return dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if "=" in line and not line.startswith("#"))


def _test_password() -> str:
    url = _read_env(TEST_ENV).get("DATABASE_URL")
    if url and make_url(url).password:
        return make_url(url).password
    return secrets.token_urlsafe(24)


def _write_test_env(host: str, port: int, password: str) -> None:
    existing = _read_env(TEST_ENV)
    url = make_url(f"postgresql+psycopg://{TEST_ROLE}@{host}:{port}/{TEST_DATABASE}").set(password=password)
    values = {
        "APP_NAME": "FootPerf AI (TEST)",
        "ENVIRONMENT": "test",
        "DEBUG": "false",
        "DATABASE_URL": url.render_as_string(hide_password=False),
        "CORS_ORIGINS": "http://localhost:5174,http://127.0.0.1:5174",
        "JWT_SECRET_KEY": existing.get("JWT_SECRET_KEY") or secrets.token_urlsafe(48),
        "JWT_ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "15",
        "REFRESH_TOKEN_EXPIRE_DAYS": "7",
        "DEMO_CREDENTIALS_FILE": ".env.test.demo",
    }
    lines = ["# Environnement de TEST isole (base footperf_ai_test). Genere par app.cli.setup_db_safety.",
             "# Ne jamais versionner. Ne jamais y mettre la base principale."]
    lines += [f"{key}={value}" for key, value in values.items()]
    TEST_ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _selftest(connect) -> dict[str, bool]:
    """Verifie chaque garde-fou sur une base jetable. Retourne {verification: reussie}."""
    results: dict[str, bool] = {}
    with connect("postgres") as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(SELFTEST_DATABASE)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(SELFTEST_DATABASE)))
    try:
        with connect(SELFTEST_DATABASE) as db:
            db.execute("CREATE TABLE public.before_guard (id int PRIMARY KEY, label text)")
            db.execute(GUARD_SQL.read_text(encoding="utf-8"))
            db.execute("CREATE TABLE public.after_guard (id int PRIMARY KEY)")
            db.execute("INSERT INTO public.before_guard SELECT g, 'x' FROM generate_series(1, 150) g")

            def refused(statement: str) -> bool:
                try:
                    with db.transaction():
                        db.execute(statement)
                    return False
                except psycopg.errors.InsufficientPrivilege:
                    return True

            results["drop_table_refuse"] = refused("DROP TABLE public.before_guard")
            results["drop_column_refuse"] = refused("ALTER TABLE public.before_guard DROP COLUMN label")
            results["drop_schema_refuse"] = refused("DROP SCHEMA public CASCADE")
            results["truncate_refuse"] = refused("TRUNCATE public.before_guard")
            results["suppression_massive_refusee"] = refused("DELETE FROM public.before_guard")
            results["nouvelle_table_protegee"] = refused("TRUNCATE public.after_guard")
            results["suppression_garde_fou_refusee"] = refused("DROP TRIGGER footperf_guard_truncate ON public.before_guard")
            with db.transaction():
                db.execute("DELETE FROM public.before_guard WHERE id <= 5")
            results["suppression_ciblee_autorisee"] = db.execute("SELECT count(*) FROM public.before_guard").fetchone()[0] == 145
            with db.transaction():
                db.execute("SELECT set_config('footperf.allow_destructive', 'authorized-by-owner', true)")
                db.execute("DROP TABLE public.after_guard")
            results["levee_explicite_fonctionne"] = db.execute(
                "SELECT to_regclass('public.after_guard') IS NULL").fetchone()[0]
    finally:
        with connect("postgres") as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(SELFTEST_DATABASE)))
    return results


def main() -> int:
    main_url = make_url(get_settings().database_url)
    if main_url.database != MAIN_DATABASE or not is_protected(main_url):
        raise SystemExit(f"backend/.env doit viser la base principale {MAIN_DATABASE} (trouve : {main_url.database}).")
    app_role = main_url.username
    host, port = main_url.host or "localhost", main_url.port or 5432

    superuser = input("Utilisateur administrateur PostgreSQL [postgres] : ").strip() or "postgres"
    password = getpass("Mot de passe PostgreSQL (saisie locale, non affichee) : ")

    def connect(dbname: str):
        return psycopg.connect(host=host, port=port, dbname=dbname, user=superuser, password=password,
                               connect_timeout=5, autocommit=True)

    report: dict = {"date": datetime.now(timezone.utc).isoformat(timespec="seconds"), "etapes": {}}
    test_password = _test_password()

    with connect("postgres") as admin:
        role_exists = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (TEST_ROLE,)).fetchone()
        verb = "ALTER" if role_exists else "CREATE"
        admin.execute(sql.SQL(verb + " ROLE {} WITH LOGIN CREATEDB NOSUPERUSER NOCREATEROLE NOREPLICATION PASSWORD {}").format(
            sql.Identifier(TEST_ROLE), sql.Literal(test_password)))
        report["etapes"]["role_test"] = "mis a jour" if role_exists else "cree"

        db_exists = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DATABASE,)).fetchone()
        if not db_exists:
            admin.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(TEST_DATABASE), sql.Identifier(TEST_ROLE)))
        admin.execute(sql.SQL("REVOKE CONNECT, TEMPORARY ON DATABASE {} FROM PUBLIC").format(sql.Identifier(TEST_DATABASE)))
        report["etapes"]["base_test"] = "deja presente" if db_exists else "creee"

        # Base principale : proprietaire postgres, acces explicite pour l'application uniquement.
        admin.execute(sql.SQL("ALTER DATABASE {} OWNER TO {}").format(sql.Identifier(MAIN_DATABASE), sql.Identifier(superuser)))
        admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(MAIN_DATABASE)))
        admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM {}").format(sql.Identifier(MAIN_DATABASE), sql.Identifier(TEST_ROLE)))
        admin.execute(sql.SQL("GRANT CONNECT, TEMPORARY ON DATABASE {} TO {}").format(sql.Identifier(MAIN_DATABASE), sql.Identifier(app_role)))
        report["etapes"]["base_principale_droits"] = "proprietaire postgres, CONNECT reserve a l'application"

    with connect(MAIN_DATABASE) as main_db:
        main_db.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(sql.Identifier(app_role)))
        main_db.execute(GUARD_SQL.read_text(encoding="utf-8"))
        main_db.execute(sql.SQL("GRANT USAGE ON SCHEMA footperf_guard TO {}").format(sql.Identifier(app_role)))
        tables = main_db.execute("""
            SELECT count(*) FILTER (WHERE EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND t.tgname = 'footperf_guard_truncate')),
                   count(*)
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'r'""").fetchone()
        events = [r[0] for r in main_db.execute("SELECT evtname FROM pg_event_trigger WHERE evtenabled <> 'D' ORDER BY 1")]
        report["etapes"]["garde_fous_principale"] = {"tables_protegees": tables[0], "tables": tables[1], "event_triggers": events}

    with connect(TEST_DATABASE) as test_db:
        test_db.execute(sql.SQL("ALTER SCHEMA public OWNER TO {}").format(sql.Identifier(TEST_ROLE)))

    _write_test_env(host, port, test_password)
    report["etapes"]["fichier_env_test"] = "backend/.env.test ecrit (mot de passe non affiche)"

    report["auto_test_garde_fous"] = _selftest(connect)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    ok = all(report["auto_test_garde_fous"].values())
    print("\nInstallation terminee." if ok else "\nATTENTION : un auto-test des garde-fous a echoue (voir ci-dessus).")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
