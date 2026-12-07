# FootPerf AI

Plateforme web d'analyse des performances des footballeurs à l'aide de l'intelligence artificielle.
PFA 2026-2027 — EMSI Rabat — Mariyam Lahrar & Youssra Akaili — Encadrant : M. Jahid Tarik.

## Architecture

```
React + TypeScript (frontend/)  →  FastAPI (backend/)  →  PostgreSQL / scikit-learn (ml/) / Ollama (qwen2.5:3b)
```

| Dossier | Contenu |
|---|---|
| `backend/` | API FastAPI : `core` (config, BD, erreurs), `api` (routes), `models`, `schemas`, `services`, `auth`, `permissions`, `ai`, `chatbot`, `tests` |
| `frontend/` | Application React + TypeScript + Vite + Tailwind + ECharts |
| `ml/` | Notebooks et modèles entraînés (non versionnés) |
| `data/` | Jeux de données : `raw` (réels), `synthetic` (synthétiques, identifiés), `processed` |
| `docs/` | Documentation technique, écarts au cahier des charges, résultats de tests |
| `scripts/` | Scripts utilitaires (base de données, seed, tests Ollama) |

## Prérequis (déjà installés)

Python 3.12 · Node.js 24 · PostgreSQL 18 · Ollama avec `qwen2.5:3b` · Git

## Installation du backend (Windows PowerShell)

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env   # puis renseigner les valeurs
```

## Lancement du backend

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

- API : http://localhost:8000/api/health
- Swagger : http://localhost:8000/docs

## Tests

```powershell
cd C:\Users\hp\Desktop\FootPerf_AI\backend
..\.venv\Scripts\python.exe -m pytest
```

## Sécurité

- Aucun secret dans le dépôt : tout passe par `backend/.env` (ignoré par Git).
- Les comptes de démonstration ne doivent jamais être utilisés en production.
- Les données synthétiques sont identifiées comme telles.
