# FootPerf AI

Plateforme web d'analyse des performances des footballeurs à l'aide de l'intelligence artificielle.
PFA 2026-2027 — EMSI Rabat — Mariyam Lahrar & Youssra Akaili — Encadrant : M. Jahid Tarik.

## Architecture

```
React + TypeScript + Vite (frontend/)  →  FastAPI (backend/)  →  PostgreSQL / scikit-learn (ml/) / Ollama (qwen2.5:3b)
```

| Dossier | Contenu |
|---|---|
| `backend/` | API FastAPI : `core` (config, BD, erreurs), `api` (routes), `models`, `schemas`, `services`, `auth`, `permissions`, `ai`, `chatbot`, `tests` |
| `frontend/` | Application React + TypeScript + Vite + Tailwind, React Router, TanStack Query, Lucide, ECharts |
| `ml/` | Notebooks et modèles entraînés (non versionnés) |
| `data/` | Jeux de données : `raw` (réels), `synthetic` (synthétiques, identifiés), `processed` |
| `docs/` | Documentation technique, écarts au cahier des charges, résultats de tests |
| `scripts/` | Scripts utilitaires (base de données, seed, tests Ollama) |

## Prérequis (déjà installés)

Python 3.12 · Node.js 24 · PostgreSQL 18 · Ollama avec `qwen2.5:3b` · Git

## Configuration initiale PostgreSQL (Windows PowerShell)

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m app.cli.provision_postgres
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.cli.seed_demo_users
..\.venv\Scripts\python.exe -m app.cli.seed_demo_data
```

`provision_postgres` demande localement, sans les afficher, un nouveau mot de passe pour
`footperf_app` et le mot de passe du superutilisateur PostgreSQL. Il met à jour
`backend/.env`, puis crée le rôle et la base `footperf_ai` s’ils sont absents.
`seed_demo_users` crée les trois comptes de démonstration et écrit leurs mots de passe
générés dans `backend/.env.demo` (fichier local ignoré par Git).

`seed_demo_data` insère le jeu de démonstration sportif **synthétique** (marqué `is_demo`,
noms « FootPerf Démo… », adversaires « (fictif) ») : 2 équipes, 25 joueurs, 4 membres du staff,
10 matchs (7 joués avec statistiques individuelles), 20 séances (14 réalisées avec présences
et données physiques) et 5 absences. Le script est déterministe et idempotent ; il ne supprime
jamais de compte. `--reset` supprime uniquement les données de démonstration puis les recrée.

État sur ce poste : rôle `footperf_app` et base `footperf_ai` créés, migrations `0001_create_users`
et `0002_admin_domain` appliquées (13 tables), comptes et données de démonstration créés.

### Comptes de démonstration

| Rôle | E-mail | Mot de passe |
|---|---|---|
| ADMIN | `admin@footperf.example.com` | voir `ADMIN_PASSWORD` dans `backend/.env.demo` |
| STAFF | `staff@footperf.example.com` | voir `STAFF_PASSWORD` dans `backend/.env.demo` |
| PLAYER | `player@footperf.example.com` | voir `PLAYER_PASSWORD` dans `backend/.env.demo` |

Le domaine réservé `example.com` est utilisé car la validation e-mail refuse les domaines à
usage spécial comme `.local`.

## Lancement des applications

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Dans un second terminal :

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\frontend
npm run dev
```

Le frontend lit l’URL de l’API dans `frontend/.env` (`VITE_API_URL=http://127.0.0.1:8000/api`).
`CORS_ORIGINS` dans `backend/.env` autorise `http://localhost:5173` et `http://127.0.0.1:5173`.

- Application : http://127.0.0.1:5173
- API : http://127.0.0.1:8000/api/health
- Swagger : http://127.0.0.1:8000/docs
- Connexion : `POST /api/auth/login` avec `{ "email": "...", "password": "..." }`
- Identite courante : `GET /api/auth/me` avec un jeton Bearer
- Tableaux ADMIN / STAFF / PLAYER : `/api/dashboard/admin`, `/api/dashboard/staff`, `/api/dashboard/player`
- API ADMIN (toutes protégées par le rôle ADMIN côté serveur) : `/api/users`, `/api/teams`,
  `/api/staff`, `/api/players` (+ `/import`), `/api/matches` (+ `/stats`, `/archive`),
  `/api/trainings` (+ `/attendance`, `/archive`), `/api/performance/players`,
  `/api/availability/summary|absences`, `/api/reports/*.csv`, `/api/reports/teams/{id}.pdf`

