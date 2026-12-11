"""Outils de securite de la base : sauvegarde, verification de restauration, integrite.

Usage (depuis backend/) ; les scripts PowerShell de scripts/db/ appellent ces commandes :
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools backup [--keep 15]
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools verify-restore [--file X.dump] [--upgrade]
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools snapshot [--env-file .env.test] [--out f.json]
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools compare AVANT.json APRES.json
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools integrity [--env-file .env.test]
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools guard-status
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools pending
    ..\\.venv\\Scripts\\python.exe -m app.cli.db_tools scan-migrations

Principes : les mots de passe passent par PGPASSWORD (jamais en ligne de commande ni dans les
journaux) ; les lectures se font en transaction READ ONLY ; la restauration ne vise JAMAIS une
base protegee : uniquement une base temporaire ``footperf_restore_check`` creee par le role de
test, puis supprimee.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import URL, make_url

from app.core.config import BACKEND_DIR
from app.core.db_safety import assert_test_database, database_name, is_protected

ROOT = BACKEND_DIR.parent
BACKUPS = ROOT / "backups"
RESTORE_CHECK_DB = "footperf_restore_check"
# Tables ecrites par l'application en continu (sessions, journal) : un ecart de comptage entre la
# sauvegarde et le comptage du manifeste y est normal si l'application tourne.
VOLATILE_TABLES = {"refresh_tokens", "activity_logs"}
# Instructions refusees dans une migration appliquee a la base principale (hors table alembic_version).
DESTRUCTIVE_SQL = re.compile(
    r"\bDROP\s+(?:TABLE|SCHEMA|DATABASE|VIEW|MATERIALIZED\s+VIEW|SEQUENCE|COLUMN)\b[^;]*"
    r"|\bTRUNCATE\b[^;]*"
    r"|\bDELETE\s+FROM\s+(?!alembic_version\b)[^;]*",
    re.IGNORECASE,
)


# ------------------------------------------------------------------ configuration
def env_url(env_file: str = ".env") -> URL:
    path = (BACKEND_DIR / env_file).resolve()
    if path.parent != BACKEND_DIR.resolve() or not path.name.startswith(".env") or not path.exists():
        raise SystemExit(f"Fichier de configuration introuvable ou invalide : backend/{env_file}")
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("DATABASE_URL="):
            return make_url(line.split("=", 1)[1].strip())
    raise SystemExit(f"DATABASE_URL absent de backend/{env_file}")


def pg_kwargs(url: URL, dbname: str | None = None) -> dict:
    return {"host": url.host or "localhost", "port": url.port or 5432, "dbname": dbname or url.database,
            "user": url.username, "password": url.password, "connect_timeout": 10}


def pg_env(url: URL) -> dict:
    env = {**os.environ, "PGPASSWORD": url.password or "", "PGCONNECT_TIMEOUT": "10"}
    return env


def pg_tool(name: str) -> str:
    candidates = []
    if os.environ.get("PG_BIN"):
        candidates.append(Path(os.environ["PG_BIN"]) / f"{name}.exe")
    candidates += sorted((Path(p) for p in glob.glob(rf"C:\Program Files\PostgreSQL\*\bin\{name}.exe")), reverse=True)
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    found = shutil.which(name)
    if found:
        return found
    raise SystemExit(f"{name} introuvable (definir PG_BIN vers le dossier bin de PostgreSQL)")


def conn_args(url: URL, dbname: str | None = None) -> list[str]:
    k = pg_kwargs(url, dbname)
    return ["-h", str(k["host"]), "-p", str(k["port"]), "-U", k["user"], "--no-password"]


# ------------------------------------------------------------------ lectures
def table_counts(url: URL, dbname: str | None = None) -> dict[str, int]:
    with psycopg.connect(**pg_kwargs(url, dbname)) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        tables = [r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")]
        return {t: conn.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(t))).fetchone()[0] for t in tables}


def alembic_version(url: URL, dbname: str | None = None) -> str | None:
    with psycopg.connect(**pg_kwargs(url, dbname)) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        if conn.execute("SELECT to_regclass('public.alembic_version')").fetchone()[0] is None:
            return None
        row = conn.execute("SELECT version_num FROM public.alembic_version").fetchone()
        return row[0] if row else None


def alembic_head() -> str:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    heads = ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini"))).get_heads()
    if len(heads) != 1:
        raise SystemExit(f"Plusieurs tetes de migration : {heads}")
    return heads[0]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dump_listing(path: Path) -> str:
    result = subprocess.run([pg_tool("pg_restore"), "--list", str(path)], capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"Sauvegarde illisible par pg_restore : {result.stderr.strip()}")
    return result.stdout


# ------------------------------------------------------------------ commandes
def cmd_backup(args) -> int:
    url = env_url(args.env_file)
    name = database_name(url)
    BACKUPS.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    final = BACKUPS / f"{name}_{stamp}.dump"
    partial = final.with_suffix(".dump.partial")
    print(f"[1/4] Sauvegarde de la base '{name}' ({url.host}:{url.port or 5432}) -> {final.name}")
    counts = table_counts(url)
    version = alembic_version(url)
    result = subprocess.run(
        [pg_tool("pg_dump"), *conn_args(url), "-d", name, "--format=custom", "--compress=9", "--file", str(partial)],
        env=pg_env(url), capture_output=True, text=True,
    )
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        raise SystemExit(f"pg_dump a echoue : {result.stderr.strip()}")
    print("[2/4] Validation du fichier (pg_restore --list)")
    listing = dump_listing(partial)
    data_entries = set(re.findall(r"TABLE DATA public (\w+)", listing))
    missing = sorted(set(counts) - data_entries)
    if missing:
        partial.unlink(missing_ok=True)
        raise SystemExit(f"Sauvegarde incomplete : donnees absentes pour {missing}")
    partial.replace(final)
    version_line = subprocess.run([pg_tool("pg_dump"), "--version"], capture_output=True, text=True).stdout.strip()
    manifest = {
        "database": name,
        "host": url.host,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "file": final.name,
        "size_bytes": final.stat().st_size,
        "sha256": sha256(final),
        "alembic_version": version,
        "table_counts": counts,
        "tables_in_dump": len(data_entries),
        "pg_dump": version_line,
        "format": "custom (pg_dump -Fc, compression 9)",
    }
    final.with_suffix(".json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[3/4] Manifeste ecrit : {final.with_suffix('.json').name} (sha256, comptages, version Alembic)")
    removed = rotate(name, args.keep)
    print(f"[4/4] Rotation : {args.keep} sauvegardes conservees pour '{name}'" + (f", {len(removed)} ancienne(s) supprimee(s)" if removed else ""))
    print(json.dumps({"file": str(final), "size_kb": round(final.stat().st_size / 1024, 1), "alembic_version": version,
                      "tables": len(counts), "rows": sum(counts.values())}, ensure_ascii=False))
    return 0


def rotate(name: str, keep: int) -> list[Path]:
    """Supprime uniquement les fichiers de sauvegarde les plus anciens de CETTE base, au-dela de `keep`."""
    if keep < 1:
        return []
    dumps = sorted(BACKUPS.glob(f"{name}_????????_??????.dump"))
    removed = []
    for old in dumps[:-keep]:
        old.unlink()
        old.with_suffix(".json").unlink(missing_ok=True)
        removed.append(old)
    return removed


def latest_backup() -> Path:
    dumps = sorted(BACKUPS.glob("footperf_ai_????????_??????.dump"))
    if not dumps:
        raise SystemExit("Aucune sauvegarde dans backups/ : lancer scripts/db/backup.ps1")
    return dumps[-1]


def cmd_verify_restore(args) -> int:
    dump = Path(args.file).resolve() if args.file else latest_backup()
    manifest_path = dump.with_suffix(".json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    test_url = env_url(".env.test")
    assert_test_database(test_url, "verify-restore")
    target = RESTORE_CHECK_DB
    if is_protected(test_url.set(database=target)) or not target.startswith("footperf_restore_check"):
        raise SystemExit("Base temporaire de verification invalide")
    print(f"[1/5] Fichier : {dump.name} ({round(dump.stat().st_size / 1024, 1)} Ko)")
    if manifest:
        if sha256(dump) != manifest["sha256"]:
            raise SystemExit("Empreinte SHA-256 differente du manifeste : fichier altere")
        print("      empreinte SHA-256 conforme au manifeste")
    listing = dump_listing(dump)
    # Les garde-fous (event triggers superutilisateur) ne sont pas restaures dans la copie de controle.
    kept = [line for line in listing.splitlines() if "EVENT TRIGGER" not in line and "footperf_guard" not in line]
    print(f"[2/5] Creation de la base temporaire isolee '{target}' (role {test_url.username}, jamais la base principale)")
    with psycopg.connect(**pg_kwargs(test_url, "postgres"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(target)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target)))
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".list", delete=False, encoding="utf-8") as handle:
            handle.write("\n".join(kept) + "\n")
            list_file = handle.name
        print("[3/5] Restauration (pg_restore --no-owner --no-privileges --exit-on-error)")
        result = subprocess.run(
            [pg_tool("pg_restore"), *conn_args(test_url), "-d", target, "--no-owner", "--no-privileges",
             "--exit-on-error", "-L", list_file, str(dump)],
            env=pg_env(test_url), capture_output=True, text=True,
        )
        os.unlink(list_file)
        if result.returncode != 0:
            raise SystemExit(f"Restauration echouee : {result.stderr.strip()}")
        restored = table_counts(test_url, target)
        version = alembic_version(test_url, target)
        print(f"[4/5] Controle : {len(restored)} tables, {sum(restored.values())} lignes, version Alembic {version}")
        problems = []
        if manifest:
            if version != manifest["alembic_version"]:
                problems.append(f"version Alembic {version} != {manifest['alembic_version']}")
            for table, expected in manifest["table_counts"].items():
                got = restored.get(table)
                if got != expected and not (table in VOLATILE_TABLES and got is not None):
                    problems.append(f"{table}: {got} lignes restaurees, {expected} attendues")
        if args.upgrade:
            print("      test de migration ascendante sur la copie restauree (alembic upgrade head)")
            env = {**os.environ, "DATABASE_URL": test_url.set(database=target).render_as_string(hide_password=False),
                   "ENVIRONMENT": "development"}
            env.pop("FOOTPERF_ENV_FILE", None)
            up = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR, env=env,
                                capture_output=True, text=True)
            if up.returncode != 0:
                problems.append(f"alembic upgrade head echoue sur la copie : {up.stderr.strip()[-500:]}")
            else:
                after = table_counts(test_url, target)
                lost = {t: (restored[t], after.get(t)) for t in restored if (after.get(t) or 0) < restored[t]}
                if lost:
                    problems.append(f"la migration fait perdre des lignes : {lost}")
                print(f"      migration OK : version {alembic_version(test_url, target)}, aucune ligne perdue" if not lost else "")
        if problems:
            print("ECHEC de la verification :\n - " + "\n - ".join(problems))
            return 1
        print("      comptages identiques au manifeste" if manifest else "      (pas de manifeste : comptages non compares)")
    finally:
        if not args.keep_db:
            with psycopg.connect(**pg_kwargs(test_url, "postgres"), autocommit=True) as admin:
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(target)))
    print(f"[5/5] Base temporaire {'conservee' if args.keep_db else 'supprimee'}. Restauration VERIFIEE.")
    return 0


def cmd_snapshot(args) -> int:
    url = env_url(args.env_file)
    data = {"database": database_name(url), "taken_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "alembic_version": alembic_version(url), "table_counts": table_counts(url)}
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0


def cmd_compare(args) -> int:
    before = json.loads(Path(args.before).read_text(encoding="utf-8"))
    after = json.loads(Path(args.after).read_text(encoding="utf-8"))
    changes, lost = {}, {}
    for table in sorted(set(before["table_counts"]) | set(after["table_counts"])):
        a, b = before["table_counts"].get(table), after["table_counts"].get(table)
        if a != b:
            changes[table] = [a, b]
            if b is None or (a is not None and b < a):
                lost[table] = [a, b]
    print(json.dumps({"database": after["database"], "alembic": [before["alembic_version"], after["alembic_version"]],
                      "changes": changes, "lost": lost}, indent=2, ensure_ascii=False))
    if lost:
        print("DONNEES PERDUES : voir 'lost'.")
        return 1
    print("Aucune perte de donnees.")
    return 0


def cmd_integrity(args) -> int:
    url = env_url(args.env_file)
    from app.models import User

    expected = set(User.metadata.tables) | {"alembic_version"}
    with psycopg.connect(**pg_kwargs(url)) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        present = {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
        invalid_fk = [r[0] for r in conn.execute("SELECT conname FROM pg_constraint WHERE contype = 'f' AND NOT convalidated")]
        fks = conn.execute("""
            SELECT con.conname, cl.relname, att.attname, fcl.relname, fatt.attname
            FROM pg_constraint con
            JOIN pg_class cl ON cl.oid = con.conrelid JOIN pg_namespace n ON n.oid = cl.relnamespace
            JOIN pg_class fcl ON fcl.oid = con.confrelid
            JOIN pg_attribute att ON att.attrelid = con.conrelid AND att.attnum = con.conkey[1]
            JOIN pg_attribute fatt ON fatt.attrelid = con.confrelid AND fatt.attnum = con.confkey[1]
            WHERE con.contype = 'f' AND n.nspname = 'public' AND array_length(con.conkey, 1) = 1""").fetchall()
        orphans = {}
        for name, table, column, ftable, fcolumn in fks:
            count = conn.execute(sql.SQL(
                "SELECT count(*) FROM public.{t} c WHERE c.{c} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM public.{ft} p WHERE p.{fc} = c.{c})"
            ).format(t=sql.Identifier(table), c=sql.Identifier(column), ft=sql.Identifier(ftable), fc=sql.Identifier(fcolumn))).fetchone()[0]
            if count:
                orphans[name] = count
    version, head = alembic_version(url), alembic_head()
    report = {
        "database": database_name(url),
        "alembic_version": version,
        "alembic_head": head,
        "tables_missing": sorted(expected - present),
        "unexpected_tables": sorted(present - expected),
        "foreign_keys_checked": len(fks),
        "foreign_keys_not_validated": invalid_fk,
        "orphan_rows": orphans,
    }
    ok = version == head and not report["tables_missing"] and not invalid_fk and not orphans
    report["ok"] = ok
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


def cmd_guard_status(args) -> int:
    url = env_url(".env")
    test_role = env_url(".env.test").username if (BACKEND_DIR / ".env.test").exists() else "footperf_test"
    with psycopg.connect(**pg_kwargs(url)) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        events = {r[0]: r[1] for r in conn.execute("SELECT evtname, evtenabled FROM pg_event_trigger")}
        tables = conn.execute("""
            SELECT c.relname,
                   EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND t.tgname = 'footperf_guard_truncate' AND t.tgenabled <> 'D'),
                   EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND t.tgname = 'footperf_guard_mass_delete' AND t.tgenabled <> 'D')
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY 1""").fetchall()
        owner = conn.execute("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database()").fetchone()[0]
        role_exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (test_role,)).fetchone() is not None
        test_connect = conn.execute("SELECT has_database_privilege(%s, current_database(), 'CONNECT')", (test_role,)).fetchone()[0] if role_exists else None
        public_connect = conn.execute("SELECT has_database_privilege('public', current_database(), 'CONNECT')").fetchone()[0]
        app_can_drop_db = owner == url.username
    report = {
        "database": database_name(url),
        "event_triggers": events,
        "tables_without_truncate_guard": [t for t, tr, _ in tables if not tr],
        "tables_without_mass_delete_guard": [t for t, _, md in tables if not md and t not in ("refresh_tokens", "alembic_version")],
        "database_owner": owner,
        "app_role_can_drop_database": app_can_drop_db,
        "test_role": test_role,
        "test_role_can_connect_main": test_connect,
        "public_can_connect_main": public_connect,
    }
    ok = (events.get("footperf_guard_block_drop") == "O" and events.get("footperf_guard_protect_new_tables") == "O"
          and not report["tables_without_truncate_guard"] and not report["tables_without_mass_delete_guard"]
          and not app_can_drop_db and test_connect is False and not public_connect)
    report["ok"] = ok
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


def cmd_pending(args) -> int:
    url = env_url(args.env_file)
    version, head = alembic_version(url), alembic_head()
    print(json.dumps({"database": database_name(url), "current": version, "head": head, "pending": version != head}))
    return 0


def cmd_scan_migrations(args) -> int:
    """Genere le SQL des migrations en attente (mode hors ligne, sans connexion) et refuse tout SQL destructif."""
    url = env_url(args.env_file)
    version, head = alembic_version(url), alembic_head()
    if version == head:
        print(json.dumps({"database": database_name(url), "pending": False, "message": "Aucune migration en attente"}))
        return 0
    env = {**os.environ}
    env.pop("FOOTPERF_ENV_FILE", None)
    if args.env_file != ".env":
        env["FOOTPERF_ENV_FILE"] = args.env_file
    result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", f"{version}:{head}", "--sql"],
                            cwd=BACKEND_DIR, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"Generation SQL impossible : {result.stderr.strip()[-500:]}")
    hits = sorted({m.group(0).strip()[:160] for m in DESTRUCTIVE_SQL.finditer(result.stdout)})
    print(json.dumps({"database": database_name(url), "from": version, "to": head, "destructive_statements": hits}, ensure_ascii=False))
    if hits:
        print("Migration DESTRUCTIVE detectee : application interdite sans autorisation explicite.")
        return 1
    print("Migration non destructive.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Outils de securite PostgreSQL FootPerf AI")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("backup"); p.add_argument("--keep", type=int, default=15); p.add_argument("--env-file", default=".env")
    p = sub.add_parser("verify-restore"); p.add_argument("--file"); p.add_argument("--upgrade", action="store_true"); p.add_argument("--keep-db", action="store_true")
    p = sub.add_parser("snapshot"); p.add_argument("--env-file", default=".env"); p.add_argument("--out")
    p = sub.add_parser("compare"); p.add_argument("before"); p.add_argument("after")
    p = sub.add_parser("integrity"); p.add_argument("--env-file", default=".env")
    sub.add_parser("guard-status")
    p = sub.add_parser("pending"); p.add_argument("--env-file", default=".env")
    p = sub.add_parser("scan-migrations"); p.add_argument("--env-file", default=".env")
    args = parser.parse_args()
    handlers = {"backup": cmd_backup, "verify-restore": cmd_verify_restore, "snapshot": cmd_snapshot, "compare": cmd_compare,
                "integrity": cmd_integrity, "guard-status": cmd_guard_status, "pending": cmd_pending,
                "scan-migrations": cmd_scan_migrations}
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
