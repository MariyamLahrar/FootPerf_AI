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
| `ml/` | Environnement IA (`ml/.venv`, `ml/requirements.txt`), notebooks exécutés ; modèles entraînés non versionnés |
| `data/` | Jeux de données : `raw` (réels), `synthetic` (synthétiques, identifiés), `processed` |
| `docs/` | Documentation technique, écarts au cahier des charges, résultats de tests |
| `scripts/` | Scripts utilitaires (base de données, seed, tests Ollama) |

## Prérequis (déjà installés)

Python 3.12 · Node.js 24 · PostgreSQL 18 · Ollama avec `qwen2.5:3b` · Git

## Installation depuis un clone (Windows PowerShell)

```powershell
git clone https://github.com/MariyamLahrar/FootPerf_AI.git
cd FootPerf_AI
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env      # puis compléter localement (jamais commité)
Copy-Item frontend\.env.example frontend\.env
cd frontend; npm install; cd ..
ollama pull qwen2.5:3b                            # modèle local de l'Assistant
```

Les modèles ML entraînés et les jeux de données bruts ne sont pas versionnés : voir la section
IA ci-dessous pour les régénérer.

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
jamais de compte. `--reset` supprime uniquement les données de démonstration puis les recrée ;
il est **refusé sur la base principale** (réservé à la base de test).
Il complète aussi l’espace PLAYER sans rien supprimer : second compte joueur
`player2@footperf.example.com` (mot de passe écrit dans `backend/.env.demo` sous `PLAYER2_*`),
liaison des comptes joueurs à « Nabil Amrani » et « Rayan Benjelloun », 30 jours de
questionnaires de bien-être (hors jour courant), fréquences cardiaques et programmes de séance,
RPE déclarés, 4 objectifs par joueur relié et notifications. Relancer le script n’ajoute que ce
qui manque. Pour l’espace STAFF, il ajoute de la même façon trois comptes reliés aux membres du
staff de démonstration (préparateur physique, analyste, staff médical ; mots de passe sous
`STAFF_PHYSICAL_*`, `STAFF_ANALYST_*`, `STAFF_MEDICAL_*` dans `backend/.env.demo`), des dossiers
de blessure fictifs pour les absences médicales de démonstration, des compositions 4-3-3 et des
exercices structurés (uniquement là où ces champs sont vides).

État sur ce poste : rôle `footperf_app` et base `footperf_ai` créés, migrations `0001_create_users`,
`0002_admin_domain`, `0003_player_space` et `0004_staff_space` appliquées (20 tables), comptes et
données de démonstration créés.

### Comptes de démonstration

| Rôle | E-mail | Mot de passe |
|---|---|---|
| ADMIN | `admin@footperf.example.com` | voir `ADMIN_PASSWORD` dans `backend/.env.demo` |
| STAFF — entraîneur | `staff@footperf.example.com` | voir `STAFF_PASSWORD` dans `backend/.env.demo` |
| STAFF — préparateur physique | `prepa@footperf.example.com` | voir `STAFF_PHYSICAL_PASSWORD` dans `backend/.env.demo` |
| STAFF — analyste de performance | `analyste@footperf.example.com` | voir `STAFF_ANALYST_PASSWORD` dans `backend/.env.demo` |
| STAFF — staff médical | `medical@footperf.example.com` | voir `STAFF_MEDICAL_PASSWORD` dans `backend/.env.demo` |
| PLAYER | `player@footperf.example.com` | voir `PLAYER_PASSWORD` dans `backend/.env.demo` |
| PLAYER (2) | `player2@footperf.example.com` | voir `PLAYER2_PASSWORD` dans `backend/.env.demo` |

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
- API STAFF : `/api/staff-space/...` (47 routes, rôle STAFF + profil + équipes affectées vérifiés
  côté serveur à chaque requête ; voir [`docs/staff-permissions.md`](docs/staff-permissions.md))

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

