# Correspondance datasets ↔ FootPerf (PostgreSQL, KPI, 7 dimensions, variables ML)

Schéma lu dans les modèles SQLAlchemy (`backend/app/models/sport.py`, `player_space.py`, `medical.py`) et les
migrations `0001` à `0004` (`backend/migrations/versions/`). Formules lues dans `services/sport.py`
(`derived_indicators`), `services/player_space.py` (`_dimensions`) et `services/wellness.py`.
**Aucune modification de PostgreSQL ni aucune migration** : ce document est une analyse.

Règle : une correspondance indique qu'un champ public **a le même sens** qu'un champ FootPerf ; elle ne
signifie jamais que des données publiques seront importées dans la base du club ni fusionnées avec ses joueurs.

## 1. Tables PostgreSQL

### `match_player_stats`

| Colonne FootPerf | StatsBomb (`player_match_stats`) | Wyscout | Remarque |
|---|---|---|---|
| `minutes` | `minutes` (union des intervalles de poste) | `minutes` (PlayeRank) | StatsBomb inclut temps additionnel et prolongations |
| `is_starter`, `position` | `is_starter`, `position` (converti vers GK…ST) | `is_starter` ; rôle DF/MD/FW seulement | Wyscout ne fournit pas le poste fin |
| `goals`, `assists` | `goals`, `assists` | `goals` (profil), `assists` | Tirs au but exclus |
| `shots`, `shots_on_target` | `shots`, `shots_on_target` (Goal, Saved, Saved To Post) | `shots` | — |
| `passes_attempted`, `passes_completed` | idem (hors touches et Injury Clearance) | `passes`, `passes_accurate` | Définitions proches, pas identiques |
| `dribbles_attempted`, `dribbles_completed` | idem | `take_ons`, `take_ons_won` | — |
| `duels`, `duels_won` | `duels`, `duels_won` (Duel + duels aériens) | `duels`, `duels_won` | — |
| `tackles`, `interceptions`, `fouls` | idem | `interceptions`, `fouls` | Tacles Wyscout non isolés |
| `yellow_cards`, `red_cards` | idem (compositions) | — (retirés de la base de prédiction) | — |
| `xg`, `xa` | `xg` (StatsBomb xG), `xa` (xG du tir après la passe clé) | — | Wyscout ne fournit pas de xG |

### `training_attendance`

| Colonne FootPerf | Source | Remarque |
|---|---|---|
| `distance_km` | SkillCorner `total_distance_p90` / 1000 (match), Metrica `distance_km`, TACKLE `total_distance_m` / 1000 (séance) | Match ≠ séance : ordres de grandeur différents |
| `max_speed_kmh` | SkillCorner `psv99_kmh`, Metrica `vmax_1s_kmh` | Utiliser une vitesse **soutenue** (1 s) plutôt qu'un pic instantané |
| `sprints` | SkillCorner `sprint_count_p90`, Metrica `sprints` (≥ 25,2 km/h, ≥ 1 s), TACKLE `sprints` (> 21 km/h) | Seuils différents : non comparables sans harmonisation |
| `accelerations` | SkillCorner `high_accel_count_p90`, Metrica `high_accelerations` (≥ 3 m/s², ≥ 0,5 s) | — |
| `minutes`, `rpe` | SoccerMon `sessions.duration`, `sessions.rpe` | RPE 0-10 dans SoccerMon, 1-10 dans FootPerf |
| `avg_heart_rate`, `max_heart_rate` | **Aucune source** retenue | PMData (non footballeurs) seulement |
| `status` (présence, retard) | **Aucune source** | — |

### `wellness_entries`

| Colonne FootPerf | SoccerMon | Remarque |
|---|---|---|
| `sleep_hours` | `sleep_duration_h` | Même unité |
| `sleep_quality`, `fatigue`, `stress`, `mood`, `soreness` | colonnes de même nom (1-5) | **Sens non documenté** ; l'indice empirique (corrélation positive de toutes les échelles avec readiness, fatigue ρ = 0,48) suggère « haut = mieux », soit l'inverse de FootPerf pour fatigue, stress et courbatures. Aucune conversion appliquée |
| `motivation` | **Aucune source** | SoccerMon a `readiness` (0-10), sans équivalent FootPerf |

### `player_rpe_reports`, `injuries`, `players`