### Espace ADMIN (complet)

| Module | URL | Fonctionnalités |
|---|---|---|
| Vue d’ensemble | `/admin` | 8 KPI PostgreSQL, 5 graphiques ECharts (postes, équipes, résultats, disponibilité, charge sRPE hebdomadaire), prochains matchs / séances, activité récente, filtres équipe / saison / période, accès rapides |
| Utilisateurs | `/admin/utilisateurs` | CRUD, rôles, activation / désactivation (dernier admin protégé), réinitialisation sécurisée (mot de passe temporaire, changement obligatoire), recherche, filtres, pagination |
| Équipes | `/admin/equipes` | CRUD, logo, archivage, affectation joueurs / staff, fiche (effectif, staff, matchs, séances, bilan), rapport PDF |
| Staff | `/admin/staff` | 4 profils, CRUD, multi-équipes, responsabilités, liaison compte STAFF, archivage, permissions métier préparées (`/api/staff/capabilities`) |
| Joueurs | `/admin/joueurs` | Profil sportif distinct du compte, photo, CRUD, archivage, liaison compte PLAYER, import CSV, vue tableau / cartes, fiche détaillée |
| Matchs | `/admin/matchs` | CRUD, score et résultat, archivage, composition, statistiques individuelles (dont xG / xA) et indicateurs dérivés calculés |
| Entraînements | `/admin/entrainements` | CRUD, annulation, archivage, vue liste / calendrier, présences, données physiques, RPE et charge sRPE |
| Performances | `/admin/performances` | Statistiques agrégées, filtres équipe / poste / saison / période, classement et comparaison radar (2 à 4 joueurs) |
| Disponibilité | `/admin/disponibilite` | Taux, motifs, état de l’effectif, absences non médicales ; motifs médicaux confidentiels |
| Rapports | `/admin/rapports` | CSV joueurs, équipes, statistiques de matchs ; PDF par équipe |
| Paramètres | `/admin/parametres` | Profil, changement de mot de passe, déconnexion de tous les appareils |

Prédictions IA et Alertes sont marquées « Bientôt » et affichent « Non disponible dans cette
version » : aucun résultat d’IA ni prédiction fictive n’est présenté.

Les espaces STAFF (`/staff`) et PLAYER (`/player`) ne sont pas encore développés : ils affichent
le profil du compte et des pages d’attente. Toute URL d’un autre espace ou d’un module non
autorisé redirige vers l’espace du rôle. L’inscription publique est désactivée.

## Tests

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m pytest
```

36 tests : authentification, sessions et refresh tokens, utilisateurs, puis CRUD et règles
métier de tous les modules ADMIN sur un schéma PostgreSQL isolé (`pytest_footperf`, vidé à
chaque test — la base de l’application n’est pas modifiée).

Frontend : depuis `frontend/`, `npm run build`.

Tests de bout en bout (API et frontend lancés, comptes de démonstration créés), depuis la racine :

```powershell
.\.venv\Scripts\python.exe scripts\smoke_api.py   # 78 vérifications : JWT, 403 par rôle, modules ADMIN, PDF, confidentialité
node scripts\smoke_ui.mjs                          # 49 vérifications : 3 comptes, 11 modules ADMIN, fiches, persistance
```

`smoke_api.py` réutilise une équipe « Equipe test smoke » (créée au premier passage puis
archivée) pour vérifier création, modification, persistance et archivage.
```

## Sécurité

- Aucun secret dans le dépôt : tout passe par `backend/.env` (ignoré par Git).
- Les identifiants générés sont conservés dans `backend/.env.demo` (ignoré par Git) ; ne pas
  les utiliser en production.
- Jeton d’accès JWT court (15 min) en `sessionStorage` ; refresh token opaque en cookie
  `httpOnly` (`SameSite=Lax`, chemin `/api/auth`), haché en base, renouvelé à chaque usage ;
  la réutilisation d’un jeton révoqué ferme toutes les sessions.
- Mots de passe : 10 caractères minimum avec lettres et chiffres, hachés ; les comptes créés
  ou réinitialisés reçoivent un mot de passe temporaire à changer à la première connexion.
- Contrôle du rôle ADMIN sur chaque route serveur ; l’administrateur ne voit pas le détail
  des indisponibilités médicales et ne peut pas en déclarer.
- Les données synthétiques sont identifiées comme telles.