| Intelligence artificielle | `/admin/predictions` | Quatre modules IA (objectif, état réel, résultats agrégés anonymes, limites), graphiques, fiche IA d’un joueur sans donnée de bien-être |
| Alertes | `/admin/alertes` | Points d’attention par niveau, comptages IA anonymes, date de dernière actualisation |

### Espace PLAYER (complet)

Toutes les routes sont sous `/api/player/me/...` : l’identité du joueur est déduite du jeton,
jamais d’un identifiant transmis par le client. Un joueur ne voit que ses données et les
informations collectives de son équipe (aucune statistique individuelle d’un coéquipier) ; les
ressources d’un autre joueur répondent 404. Les entrées refusent tout champ inattendu (422).

| Module | URL | Fonctionnalités |
|---|---|---|
| Tableau de bord | `/player` | En-tête personnalisé (photo, nom, équipe, poste, numéro, disponibilité), KPI adaptés au poste, 5 graphiques (performances par match, minutes, charge hebdomadaire, fatigue / bien-être, radar des dimensions), prochain match et entraînement, derniers résultats, activité récente, rappel du questionnaire, notifications, recommandations |
| Mon profil | `/player/profil` | Photo, date de naissance, nationalité et e-mail modifiables ; fiche sportive officielle (équipe, poste, numéro, mensurations, statut, disponibilité) verrouillée ; changement de mot de passe |
| Mes statistiques | `/player/statistiques` | Totaux, xG / xA, indicateurs par 90 min, filtres saison / compétition / période, historique par match, forme récente (3 derniers matchs vs 3 précédents), indicateurs clés du poste ; lecture seule, valeurs absentes affichées « — » |
| Mes performances | `/player/performances` | 7 dimensions (technique, tactique, physique, charge physiologique, bien-être, médical / disponibilité, discipline), radar, période récente vs précédente (30 / 45 / 90 j), points forts (≥ 75) et axes d’amélioration (< 50), records, tendances (> 10 %) |
| Mes matchs | `/player/matchs` | À venir / joués, filtres compétition et période, vue liste ou calendrier, badges V / N / D, temps de jeu ; fiche match avec mes statistiques et données collectives de l’équipe |
| Mes entraînements | `/player/entrainements` | À venir / historique, calendrier, programme, présence officielle, GPS (distance, vitesse, sprints, accélérations), fréquence cardiaque, saisie du RPE (7 jours après la séance, hors absence), sRPE, charge aiguë / chronique, ACWR, monotonie |
| Mon bien-être | `/player/bien-etre` | Questionnaire quotidien (sommeil, qualité, fatigue, stress, humeur, douleurs, motivation, commentaire), une réponse par jour modifiable le jour même, calendrier de complétion, graphiques, historique, écart personnel (z-score) |
| Ma récupération | `/player/recuperation` | Disponibilité officielle, dernière réponse, charge récente, tendances 7 j, graphiques 7 / 30 j, messages issus de règles documentées invitant à contacter le staff (pas de diagnostic) |
| Mes objectifs | `/player/objectifs` | Création (catégorie, indicateur, cible, échéance), progression calculée automatiquement, modification, archivage ; aucune statistique officielle modifiée |
| Mes recommandations | `/player/recommandations` | Règles simples et explicites (questionnaire, fatigue, douleurs, sommeil, RPE en attente, prochains événements, ACWR, objectifs), séparées des futures recommandations IA |
| Mes notifications | `/player/notifications` | Prochain match, prochain entraînement, questionnaire à compléter, objectif atteint, nouvelles statistiques ; cloche avec compteur, marquer lu / tout lu, historique, sans doublon |
| Coach Assistant | `/player/assistant` + bouton flottant | Assistant local Ollama `qwen2.5:3b` limité aux données du joueur connecté (étape 13, voir plus bas) |
| Paramètres | `/player/parametres` | Compte, mot de passe, déconnexion de tous les appareils |

Règles de calcul (affichées dans l’interface) : score de bien-être = qualité du sommeil + humeur
+ (6 − fatigue) + (6 − stress) + (6 − douleurs), de 5 à 25 (≥ 20 bon, 15–19 à surveiller, < 15
bas) ; sRPE = RPE × minutes ; charge aiguë = somme sur 7 jours, chronique = somme sur 28 jours / 4,
ACWR à partir de 3 séances chargées (> 1,5 charge élevée). L’IPG (percentiles et pondérations
par poste) n’est pas calculé : il est réservé au bloc IA, comme le chatbot et les modèles ML.

