# ML 1 : prédiction de la note de performance du prochain match (phase 8)

Code : `ml/performance/` (`features.py`, `train.py`, `predict.py`). Notebook exécuté :
`ml/notebooks/02_prediction_performance.ipynb`. Résultats : `ml/reports/performance/`. Figures :
`docs/ml/figures/perf_*.png`. Tests : `ml/tests/test_performance.py`.

## 1. Problème

- **Tâche** : régression. Prédire la note **PlayeRank** d'un joueur sur son prochain match de championnat,
  uniquement à partir d'informations connues avant le coup d'envoi.
- **Cible** : `playerank_score` (Pappalardo et al., 2019). C'est un score continu sans unité, centré près de 0.
  - Apprentissage : moyenne 0,0067, écart-type 0,0181, minimum −0,0956, maximum 0,1731.
  - Ce n'est **pas** l'IPG FootPerf (0–100) et la prédiction ne doit jamais être présentée comme tel.
- **Données** : Wyscout, 5 championnats 2017/18 (CC BY 4.0), base préparée en phase 6 : 41 820 lignes
  joueur-match, 2 185 joueurs, sans gardiens.

## 2. Variables et prévention de la fuite

Toutes les variables sont calculées sur les matchs **antérieurs** du joueur (décalage d'un match, ordre
chronologique) ou sont connues avant le match. Les statistiques du match cible ne sont jamais des entrées,
ce que vérifie un test dédié : modifier le match cible ne change pas ses variables.

| Groupe | Variables (fenêtre des 5 matchs précédents sauf mention) | Variante FootPerf | Variante complète |
|---|---|---|---|
| Temps de jeu | `prev_matches`, `minutes_last`, `minutes_mean_prev3/5` (min), `starter_rate_prev5` (0–1), `days_since_prev` (jours) | oui | oui |
| Production | `goals_prev5`, `assists_prev5`, `cards_prev5` (nombres) | oui | oui |
| Technique | `passes_p90_prev5`, `pass_accuracy_prev5` (%), `shots_p90_prev5`, `dribbles_p90_prev5`, `fouls_p90_prev5` (par 90 min) | oui | oui |
| Joueur et contexte | `age` (ans à la date du match), `height` (cm), `weight` (kg), `role` (DF / MD / FW), `is_home`, `form_prev5` (points moyens de l'équipe, 0–3) | oui | oui |
| Historique de notes | `score_last`, `score_mean_prev3/5`, `score_mean_all` (moyenne de tous les matchs précédents), `score_std_prev5` (régularité) | non | oui |
| Spécifique au dataset | `duels_p90_prev5`, `duel_success_prev5`, `interceptions_p90_prev5` (définitions Wyscout), `opponent_form_prev5`, `competition`, `prev_role_cluster` | non | oui |

Règles de construction :
- **Taux par 90 minutes et pourcentages** : calculés seulement si la fenêtre totalise au moins 90 minutes,
  sinon la valeur est manquante. Sans ce seuil, quelques minutes donnaient jusqu'à 420 passes par 90 min.
- **Statistiques techniques** : agrégées par joueur et par match à partir des événements Wyscout bruts, déjà
  téléchargés (mise en cache dans `data/processed/wyscout/player_match_events.csv`, non versionné).
- **Cartons** : dans les compositions Wyscout, `yellowCards` et `redCards` contiennent la **minute** du
  carton (de 0 à 119), pas un nombre. Un carton est donc compté par valeur supérieure à 0. La description de
  ces colonnes de la phase 6 a été corrigée ; aucun modèle ni aucune référence antérieurs ne les utilisaient.
- **Prétraitements** : imputation par la médiane avec indicateurs de valeur manquante, normalisation et
  encodage one-hot. Ils sont réunis dans un `Pipeline` ajusté uniquement sur les lignes d'apprentissage de
  chaque pli (testé). `HistGradientBoosting` traite les valeurs manquantes nativement.

## 3. Séparation temporelle et sélection

- **Test final** : séparation de la phase 6, reprise à l'identique (contrôle : 41 820 lignes et mêmes
  moyennes glissantes que la base).
  - Apprentissage : 33 087 lignes, du 11/08/2017 au 01/04/2018 15:00.
  - Test : 8 733 lignes, du 01/04/2018 16:00 au 20/05/2018.
