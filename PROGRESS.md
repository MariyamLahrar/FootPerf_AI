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

## Reste à faire

- Espace STAFF : interfaces métier filtrées par équipes affectées (permissions backend déjà
  préparées dans `app/permissions/scopes.py`), saisie médicale par le staff médical.
- Espace PLAYER : statistiques personnelles, bien-être, récupération.
- Prédictions IA (scikit-learn), recommandations et alertes intelligentes.
- Chatbot Coach Assistant (Ollama `qwen2.5:3b`) — emplacement UI prêt, test Ollama à faire.
- Notifications réelles (emplacement UI prêt).
- Limites connues : images (logos, photos) stockées en data-URL en base (400 Ko max) ; import CSV
  envoyé en JSON (pas de dépendance multipart) ; PDF généré par un module interne simple (polices
  standard, pas d’images).
