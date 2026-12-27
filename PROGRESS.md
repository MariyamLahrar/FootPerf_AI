# Suivi d'avancement — FootPerf AI

Délai : 21 jours (début le 07/12/2026).

## Étape 1 — Socle Full Stack (jours 1-2)

| Bloc | Contenu | Statut |
|---|---|---|
| A | Projet, venv Python 3.12, Git, backend FastAPI (config, erreurs, CORS, Swagger, /health) | Terminé |
| B | Modèle utilisateur, migrations Alembic, authentification JWT, RBAC et création CLI de comptes | Terminé — PostgreSQL provisionné, migration appliquée |
| C | Frontend React, design system, page de connexion | Terminé |
| D | Intégration frontend-backend, espaces ADMIN / STAFF / PLAYER | Terminé — validé sur PostgreSQL réel |
| E | Tests, comptes de démonstration, test Ollama, corrections | Terminé sauf test Ollama (14 tests backend, 26 vérifications API, 24 vérifications UI) |

## Étape 2 — Espace ADMIN (jour 2)

| Module | Backend | Frontend | Tests | Statut |
|---|---|---|---|---|
| Utilisateurs et sessions (refresh token) | Terminé | Terminé | pytest + smoke | Terminé |
| Équipes | Terminé | Terminé | pytest + smoke | Terminé |
| Staff (4 profils, permissions préparées) | Terminé | Terminé | pytest + smoke | Terminé |
| Joueurs (profil sportif, CSV) | Terminé | Terminé | pytest + smoke | Terminé |
| Matchs et statistiques | Terminé | Terminé | pytest + smoke | Terminé |
| Entraînements et données physiques | Terminé | Terminé | pytest + smoke | Terminé |
| Performances et disponibilité | Terminé | Terminé | pytest + smoke | Terminé |
| Rapports (CSV, PDF) et paramètres | Terminé | Terminé | pytest + smoke | Terminé |
| Seed de démonstration | Terminé | — | vérifié sur PostgreSQL | Terminé |
| Tableau de bord dynamique | Terminé | Terminé | smoke | Terminé |

## Étape 3 — Espace PLAYER (jour 3)

| Module | Backend | Frontend | Tests | Statut |
|---|---|---|---|---|
| Liaison compte / profil joueur | Terminé | Terminé | pytest + smoke | Terminé |
| Mon profil (champs personnels / officiels verrouillés) | Terminé | Terminé | pytest + smoke | Terminé |
| Mes matchs (liste, calendrier, fiche) | Terminé | Terminé | pytest + smoke | Terminé |
| Mes statistiques (filtres, comparaison) | Terminé | Terminé | pytest + smoke | Terminé |
| Mes entraînements (GPS, FC, RPE, sRPE, ACWR) | Terminé | Terminé | pytest + smoke | Terminé |
| Mon bien-être (questionnaire quotidien) | Terminé | Terminé | pytest + smoke | Terminé |
| Ma récupération | Terminé | Terminé | pytest + smoke | Terminé |
| Mes performances (7 dimensions) | Terminé | Terminé | pytest + smoke | Terminé |
| Mes objectifs (extension, hors 12 modules du cahier des charges) | Terminé | Terminé | pytest + smoke | Terminé |
| Mes recommandations (règles) | Terminé | Terminé | pytest + smoke | Terminé |
| Notifications (cloche, historique) | Terminé | Terminé | pytest + smoke | Terminé |
| Tableau de bord PLAYER | Terminé | Terminé | pytest + smoke | Terminé |
| Coach Assistant (périmètre préparé, sans IA) | Préparé | Terminé | pytest + smoke | Bloc IA |

## Étape 4 — Espace STAFF (jour 4)

| Module | Backend | Frontend | Tests | Statut |
|---|---|---|---|---|
| Matrice de permissions centralisée (4 profils, équipes affectées) | Terminé | Terminé (menus filtrés, pages verrouillées) | pytest + smoke | Terminé |
| Tableau de bord adapté au profil | Terminé | Terminé | pytest + smoke | Terminé |
| Mes équipes, calendrier | Terminé | Terminé | pytest + smoke | Terminé |
| Joueurs (cartes / tableau) et fiche 360° | Terminé | Terminé | pytest + smoke | Terminé |
| Matchs, composition sur terrain interactif, statistiques | Terminé | Terminé | pytest + smoke | Terminé |
| Entraînements, exercices, présences, données physiques | Terminé | Terminé | pytest + smoke | Terminé |
| Import GPS CSV (modèle, contrôle, prévisualisation, confirmation) | Terminé | Terminé | pytest + smoke | Terminé |
| Statistiques, performances (7 dimensions), comparaisons | Terminé | Terminé | pytest + smoke | Terminé |
| Charge, fatigue, bien-être, récupération | Terminé | Terminé | pytest + smoke | Terminé |
| Disponibilité, absences non médicales | Terminé | Terminé | pytest + smoke | Terminé |
| Blessures, suivi médical, journal d'accès | Terminé | Terminé | pytest + smoke | Terminé |
| Alertes (règles), notifications (cloche, sans doublon) | Terminé | Terminé | pytest + smoke | Terminé |
| Rapports PDF / CSV | Terminé | Terminé | pytest + smoke | Terminé |
| Profil, paramètres | Terminé | Terminé | smoke | Terminé |
| Coach Assistant (périmètre préparé, sans IA) | Préparé | Terminé | pytest + smoke | Bloc IA |