### Espace STAFF (complet)

Un seul espace `/staff` pour les quatre profils (entraîneur, préparateur physique, analyste de
performance, staff médical). `GET /api/staff-space/me` renvoie le profil, les équipes affectées
**actives** et les modules autorisés : la barre latérale (catégories ESPACE DE TRAVAIL, GESTION
SPORTIVE, ANALYSE, SUIVI PHYSIQUE, SUIVI MÉDICAL, ACCOMPAGNEMENT, COMPTE) n’affiche que ces
modules, et une URL non autorisée affiche une page verrouillée. Le serveur reste seul juge :
chaque route vérifie la capacité requise et l’appartenance de la ressource à une équipe affectée
(403 sinon, 404 si la ressource n’existe pas). Matrice complète :
[`docs/staff-permissions.md`](docs/staff-permissions.md).

| Module | URL | Fonctionnalités |
|---|---|---|
| Tableau de bord | `/staff` | Accueil personnalisé (nom, profil, équipes), filtres équipe / saison / période, KPI, prochain match et séance, disponibilité, résultats, activités ; selon le profil : indicateurs collectifs, charge, bien-être, alertes |
| Mes équipes | `/staff/equipes` | Équipes affectées (effectif, staff, bilan) ; fiche avec onglets effectif, matchs, entraînements, calendrier, performances ; rapport PDF / CSV |
| Calendrier | `/staff/calendrier` | Calendrier mensuel des matchs et séances, à venir / récents |
| Joueurs | `/staff/joueurs` | Cartes ou tableau, avatars, recherche, filtres (équipe, poste, disponibilité), tri, pagination ; fiche 360° dont les onglets dépendent du profil (profil, statistiques, performances, entraînements et charge, bien-être, récupération, médical) |
| Matchs | `/staff/matchs` | CRUD (entraîneur), filtres, score ; terrain interactif (7 schémas, clic ou glisser-déposer, titulaires / remplaçants, joueurs indisponibles signalés) ; statistiques individuelles et temps de jeu contrôlés (buts ≤ score) |
| Entraînements | `/staff/entrainements` | Planification, objectifs, exercices, annulation (jamais de suppression), présences ; données physiques et import GPS CSV (modèle pré-rempli, contrôle des colonnes et unités, prévisualisation, doublons, lignes invalides, confirmation) réservés au préparateur physique |
| Disponibilité | `/staff/disponibilite` | Statuts partageables (disponible, en reprise, indisponible ; motif médical affiché « Raison médicale ») ; absences non médicales (entraîneur, staff médical) |
| Statistiques | `/staff/statistiques` | Collectif et individuel, filtres saison / compétition / poste / période, tri, graphiques par match et par ligne |
| Performances | `/staff/performances` | 7 dimensions par joueur, radar, période récente vs précédente, points forts, records ; pas d’IPG inventé |
| Comparaisons | `/staff/comparaisons` | 2 à 4 joueurs (radar, tableau, histogramme) ; deux périodes pour un joueur ou le collectif |
| Rapports | `/staff/rapports` | Joueur, équipe, match, entraînement, charge, disponibilité en PDF et CSV, mêmes permissions que l’API, export tracé |
| Charge physique | `/staff/charge` | sRPE, charge aiguë / chronique, ACWR, monotonie, distance, vitesse, sprints, accélérations, FC, carte de chaleur 14 j |
| Fatigue / Bien-être / Récupération | `/staff/fatigue`, `/staff/bien-etre`, `/staff/recuperation` | Questionnaires des joueurs en lecture seule, tendances 7 / 30 j, taux de réponse, questionnaires manquants ; commentaires réservés au préparateur et au médical ; état de récupération par règles transparentes (aucun diagnostic) |
| Blessures / Suivi médical | `/staff/blessures`, `/staff/suivi-medical` | Staff médical uniquement : dossiers confidentiels, étapes de reprise, décisions de retour (auteur obligatoire), retours prévus, relances, journal des accès |
| Alertes | `/staff/alertes` | Règles documentées (ACWR, z-score de bien-être, sommeil, fatigue, vitesse max, questionnaires, suivi médical), filtrées par profil |
| Notifications | `/staff/notifications` + cloche | Matchs, séances, changements de disponibilité, questionnaires, relances, alertes ; sans doublon ; lu / tout lu |
| Coach Assistant | `/staff/assistant` + bouton flottant | Assistant local Ollama limité au profil et aux équipes affectées (étape 13, voir plus bas) |
| Profil / Paramètres | `/staff/profil`, `/staff/parametres` | Profil, équipes et permissions en lecture seule ; mot de passe, sessions |