| Table.colonne FootPerf | Source | Remarque |
|---|---|---|
| `player_rpe_reports.rpe` | SoccerMon `sessions.rpe` | 0-10 vs 1-10 |
| `injuries.injury_date`, `body_area` | SoccerMon `injury_episodes.start_date`, `body_area` ; TACKLE `injury_episodes.first_session` (rang, pas une date) | Douleurs déclarées / incapacité de participer, sans diagnostic |
| `injuries.severity` (minor ≤ 7 j, moderate 8-28 j, severe > 28 j) | SoccerMon minor / major | **Non correspondant** : FootPerf définit la gravité par la durée d'absence, inconnue dans les sources |
| `injuries.injury_type`, `side`, `mechanism`, `context`, `status`, dates de retour | **Aucune source** (côté seulement implicite dans la zone SoccerMon) | — |
| `players.primary_position`, `height_cm`, `weight_kg`, `strong_foot`, `birth_date` | Wyscout (rôle, taille, poids, pied, naissance), SkillCorner (groupe de postes, naissance), TACKLE (taille, poids, pied, âge) | Postes convertis : SkillCorner `Midfield` → DM/CM/AM, etc. |

## 2. KPI FootPerf (`derived_indicators`)

| KPI | Formule FootPerf | Calculable avec |
|---|---|---|
| `pass_accuracy` | passes réussies / tentées × 100 | StatsBomb, Wyscout |
| `shot_accuracy` | tirs cadrés / tirs × 100 | StatsBomb |
| `conversion_rate` | buts / tirs × 100 | StatsBomb, Wyscout |
| `dribble_success` | dribbles réussis / tentés × 100 | StatsBomb, Wyscout |
| `duel_success` | duels gagnés / duels × 100 | StatsBomb, Wyscout |
| `goal_contributions` | buts + passes décisives | StatsBomb, Wyscout |
| `goals_per90`, `assists_per90`, `xg_per90`, `xa_per90` | valeur × 90 / minutes | StatsBomb (xG, xA), Wyscout (buts, passes décisives) |
| `defensive_actions_per90` | (tacles + interceptions) × 90 / minutes | StatsBomb |

Les scripts reprennent ces formules à l'identique ; les valeurs par 90 minutes sont laissées vides sous
30 minutes de jeu (choix de préparation, à reprendre dans FootPerf si l'IPG utilise ces percentiles).

## 3. Les 7 dimensions

| Dimension | Calcul FootPerf actuel | Données publiques utiles | Suffisance |
|---|---|---|---|
| Technique | moyenne de pass_accuracy, dribble_success, shot_accuracy | StatsBomb, Wyscout : percentiles par poste (`ipg_reference_percentiles`) | **Suffisante** |
| Tactique | duel_success, part des minutes ; indicateurs defensive_actions_per90, contributions_per90 | StatsBomb, Wyscout | **Suffisante** |
| Physique | pas de score (référentiel par poste attendu) | SkillCorner (`physical_reference_percentiles`, 5 groupes de postes), validé par Metrica | **Suffisante pour des références de match** ; aucune référence d'entraînement ; pas de gardiens |
| Charge physiologique | charge hebdomadaire, aiguë, ACWR, monotonie (sRPE) | SoccerMon (sRPE, ACWR recalculé sans fuite) ; TACKLE (ACWR fourni) | **Partielle** : population féminine ; aucune fréquence cardiaque ni HRV |
| Bien-être | (score − 5) / 20 × 100, z-score individuel sur 28 jours | SoccerMon (échelles brutes, z-scores individuels) | **Partielle** : sens des échelles non documenté, femmes seulement ; la méthode (écart individuel) est transposable, pas les seuils |
| Médicale | taux de disponibilité | SoccerMon (douleurs), TACKLE (9 épisodes) | **Insuffisante** : aucune donnée d'indisponibilité ni de diagnostic |
| Discipline | présence, ponctualité, matchs sans carton | StatsBomb (cartons) | **Insuffisante** pour présence et ponctualité : aucune donnée publique |

## 4. Variables ML futures

| Modèle | Variables (tables préparées) | Équivalent dans la base FootPerf pour l'inférence |
|---|---|---|
| Prédiction de performance | `score_mean_prev3/5`, `minutes_mean_prev3/5`, `goals_prev5`, `starter_rate_prev5`, `days_since_prev`, `prev_role_cluster`, `form_prev5`, `opponent_form_prev5`, `is_home`, `age`, `height`, `weight`, `role` | `match_player_stats` (historique), `matches` (résultats, domicile), `players` ; la cible PlayeRank n'existe pas dans FootPerf : remplacée par l'IPG une fois défini |
| Profilage | métriques par 90 min de `player_season_profiles`, `player_physical` | agrégats de `match_player_stats` et `training_attendance` par joueur |
| Anomalies de fatigue | `*_z`, `*_base_mean`, `acute_load_7d`, `chronic_load_28d`, `acwr_prev`, `monotony_prev7` | `wellness_entries`, `player_rpe_reports`, `training_attendance` (mêmes calculs, déjà présents dans `services/wellness.py` pour le z-score) |
| Risque de blessure (prototype) | variables de séance et de la séance précédente, ACWR, antécédents, taille, poids, âge | `training_attendance`, `injuries` (antécédents), `players` |