## Étape 5 — Amélioration UI/UX et dashboards (branche `feature/ui-ux-enhancement`)

Phase principalement frontend, sans migration. Seul ajout backend : agrégats en lecture seule
du tableau de bord ADMIN (`/api/dashboard/admin`).

| Lot | Statut |
|---|---|
| Analyse de l'existant, captures « avant » (`docs/captures/phase5/avant`) | Terminé |
| Design system : jetons clair/sombre (`theme.css`), KPI, bibliothèque de graphiques | Terminé |
| Sidebar compacte/repliable, barre supérieure (Ariane, recherche, état système, thème) | Terminé |
| Dashboard ADMIN | Terminé |
| Dashboard PLAYER | Terminé |
| Dashboards STAFF (entraîneur, préparateur, analyste, médical) | Terminé |
| Harmonisation des pages secondaires (jetons, thème sombre, responsive) | Terminé |
| Coach Assistant (interface préparée, non connecté) | Terminé |
| Tests (pytest, smoke API/UI, build), captures « après » (`docs/captures/phase5/apres`) | Terminé |

Reprise : `node scripts/ui_screenshots.mjs <dossier> [light|dark|both]` (API 8001 + front 5174,
variables `ONLY=admin,player`, `SIZES=small|responsive` et `PAGES=a,b` facultatives).

## Étape 6 — Recherche et préparation des datasets IA (branche `feature/datasets-ia`)

Aucune migration, aucun accès à PostgreSQL, aucun modèle entraîné. Rapport :
[`docs/datasets/recherche-datasets.md`](docs/datasets/recherche-datasets.md).