Les modifications faites par le staff (matchs, compositions, statistiques, séances, présences,
absences, statut de disponibilité) sont immédiatement visibles dans les espaces ADMIN et PLAYER :
les trois espaces lisent les mêmes tables.

Toute URL d’un autre espace redirige vers l’espace du rôle. L’inscription publique est désactivée.

## Interface (UI/UX, étape 5)

- **Thème clair / sombre** : bouton dans la barre supérieure et dans le menu du profil,
  mémorisé dans le navigateur (`footperf.theme`) ; les graphiques ECharts suivent le thème.
  Jetons de couleur dans `frontend/src/theme.css` (marine `#0F172A`, émeraude `#10B981`).
- **Sidebar** : mode compact (icônes + infobulles) ou étendu, catégories repliables,
  préférences mémorisées par rôle, déconnexion accessible ; seuls les modules autorisés
  apparaissent (règles inchangées).
- **Barre supérieure** : fil d’Ariane, recherche contextuelle `Ctrl+K` (modules autorisés,
  joueurs et équipes accessibles au compte), notifications, menu du profil, indicateur d’état
  réellement vérifié par `GET /api/health` (API + base) toutes les 60 s.
- **Tableaux de bord** : ADMIN (centre de pilotage), PLAYER (espace athlète) et un tableau par
  profil STAFF (entraîneur, préparateur physique, analyste, médical). Les filtres (équipe,
  saison, période) relancent réellement les requêtes ; aucune variation ni donnée fictive, une
  valeur absente s’affiche « — ».
- **Composants** : `components/charts` (ligne, aire, barres, anneau, radar, nuage de points,
  comparaison, sparkline ; états chargement / vide, export PNG), `components/dashboard/Dash.tsx`,
  `KpiCard` (unité, info-bulle, tendance, variation réelle).
- **Coach Assistant** : panneau de conversation préparé à l'étape 5, connecté à Ollama à l'étape 13.
- **Captures** : `node scripts/ui_screenshots.mjs <dossier> [light|dark|both]` (environnement de
  test uniquement ; variables `ONLY`, `SIZES=small|responsive`, `PAGES`). Captures avant/après
  dans `docs/captures/phase5/`.

## Datasets publics et préparation IA (étape 6)

Aucun modèle n'est encore entraîné ; aucune donnée publique n'est importée dans PostgreSQL.
Documentation : [`docs/datasets/`](docs/datasets/) (recherche, catalogue, dictionnaire des variables,
correspondance FootPerf, faisabilité des modèles, limites).

```powershell
py -3.12 -m venv ml\.venv
.\ml\.venv\Scripts\python.exe -m pip install -r ml\requirements.txt
.\.venv\Scripts\python.exe scripts\datasets\download_open_datasets.py --with-statsbomb-wc2022  # data\raw\ (~340 Mo)
.\ml\.venv\Scripts\python.exe scripts\datasets\prepare_all.py          # data\processed\<source>\ (~50 s)
.\ml\.venv\Scripts\python.exe ml\notebooks\build_01_exploration.py     # notebook exécuté + figures
```

