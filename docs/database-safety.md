# Sécurité des données PostgreSQL — FootPerf AI

Git conserve le **code**, pas les **données** : le contenu de la base `footperf_ai` n'existe
que dans PostgreSQL et dans les sauvegardes `backups/`. Ce document décrit comment ces données
sont protégées, sauvegardées, restaurées et séparées des tests.

## 1. Vue d'ensemble

| | Base principale | Base de test |
|---|---|---|
| Base | `footperf_ai` | `footperf_ai_test` |
| Rôle applicatif | `footperf_app` | `footperf_test` |
| Propriétaire de la base | `postgres` | `footperf_test` |
| Configuration | `backend/.env` | `backend/.env.test` (`ENVIRONMENT=test`) |
| Comptes de démonstration | `backend/.env.demo` | `backend/.env.test.demo` |
| API | http://127.0.0.1:8000 | http://127.0.0.1:8001 |
| Frontend | http://127.0.0.1:5173 (`npm run dev`) | http://127.0.0.1:5174 (`npm run dev:test`) |
| Données | réelles + démonstration | synthétiques uniquement |
| Tests automatisés | **jamais** | pytest, `smoke_api.py`, `smoke_ui.mjs` |

Le fichier de configuration est choisi par la variable `FOOTPERF_ENV_FILE` (par défaut `.env`) ;
seuls les fichiers `.env*` du dossier `backend/` sont acceptés. Tous les fichiers `.env*` et
le dossier `backups/` sont ignorés par Git ; seuls les modèles `*.example` sont versionnés.

## 2. Installation des protections (une fois, par le propriétaire)

