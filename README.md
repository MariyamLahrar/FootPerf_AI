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
```

`provision_postgres` demande localement, sans les afficher, un nouveau mot de passe pour
`footperf_app` et le mot de passe du superutilisateur PostgreSQL. Il met à jour
`backend/.env`, puis crée le rôle et la base `footperf_ai` s’ils sont absents.
`seed_demo_users` crée les trois comptes de démonstration et écrit leurs mots de passe
générés dans `backend/.env.demo` (fichier local ignoré par Git).

État sur ce poste : rôle `footperf_app` et base `footperf_ai` créés, migration `0001_create_users`
appliquée (tables `users` et `alembic_version`), comptes de démonstration créés.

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
- Liste des comptes (ADMIN uniquement) : `GET /api/users?role=staff|player|admin`

### Espaces frontend

| Rôle | URL | Pages avec données réelles | Pages en état vide (modules à venir) |
|---|---|---|---|
| ADMIN | `/admin` | Vue d’ensemble (KPI, graphique, derniers comptes), Utilisateurs, Staff, Joueurs, Mon profil | Équipes, Matchs, Entraînements, Performances, Prédictions IA, Alertes, Rapports, Paramètres |
| STAFF | `/staff` | Mon profil | Vue d’ensemble, Équipes affectées, Joueurs, Matchs, Entraînements, Performances, Fatigue, Prédictions, Rapports |
| PLAYER | `/player` | Mon profil | Mon espace, Statistiques, Performances, Entraînements, Bien-être, Récupération, Recommandations |

Après connexion, chaque compte est redirigé vers son espace ; toute URL d’un autre espace
ou d’un module non autorisé redirige vers l’espace du rôle.

L'inscription publique est désactivée. Les routes de tableau de bord refusent tout rôle
autre que celui attendu. Les sections sportives encore non implémentées affichent un état
vide ; les premiers KPI ADMIN sont calculés depuis les comptes PostgreSQL existants.

## Tests

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m pytest
```

Frontend : depuis `frontend/`, `npm run build`.

Tests de bout en bout (API et frontend lancés, comptes de démonstration créés), depuis la racine :

```powershell
.\.venv\Scripts\python.exe scripts\smoke_api.py   # API réelle : JWT, PostgreSQL, 403 par rôle
node scripts\smoke_ui.mjs                          # Interface via Edge headless : 3 comptes
```

## Sécurité

- Aucun secret dans le dépôt : tout passe par `backend/.env` (ignoré par Git).
- Les identifiants générés sont conservés dans `backend/.env.demo` (ignoré par Git) ; ne pas
  les utiliser en production.
- Le jeton d'accès frontend est conservé dans `sessionStorage` et supprimé à la déconnexion.
- Les données synthétiques sont identifiées comme telles.