`data/raw/` et `data/processed/` ne sont jamais versionnés (licence StatsBomb : redistribution
interdite ; Metrica : aucune licence formelle). Crédits : StatsBomb, Wyscout / Pappalardo et al.,
SkillCorner, Metrica Sports, SoccerMon (Midoglu et al.), TACKLE.

## KPI, sept dimensions et IPG (étape 7)

Chaque joueur est évalué sur 7 dimensions :

1. Technique
2. Tactique
3. Physique
4. Charge physiologique
5. Bien-être et état mental
6. État médical et disponibilité
7. Discipline

Chaque dimension est notée sur 100 à partir des données PostgreSQL. Les notes s'appuient sur des
centiles par poste (référentiels publics agrégés) ou sur des centiles internes à l'effectif.
Une dimension sans données suffisantes est « Non évaluée », jamais 0.

L'**IPG** (0–100) est la moyenne pondérée par poste des dimensions évaluées. Les pondérations
sont provisoires. Le résultat est accompagné d'un taux de couverture et d'un niveau de confiance.
Il n'est calculé qu'à partir de 60 % de couverture, et il est affiché « partiel » s'il manque des
dimensions.

Les dimensions qu'un profil STAFF n'est pas autorisé à voir sont masquées et exclues du calcul.
Méthodologie, seuils et exemples chiffrés : [`docs/kpi-ipg.md`](docs/kpi-ipg.md).

## Intégration IA et recommandations (étape 12)

Les quatre modules ML sont calculés à la demande, en lecture seule, sans migration ni réentraînement.
Ils sont affichés dans les pages existantes :

- PLAYER : « Mes recommandations » ;
- STAFF : onglet « Analyse IA » de la fiche joueur et synthèse sur le tableau de bord ;
- ADMIN : fiche joueur et carte « Modules IA » de la vue d'ensemble.

Les quatre modules :

- **Estimation de performance** : expérimentale, sur l'échelle PlayeRank. Ce n'est ni l'IPG ni une note sur 100.
- **Profil de jeu** : au moins 900 minutes et 10 matchs.
- **Vigilance charge et récupération** : aucune probabilité de blessure.
- **Écarts de fatigue** : seuils expérimentaux.

S'y ajoutent des recommandations déterministes. Chacune est justifiée par une priorité, ses déclencheurs,
ses sources et sa date de calcul.

Accès selon le profil, vérifiés côté serveur (`/api/ai/*`) ; aucune donnée médicale ni commentaire lu.
Documentation : [`docs/ai-integration.md`](docs/ai-integration.md).

```powershell
# Dépendances IA du venv backend (versions exactes des fiches de modèles)
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
# Modèles non versionnés, régénérés par les scripts ml/ des étapes 8 et 10 :
#   ml\models\performance_footperf.joblib, ml\models\profiling_footperf.joblib
# Seuils de fatigue versionnés : ml\reports\fatigue\detector_config.json
# État des artefacts : GET /api/ai/admin/status (ADMIN)
```

## Coach Assistant (étape 13)

Assistant conversationnel **local** : Ollama avec `qwen2.5:3b`, sans cloud ni API payante. Il est
accessible par le bouton flottant de chaque espace, et en plein écran sur `/player/assistant` et
`/staff/assistant`.

- **Données.** Le modèle n'accède jamais à la base. Il rédige uniquement à partir de 15 fonctions métier
  en lecture seule (`backend/app/chatbot/tools.py`), qui revérifient le jeton JWT, le profil et les
  équipes affectées. Aucun SQL libre, aucune commande exécutée.
- **Sécurité.** Les injections, les questions médicales et, pour un joueur, les questions sur un autre
  joueur sont refusées par des règles, sans appel au modèle. L'ADMIN n'obtient ni bien-être ni charge
  individuelle (refus par défaut).
- **Contrôle des réponses.** Chaque nombre doit venir des données. Les formulations médicales et les
  jugements d'aptitude sont interdits. Sinon, la réponse structurée (faits exacts) est affichée.
- **Ollama arrêté.** L'assistant répond avec les données structurées et l'indique clairement.
- Tableaux et graphiques ECharts construits à partir des valeurs du backend uniquement.

