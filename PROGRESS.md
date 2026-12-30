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

Aucune migration, aucun accès à PostgreSQL, aucun modèle entraîné. Rapports dans
[`docs/datasets/`](docs/datasets/) : recherche, catalogue et matrice comparative, dictionnaire des
variables, correspondance FootPerf, faisabilité des 4 modèles, limites.

| Lot | Statut |
|---|---|
| Recherche des sources (StatsBomb, Metrica, SkillCorner, SoccerNet, Kaggle, UCI, Zenodo, figshare, publications) | Terminé |
| Vérification des licences, liens, tailles, MD5 ; profilage mesuré de 6 sources | Terminé |
| Correspondance avec le schéma FootPerf et faisabilité des 8 fonctionnalités IA | Terminé |
| Préparation reproductible de 6 sources (`scripts/datasets/prepare_*.py`, 20 tables, 337 variables documentées) | Terminé |
| Notebook exploratoire exécuté (`ml/notebooks/01_exploration_datasets.ipynb`, 13 figures, 0 erreur) | Terminé |
| Correspondance PostgreSQL / KPI / 7 dimensions / variables ML ; conception des 4 modèles ; limites | Terminé |
| Entraînement des modèles | Bloc ML, après validation de l'étape 7 |

Reprise : `scripts\datasets\download_open_datasets.py --with-statsbomb-wc2022`, puis
`ml\.venv\Scripts\python.exe scripts\datasets\prepare_all.py` et
`ml\.venv\Scripts\python.exe ml\notebooks\build_01_exploration.py`
(environnement : `ml/requirements.txt`). Données dans `data/raw/` et `data/processed/`, jamais
versionnées : la licence StatsBomb interdit la redistribution.

