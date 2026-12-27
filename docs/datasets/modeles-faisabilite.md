# Les quatre futurs modèles : conception et faisabilité

**Aucun modèle n'est entraîné dans la phase 6.** Ce document fixe, pour chaque modèle, les données, les
entrées, la cible, les algorithmes candidats (scikit-learn uniquement), le découpage, les métriques et les
limites. Aucune donnée ni aucun label n'est fabriqué : chaque cible existe dans une source publique vérifiée.

## Tableau de faisabilité

| Modèle | Dataset | Volume utile | Cible | Faisabilité | Statut |
|---|---|---|---|---|---|
| 1. Prédiction de performance | Wyscout / PlayeRank | 41 820 lignes joueur-match (33 087 apprentissage, 8 733 test), 2 185 joueurs | `playerank_score` du match | **Élevée** | Prêt à entraîner (phase 7) |
| 2. Profilage automatique | Wyscout (+ SkillCorner, StatsBomb pour vérification) | 1 487 profils joueur × championnat (≥ 900 min) | Aucune (non supervisé) ; `role` sert de contrôle | **Élevée** | Prêt |
| 3. Anomalies de fatigue | SoccerMon | 17 008 jours-joueuse (7 085 en 2020, 9 923 en 2021), 50 joueuses | Aucune (non supervisé) ; évaluation indirecte | **Moyenne à élevée** | Prêt, avec réserves de population |
| 4. Risque de blessure | TACKLE (SoccerMon en exploration) | 219 lignes, **9 épisodes** (8 joueurs) | `target_onset` (début d'épisode) | **Insuffisante** pour un modèle validé | Prototype expérimental, sans prétention médicale |

## 1. Prédiction de la performance

- **Données** : `wyscout/performance_prediction_base.csv` (5 championnats 2017/18).
- **Entrées** : uniquement des informations connues avant le coup d'envoi.
  - Historique du joueur, décalé d'un match : `score_mean_prev3/5`, `minutes_mean_prev3/5`, `goals_prev5`, `starter_rate_prev5`, `days_since_prev`, `prev_role_cluster`, `prev_matches`.
  - Contexte : `form_prev5` (points moyens de l'équipe sur ses 5 matchs précédents), `opponent_form_prev5`, `is_home`, `competition`.
  - Joueur : `age` à la date du match, `height`, `weight`, `role`.
  - Retirés car connus seulement après le match : minutes, buts, titularisation, `role_cluster` du match, cartons.
- **Cible** : `playerank_score` (régression). Variante possible : classe « au-dessus de sa moyenne passée ».
- **Algorithmes candidats** :
  - référence naïve : `score_mean_prev5` comme prédiction ;
  - `Ridge` ;
  - `RandomForestRegressor` ;
  - `HistGradientBoostingRegressor`, qui gère nativement les NaN des premiers matchs.
- **Découpage** : temporel. Apprentissage avant le 2018-04-01, test après (80 % / 20 % des dates). Chaque premier match de joueur est exclu.
  - Réglage des hyperparamètres : `TimeSeriesSplit` sur l'apprentissage seulement.
  - Imputation et normalisation : ajustées sur l'apprentissage, dans un `Pipeline`.
  - En complément, `GroupKFold` par joueur pour mesurer la généralisation à des joueurs inconnus (seulement 145 lignes de test concernent des joueurs absents de l'apprentissage).
- **Métriques** :
  - MAE et RMSE comparées à la référence naïve (gain relatif) ;
  - R² ;
  - corrélation de Spearman entre prédiction et réalité, par poste ;
  - analyse des résidus par championnat et par rôle.
- **Signal attendu** (corrélations mesurées sur l'apprentissage) : ρ = 0,27 pour `score_mean_prev5`, entre 0,10 et 0,16 pour taille, poids, buts et forme, et moins de 0,06 pour le reste. La performance d'un match est fortement aléatoire : un R² modeste est attendu et doit être présenté honnêtement.
- **Limites** :
  - PlayeRank est un score de chercheurs, pas une vérité terrain ;
  - pas de gardiens ;
  - une seule saison ;
  - aucune variable de charge ni de bien-être pour ces joueurs ;
  - transfert vers FootPerf : la cible devra être l'IPG du club, et le modèle devra être réévalué sur ses données.

## 2. Profilage automatique

- **Données** : `wyscout/player_season_profiles.csv`, métriques par 90 minutes et taux de réussite. Profils physiques en complément : `skillcorner/player_physical.csv`, analysé séparément, sans fusion d'individus.
- **Entrées** : passes, passes clés, centres, tirs, duels (au sol, aériens, défensifs), dribbles, interceptions, dégagements, fautes, accélérations par 90 minutes, `pass_accuracy` et `duel_success`. Les entrées sont normalisées (`StandardScaler`, ajusté sur l'ensemble du jeu, car l'apprentissage est non supervisé et aucune cible n'est prédite).
- **Cible** : aucune. Le rôle Wyscout (DF, MD, FW) et le `roleCluster` PlayeRank servent de **contrôle externe**, jamais d'entrée.
- **Algorithmes candidats** : `PCA` (pour la visualisation), `KMeans`, `GaussianMixture` et `AgglomerativeClustering`.
- **Découpage** :
  - pas de test supervisé ;
  - stabilité mesurée par ré-échantillonnage (bootstrap, indice de Rand ajusté entre exécutions) ;
  - contrôle par championnat : profils obtenus en excluant un championnat, puis projetés sur ce championnat.
- **Métriques** : silhouette, Davies-Bouldin, ARI entre clusters et rôles, ARI de stabilité. Interprétation des centroïdes avec le staff.
- **Limites** :
  - le nombre de profils est un choix d'analyste ;
  - 2017/18 uniquement ;
  - pas de gardiens dans PlayeRank, mais ils sont présents dans StatsBomb (130 lignes) ;
  - les profils décrivent un style statistique, pas une qualité.

## 3. Détection d'anomalies de fatigue

- **Données** : `soccermon/fatigue_features.csv`.
- **Entrées** : écarts individuels `*_z` (fatigue, humeur, readiness, sommeil, courbatures, stress). Chaque écart est calculé par rapport aux 28 jours **précédents**, avec au moins 7 réponses. S'y ajoutent `acute_load_7d`, `chronic_load_28d`, `acwr_prev` et `monotony_prev7`, qui sont des charges calculées jusqu'à la veille. Les écarts individuels sont indépendants du sens des échelles, qui n'est pas documenté.
- **Cible** : aucune (non supervisé). Il n'existe pas de label « fatigue anormale » et il n'en sera pas fabriqué.
- **Algorithmes candidats** :
  - référence par règles : |z| ≥ 2 sur au moins deux variables, cohérente avec le service `wellness` de FootPerf, qui alerte à z ≤ −1 ;
  - `IsolationForest` ;
  - `LocalOutlierFactor(novelty=True)` ;
  - `EllipticEnvelope`.
- **Découpage** : 2020 pour l'apprentissage, 2021 pour le test (temporel).
  - Seuil de contamination : fixé sur 2020 uniquement.
  - Généralisation à de nouvelles joueuses : `GroupKFold` par joueuse, en complément.
- **Métriques**, faute de vérité terrain :
  - taux d'alertes par joueuse et par semaine, qui doit rester exploitable par un staff ;
  - stabilité des alertes ;
  - **évaluation indirecte** : association des alertes avec les douleurs déclarées le même jour ou dans les jours suivants (`injury_report_same_day`, `injury_episodes`), mesurée par l'odds ratio avec intervalle de confiance. Cette association ne sert jamais d'entrée.
- **Limites** :
  - joueuses norvégiennes : les seuils ne sont pas transposables, seule la méthode l'est ;
  - réponses manquantes (53,5 % de cellules vides dans la source) ;
  - auto-déclaratif ;
  - forte baisse des déclarations de douleur en 2021 (89 épisodes commencent en 2020, 12 en 2021) : l'évaluation indirecte sur 2021 est fragile, probablement à cause d'un changement de pratique de déclaration.

## 4. Risque de blessure : prototype expérimental

> Prototype pédagogique **sans valeur médicale** : il ne doit jamais être présenté comme un diagnostic,
> une probabilité clinique ou une aide à la décision médicale.

- **Données** : `tackle/risk_model_base.csv`. Les séances d'un épisode déjà commencé sont retirées (le joueur est déjà blessé).
- **Entrées** :
  - variables de la séance : sprints, distances par zone, TII, frappes, ACWR fourni ;
  - mêmes variables à la séance précédente (`*_prev`) ;
  - antécédents de blessure (questionnaire) ;
  - taille, poids moyen, pied, âge.
  - Les 51 lignes sans capteur gardent leurs NaN. Si une imputation est retenue, elle se fera dans le `Pipeline`, sur les plis d'apprentissage seulement.
- **Cible** : `target_onset`, le début d'un épisode. Elle repose sur le label publié par TACKLE : joueur incapable de participer pleinement à la séance ou au lendemain.
- **Volume** : **9 positifs pour 210 négatifs**, 8 joueurs concernés, dont 2 positifs sans capteur. C'est **insuffisant** pour entraîner et valider un modèle fiable : chaque pli de test contient 0 ou 1 positif, et toute métrique a une variance énorme.
- **Algorithmes candidats** (démonstration de chaîne uniquement) : `LogisticRegression(class_weight="balanced")` fortement régularisée, et un arbre de décision peu profond pour l'explicabilité. Pas de modèle complexe sur 9 événements.
- **Découpage** : validation croisée **leave-one-player-out** (`LeaveOneGroupOut`), sans test indépendant possible.
- **Métriques** : PR-AUC et rappel des 9 épisodes, présentés avec leur instabilité, comparés à un classement aléatoire et à une règle simple sur l'ACWR. Calibration non estimable.
- **Biais identifiés** :
  - les ACWR extrêmes (> 2) apparaissent **pendant ou après** les épisodes (reprise) : causalité inverse ;
  - les antécédents sont constants par joueur, d'où un risque de mémoriser le joueur ;
  - le README annonce accélérations et vitesse maximale, absentes du fichier.
- **SoccerMon en complément exploratoire** : 101 épisodes de douleur déclarée chez 15 joueuses, sans diagnostic, majoritairement en 2020. Utilisable pour étudier l'association charge / bien-être → douleur, pas pour prédire une blessure médicale.
- **Conclusion** : les données publiques sont **insuffisantes** pour un modèle de risque de blessure validé. Dans FootPerf, la fonctionnalité restera un indicateur expérimental, explicable, affiché avec un avertissement. Elle ne deviendra un modèle qu'avec des blessures diagnostiquées du club, en nombre suffisant.
