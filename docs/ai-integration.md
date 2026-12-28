# Intégration IA et recommandations personnalisées (étape 12)

Branche `feature/ai-integration`. Les quatre modules ML des étapes 8 à 11 sont branchés sur FastAPI et
React. Ils sont **calculés à la demande** en lecture seule sur PostgreSQL : aucune migration, aucune table
nouvelle, aucun résultat stocké, aucun réentraînement. Il n'y a ni LLM ni chatbot dans cette étape :
le Coach Assistant (Ollama `qwen2.5:3b`) relève de l'étape 13.

## 1. Architecture

```
React (pages existantes)  →  /api/ai/*  (routes/ai.py, schémas Pydantic schemas/ai.py)
                               │  contrôle du rôle, du profil STAFF et des équipes affectées
                               ▼
                          app/ai/tools.py            points d'entrée sécurisés (API + futur Coach Assistant)
                               ▼
                          app/ai/service.py          4 modules, matrice de capacités, enveloppes de résultat
                          app/ai/recommendations.py  moteur de recommandations déterministe
                               ▼
                          app/ai/data.py             requêtes SQLAlchemy en lecture seule, bornées dans le temps
                          app/ai/runtime.py          chargement paresseux et vérifié des artefacts ml/
                               ▼
                          ml/ (fonctions des étapes 8 à 11, inchangées)
```

| Module | Fonction ML réutilisée | Artefact |
|---|---|---|
| `performance` | `ml.performance.predict.predict_next_match` | `ml/models/performance_footperf.joblib` (variante FootPerf seule) |
| `profile` | `ml.profiling.assign.assign_profile` | `ml/models/profiling_footperf.joblib` |
| `vigilance` | `ml.injury.vigilance.assess_load_vigilance` | aucun (règles) |
| `fatigue` | `ml.fatigue.detect.detect_fatigue_anomaly` | `ml/reports/fatigue/detector_config.json` |

### Chargement des artefacts (`runtime.py`)

- Chargement au premier appel, puis conservation en mémoire (verrou `threading.Lock`). Le premier appel
  prend quelques secondes (imports scikit-learn) ; les suivants réutilisent le modèle.
- Seuls les fichiers situés dans le dépôt sont acceptés. Un autre chemin est refusé.
- Les versions de scikit-learn, numpy, pandas et joblib sont comparées à la fiche du modèle. Un écart
  rend le module indisponible.
- Les seuils de `detect.py` doivent être identiques à `detector_config.json`.
- La variante « complète » du modèle de performance n'est jamais chargée.
- Un artefact absent, corrompu ou incompatible donne le statut `model_unavailable`, sans résultat de repli.
  L'erreur est mémorisée jusqu'au redémarrage de l'API.

### Dépendances du venv backend (`.venv`)

Ce sont les versions exactes des fiches de modèles, ajoutées à `backend/requirements.txt` :

- numpy 2.5.5
- pandas 3.1.2
- scipy 1.18.1
- scikit-learn 1.10.0
- joblib 1.6.0
- threadpoolctl 3.8.0

pip a aussi installé automatiquement cloudpickle 3.1.3, narwhals 2.31.0 et python-dateutil 4.0.0.

## 2. Données utilisées (`data.py`, lecture seule)

| Fonction | Contenu | Bornes temporelles |
|---|---|---|
| `match_history` | Matchs joués, non archivés : minutes, buts, passes décisives, tirs, passes tentées et réussies, dribbles, fautes, cartons, titulaire | kickoff strictement antérieur au moment de référence |
| `next_match` | Prochain match programmé de l'équipe | kickoff ≥ maintenant |
| `team_form` | Points moyens sur les 5 derniers matchs joués avec score | avant le match cible |
| `session_records` | Date, RPE, minutes. Le RPE officiel est prioritaire, sinon l'auto-déclaration ; présences seulement ; séances annulées exclues | 60 jours jusqu'à la date évaluée |
| `wellness_records` | Les 6 échelles du questionnaire | 60 jours jusqu'à la date évaluée |

Ce qui n'est **jamais lu** :
- blessures, suivis médicaux et décisions de retour ;
- commentaires des questionnaires ;
- la motivation.

Les données postérieures à la date évaluée sont exclues. C'est le cas même d'un match futur marqué « joué » par erreur (test dédié).

## 3. Résultats par module

Chaque module renvoie une enveloppe : `module`, `status`, `available`, `message`, `computed_at`, `data`,
`limits`, `model`. `available` vaut vrai seulement pour les statuts `ok`, `atypical` (profil) et `partial` (vigilance). Dans tous
les autres cas, `data` est vide : l'interface affiche le statut et le message, **jamais un zéro**.

### Performance

- Contenu : estimation expérimentale de la note PlayeRank du prochain match.
- Échelle sans unité, centrée près de 0. **Ce n'est ni l'IPG ni une note sur 100.**
- Comparaison à la moyenne d'apprentissage (0,0067 ± 0,0181) : supérieure, inférieure ou proche.
- Indications fournies :
  - l'erreur absolue moyenne (0,0117) ;
  - le nombre de matchs antérieurs utilisés (fenêtre de 5) ;
  - la forme de l'équipe.