Résultats clés de la préparation (27/12/2026) :
- StatsBomb Coupe du monde 2022 : 1 995 lignes joueur-match, 680 joueurs ; minutes corrigées par
  union des intervalles (somme naïve jusqu'à 203 min → max 124,1) ; 169 buts pour 155,9 xG.
- Wyscout : 3 251 294 événements agrégés (conforme à l'article) ; base de prédiction 41 820 lignes
  sans fuite (découpage temporel au 2018-04-01 : 33 087 / 8 733) ; 1 487 profils ; pas de gardiens.
- SkillCorner : les 138 « doublons » de `player_id` sont des lignes joueur × club × poste
  légitimes (0 ligne identique) : conservées.
- Metrica : 434 vitesses brutes aberrantes (jusqu'à 2 005 km/h) retirées, filtre de Savitzky-Golay ;
  vitesse maximale soutenue sur 1 s 21,8-33,1 km/h, cohérente avec le PSV-99 SkillCorner.
- SoccerMon : sens des échelles 1-5 non documenté → aucune conversion ; indice empirique :
  toutes corrélées positivement à readiness (fatigue ρ = 0,48), donc probablement « haut = mieux ».
  101 épisodes de douleur (89 en 2020, 12 en 2021).
- TACKLE : 230 observations, 20 lignes label 1 = 9 épisodes (8 joueurs) : insuffisant pour toute
  validation clinique ; ACWR > 2 observé pendant ou après les épisodes (causalité inverse).
- Deux exécutions successives de `prepare_all.py` : 20 tables identiques (MD5).

## Étape 7 — KPI, sept dimensions et IPG (branche `feature/kpi-ipg`)

Aucune migration : l'IPG est calculé à la volée à partir des tables existantes. Méthodologie
complète, référentiels, pondérations et exemples chiffrés : [`docs/kpi-ipg.md`](docs/kpi-ipg.md).

| Lot | Statut |
|---|---|
| Moteur pur `services/ipg.py` : 4 méthodes de notation (référentiel, centile d'effectif, absolu, zone), 7 dimensions, IPG renormalisé, couverture, confiance | Terminé |
| Référentiels agrégés par poste (Wyscout DF/MD/FW, SkillCorner PSV-99) exportés par `scripts/datasets/export_ipg_references.py` | Terminé |
| Intégration aux données PostgreSQL (`player_space`), historique sur 6 fenêtres de 30 jours, classement par poste | Terminé |
| Masquage par capacités : dimension `restricted` exclue de l'IPG (correction d'une fuite charge/bien-être vers l'analyste : performance, fiche 360, comparaison) | Terminé |
| Endpoints PLAYER, STAFF (classement IPG) et ADMIN (classement, fiche joueur, méthodologie) | Terminé |
| Interfaces : score, radar, statuts « Non évaluée », couverture, évolution, comparaison au poste (PLAYER, STAFF, ADMIN) | Terminé |
| Tests : `test_kpi_ipg.py` (20 tests), suite complète de l'environnement de test | Terminé |
| Validation des pondérations et seuils par le staff | À faire (provisoires, marqués expérimentaux) |

Résultats (27/12/2026) :
- Exemple de référence (milieu) : IPG 72,0, complet, couverture 100 %. Exemple réel en base de
  test (défenseur central) : IPG 63,7, complet.
- `run-tests.ps1` : pytest, smoke API et smoke UI (224/224) réussis ; base principale inchangée
  (`changes: {}`, `lost: {}`).
- Deux vérifications de smoke dépendaient de la date (absence médicale de test terminée le
  23/12, plus aucune séance à venir) : vérification rendue indépendante de la date, sans perte
  de contrôle de confidentialité. La page Entraînements du joueur ouvre l'historique quand
  aucune séance n'est programmée.
- Le radar de comparaison n'affiche plus de 0 fictif pour une dimension non notée : il est
  remplacé par un message explicite s'il reste moins de trois dimensions communes.

## Étape 8 — ML 1 : prédiction de performance (branche `feature/ml-performance`)

Aucun accès à PostgreSQL, aucune migration, aucune modification des fonctionnalités validées.
Documentation scientifique : [`docs/ml/ml1-prediction-performance.md`](docs/ml/ml1-prediction-performance.md).

| Lot | Statut |
|---|---|
| Variables décalées d'un match (historique de notes, minutes, statistiques techniques issues des événements, poste, régularité, contexte) ; test anti-fuite | Terminé |
| Séparation temporelle de la phase 6 (33 087 / 8 733) ; sélection sur 3 plis temporels internes, figée avant le test | Terminé |
| Baselines (moyenne du poste, dernière note, moyenne des 5, moyenne historique), Ridge, Random Forest, HistGradientBoosting | Terminé |
| Deux variantes : complète (recherche) et compatible FootPerf (20 variables présentes dans FootPerf) | Terminé |
| Modèles et pipelines joblib (non versionnés, régénérables), fiches JSON, métriques, 5 figures, notebook exécuté | Terminé |
| Fonction `predict_next_match` (gardiens, historique insuffisant, entrées manquantes) et 12 tests ciblés | Terminé |
| Intégration FastAPI / React | Phase 12 |

Résultats sur le test (8 733 matchs) :
- Variante FootPerf, HGB perte absolue : MAE 0,01167 contre 0,01246 pour la moyenne du poste (−6,3 %), RMSE
  0,01838 contre 0,01846, R² 0,023.
- Variante complète : MAE 0,01146 contre 0,01203 pour la moyenne historique (−4,7 %), mais RMSE et R² moins
  bons que cette baseline. Le Random Forest a le meilleur R² (0,094).
- Prévisibilité faible (R² < 0,10), attendue pour une note de match.
- Correction de données : dans les compositions Wyscout, `yellow_cards` et `red_cards` sont des minutes, pas
  des nombres. Le modèle compte un carton par valeur supérieure à 0, et la description de la phase 6 a été
  corrigée.

Reprise : `ml\.venv\Scripts\python.exe -m ml.performance.train` (environ 6 min, 2 cœurs), puis
`ml\.venv\Scripts\python.exe ml\notebooks\build_02_performance.py` et
`ml\.venv\Scripts\python.exe -m pytest ml\tests`.

## Étape 9 — ML 2 : risque de blessure, prototype exploratoire (branche `feature/ml-injury-risk`)

Aucun accès à PostgreSQL, aucune migration. Documentation : [`docs/ml/ml2-risque-blessure.md`](docs/ml/ml2-risque-blessure.md).

| Lot | Statut |
|---|---|
| TACKLE : cible = début d'épisode, horizon = séance suivante, entrées de t−1 seulement ; causalité inverse de l'ACWR démontrée | Terminé |
| Leave-one-player-out, contrôle chronologique, test de permutation ; Dummy, régression logistique, forêt peu profonde, règle ACWR | Terminé |
| SoccerMon : association descriptive douleur déclarée / charge et récupération de la veille (sans fusion d'individus) | Terminé |
| Fonction FootPerf `assess_load_vigilance` (règles identiques au backend, aucune probabilité) ; 11 tests | Terminé |
| Modèle prédictif sauvegardé | Non : aucune validation défendable |

Résultats :
- TACKLE (208 séances, 9 débuts d'épisode) : aucun modèle ne se distingue du hasard. PR-AUC leave-one-player-out de
  0,040 (régression logistique, p = 0,71) et 0,078 (forêt, p = 0,17), pour une prévalence de 0,043.
- Avant un épisode, l'ACWR reste entre 0,78 et 1,28 ; les 13 valeurs supérieures à 2 surviennent pendant ou après.
- SoccerMon (95 débuts de douleur) : aucune association établie (tous les IC à 95 % incluent 0).
- Conclusion : données insuffisantes pour un modèle prédictif. FootPerf affichera des indicateurs de vigilance,
  sans valeur médicale.

Reprise : `ml\.venv\Scripts\python.exe -m ml.injury.tackle` (environ 9 min, permutations comprises),
`-m ml.injury.soccermon_pain` (environ 2 min), puis `ml\notebooks\build_03_injury_risk.py` et `-m pytest ml\tests`.

## Étape 10 — ML 3 : profilage des joueurs (branche `feature/ml-player-profiling`)

Aucun accès à PostgreSQL, aucune migration. Documentation : [`docs/ml/ml3-profilage-joueurs.md`](docs/ml/ml3-profilage-joueurs.md).

| Lot | Statut |
|---|---|
| Variables /90 sans redondance (Spearman > 0,8 retirées) ; variante FootPerf (7) et complète (13) ; log1p, bornage, standardisation | Terminé |
| Grille KMeans / agglomératif / GMM × k = 2..8 × global et par poste ; règle de sélection fixée à l'avance (taille, stabilité, rang moyen) | Terminé |
| Modèle retenu : KMeans k = 3 par poste (DF, MD, FW), variante FootPerf, 9 profils nommés après analyse | Terminé |
| Fonction `assign_profile` (centroïde le plus proche, statuts hors domaine, distance non probabiliste) ; 7 tests | Terminé |

Résultats :
- Silhouettes faibles (0,18 à 0,23 par poste) : les styles forment un continuum. Stabilité KMeans élevée (ARI de 0,85
  à 0,89).
- Le clustering global retrouve surtout le poste (ARI avec le poste de 0,30) : le clustering par poste est retenu.
- La variante FootPerf ne contient aucune variable défensive : son accord avec la variante complète est modéré
  (ARI de 0,33 à 0,57).
- Sur les 1 487 profils, la voie FootPerf reproduit exactement les clusters d'entraînement ; 17 profils sont
  atypiques (au-delà du p99 des distances).

Reprise : `ml\.venv\Scripts\python.exe -m ml.profiling.evaluate` (environ 3 min), `-m ml.profiling.train`, puis
`ml\notebooks\build_04_profiling.py` et `-m pytest ml\tests`.

## Étape 11 — ML 4 : détection d'écarts de fatigue (branche `feature/ml-fatigue-detection`)

Aucun accès à PostgreSQL, aucune migration. Documentation : [`docs/ml/ml4-detection-fatigue.md`](docs/ml/ml4-detection-fatigue.md).

| Lot | Statut |
|---|---|
| Écarts robustes à la référence individuelle passée (28 j, au moins 7 réponses, plancher car MAD nulle dans 74-83 % des fenêtres 1-5), charge jusqu'à la veille | Terminé |
| Comparaison z robuste (norme, max), Isolation Forest, LOF novelty, One-Class SVM ; apprentissage 2020, test 2021, 13 joueuses jamais vues ; stabilité, accord, cohérence, sensibilité | Terminé |
| Détecteur retenu : norme des z robustes, seuils p95 = 5,07 et p99 = 6,66 (2020) ; aucun modèle sauvegardé (pas justifié) | Terminé |
| Fonction FootPerf `detect_fatigue_anomaly` (réutilise les règles de charge de la phase 9, facteurs expliqués, statuts hors domaine, sans probabilité) ; 9 tests | Terminé |

Résultats (test 2021) :
- Norme des z robustes : 4,9 % d'alertes (joueuses vues) et 5,8 % (jamais vues) ; stabilité de 0,98.
- Readiness, non utilisée en entrée : z moyen de −1,25 les jours d'alerte contre −0,17 les autres jours.
- Aucun lien avec les douleurs déclarées (6,4 % d'alertes pour un taux de base d'environ 5 %).
- Modèles globaux moins stables (Isolation Forest 0,78, LOF 0,70) et alertes concentrées sur certaines joueuses
  (jusqu'à 31 % de leurs jours).
- Une alerte est un écart statistique à l'habitude, pas une fatigue physiologique.

Reprise : `ml\.venv\Scripts\python.exe -m ml.fatigue.evaluate` (environ 4 min), `-m ml.fatigue.figures`, puis
`ml\notebooks\build_05_fatigue.py` et `-m pytest ml\tests`.

## Étape 12 — Intégration IA et recommandations personnalisées (branche `feature/ai-integration`)

Calcul à la demande en lecture seule : aucune migration, aucun résultat stocké, aucun réentraînement, aucun LLM.
Documentation : [`docs/ai-integration.md`](docs/ai-integration.md).

| Lot | Statut |
|---|---|
| Dépendances ML exactes dans le venv backend (numpy 2.5.5, pandas 3.1.2, scipy 1.18.1, scikit-learn 1.10.0, joblib 1.6.0, threadpoolctl 3.8.0) | Terminé |
| `app/ai/runtime.py` : chargement paresseux et vérifié (chemin dans le dépôt, versions, seuils), variante complète jamais chargée | Terminé |
| `app/ai/data.py` : lectures bornées dans le temps ; ni médical, ni commentaires, ni motivation | Terminé |
| `app/ai/service.py` : 4 modules, matrice de capacités, enveloppes de statut sans valeur de repli | Terminé |
| `app/ai/recommendations.py` : moteur déterministe, une recommandation par sujet, priorités justifiées, règles joueur absorbées | Terminé |
| `app/ai/tools.py` : points d'entrée sécurisés réutilisables par le Coach Assistant (étape 13), sans SQL libre | Terminé |
| 6 routes `/api/ai/*`, schémas Pydantic documentés | Terminé |
| Interface : PLAYER (Mes recommandations), STAFF (onglet « Analyse IA », synthèse du tableau de bord), ADMIN (fiche joueur, carte « Modules IA ») | Terminé |
| 16 tests `test_ai.py` sur la base de test | Terminé |

Vérifications du 28/12/2026 :
- Tests backend sur `footperf_ai_test` (`test_ai`, `test_staff_space`, `test_player_space`) : 48/48 réussis.
- Tests ML : 39/39 réussis.
- `tsc --noEmit` et `npm run build` réussis.
- Contrôle des 6 profils par l'API de test (8001).
- Captures d'écran de l'interface (5174).
- Base principale identique avant et après (snapshot et intégrité en lecture seule).

Limites :
- Profil de jeu : données de démonstration insuffisantes (au plus 4 matchs et 360 minutes par joueur ; il en faut 10 et 900).
- Fatigue : aucun questionnaire récent dans la base principale (dernier le 11/12/2026).
- Estimation de performance : peu explicative (R² 0,02), sans effet sur les recommandations.

## Étape 13 — Coach Assistant avec Ollama (branche `feature/coach-assistant`)

Assistant local `qwen2.5:3b` (Ollama), sans migration ni écriture en base.
Documentation : [`docs/coach-assistant.md`](docs/coach-assistant.md).

| Lot | Statut |
|---|---|
| Évaluation réelle du tool calling natif (12/14, arguments inventés) : routage déterministe principal, tool calling en secours restreint | Terminé |
| `app/chatbot/access.py` : identité, profil et équipes depuis le jeton ; capacités du chatbot (jamais médical ni commentaires ; ADMIN sans bien-être ni charge) | Terminé |
| `app/chatbot/router.py` : intentions, injections, questions médicales, joueurs cherchés dans le périmètre seulement, suivi de conversation | Terminé |
| `app/chatbot/tools.py` : 15 fonctions métier en lecture seule, points clés calculés par le backend, tableaux et graphiques exacts | Terminé |
| `app/chatbot/llm.py` : une génération à la fois, contexte 2048, délais bornés, préchargement | Terminé |
| `app/chatbot/guard.py` : contrôle des nombres, formulations médicales, aptitude, lieu du match ; repli structuré | Terminé |
| Routes `/api/assistant` (`status`, `warmup`, `chat`, `chat/stream` NDJSON) | Terminé |
| Interface : bouton flottant, pages PLAYER et STAFF, bulles, suggestions par profil, graphiques ECharts, mode sombre, mobile, Ollama indisponible | Terminé |
| 28 tests `test_assistant.py` (dont 2 avec le vrai modèle) | Terminé |

Vérifications du 28/12/2026 (base `footperf_ai_test`, vrai modèle `qwen2.5:3b`) :
- Tests backend `test_assistant`, `test_staff_space`, `test_player_space`, `test_ai` : 76/76 réussis, dont 2 avec
  Ollama réel.
- `tsc --noEmit` et `npm run build` réussis.
- Sonde réelle sur les 6 profils :
  - réponses rédigées en 8 à 40 s ;
  - refus, injections, questions médicales et hors périmètre en 0 s ;
  - agrégats collectifs en réponse structurée exacte.
- Ressources mesurées : `llama-server` environ 2 Go, processeur environ 80 % pendant la génération.
- Captures de l'interface : thèmes clair et sombre, mobile, Ollama arrêté (réponse structurée et message clair).
- Base principale identique avant et après (snapshot, comparaison, intégrité en lecture seule) ;
  questionnaire ajouté manuellement conservé.

Limites :
- Modèle 3B : contresens possibles sur les données déjà contrôlées ; interprétations non vérifiées
  (les tableaux font foi).
- Agrégats collectifs non rédigés.

## Étape 14 — Finalisation (branche `feature/finalisation`)

Le cahier des charges original n'est pas dans le dépôt : la conformité au document original n'a pas été vérifiée.
Matrice fondée sur les consignes et la documentation : [`docs/conformite.md`](docs/conformite.md).
Avant toute intervention : sauvegarde `footperf_ai_20261229_105516.dump` vérifiée par restauration
(20 tables, 1 244 lignes), instantané et intégrité de la base principale en lecture seule.

| Sous-phase | Statut |
|---|---|
| 14.1 Audit et matrice de conformité | Terminé (matrice initiale) |
| 14.5 A Isolation des conversations par identité (bug critique) | Corrigé et vérifié : 9 scénarios navigateur réussis (Edge isolé), voir `docs/tests/phase14/isolation-results.json` ; correctif multi-onglets (jeton de l'onglet abandonné quand un autre onglet se connecte ou se déconnecte) |
| 14.2 A Bouton « Renseigner » du RPE | Corrigé (ouvre le formulaire de la séance la plus ancienne en attente) ; test du parcours |
| 14.2 B Questionnaires : lectures bornées à la date du jour | Corrigé ; test d'une ligne datée dans le futur |
| 14.7 Confidentialité ADMIN (bien-être individuel) | Corrigé : `VIEW_WELLNESS` retiré de l'ADMIN (vigilance, écarts de fatigue, dimension bien-être, assistant) ; seuls des comptages anonymes restent |
| 14.5 B–F Compréhension des questions | `chatbot/understanding.py` : intentions pondérées, paramètres (joueurs, équipe, poste, période, dimension, indicateur, critère, top N), questions de suivi, clarification ; comparaison personnelle du joueur autorisée |
| 14.5 C Périodes | `chatbot/periods.py` : périodes réellement appliquées ; période demandée et période couverte affichées ; « non applicable » signalé quand une analyse a une fenêtre fixe |
| 14.5 D Analyses football | `chatbot/analyses.py` : 33 analyses déterministes (match par match, meilleur match, comparaisons, points forts, classements à critère explicite, domicile / extérieur, efficacité, composition indicative, GPS, charge, ADMIN agrégé) |
| 14.5 G–H Cohérence et prudence | Contrôles sémantiques (tendance inversée, point fort / faiblesse, unités xG, nom mal orthographié, graphique « indisponible ») ; aucune hausse de charge conseillée en cas de douleurs ou fatigue élevées |
| 14.5 I Formulations IA | Erreur absolue moyenne ≠ intervalle de confiance, distance ≠ probabilité, écart ≠ diagnostic ; messages ML accentués |
| 14.3 Interface | « VERSION 0.2 » supprimé ; thèmes ECharts clair / sombre (axes, légendes, infobulles, radar) ; tableaux Markdown dans l'assistant ; priorités en français |
| 14.4 Pages ADMIN | « Prédictions IA », « Alertes » et cloche de notifications ADMIN implémentées (services existants, agrégats sans nom) |
| 14.6 Démonstration | `app.cli.seed_demo_history` : saison fictive pour la base de test uniquement (refus sur toute autre base) |
| 14.5 J Campagne Qwen réelle (6 profils, 32 questions) | 1er passage : 27/32 ; 3 défauts de routage corrigés (deux fenêtres « 3 derniers mois / 3 mois précédents », « nos défaites », « limites de vigilance ») + suivi « mois précédent » après comparaison ; test de non-régression ajouté. 2e passage (après correctifs, Qwen réel) : **32/32**, aucune formulation interdite ; réponses rédigées : 20,3 s en moyenne, 37,2 s au maximum ; voir `docs/tests/phase14/campaign-results-2.json` |
| 14.7 Sécurité | Scan dépôt + historique (aucune valeur affichée) : aucun fichier sensible suivi ; ancien mot de passe de test dans `conftest.py` (07/12), différent des mots de passe actuels, risque faible ; `npm audit` 0 vulnérabilité ; `pip-audit` absent (audit Python non automatisé) |
| 14.9 Documentation | `docs/guide-demo-jury.md`, `docs/guide-utilisateur.md`, `docs/conformite.md` § 2 (statut final) rédigés |

### Point d'arrêt du 29/12/2026 (reprise)

Tests réussis à ce point : suite backend complète 160/160 (avant les derniers correctifs) ; `test_assistant`,
`test_assistant_engine` (12), `test_ai`, `test_demo_history` réussis après correctifs ; ML 39/39 ; `tsc --noEmit` propre ;
9/9 scénarios d'isolation navigateur. Base principale non touchée pendant l'étape 14 (aucune commande d'écriture).

### Clôture de l'étape 14 (29/12/2026, soir)

| Sous-phase | Résultat |
|---|---|
| 14.8 Suite backend complète | **165 tests, 0 échec, 0 erreur** (468 s, base `footperf_ai_test`) |
| 14.8 Frontend | `tsc --noEmit` et `npm run build` sans erreur. Avertissement : bundle principal ≈ 1,1 Mo (ECharts), découpage non fait |
| 14.8 Mode sombre et responsive | Captures des six tableaux de bord : 1366 px en clair et sombre, 390 et 820 px en sombre. Deux débordements horizontaux trouvés par mesure et corrigés : tableaux de la page Performances du joueur (87–90 px), grille du tableau de bord STAFF en mobile (186 px). Après correction, aucun débordement (`docs/tests/phase14/ui-checks.json`) |
| 14.8 Base principale | Instantané après intervention identique à l'instantané initial : mêmes nombres de lignes, Alembic `0004_staff_space`. Intégrité : 27 clés étrangères, 0 orpheline. Aucune commande d'écriture pendant l'étape 14 |
| 14.9 Documentation | `docs/coach-assistant.md` § 9, README (étape 14, tests), `docs/conformite.md` § 2 (statut final), guides utilisateur et jury, captures `docs/captures/phase14/`, résultats `docs/tests/phase14/` |

**Reste ouvert** (limites connues, non bloquantes) :
- `pip-audit` absent : l'audit des dépendances Python n'est pas automatisé.
- Le contrôle des réponses de Qwen ne vérifie pas toutes les affirmations non chiffrées.
- Bundle frontend non découpé.
- ~~Bloc « Analyse IA de l'effectif » sans fond de carte~~ : corrigé à l'étape 15 (marge des cartes de section).
- Conformité au cahier des charges original non vérifiée (document absent).
- Branche non poussée, en attente d'autorisation.

## Étape 15 — Corrections finales après les tests manuels (branche `feature/corrections-finales`)

Anomalies relevées par la propriétaire dans les six espaces, corrigées sans reconstruction :
voir [`docs/corrections-finales-tests-manuels.md`](docs/corrections-finales-tests-manuels.md).
Aucune migration, aucun réentraînement, aucune commande d'écriture sur `footperf_ai`.

| Groupe | Commit | Contenu |
|---|---|---|
| Coach Assistant | `eecdcd7` | Définitions centralisées, comparaisons déterministes sur une période commune, récupération d'un joueur, comparaison d'équipes ADMIN, échéances de retour (médical, dates seulement), un niveau par joueur, bilan ADMIN, 4 modules IA, demandes mixtes, contrôles sémantiques |
| Tableaux de bord et médical | `cef6f9d` | Filtres de période Analyste, comparaison en unités réelles, infobulles arrondies, portée des KPI ADMIN, libellé démo, échéances dépassées, historique des absences, journal médical |
| Comptes ADMIN | `33ad1ce` | Sous-rôle STAFF, équipes affectées, lien vers les affectations, modales en mode sombre |
| IA et Alertes | `426954a` | Page « Intelligence artificielle et aide à la décision », 4 cartes et graphiques, poste réel vs profil K-Means, fiche IA, page Alertes |
| Assistant (campagne) | `61b2e3d` | Calendrier exact, garde contre les allusions médicales, résultats de la campagne Qwen |

Vérifications :
- tests ciblés assistant 48/48 et IA 16/16 ;
- suite backend complète (`footperf_ai_test`) : **174 tests réussis, 0 échec, 0 erreur** ;
- `tsc --noEmit` et `npm run build` sans erreur ; `npm audit` 0 vulnérabilité ; `pip-audit` absent ;
- campagne Qwen réelle : 20 questions, routage et refus 20/20, deux défauts de rédaction corrigés puis rejoués ;
- historique Git : anciens identifiants de `conftest.py` différents des 22 secrets actuels ;
- base principale : instantanés avant / après identiques, intégrité 27 clés étrangères, 0 orpheline.

### Corrections ciblées du 30/12/2026

Filtres temporels Entraîneur et Médical, infobulle sombre, période du graphique de récupération et questions
combinées du Coach Assistant : voir `docs/corrections-finales-tests-manuels.md` § 9. Tests ciblés 98 + 50 réussis,
build sans erreur, base principale inchangée.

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

### Corrections reportées à l'étape 14 (vérification manuelle du 28/12/2026)

- Bouton « Renseigner » du RPE non fonctionnel (espace PLAYER).
- Contraste insuffisant des graphiques et des avertissements en mode sombre.
- Nom du joueur quasiment invisible dans la fiche STAFF en mode sombre.
- Textes français sans accents (messages backend et modules ML, ex. « charge peu variee »).
- Pages ADMIN « Prédictions IA » et « Alertes » encore marquées « Bientôt ».
- Présentation de la MAE à corriger : « marge d'erreur ± » laisse croire à un intervalle de confiance (le Coach
  Assistant l'écrit déjà correctement : « erreur absolue moyenne du modèle, pas un intervalle de confiance »).
- Historique insuffisant pour démontrer le profilage (au plus 4 matchs par joueur dans les données de démonstration).
- Statuts manquants dans les agrégats ADMIN (carte « Modules IA »).
- Validation backend des questionnaires datés dans le futur (règles joueur sans borne de date supérieure).
- Vérification des permissions sensibles selon le cahier des charges (absent du dépôt), en particulier l'accès ADMIN
  aux douleurs musculaires déclarées dans l'application ; le Coach Assistant refuse déjà ces données à l'ADMIN.
- Performance de la synthèse IA collective (calcul joueur par joueur, sans cache).


- UI : fusion de la branche `feature/ui-ux-enhancement` dans `main` (non faite) ; chunk ECharts
  de 690 Ko (chargé à la demande, découpage plus fin possible) ; notifications ADMIN dans la
  cloche ; heatmaps / positionnement impossibles sans données de tracking.
- Espace STAFF : seuils physiques individualisés validés par le préparateur (pour noter les
  dimensions « Physique » et « Charge physiologique »), import GPS multi-séances, export PDF
  avec graphiques avancés.
- IPG : validation des pondérations provisoires et des seuils expérimentaux par le staff ;
  KPI spécifiques aux gardiens ; recalibrage des référentiels sur l'effectif ; neutralisation
  de l'ACWR pendant les coupures.
- Prédiction de performance : réévaluation sur des données réelles du club.
- Risque de blessure : un modèle ne sera envisageable qu'avec des blessures diagnostiquées du club en nombre suffisant.
- Profilage : profils gardiens et variables défensives FootPerf à définir ; historique suffisant (10 matchs, 900 min)
  à constituer.
- Détection de fatigue : suivi du taux d'alertes réel de l'effectif (seuils issus de SoccerMon).
- IA (étape 12) : validation des recommandations par le staff ; page « Prédictions IA » / « Alertes » ADMIN toujours
  « Bientôt » ; borne de date manquante sur le dernier questionnaire dans les règles joueur existantes (saisie future
  impossible depuis l'interface).
- Coach Assistant : temps de réponse de 8 à 40 s sur ce processeur ; contresens possibles du modèle 3B malgré
  les points clés (les tableaux et graphiques font foi) ; routage par mots-clés à enrichir selon les usages réels.
- Notifications ADMIN (celles du joueur et du staff sont en place).
- Limites connues : images (logos, photos) stockées en data-URL en base (400 Ko max) ; import CSV
  envoyé en JSON (pas de dépendance multipart) ; PDF généré par un module interne simple (polices
  standard, pas d’images).
- Données : sauvegardes non planifiées automatiquement et stockées sur le même disque (copie
  externe à faire) ; lignes de test de l’étape PLAYER encore présentes dans la base principale
  (« Objectif test UI » archivé, questionnaire / RPE du jour de `player@`), à supprimer seulement
  sur décision du propriétaire. Limites des garde-fous : voir `docs/database-safety.md` §8.