- **Validation interne** : sur l'apprentissage seulement, 3 plis à fenêtre croissante découpés par **date**
  (une même date n'est jamais des deux côtés).

| Pli | Lignes d'apprentissage | Validation |
|---|---|---|
| 1 | 16 534 | 10/12/2017 au 20/01/2018 (5 700 lignes) |
| 2 | 22 234 | 20/01/2018 au 23/02/2018 (5 247 lignes) |
| 3 | 27 481 | 23/02/2018 au 01/04/2018 (5 606 lignes) |

- **Critère fixé à l'avance** : MAE moyenne de validation. Il est robuste aux notes extrêmes, dont la
  distribution a une queue lourde.
- La sélection a été figée dans `selection.json` **avant** toute évaluation sur le test. Les autres modèles
  ont été évalués sur le test ensuite, pour information seulement.
- **Grilles légères** (9 configurations par variante) :
  - Ridge, α ∈ {1, 10, 100, 1000} ;
  - Random Forest, 150 arbres, (profondeur 10, feuille 50) ou (16, 20) ;
  - HistGradientBoosting, 300 itérations, taux 0,05, 15 ou 31 feuilles, perte quadratique ou absolue.
- **Contraintes matérielles** : au plus 2 cœurs (`n_jobs=2`, `OMP_NUM_THREADS=2`), exécution séquentielle.
  Durée totale : 359 s.

## 4. Résultats

### Validation interne (MAE moyenne ± écart-type sur 3 plis)

| Modèle | Variante complète | Variante FootPerf |
|---|---|---|
| Baseline moyenne du poste | 0,01237 | 0,01237 |
| Baseline moyenne historique des notes | 0,01205 | 0,01205 * |
| Baseline moyenne des 5 dernières notes | 0,01272 | — |
| Baseline dernière note | 0,01600 | — |
| Ridge (meilleur α) | 0,01168 | 0,01196 |
| Random Forest (profondeur 10, feuille 50) | 0,01164 | 0,01180 |
| **HGB, perte absolue** | **0,01126 ± 0,00034** | **0,01145 ± 0,00037** |

\* Calculable sur le dataset, mais pas dans FootPerf, qui ne produit pas de note PlayeRank.

### Test final (8 733 matchs, évalué une seule fois)

| Modèle | MAE | RMSE | R² | Apprentissage (s) | Inférence (ms / 1 000 lignes) |
|---|---|---|---|---|---|
| Baseline moyenne du poste | 0,01246 | 0,01846 | 0,014 | — | — |
| Baseline moyenne historique | 0,01203 | 0,01798 | 0,065 | — | — |
| Baseline moyenne des 5 dernières notes | 0,01299 | 0,01912 | −0,058 | — | — |
| Baseline dernière note | 0,01649 | 0,02435 | −0,716 | — | — |
| **Complète : HGB, perte absolue (retenu)** | **0,01146** | 0,01817 | 0,045 | 6,2 | 14,7 |
| Complète : Random Forest | 0,01173 | **0,01770** | **0,094** | 28,5 | 36,9 |
| Complète : Ridge α = 100 | 0,01175 | 0,01777 | 0,087 | 0,4 | 5,3 |
| **FootPerf : HGB, perte absolue (retenu)** | **0,01167** | 0,01838 | 0,023 | 3,1 | 16,7 |
| FootPerf : Random Forest | 0,01191 | 0,01798 | 0,065 | 13,6 | 28,0 |
| FootPerf : Ridge α = 1000 | 0,01206 | 0,01809 | 0,054 | 0,2 | 2,3 |

Lecture honnête :
- **Variante complète.** Le modèle retenu bat la meilleure baseline en MAE (−4,7 % par rapport à la moyenne
  historique), mais **pas en RMSE (+1,1 %) ni en R²**. La perte absolue prédit une médiane conditionnelle :
  elle réduit l'erreur typique, mais elle sous-estime les matchs exceptionnels. Le Random Forest est le
  meilleur en RMSE et en R² (0,094) ; il serait préférable si les grandes erreurs devaient être pénalisées.
- **Variante FootPerf.** Face à la seule baseline disponible dans FootPerf (moyenne du poste), le modèle gagne
  sur les trois métriques : MAE −6,3 %, RMSE −0,4 %, R² 0,023 contre 0,014. Il fait aussi mieux en MAE que la
  moyenne historique des notes (−3,0 %), sans utiliser aucune note.
- **Prévisibilité faible.** Les R² restent inférieurs à 0,10 pour tous les modèles : la note d'un match est
  très aléatoire. Ce résultat était attendu dès la phase 6 (corrélation ρ = 0,27 pour la meilleure variable).

### Erreurs par poste (MAE sur le test)

| Poste | n | Baseline historique | Complète | FootPerf |
|---|---|---|---|---|
| Défenseurs | 3 168 | 0,00957 | 0,00923 | 0,00954 |
| Milieux | 3 482 | 0,01247 | 0,01182 | 0,01203 |
| Attaquants | 2 083 | 0,01502 | 0,01426 | 0,01431 |

Les attaquants sont les plus difficiles à prédire (notes plus dispersées, buts rares). Pour eux, le RMSE des
modèles (0,0216) est légèrement moins bon que celui de la baseline (0,0212).

### Autres analyses

- **Selon l'historique.** La MAE de la variante complète est de 0,0091 avec 1 à 2 matchs antérieurs, de
  0,0101 avec 5 à 9 et de 0,0122 avec 20 et plus. Les joueurs à historique court sont surtout des remplaçants
  à notes proches de 0 : l'erreur absolue n'est donc pas une mesure de fiabilité par joueur. Le minimum de
  3 matchs reste recommandé, car les moyennes glissantes sont instables en dessous.
- **Joueurs inconnus** (absents de l'apprentissage, 145 lignes) : MAE 0,0084 (complète) et 0,0087 (FootPerf),
  contre 0,0109 pour la baseline.
- **Importance par permutation** (test) :
  - variante complète : la moyenne historique des notes domine, loin devant la précision de passe et le rôle ;
  - variante FootPerf : précision de passe, taille, rôle, tirs et dribbles par 90 min.
  - Ce sont des associations, pas des causes (la taille sert probablement de marqueur du poste et du style).

### Exemple sur une observation de test

Match 2516988 du 01/04/2018, milieu avec 20 matchs antérieurs. Valeurs des 5 derniers matchs : 86,4 min en
moyenne, titulaire à chaque fois, 57,1 passes par 90 min à 86,5 % de réussite, 0,83 tir et 2,5 dribbles par
90 min, 1 but, 1 carton ; 21 jours depuis le match précédent ; extérieur.

| | Note réelle | Prédite (complète) | Prédite (FootPerf) |
|---|---|---|---|
| Valeur | 0,0032 | 0,0058 | 0,0066 |

## 5. Modèle retenu et artefacts

| Variante | Fichier (non versionné) | Fiche | Usage |
|---|---|---|---|
| `footperf` : HGB, perte absolue, 20 entrées | `ml/models/performance_footperf.joblib` (≈ 0,2 Mo) | `ml/reports/performance/model_card_footperf.json` | **production** (phase 12) |
| `full` : HGB, perte absolue, 31 entrées | `ml/models/performance_full.joblib` | `ml/reports/performance/model_card_full.json` | recherche, borne haute |

- **Contenu de chaque fichier joblib** : `{"pipeline", "card"}`. Le pipeline embarque prétraitement et modèle.
- **Contenu de la fiche** : ordre exact des variables (`features_order`), types, cible et échelle, rôles
  couverts, conditions minimales, métriques de validation et de test, médianes d'apprentissage, temps et
  versions.
- **Versions** : Python 3.12.7, scikit-learn 1.10.0, numpy 2.5.5, pandas 3.1.2, joblib 1.6.0.
- **Reproduction** : `ml/.venv/Scripts/python.exe -m ml.performance.train`, puis
  `ml/.venv/Scripts/python.exe ml/notebooks/build_02_performance.py`.
- **Publication** :
  - Les données Wyscout (CC BY 4.0) autorisent la diffusion d'un modèle dérivé, avec attribution à
    Pappalardo et al. (2019).
  - Les fichiers `*.joblib` restent toutefois hors de Git, comme le prévoit déjà le `.gitignore` : ce sont
    des fichiers pickle, à ne charger que s'ils sont de confiance, et ils se régénèrent à l'identique avec
    une graine fixée à 42.
  - Seuls des agrégats (métriques, fiches, figures) sont versionnés.

## 6. Compatibilité FootPerf et fonction de prédiction

`predict.predict_next_match(model, player, history, upcoming)` est prévue pour la phase 12.

- **Entrées** :
  - `player` : champs de `Player` (`position`, `birth_date`, `height_cm`, `weight_kg`) ;
  - `history` : matchs de championnat antérieurs, avec les champs de `MatchPlayerStat` (`minutes`,
    `is_starter`, `goals`, `assists`, `yellow_cards`, `red_cards`, `passes_attempted`, `passes_completed`,
    `shots`, `dribbles_attempted`, `fouls`) et la date ;
  - `upcoming` : `date`, `is_home`, `team_form_prev5`.
- **Garanties** :
  - Les mêmes règles qu'à l'entraînement sont appliquées. Un test compare, sur 150 lignes réelles, les
    variables calculées depuis des enregistrements au format FootPerf à celles de l'entraînement : elles
    sont identiques.
  - Les matchs postérieurs ou égaux à la date cible sont ignorés.
- **Sortie** : `status`, `prediction` (échelle PlayeRank), `warnings`, `imputed_inputs` et les variables
  utilisées.

| Cas | Statut | Comportement |
|---|---|---|
| Gardien (`GK`) | `position_not_covered` | aucune prédiction (aucun gardien dans les données) |
| Poste absent ou inconnu | `position_not_covered` | aucune prédiction |
| Aucun match antérieur | `insufficient_history` | aucune prédiction |
| 1 ou 2 matchs antérieurs | `ok` | avertissement « prédiction peu fiable » |
| Moins de 90 min sur les 5 derniers matchs | `ok` | taux manquants, imputés par le pipeline, listés |
| Âge, taille, poids ou forme absents | `ok` | imputés par la médiane d'apprentissage, listés dans `imputed_inputs` |

Correspondance des variables :

| Variable | Source FootPerf | Disponibilité |
|---|---|---|
| Minutes, titularisation, buts, passes décisives, cartons, passes, tirs, dribbles, fautes | `MatchPlayerStat` | disponible (saisie manuelle) |
| Âge, taille, poids, poste | `Player` (`birth_date`, `height_cm`, `weight_kg`, `primary_position`) | disponible (champs facultatifs) |
| Domicile, date | `Match` | disponible |
| `form_prev5` | à calculer depuis les résultats de `Match` de l'équipe (5 derniers, au moins 3) | à implémenter en phase 12 |
| Historique de notes PlayeRank | **absent** : FootPerf n'a pas les événements nécessaires | variante `full` inutilisable ; c'est la raison de la variante `footperf` |
| Duels et interceptions (définition Wyscout), forme de l'adversaire, championnat, rôle PlayeRank | **absents ou non comparables** | exclus de la variante `footperf` |

**Dépendances de la phase 12.** Le venv backend ne contient ni scikit-learn, ni numpy, ni pandas, ni joblib. Il
faudra les installer **dans les versions de la fiche** : un fichier joblib n'est garanti qu'avec la même
version de scikit-learn.

## 7. Limites scientifiques

- PlayeRank est un score de chercheurs, issu d'un autre modèle : ce n'est pas une vérité terrain. Prédire
  PlayeRank, c'est prédire ce modèle.
- **Une seule saison** (2017/18), hommes, élite européenne. Le test couvre 7 semaines de fin de saison, où les
  enjeux diffèrent. Aucune validation sur une autre saison ni sur la population FootPerf.
- **Prévisibilité faible** (R² < 0,10). Le modèle sert à estimer une tendance, pas à prédire un match
  précis.
- **Arbitrage MAE / RMSE.** Le modèle retenu minimise l'erreur typique, au prix des matchs exceptionnels, qu'il
  sous-estime. Le Random Forest est l'alternative documentée.
- **Transfert vers FootPerf non validé.**
  - Les statistiques FootPerf sont saisies à la main, et leur définition peut différer des événements Wyscout
    (passes tentées, dribbles).
  - Le niveau de jeu et la population diffèrent.
  - Une réévaluation sur des données réelles du club est nécessaire avant tout usage décisionnel.
- **Pas de gardiens**, pas de variables de charge ni de bien-être dans les données d'apprentissage.
- **Variables de contexte limitées** : pas de composition adverse, de blessures ni de tactique.
