# CLAUDE.md — règles du projet FootPerf AI

Ces règles s'appliquent à **tous** les travaux sur le projet (espaces STAFF, PLAYER, ADMIN,
bloc ML, chatbot, migrations, scripts). Détails techniques : `docs/database-safety.md`.

## Données PostgreSQL : principes

- **Git sauvegarde le code, pas les données.** Le contenu de la base principale `footperf_ai`
  n'existe que dans PostgreSQL et dans `backups/`. Un `git checkout` ne restaure aucune donnée.
- **La base principale (`footperf_ai`) n'est jamais utilisée pour tester.** Les tests utilisent
  exclusivement la base isolée `footperf_ai_test` (rôle `footperf_test`, `backend/.env.test`,
  API 8001, frontend 5174).
- **Une sauvegarde vérifiée précède toute migration** de la base principale
  (`scripts/db/migrate.ps1`, qui sauvegarde et vérifie avant d'appliquer).
- **Aucune opération destructive sur la base principale sans l'autorisation explicite du
  propriétaire du projet**, demandée dans le chat pour cette opération précise et pour cette
  fois seulement.

## Interdit sur la base principale sans autorisation explicite

- `alembic downgrade`, `alembic stamp`, toute migration descendante ;
- `DROP DATABASE`, `DROP SCHEMA`, `DROP TABLE`, `DROP COLUMN`, `TRUNCATE` ;
- suppression massive (`DELETE` sans filtre précis), réinitialisation, `seed_demo_data --reset` ;
- restauration d'une ancienne sauvegarde par-dessus la base ;
- toute commande « pour vérifier qu'une protection fonctionne » : les protections se testent
  sur la base de test ou sur une base jetable, **jamais** sur la base principale ;
- toute migration lancée uniquement pour démontrer une procédure.

Ne jamais contourner un garde-fou (désactiver un déclencheur, définir
`footperf.allow_destructive`, `FOOTPERF_DESTRUCTIVE_AUTHORIZATION`, modifier
`PROTECTED_DATABASES`, changer le propriétaire de la base) sans autorisation explicite.

## Procédures obligatoires

- **Avant toute commande sur une base** : identifier la base ciblée (`DATABASE_URL`,
  `FOOTPERF_ENV_FILE`). Alembic affiche la base avant chaque commande ; lire cette ligne.
- **Nouvelle migration** : uniquement ascendante et non destructive. L'écrire, la tester sur la
  base de test (`FOOTPERF_ENV_FILE=.env.test`), puis l'appliquer à la base principale
  **uniquement** via `.\scripts\db\migrate.ps1 -Apply` (sauvegarde → vérification → test →
  non-régression → analyse non destructive → upgrade → intégrité). S'arrêter à la première
  erreur et la signaler.
- **Ne jamais enchaîner** plusieurs commandes de migration dans une seule ligne
  (`upgrade && downgrade && …`) : un échec masqué a déjà fait perdre des tables (incident du
  11/12/2026, voir `PROGRESS.md`).
- **Tests** : lancer `.\scripts\test-env\start-test-backend.ps1`,
  `.\scripts\test-env\start-test-frontend.ps1`, puis `.\scripts\test-env\run-tests.ps1`.
  Les scripts refusent de viser la base principale : ne pas lever ce refus, corriger la
  configuration. Les nouveaux tests d'intégration utilisent la fixture `pg_engine`
  (base `*_test` uniquement) ; les nouveaux scripts de test doivent exiger `environment=test`.
- **Données de démonstration / seeds** : seulement des ajouts idempotents sur la base
  principale ; toute suppression ou réinitialisation se fait sur la base de test.
- **Sauvegarde ponctuelle** : `.\scripts\db\backup.ps1` (vérifiée par `-VerifyRestore`).

## Secrets

- Jamais de mot de passe dans le chat, le code, la documentation ou un commit. Le mot de passe
  PostgreSQL est saisi par le propriétaire localement (terminal ou fichier `.env`).
- Ignorés par Git et jamais commités : `backend/.env`, `backend/.env.demo`,
  `backend/.env.test`, `backend/.env.test.demo`, `frontend/.env*`, `backups/`, `*.dump`.
  Seuls les modèles `*.env*.example` sans secret sont versionnés.
- Avant chaque commit : `git status` et vérification qu'aucun de ces fichiers n'est indexé.

## Périmètre technique

- Pile : FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 18, React + Vite, scikit-learn, Ollama
  `qwen2.5:3b`. Pas de Docker, Kubernetes, n8n, Redis, Celery, TensorFlow, PyTorch ni autre LLM.
- Ne pas réinstaller d'outil déjà présent. Ne pas toucher à la base `car_rental_saas`.
- Ne pas affirmer qu'une vérification a réussi sans l'avoir réellement exécutée.