Nécessite le mot de passe du superutilisateur PostgreSQL, saisi **localement** (jamais dans le
chat ni dans un fichier versionné) :

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m app.cli.setup_db_safety
```

Le script est idempotent. Il :

1. crée le rôle `footperf_test` (LOGIN, CREATEDB, ni superutilisateur ni CREATEROLE) et la base
   `footperf_ai_test` dont il est propriétaire ; écrit `backend/.env.test` ;
2. transfère la propriété de `footperf_ai` à `postgres` : `footperf_app` ne peut plus
   supprimer la base ; retire `CONNECT` à `PUBLIC` et à `footperf_test` ;
3. installe les garde-fous SQL (`backend/sql/footperf_guard.sql`) dans la base principale ;
4. vérifie chaque garde-fou sur une base jetable `footperf_guard_selftest`, puis la supprime ;
5. écrit un rapport dans `backups/db_safety_setup_report.json`.

Puis, pour préparer la base de test (migrations + données synthétiques) :

```powershell
.\scripts\test-env\init-test-db.ps1          # -Reset pour régénérer les données de démonstration de TEST
```

## 3. Sauvegarde

```powershell
.\scripts\db\backup.ps1                      # sauvegarde + validation
.\scripts\db\backup.ps1 -VerifyRestore       # + restauration de contrôle
```

- `pg_dump -Fc --compress=9` de `footperf_ai` vers `backups/footperf_ai_AAAAMMJJ_HHMMSS.dump` ;
  écrit d'abord en `.partial`, renommé seulement si `pg_dump` réussit ;
- validation par `pg_restore --list` ; manifeste `.json` à côté (SHA-256, taille, nombre de
  lignes par table, version Alembic) ;
- rotation : les 15 sauvegardes les plus récentes sont conservées (`-Keep N`) — une base de
  démonstration fait environ 90 Ko ;
- le mot de passe est transmis par `PGPASSWORD`, jamais sur la ligne de commande.

Copier régulièrement `backups/` sur un support externe : une sauvegarde sur le même disque ne
protège pas d'une panne du disque.

## 4. Vérification de restauration

```powershell
.\scripts\db\verify-restore.ps1                                   # dernière sauvegarde
.\scripts\db\verify-restore.ps1 -File backups\footperf_ai_20261211_192241.dump -Upgrade
```

1. contrôle du SHA-256 par rapport au manifeste ;
2. création d'une base **temporaire isolée** `footperf_restore_check` par le rôle de test
   (jamais la base principale) ;
3. `pg_restore --no-owner --no-privileges --exit-on-error` (les déclencheurs d'événement
   `footperf_guard` sont exclus : ils exigent un superutilisateur) ;
4. comparaison des tables et du nombre de lignes avec le manifeste ; `-Upgrade` teste aussi
   `alembic upgrade head` sur la copie ;
5. suppression de la base temporaire.

**Restauration réelle de la base principale** : jamais automatique. Elle remplace des
données ; elle se fait uniquement à la main, avec l'accord explicite du propriétaire, après une
sauvegarde de l'état courant. Procédure (superutilisateur) : créer une base neuve
`footperf_ai_restored`, y restaurer le dump, vérifier (`db_tools integrity`), puis basculer
`DATABASE_URL` vers elle — l'ancienne base est conservée tant que la bascule n'est pas validée.

## 5. Procédure de migration obligatoire

```powershell
.\scripts\db\migrate.ps1           # étapes 1 à 6 seulement (simulation)
.\scripts\db\migrate.ps1 -Apply    # étapes 1 à 8 : applique sur la base principale
```

Le script s'arrête à la première erreur :

1. identification de la base ciblée et des migrations en attente (arrêt si rien à faire) ;
2. sauvegarde de la base principale ;
3. vérification de la sauvegarde (restauration temporaire + `upgrade head` sur la copie) ;
4. migration de la base de test ;
5. tests de non-régression sur l'environnement de test ;
6. analyse du SQL généré (`alembic upgrade --sql`) : refus si `DROP TABLE/COLUMN/SCHEMA/…`,
   `TRUNCATE` ou `DELETE FROM` ;
7. (`-Apply`) `alembic upgrade head` sur la base principale — **upgrade uniquement** ;
8. contrôle d'intégrité et comparaison avant / après (aucune ligne perdue).

Une migration qui supprime légitimement des données doit être discutée et autorisée
explicitement : le script la refuse.

## 6. Tests (environnement isolé)

```powershell
# terminal 1
.\scripts\test-env\start-test-backend.ps1      # API de test : 8001
# terminal 2
.\scripts\test-env\start-test-frontend.ps1     # frontend de test : 5174
# terminal 3
.\scripts\test-env\run-tests.ps1               # -SkipUi pour ignorer le navigateur
```

`run-tests.ps1` prend un instantané (lecture seule) de la base principale, lance pytest,
`smoke_api.py` et `smoke_ui.mjs`, reprend un instantané et échoue si une ligne a disparu.

Commandes séparées :

```powershell
cd backend; ..\.venv\Scripts\python.exe -m pytest              # lit backend/.env.test
cd ..; .\.venv\Scripts\python.exe scripts\smoke_api.py          # API 8001
node scripts\smoke_ui.mjs                                       # frontend 5174 -> API 8001
cd frontend; npm run build
```

`SMOKE_API_URL` permet de changer l'URL de l'API de test ; l'instance doit toujours répondre
`environment=test`.

## 7. Protections techniques

### Côté application

| Protection | Où |
|---|---|
| pytest refuse une base qui n'est pas `*_test` (`TEST_DATABASE_URL` ou `.env.test`) et la revérifie avant chaque `DROP/TRUNCATE` | `backend/tests/conftest.py` |
| L'instance `ENVIRONMENT=test` refuse de démarrer sur une base qui n'est pas `*_test` | `app/main.py` |
| `smoke_api.py` / `smoke_ui.mjs` refusent toute API dont `/api/health` ne répond pas `environment=test` ; `smoke_ui` vérifie que **toutes** les requêtes du navigateur visent l'API de test | `scripts/` |
| `alembic downgrade` et `alembic stamp` refusés sur la base principale ; chaque étape non `upgrade` refusée en dernier recours | `migrations/env.py` |
| `seed_demo_data --reset` refusé sur la base principale | `app/cli/seed_demo_data.py` |
| La base ciblée est affichée avant chaque commande Alembic | `migrations/env.py` |

Une opération destructive sur la base principale exige **les deux** conditions :
`FOOTPERF_DESTRUCTIVE_AUTHORIZATION=footperf_ai` **et** la saisie du nom de la base dans un
terminal interactif. Un processus non interactif (script, agent, CI) ne peut jamais l'obtenir.

### Côté PostgreSQL (base principale)

| Opération | Protection |
|---|---|
| `DROP DATABASE footperf_ai` | la base appartient à `postgres` : `footperf_app` ne peut pas la supprimer |
| Connexion par le rôle de test | `CONNECT` retiré à `PUBLIC` et à `footperf_test` |
| `DROP TABLE / VIEW / SCHEMA`, `ALTER TABLE … DROP COLUMN` | déclencheur d'événement `footperf_guard_block_drop` |
| `TRUNCATE` | déclencheur `footperf_guard_truncate` sur chaque table |
| `DELETE` de plus de 100 lignes en une instruction | déclencheur `footperf_guard_mass_delete` (sauf `refresh_tokens`, `alembic_version`) |
| Nouvelle table créée par une migration | protégée automatiquement (`footperf_guard_protect_new_tables`) |
| Suppression des garde-fous eux-mêmes | bloquée par `footperf_guard_block_drop` |

Contournement autorisé (session unique, après autorisation explicite du propriétaire) :
`SELECT set_config('footperf.allow_destructive', 'authorized-by-owner', true);` — utilisé
uniquement par les commandes ci-dessus après la double confirmation.

État des protections (lecture seule) :

```powershell
cd backend; ..\.venv\Scripts\python.exe -m app.cli.db_tools guard-status
..\.venv\Scripts\python.exe -m app.cli.db_tools integrity
```

## 8. Limites

- Un **superutilisateur** PostgreSQL peut tout faire (y compris `DROP DATABASE`) : son mot de
  passe ne doit jamais être stocké dans le projet.
- Le propriétaire d'une table peut désactiver ses déclencheurs (`ALTER TABLE … DISABLE
  TRIGGER`) : ce n'est pas un usage normal de l'application, mais les garde-fous ne
  remplacent pas les sauvegardes.
- Une suppression de 100 lignes ou moins par instruction, ou un `UPDATE` erroné, n'est pas
  bloqué : seule une sauvegarde permet de revenir en arrière.
- Les sauvegardes sont sur le même disque que la base ; une copie externe reste nécessaire.
- Les sauvegardes ne sont pas planifiées automatiquement : lancer `backup.ps1` avant toute
  migration (fait par `migrate.ps1`) et régulièrement.
- La base principale contient encore quelques lignes créées par les tests de l'étape PLAYER
  (objectif « Objectif test UI » archivé, questionnaire et RPE du jour du compte `player@`).
  Elles n'ont pas été supprimées : une suppression demande l'accord du propriétaire.