- Statuts possibles :
  - `ok` ;
  - `no_upcoming_match` ;
  - `insufficient_history` ;
  - `position_not_covered` (gardiens) ;
  - `model_unavailable`, `error`.
- Le modèle a un R² de 0,02. Cette estimation ne déclenche donc **aucune recommandation** et n'apparaît pas dans les synthèses d'équipe.

### Profil de jeu

- Contenu : l'un des 9 profils statistiques par poste, calculé sur les 12 derniers mois.
- Seuil : au moins 900 minutes et 10 matchs.
- Traits affichés : variables dont le centre du profil s'écarte d'au moins 0,5 écart-type.
- Statuts possibles :
  - `ok` ;
  - `atypical` (loin de tous les centres) ;
  - `insufficient_history` ;
  - `position_not_covered` (gardiens, poste inconnu).

### Vigilance charge et récupération

- Indicateurs utilisés : ACWR (sRPE 7 j / 28 j), monotonie, sommeil, fatigue, douleurs et score de bien-être.
- Les règles sont celles des pages charge et récupération.
- **Aucune probabilité de blessure** : le modèle prédictif de l'étape 9 n'est pas validé.
- Statuts possibles :
  - `ok` ;
  - `partial` (historique incomplet mais indicateurs présents) ;
  - `insufficient_history` ;
  - `no_data`.

### Écarts de fatigue et de récupération

- Méthode : écarts z robustes du questionnaire par rapport aux 28 jours précédents du joueur.
- Conditions : au moins 7 réponses ; la charge est prise en compte jusqu'à la veille.
- Questionnaire évalué : celui du jour, ou le plus récent s'il date de 2 jours au plus. La date est affichée.
- Pour chaque facteur, l'écart z et le sens sont donnés (favorable ou défavorable).
- Niveaux, définis par des seuils expérimentaux non validés cliniquement :
  - `habituel` ;
  - `ecart_inhabituel` (norme ≥ 5,07, p95) ;
  - `ecart_marque` (norme ≥ 6,66, p99).
- L'ACWR est retiré de ce bloc, car la vigilance l'affiche déjà.
- Aucune probabilité n'est donnée.
- Statuts possibles : `ok`, `no_wellness_today`, `insufficient_history`.

## 4. Moteur de recommandations (`recommendations.py`)

Le moteur est déterministe, n'utilise aucun LLM et reste explicable.

Chaque recommandation contient :
- `category` ;
- `priority` (haute, moyenne ou info) et `priority_reason` ;
- `title` et `description` ;
- `triggers`, c'est-à-dire les valeurs qui l'ont déclenchée ;
- `sources` ;
- `computed_at`.

| Sujet | Déclencheurs | Priorité |
|---|---|---|
| Charge | ACWR en zone de vigilance ou élevée, monotonie > 2, facteur de charge défavorable | haute si une règle et un écart défavorable concordent ou si l'écart est marqué ; moyenne pour un signal isolé ; info si la valeur est habituelle pour le joueur ou si l'écart est favorable |
| Sommeil, fatigue, douleurs, état (stress et humeur) | Règle de vigilance et/ou écart individuel du même facteur | même logique |
| Récupération globale | Score de bien-être z ≤ −1 | moyenne |
| Dimensions IPG | Variation d'au moins 10 points sur 30 jours par rapport aux 30 jours précédents. Seulement pour les dimensions technique, tactique, physique et discipline, pour ne pas doubler la vigilance | moyenne pour une baisse, info pour une hausse |
| Profil | Profil ou profil atypique | info |

Garde-fous du moteur :

- **Une recommandation par sujet.** Les signaux de vigilance et de fatigue sur un même facteur sont fusionnés,
  ce qui évite les doublons et les contradictions.
- **Règles absorbées.** Une règle simple de la page « Mes recommandations » couverte par une recommandation IA
  (fatigue élevée, douleurs, sommeil, ACWR élevé) est listée dans `absorbed_rules`, et la page ne l'affiche
  plus en double.
- **Sources contrôlées.** Une recommandation dont une source n'est pas autorisée pour le profil est
  supprimée.
- **Rédaction contrôlée.** Les textes sont des pistes d'échange avec le staff : aucun diagnostic, aucune
  prescription, aucune décision automatique de retour au jeu. Le texte diffère pour le joueur (« vous ») et
  pour le staff.

## 5. Permissions

Les permissions sont vérifiées côté serveur, à chaque requête. Un module non autorisé n'est **ni calculé ni renvoyé**.

| Profil | Performance | Profil | Vigilance | Fatigue | Périmètre |
|---|---|---|---|---|---|
| PLAYER | oui | oui | oui | oui | ses propres données uniquement (`/ai/me`, sans identifiant) |
| COACH | oui | oui | oui | oui | équipes affectées |
| PHYSICAL_TRAINER | oui | oui | oui | oui | équipes affectées |
| PERFORMANCE_ANALYST | oui | oui | non | non | équipes affectées |
| MEDICAL | non | non | oui | oui | équipes affectées |
| ADMIN | oui | oui | oui | oui | tous les joueurs, plus des agrégats sans nom |