```powershell
# Ollama doit être lancé (application Ollama, ou en terminal) :
ollama serve
ollama list            # qwen2.5:3b doit apparaître (déjà installé, ne pas retélécharger)
# Variables backend (facultatives) : OLLAMA_BASE_URL=http://127.0.0.1:11434, OLLAMA_MODEL=qwen2.5:3b
# État : GET /api/assistant/status ; questions : POST /api/assistant/chat/stream
```

Sur ce poste (i5-8350U, 16 Go, sans GPU), une réponse rédigée prend 8 à 40 s, et une réponse par
règle est immédiate. Documentation : [`docs/coach-assistant.md`](docs/coach-assistant.md).

**Étape 14** (`docs/coach-assistant.md` § 9) :
- **Compréhension structurée** (`chatbot/understanding.py`) : intentions pondérées, paramètres, questions
  composées, suivis et clarification.
- **Périodes réellement appliquées** (`chatbot/periods.py`) : la période demandée et la période couverte sont affichées.
- **Analyses football déterministes** (`chatbot/analyses.py`) : 33 analyses, 48 outils au total.
- **Contrôles sémantiques** des réponses.
- **Validation** :
  - campagne réelle Qwen sur les six profils : **32/32** ;
  - isolation des conversations entre comptes et entre onglets : **9/9** scénarios navigateur.

  Résultats : [`docs/tests/phase14/`](docs/tests/phase14/).

## Finalisation (étape 14)

- Matrice de conformité : [`docs/conformite.md`](docs/conformite.md). Le cahier des charges original n'est pas
  dans le dépôt, donc la conformité à ce document n'a pas été vérifiée.
- Guide utilisateur : [`docs/guide-utilisateur.md`](docs/guide-utilisateur.md).
- Guide de démonstration pour le jury : [`docs/guide-demo-jury.md`](docs/guide-demo-jury.md).
- Historique de saison fictif, **base de test uniquement** (refus sur toute autre base, idempotent) :

  ```powershell
  cd backend
  $env:FOOTPERF_ENV_FILE = ".env.test"
  ..\.venv\Scripts\python.exe -m app.cli.seed_demo_history
  ```

  Il produit au moins 10 matchs et 900 minutes par joueur, des séances avec GPS et RPE, et des situations de
  vigilance variées. Ces données ne servent à aucune évaluation des modèles d'IA.
- ADMIN :
  - pages « Intelligence artificielle » (ex-« Prédictions IA ») et « Alertes », et cloche de notifications ;
  - aucune donnée de bien-être individuelle, seulement des comptages anonymes.
- Interface :
  - thèmes ECharts clair et sombre ;
  - mention « VERSION 0.2 » retirée ;
  - priorités en français.

## Corrections finales après les tests manuels (étape 15)

Branche `feature/corrections-finales`. Détail des anomalies, causes, fichiers et preuves :
[`docs/corrections-finales-tests-manuels.md`](docs/corrections-finales-tests-manuels.md).

- Coach Assistant : définitions centralisées (`chatbot/definitions.py`), seuils implémentés uniquement, période
  toujours affichée, comparaisons de joueurs et d'équipes déterministes sur une période commune, analyse de
  récupération d'un seul joueur, échéances de retour pour le staff médical (dates seulement), un niveau global
  par joueur dans les alertes, réponses partielles pour les demandes mixtes.
- Tableaux de bord : filtres de période effectifs (Analyste), unités réelles dans les comparaisons, portée
  filtrée ou globale des KPI ADMIN, libellé « Données de démonstration » en test.
- Suivi médical : échéances dépassées en jours, historique des absences typé, journal lisible.
- Comptes ADMIN : sous-rôle STAFF et équipes affectées, lien vers la gestion des affectations.
- IA : page « Intelligence artificielle et aide à la décision », poste réel affiché à côté du profil K-Means.
- Aucune migration, aucun réentraînement, base principale inchangée.

## Sauvegardes et sécurité des données