| Lot | Statut |
|---|---|
| Recherche des sources (StatsBomb, Metrica, SkillCorner, SoccerNet, Kaggle, UCI, Zenodo, figshare, publications) | Terminé |
| Vérification des licences, liens, tailles, MD5 ; profilage mesuré de 6 sources | Terminé |
| Correspondance avec le schéma FootPerf et faisabilité des 8 fonctionnalités IA | Terminé |
| Préparation des données (nettoyage, harmonisation des échelles, jeux d'entraînement) | À faire (suite du cahier des charges) |

Reprise : `scripts\datasets\download_open_datasets.py` puis `scripts\datasets\profile_datasets.py`
(données dans `data/raw/`, jamais versionnées : la licence StatsBomb interdit la redistribution).

## Journal

- **07/12/2026 — Bloc A** : arborescence créée, venv Python 3.12.7, dépendances backend installées,
  squelette FastAPI en couches, configuration par `.env`, erreurs JSON uniformes, CORS restrictif,
  Swagger, `/api/health`, tests pytest, dépôt Git initialisé.
- **07/12/2026 — Bloc B (code)** : modèle utilisateur et rôles, migration initiale Alembic,
  connexion JWT et route `/api/auth/me`, contrôle d'accès réutilisable par rôle, création interactive
  de comptes. La base PostgreSQL locale et l'application de la migration restent à valider sur cette
  machine.
- **07/12/2026 — Blocs B–E (suite)** : service PostgreSQL 18 détecté actif et port 5432 accessible.
  `backend/.env` pointe vers `footperf_ai` / `footperf_app`, mais le mot de passe est encore un
  placeholder et la connexion échoue. Ajout d'une commande interactive de provisionnement qui
  saisit les mots de passe localement sans les afficher. Frontend React 19 / Vite 8 / Tailwind 4
  développé, login JWT connecté, routes par rôle, navigation responsive, états vides et KPI ADMIN
  issus de PostgreSQL. 11 tests backend passent; build frontend réussi. Le provisionnement,
  l'application de migration, les comptes de démonstration et le test réel des services attendent
  l'intervention locale pour les mots de passe PostgreSQL.
- **07/12/2026 — Validation réelle** : rôle `footperf_app` et base `footperf_ai` provisionnés,
  migration `0001_create_users` appliquée (tables `users`, `alembic_version`), trois comptes de
  démonstration créés. Corrections : les e-mails de démonstration en `.local` étaient refusés à la
  connexion (422, domaine à usage spécial) → passage à `footperf.example.com` et test de
  non-régression ; CORS n’autorisait pas l’origine `127.0.0.1:5173` utilisée par Vite → ajoutée ;
  messages d’état vide accentués. Ajouts : `GET /api/users` (ADMIN, filtre par rôle),
  `created_at` dans `/auth/me`, KPI comptes actifs et derniers comptes créés sur le tableau ADMIN,
  pages Utilisateurs / Staff / Joueurs (ADMIN) et Mon profil (tous rôles), lien profil dans le
  menu, garde frontend des modules par rôle, composants `PageHeader`, `RoleBadge`, `StatusBadge`.
  Résultats : 14 tests pytest, `scripts/smoke_api.py` 26/26, `scripts/smoke_ui.mjs` 24/24.

- **08/12/2026 — Espace ADMIN** : migration `0002_admin_domain` (11 tables : équipes, staff,
  affectations, joueurs, absences, matchs, statistiques, séances, présences, refresh tokens,
  journal d’activité). Sessions sécurisées par refresh token en cookie httpOnly avec rotation,
  mot de passe temporaire et changement obligatoire. API et pages React pour les 11 modules
  ADMIN, seed synthétique idempotent, sidebar compacte par catégories, composants UI partagés
  (modales, confirmations, toasts, formulaires, onglets, avatars, graphiques). Confidentialité
  médicale appliquée côté serveur. Résultats : 36 tests pytest, `smoke_api.py` 78/78,
  `smoke_ui.mjs` 49/49, build frontend réussi.

- **11/12/2026 — Espace PLAYER** : migration `0003_player_space` (questionnaires de bien-être,
  RPE déclarés, objectifs, notifications ; fréquence cardiaque moyenne / max sur les présences).
  API `/api/player/me/...` (identité issue du jeton), services de calcul documentés
  (`wellness.py`, `training_load.py`, `player_space.py`, `notifications.py`,
  `player_dashboard.py`), contexte du futur chatbot limité au joueur connecté. 13 pages React,
  cloche de notifications réelle, navigation par sections, identité visuelle sportive, garde
  d’erreur par page. Seed complété (2ᵉ compte joueur, 30 jours de bien-être, RPE, objectifs,
  notifications) sans suppression. Résultats : 52 tests pytest, `smoke_api.py` 119/119,
  `smoke_ui.mjs` 93/93 (ADMIN non régressé), build frontend réussi.
  **Incident** : pendant la vérification de la migration, une commande enchaînée
  `upgrade / downgrade / upgrade` a été lancée sur la base réelle ; l’échec masqué de la première
  étape a fait redescendre la base de `0002` à `0001`, supprimant les tables du domaine ADMIN.
  Aucune donnée réelle n’a été perdue (dernière modification d’un compte antérieure à
  l’incident ; seules les données de démonstration, régénérées à l’identique par le seed
  déterministe, le journal d’activité, les sessions et l’équipe archivée « Equipe test smoke »
  recréée par `smoke_api.py` étaient concernés ; les dates de dernière connexion ont été remises
  à zéro). Les comptes et mots de passe sont intacts. Règle adoptée : aucune rétrogradation de
  migration sur la base réelle, uniquement sur un schéma de test.

- **11/12/2026 — Sécurisation PostgreSQL (avant STAFF)** : aucune fonctionnalité métier.
  Sauvegardes `pg_dump` horodatées et validées (`backups/`, ignoré par Git, manifeste SHA-256 et
  comptages), vérification de restauration dans une base temporaire isolée, procédure de
  migration en 8 étapes (`scripts/db/migrate.ps1`). Environnement de test isolé : base
  `footperf_ai_test`, rôle `footperf_test` sans accès à la base principale, `backend/.env.test`,
  API 8001, frontend 5174 ; pytest, `smoke_api.py` et `smoke_ui.mjs` refusent de viser la base
  principale. Garde-fous PostgreSQL sur `footperf_ai` (propriétaire `postgres`, déclencheurs
  contre DROP / TRUNCATE / suppressions massives) ; `alembic downgrade|stamp` et
  `seed_demo_data --reset` refusés sur la base principale sans double autorisation interactive.
  Règles consignées dans `CLAUDE.md` et `docs/database-safety.md`. Résultats (environnement de
  test) : 67 tests pytest, `smoke_api.py` 120/120, `smoke_ui.mjs` 94/94 (toutes les requêtes
  vers l’API 8001), build frontend réussi ; restauration de la sauvegarde vérifiée ; base
  principale identique avant / après (instantanés comparés).

- **11/12/2026 — Espace STAFF (branche `feature/espace-staff`)** :
  backend (`fab9df4`) — matrice de permissions centralisée (`permissions/scopes.py`,
  `docs/staff-permissions.md`), contexte STAFF résolu côté serveur (`permissions/staff_context.py`),
  migration `0004_staff_space` (dossiers médicaux, suivi, journal d'accès, schéma de composition,
  exercices), API `/api/staff-space` (47 routes), seed STAFF additif. Frontend (`eee0bba`) —
  barre latérale par catégories filtrée selon le profil, 25 pages (terrain interactif,
  assistant d'import GPS, dossiers médicaux, charge, bien-être, comparaisons, rapports…),
  cloche de notifications STAFF. Tests sur `footperf_ai_test` : pytest 83/83, smoke API 214/214,
  smoke UI 224/224, `npm run build` OK, base principale inchangée pendant les tests.
  Base principale : migration appliquée via `migrate.ps1 -Apply` (sauvegarde
  `footperf_ai_20261211_204400.dump` vérifiée par restauration, tests, analyse non destructive,
  intégrité OK, aucune perte), puis sauvegarde `footperf_ai_20261211_205504.dump` et seed
  additif (3 comptes STAFF, 2 dossiers fictifs, 7 compositions, 20 listes d'exercices ; aucune
  ligne perdue, équipe « st » et lignes de test PLAYER conservées).

- **17/12/2026 — Étape 5 : UI/UX et dashboards (branche `feature/ui-ux-enhancement`)** :
  design system clair/sombre (`theme.css`, `lib/theme.tsx`), sidebar compacte/repliable mémorisée,
  barre supérieure (fil d'Ariane, recherche `Ctrl+K`, état système vérifié par `/api/health`,
  bascule de thème), bibliothèque de graphiques ECharts (`components/charts`), KPI enrichis
  (unité, info-bulle, tendance, variation réelle uniquement), dashboards ADMIN, PLAYER et quatre
  dashboards STAFF par profil, Coach Assistant (interface seule, non connecté). Aucune migration ;
  seul ajout backend : agrégats en lecture seule de `/api/dashboard/admin` (comptes par rôle,
  activité mensuelle, dernières connexions, points d'attention). Résultats sur l'environnement de
  test : pytest 84/84, `smoke_api.py` 214/214, `smoke_ui.mjs` 224/224, `npm run build` réussi,
  base principale inchangée (contrôle avant/après de `run-tests.ps1`). Contrôles de smoke ajustés :
  nouvelles classes du dashboard, salutation en capitales, unicité des rappels quotidiens par jour
  (clé `wellness:<date>` déjà par jour côté serveur).

## Reste à faire

- UI : fusion de la branche `feature/ui-ux-enhancement` dans `main` (non faite) ; chunk ECharts
  de 690 Ko (chargé à la demande, découpage plus fin possible) ; notifications ADMIN dans la
  cloche ; heatmaps / positionnement impossibles sans données de tracking.
- Espace STAFF : seuils physiques individualisés validés par le préparateur (pour noter les
  dimensions « Physique » et « Charge physiologique »), import GPS multi-séances, export PDF
  avec graphiques avancés.
- Espace PLAYER : IPG (percentiles et pondérations par poste), recommandations IA et
  chatbot — prévus dans le bloc IA ; validation de seuils physiques par le staff pour noter
  les dimensions « Physique » et « Charge physiologique ».
- Prédictions IA (scikit-learn), recommandations et alertes intelligentes.
- Chatbot Coach Assistant (Ollama `qwen2.5:3b`) — emplacement UI prêt, test Ollama à faire.
- Notifications ADMIN (celles du joueur et du staff sont en place).
- Limites connues : images (logos, photos) stockées en data-URL en base (400 Ko max) ; import CSV
  envoyé en JSON (pas de dépendance multipart) ; PDF généré par un module interne simple (polices
  standard, pas d’images).
- Données : sauvegardes non planifiées automatiquement et stockées sur le même disque (copie
  externe à faire) ; lignes de test de l’étape PLAYER encore présentes dans la base principale
  (« Objectif test UI » archivé, questionnaire / RPE du jour de `player@`), à supprimer seulement
  sur décision du propriétaire. Limites des garde-fous : voir `docs/database-safety.md` §8.
