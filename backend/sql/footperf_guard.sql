-- =====================================================================================
-- FootPerf AI : garde-fous PostgreSQL de la base PRINCIPALE (footperf_ai)
--
-- Installe par : ..\.venv\Scripts\python.exe -m app.cli.setup_db_safety (superutilisateur,
-- saisie locale du mot de passe). Idempotent. Ne modifie aucune donnee.
--
-- Bloque, pour TOUS les roles (y compris le superutilisateur) :
--   * la suppression de tables, colonnes, vues, schemas (event trigger sql_drop) -> couvre
--     alembic downgrade, DROP TABLE, DROP SCHEMA, ALTER TABLE ... DROP COLUMN ;
--   * TRUNCATE sur chaque table (trigger BEFORE TRUNCATE) ;
--   * les suppressions massives : plus de 100 lignes en une instruction (trigger AFTER DELETE) ;
--   * la suppression des garde-fous eux-memes.
-- Les nouvelles tables creees par les migrations sont protegees automatiquement.
--
-- Levee ponctuelle, UNIQUEMENT avec l'autorisation explicite du proprietaire du projet et
-- apres une sauvegarde verifiee, pour la session courante :
--   SELECT set_config('footperf.allow_destructive', 'authorized-by-owner', false);
-- (les outils du projet ne le font qu'apres une confirmation interactive, voir
-- app/core/db_safety.py).
-- =====================================================================================

CREATE SCHEMA IF NOT EXISTS footperf_guard;
REVOKE ALL ON SCHEMA footperf_guard FROM PUBLIC;
COMMENT ON SCHEMA footperf_guard IS 'Garde-fous FootPerf AI : ne pas supprimer (voir docs/database-safety.md)';

CREATE OR REPLACE FUNCTION footperf_guard.authorized() RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT coalesce(current_setting('footperf.allow_destructive', true), '') = 'authorized-by-owner'
$$;

CREATE OR REPLACE FUNCTION footperf_guard.max_rows_per_delete() RETURNS integer
LANGUAGE sql IMMUTABLE AS $$ SELECT 100 $$;

-- Suppression d'objets (tables, colonnes, vues, schemas, garde-fous)
CREATE OR REPLACE FUNCTION footperf_guard.block_drop() RETURNS event_trigger
LANGUAGE plpgsql AS $$
DECLARE
  obj record;
BEGIN
  IF footperf_guard.authorized() THEN
    RETURN;
  END IF;
  FOR obj IN SELECT * FROM pg_event_trigger_dropped_objects() LOOP
    IF obj.is_temporary THEN
      CONTINUE;
    END IF;
    IF obj.object_type IN ('table', 'table column', 'schema', 'view', 'materialized view', 'foreign table')
       OR (obj.object_type = 'trigger' AND obj.object_identity LIKE 'footperf_guard_%')
       OR obj.schema_name = 'footperf_guard' THEN
      RAISE EXCEPTION 'FootPerf : suppression interdite sur la base principale (% %). Autorisation explicite et sauvegarde requises (docs/database-safety.md).',
        obj.object_type, obj.object_identity
        USING ERRCODE = 'insufficient_privilege';
    END IF;
  END LOOP;
END
$$;

CREATE OR REPLACE FUNCTION footperf_guard.block_truncate() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF NOT footperf_guard.authorized() THEN
    RAISE EXCEPTION 'FootPerf : TRUNCATE interdit sur la base principale (table %).', TG_TABLE_NAME
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN NULL;
END
$$;

CREATE OR REPLACE FUNCTION footperf_guard.block_mass_delete() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
  deleted bigint;
BEGIN
  IF footperf_guard.authorized() THEN
    RETURN NULL;
  END IF;
  SELECT count(*) INTO deleted FROM old_rows;
  IF deleted > footperf_guard.max_rows_per_delete() THEN
    RAISE EXCEPTION 'FootPerf : suppression massive interdite sur la base principale (% lignes dans %, limite %).',
      deleted, TG_TABLE_NAME, footperf_guard.max_rows_per_delete()
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN NULL;
END
$$;

-- Pose les triggers sur une table (idempotent). Les jetons de session (refresh_tokens) et la
-- table de version Alembic sont exclus du controle de suppression massive, pas du TRUNCATE.
CREATE OR REPLACE FUNCTION footperf_guard.protect_table(target regclass) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
  rel name;
BEGIN
  SELECT relname INTO rel FROM pg_class WHERE oid = target;
  IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid = target AND tgname = 'footperf_guard_truncate') THEN
    EXECUTE format('CREATE TRIGGER footperf_guard_truncate BEFORE TRUNCATE ON %s FOR EACH STATEMENT EXECUTE FUNCTION footperf_guard.block_truncate()', target);
  END IF;
  IF rel NOT IN ('refresh_tokens', 'alembic_version')
     AND NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid = target AND tgname = 'footperf_guard_mass_delete') THEN
    EXECUTE format('CREATE TRIGGER footperf_guard_mass_delete AFTER DELETE ON %s REFERENCING OLD TABLE AS old_rows FOR EACH STATEMENT EXECUTE FUNCTION footperf_guard.block_mass_delete()', target);
  END IF;
END
$$;

-- Protection automatique des tables creees ensuite (migrations futures)
CREATE OR REPLACE FUNCTION footperf_guard.protect_new_tables() RETURNS event_trigger
LANGUAGE plpgsql AS $$
DECLARE
  cmd record;
BEGIN
  FOR cmd IN SELECT * FROM pg_event_trigger_ddl_commands()
             WHERE object_type = 'table' AND schema_name = 'public' LOOP
    PERFORM footperf_guard.protect_table(cmd.objid::regclass);
  END LOOP;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_event_trigger WHERE evtname = 'footperf_guard_block_drop') THEN
    CREATE EVENT TRIGGER footperf_guard_block_drop ON sql_drop
      EXECUTE FUNCTION footperf_guard.block_drop();
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_event_trigger WHERE evtname = 'footperf_guard_protect_new_tables') THEN
    CREATE EVENT TRIGGER footperf_guard_protect_new_tables ON ddl_command_end
      WHEN TAG IN ('CREATE TABLE', 'CREATE TABLE AS', 'SELECT INTO')
      EXECUTE FUNCTION footperf_guard.protect_new_tables();
  END IF;
END
$$;

SELECT footperf_guard.protect_table(c.oid::regclass)
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r';