Git ne sauvegarde **pas** les données PostgreSQL. Procédures complètes, protections et limites :
[`docs/database-safety.md`](docs/database-safety.md) ; règles de travail : [`CLAUDE.md`](CLAUDE.md).

```powershell
.\scripts\db\backup.ps1 -VerifyRestore    # sauvegarde horodatée dans backups/ + restauration de contrôle
.\scripts\db\verify-restore.ps1           # restaure la dernière sauvegarde dans une base temporaire isolée
.\scripts\db\migrate.ps1 [-Apply]         # procédure de migration en 8 étapes (sauvegarde d'abord)
```

La base principale est protégée par des déclencheurs PostgreSQL (DROP, TRUNCATE, suppressions
massives) installés par `app.cli.setup_db_safety` ; `alembic downgrade`, `alembic stamp` et
`seed_demo_data --reset` y sont refusés.

## Tests

Les tests s’exécutent **uniquement** sur l’environnement de test isolé : base
`footperf_ai_test` (rôle `footperf_test`, configuration `backend/.env.test`), API sur le port
8001, frontend sur le port 5174. Ils refusent de démarrer s’ils visent la base principale.

Préparation (une fois) : `app.cli.setup_db_safety` (voir `docs/database-safety.md`), puis
`.\scripts\test-env\init-test-db.ps1` (migrations + données synthétiques ; comptes de test
dans `backend/.env.test.demo`).

```powershell
.\scripts\test-env\start-test-backend.ps1    # terminal 1 : API de test (8001)
.\scripts\test-env\start-test-frontend.ps1   # terminal 2 : frontend de test (5174)
.\scripts\test-env\run-tests.ps1             # terminal 3 : pytest + smoke API + smoke UI + contrôle de la base principale
```

- `pytest` (depuis `backend/`) — 84 tests : authentification, sessions, utilisateurs, modules
  ADMIN, espace PLAYER, espace STAFF (16 tests : matrice, isolation par équipe, confidentialité
  médicale, import GPS, rapports…) et 15 tests des protections de la base. Les tests d’intégration
  tournent dans un schéma `pytest_footperf` de `footperf_ai_test`, vidé à chaque test.
- `scripts\smoke_api.py` — 214 vérifications : JWT, 403 par rôle, modules ADMIN, PDF,
  confidentialité, espace PLAYER, isolation de 2 joueurs, matrice des 4 profils STAFF ; refuse toute API qui ne répond pas
  `environment=test`.
- `node scripts\smoke_ui.mjs` — 224 vérifications : comptes ADMIN / PLAYER / 4 STAFF, modules
  ADMIN, PLAYER et STAFF (menus par profil, pages verrouillées, fiches, composition sur le
  terrain, import GPS, dossier médical), formulaires, persistance ; vérifie que toutes les requêtes du navigateur visent l’API
  de test.
- Frontend : depuis `frontend/`, `npm run build`.
- **État au 29/12/2026 (fin de l'étape 14)** :
  - backend : **165 tests, 0 échec** (468 s) ;
  - ML : 39 tests (`ml/.venv/Scripts/python.exe -m pytest ml/tests -q`) ;
  - frontend : `tsc --noEmit` et `npm run build` sans erreur ;
  - Coach Assistant (Qwen réel, six profils) : 32/32 ;
  - isolation navigateur : 9/9 ;
  - débordement horizontal : aucun sur les 6 tableaux de bord, en 1366, 820 et 390 px.

  Détails : [`docs/tests/phase14/`](docs/tests/phase14/).
- Captures et mesure du débordement horizontal (une ligne `overflow_check` par capture) :
  `node scripts\ui_screenshots.mjs <dossier> both`. Variables : `SIZES=small|responsive`, `ONLY=player,coach`,
  `PAGES=performances`.

`run-tests.ps1` prend un instantané en lecture seule de la base principale avant et après les
tests et échoue si une ligne a disparu.

## Sécurité

- Aucun secret dans le dépôt : tout passe par `backend/.env` / `backend/.env.test` (ignorés par
  Git, modèles `*.example` sans secret) ; `backups/` et les fichiers `*.dump` sont ignorés.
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