- Règles d'accès : performance et profil exigent `view_performance` ; vigilance et fatigue exigent `view_load` et `view_wellness`.
- Pour un STAFF, un joueur hors des équipes affectées donne une erreur 403, sans calcul.
- Les tendances IPG ne portent que sur les dimensions visibles par le profil (`visible_dimensions`).
- Aucune donnée médicale ni aucun commentaire de questionnaire n'est lu.
- Aucun profil ne peut donc en déduire une information interdite. C'est le cas de l'ADMIN, qui n'a pas `view_medical`, et de l'analyste, qui n'a pas le bien-être.

## 6. Endpoints (`/api/ai`, tag « IA » dans Swagger)

| Méthode et chemin | Accès | Réponse |
|---|---|---|
| `GET /ai/me` | PLAYER | `AIInsights` : modules et recommandations du joueur connecté |
| `GET /ai/staff/players/{player_id}` | STAFF (équipe affectée) | `AIInsights` selon le profil interne |
| `GET /ai/staff/overview?team_id=` | STAFF | `AITeamOverview` : profil, vigilance et fatigue par joueur, sans estimation de performance |
| `GET /ai/admin/status` | ADMIN | `AIStatus` : état des artefacts sans les charger |
| `GET /ai/admin/overview` | ADMIN | `AIAdminOverview` : état des modèles et répartition des statuts, sans nom |
| `GET /ai/admin/players/{player_id}` | ADMIN | `AIInsights` (capacités ADMIN, sans médical) |

Codes d'erreur : 401 sans jeton, 403 pour un rôle ou une équipe non autorisés, 404 pour un joueur inconnu.
Une erreur de modèle ne provoque pas d'erreur HTTP : elle apparaît comme le statut du module concerné.

## 7. Interface

L'analyse est intégrée aux pages existantes, sans nouvelle navigation.

| Espace | Page | Ajout |
|---|---|---|
| PLAYER | Mes recommandations | Recommandations personnalisées et 4 cartes. Les règles absorbées sont masquées. |
| STAFF | Fiche joueur | Onglet « Analyse IA », visible selon le profil |
| STAFF | Tableau de bord | Carte de synthèse IA de l'équipe, masquée en cas de 403 |
| ADMIN | Fiche joueur | Section « Analyse IA », chargée à la demande par un bouton |
| ADMIN | Vue d'ensemble | Carte « Modules IA » : état des artefacts et agrégats |

Composants : `frontend/src/components/ai/AiInsights.tsx`, styles `ai.css` (jetons du thème, clair et
sombre), client `frontend/src/lib/aiApi.ts` (délai de 90 s pour le premier chargement des modèles).

Comportement de l'interface :
- états chargement, vide et erreur ;
- limites dépliables sur chaque carte ;
- graphique ECharts divergent des écarts z (rouge défavorable, vert favorable, gris si |z| < 2).

## 8. Fonctions pour l'étape 13 (Coach Assistant)

Le futur assistant appellera **uniquement** les fonctions de `app/ai/tools.py`. Elles appliquent les mêmes
contrôles que l'API et renvoient des dictionnaires sérialisables. Elles ne donnent **aucun accès SQL libre** :
pas de requête construite par le modèle, pas d'identifiant de table exposé.

| Fonction | Usage |
|---|---|
| `player_self(db, user)` | Joueur connecté (périmètre : lui-même) |
| `staff_player(db, ctx, player_id)` | STAFF : 403 hors des équipes affectées ; modules selon le profil |
| `team_overview(db, ctx, team_id)` | Synthèse d'équipe STAFF |
| `admin_player(db, player_id)` | ADMIN, sans médical |
| `admin_overview(db)` | Agrégats ADMIN sans nom |
| `ai_status()` | État des artefacts |

## 9. Limites

- **Données de démonstration insuffisantes pour le profil.** Les joueurs ont au plus 4 matchs et 360 minutes,
  pour un minimum de 10 matchs et 900 minutes. Le profil affiche donc « Historique insuffisant » pour les
  joueurs de champ et « Poste non couvert » pour les gardiens.
- **Fatigue sur la base principale.** Le dernier questionnaire date du 11/12/2026, au-delà de la fenêtre de 2 jours. Le
  module indique donc l'absence de questionnaire récent tant que de nouvelles réponses ne sont pas saisies.
- **Performance.** Modèle peu explicatif (R² 0,02), appris sur l'élite masculine 2017/18. L'estimation n'est
  disponible que s'il y a un match programmé et un historique antérieur.
- **Seuils de fatigue.** Issus de SoccerMon 2020, non validés sur l'effectif ni cliniquement.
- **Temps de calcul.** Pas de cache des résultats, conformément au choix du calcul à la demande : le premier
  appel après le démarrage charge les modèles (quelques secondes), et la synthèse d'équipe calcule chaque
  joueur.
- **Cas limite des règles joueur.** Les règles simples existantes de `player_space.recommendations` lisent le
  dernier questionnaire sans borne de date supérieure. Une saisie datée dans le futur, impossible depuis
  l'interface, serait donc retenue. Ce code n'a pas été modifié.
