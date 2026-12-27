# Dictionnaire des variables préparées

337 variables documentées sur 6 sources.

Document **généré** par `scripts/datasets/build_dictionary_doc.py` à partir des fichiers
`data/processed/<source>/dictionary.csv` (non versionnés). Ne pas modifier à la main : relancer le script.

Rôles : `cle` identifiant ; `cible` variable à prédire ; `variable ML` entrée candidate (connue avant
l'événement prédit) ; `fuite` information du match cible, interdite en entrée ; `qualite` indicateur de
contrôle ; `reference` table de normes ; `contexte`, `groupe`, `exposition` descriptifs.

## statsbomb

Licence : StatsBomb Public Data User Agreement (redistribution interdite, credit + logo obligatoires)

### `player_match_stats` — 1995 lignes × 33 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `match_id` | int |  | Identifiant StatsBomb du match | cle | 0 |
| `match_date` | date | AAAA-MM-JJ | Date du match | ordre temporel | 0 |
| `team` | texte |  | Equipe (selection nationale) | groupe | 0 |
| `player_id` | int |  | Identifiant StatsBomb du joueur | cle / groupe | 0 |
| `player_name` | texte |  | Nom du joueur (donnee publique StatsBomb, non redistribuee) | affichage | 0 |
| `statsbomb_position` | texte |  | Poste StatsBomb occupe le plus longtemps | contexte | 0 |
| `position` | categorie | GK/CB/LB/RB/DM/CM/AM/LW/RW/ST | Poste converti vers l'enumeration FootPerf | variable d'entree | 0 |
| `is_starter` | booleen |  | Titulaire (Starting XI) | variable d'entree | 0 |
| `minutes` | reel | min | Minutes jouees (hors tirs au but) | exposition | 0 |
| `goals` | entier | nb | Buts (hors contre son camp) | KPI | 0 |
| `assists` | entier | nb | Passes decisives (goal_assist) | KPI | 0 |
| `shots` | entier | nb | Tirs | KPI | 0 |
| `shots_on_target` | entier | nb | Tirs cadres (Goal, Saved, Saved To Post) | KPI | 0 |
| `passes_attempted` | entier | nb | Passes tentees (hors touches et Injury Clearance) | KPI | 0 |
| `passes_completed` | entier | nb | Passes reussies (sans attribut outcome) | KPI | 0 |
| `dribbles_attempted` | entier | nb | Dribbles tentes | KPI | 0 |
| `dribbles_completed` | entier | nb | Dribbles reussis (outcome Complete) | KPI | 0 |
| `duels` | entier | nb | Duels au sol + duels aeriens gagnes | KPI | 0 |
| `duels_won` | entier | nb | Duels gagnes (Won/Success*) + duels aeriens gagnes | KPI | 0 |
| `tackles` | entier | nb | Tacles (Duel de type Tackle) | KPI | 0 |
| `interceptions` | entier | nb | Interceptions | KPI | 0 |
| `fouls` | entier | nb | Fautes commises | KPI | 0 |
| `yellow_cards` | entier | nb | Cartons jaunes | KPI discipline | 0 |
| `red_cards` | entier | nb | Cartons rouges (dont second jaune) | KPI discipline | 0 |
| `xg` | reel | buts attendus | Somme des xG StatsBomb des tirs du joueur | KPI | 0 |
| `xa` | reel | buts attendus | Somme des xG des tirs issus de ses passes cles | KPI | 0 |
| `pass_accuracy` | reel | % | 100 x passes reussies / tentees (vide si 0 tentee) | dimension technique | 0.95 |
| `shot_accuracy` | reel | % | 100 x tirs cadres / tirs (vide si 0 tir) | dimension technique | 57.94 |
| `dribble_success` | reel | % | 100 x dribbles reussis / tentes (vide si 0) | dimension technique | 55.99 |
| `duel_success` | reel | % | 100 x duels gagnes / duels (vide si 0) | dimension tactique | 17.99 |
| `xg_per90` | reel | par 90 min | xG x 90 / minutes (vide sous 30 min) | dimension technique | 17.69 |
| `xa_per90` | reel | par 90 min | xA x 90 / minutes (vide sous 30 min) | dimension technique | 17.69 |
| `defensive_actions_per90` | reel | par 90 min | (tacles + interceptions) x 90 / minutes (vide sous 30 min) | dimension tactique | 17.69 |

### `matches` — 64 lignes × 7 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `match_id` | int |  | Identifiant du match | contexte | 0 |
| `match_date` | date |  | Date | contexte | 0 |
| `stage` | texte |  | Phase du tournoi | contexte | 0 |
| `home_team` | texte |  | Equipe a domicile (designation StatsBomb) | contexte | 0 |
| `away_team` | texte |  | Equipe a l'exterieur | contexte | 0 |
| `home_score` | entier |  | Score domicile (hors tirs au but) | contexte | 0 |
| `away_score` | entier |  | Score exterieur (hors tirs au but) | contexte | 0 |

**Notes de préparation**

- Minutes maximales par match : de 93.9 a 124.1 (temps additionnel et prolongations inclus, tirs au but exclus).

## wyscout

Licence : CC BY 4.0 (DataCite) - citer Pappalardo et al. 2019 (Scientific Data) et PlayeRank (ACM TIST)

### `player_match_scores` — 46897 lignes × 22 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `match_id` | int |  | Identifiant Wyscout du match | cle | 0 |
| `date` | datetime | UTC | Coup d'envoi | ordre temporel | 0 |
| `competition_id` | int |  | Identifiant de la competition | groupe | 0 |
| `team_id` | int |  | Equipe du joueur | groupe | 0 |
| `opponent_id` | int |  | Adversaire | contexte | 0 |
| `is_home` | booleen |  | Joue a domicile (connu avant le match) | variable d'entree | 0 |
| `player_id` | int |  | Identifiant Wyscout du joueur | cle / groupe | 0 |
| `role` | categorie | GK/DF/MD/FW | Poste officiel Wyscout | variable d'entree | 0 |
| `role_cluster` | categorie |  | Role PlayeRank observe pendant le match (connu apres le match) | contexte | 0 |
| `is_starter` | booleen |  | Titulaire | contexte | 0 |
| `minutes` | entier | min | Minutes jouees (PlayeRank) | exposition | 0 |
| `goals` | entier | nb | Buts | KPI | 0 |
| `yellow_cards` | entier | min | Minute du carton jaune dans la composition (0 = aucun ; ce n'est pas un nombre) | KPI | 0 |
| `red_cards` | entier | min | Minute du carton rouge dans la composition (0 = aucun ; ce n'est pas un nombre) | KPI | 0 |
| `age` | reel | annees | Age au jour du match | variable d'entree | 0 |
| `height` | reel | cm | Taille (0 de la source -> manquant) | variable d'entree | 0.04 |
| `weight` | reel | kg | Poids (0 de la source -> manquant) | variable d'entree | 0.13 |
| `foot` | categorie |  | Pied fort | variable d'entree | 0.03 |
| `form_prev5` | reel | points / match | Points moyens de l'equipe sur ses 5 matchs precedents (>= 3) | variable d'entree | 11.89 |
| `opponent_form_prev5` | reel | points / match | Idem pour l'adversaire | variable d'entree | 11.89 |
| `playerank_score` | reel | score | Note PlayeRank du joueur pour ce match | cible (prediction) | 0 |
| `competition` | texte |  | Competition | groupe | 0 |

### `performance_prediction_base` — 41820 lignes × 24 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `match_id` | int |  | Identifiant Wyscout du match | cle | 0 |
| `date` | datetime | UTC | Coup d'envoi | ordre temporel | 0 |
| `competition` | texte |  | Competition | groupe | 0 |
| `player_id` | int |  | Identifiant Wyscout du joueur | cle / groupe | 0 |
| `team_id` | int |  | Equipe du joueur | groupe | 0 |
| `opponent_id` | int |  | Adversaire | contexte | 0 |
| `is_home` | booleen |  | Joue a domicile (connu avant le match) | variable d'entree | 0 |
| `role` | categorie | GK/DF/MD/FW | Poste officiel Wyscout | variable d'entree | 0 |
| `age` | reel | annees | Age au jour du match | variable d'entree | 0 |
| `height` | reel | cm | Taille (0 de la source -> manquant) | variable d'entree | 0.01 |
| `weight` | reel | kg | Poids (0 de la source -> manquant) | variable d'entree | 0.09 |
| `prev_matches` | entier | nb | Matchs de championnat anterieurs du joueur | variable d'entree | 0 |
| `score_mean_prev3` | reel | score | Note moyenne sur les 3 matchs precedents | variable d'entree | 0 |
| `score_mean_prev5` | reel | score | Note moyenne sur les 5 matchs precedents | variable d'entree | 0 |
| `minutes_mean_prev3` | reel | min | Minutes moyennes sur les 3 matchs precedents | variable d'entree | 0 |
| `minutes_mean_prev5` | reel | min | Minutes moyennes sur les 5 matchs precedents | variable d'entree | 0 |
| `goals_prev5` | entier | nb | Buts sur les 5 matchs precedents | variable d'entree | 0 |
| `starter_rate_prev5` | reel | proportion | Part de titularisations sur les 5 matchs precedents | variable d'entree | 0 |
| `days_since_prev` | entier | jours | Jours depuis le match precedent du joueur | variable d'entree | 0 |
| `prev_role_cluster` | categorie |  | Role PlayeRank du match precedent | variable d'entree | 0 |
| `form_prev5` | reel | points / match | Points moyens de l'equipe sur ses 5 matchs precedents (>= 3) | variable d'entree | 4.8 |
| `opponent_form_prev5` | reel | points / match | Idem pour l'adversaire | variable d'entree | 4.81 |
| `playerank_score` | reel | score | Note PlayeRank du joueur pour ce match | cible (prediction) | 0 |
| `split` | categorie | train/test | Jeu attribue par la coupure temporelle | separation | 0 |

### `player_season_profiles` — 1487 lignes × 48 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | int |  | Identifiant Wyscout du joueur | cle / groupe | 0 |
| `competition_id` | int |  | Identifiant de la competition | groupe | 0 |
| `passes` | entier | nb | Total passes sur la competition (evenements) | agregat | 0 |
| `passes_accurate` | entier | nb | Total passes_accurate sur la competition (evenements) | agregat | 0 |
| `key_passes` | entier | nb | Total key_passes sur la competition (evenements) | agregat | 0 |
| `crosses` | entier | nb | Total crosses sur la competition (evenements) | agregat | 0 |
| `smart_passes` | entier | nb | Total smart_passes sur la competition (evenements) | agregat | 0 |
| `shots` | entier | nb | Total shots sur la competition (evenements) | agregat | 0 |
| `goals` | entier | nb | Buts | KPI | 0 |
| `assists` | entier | nb | Total assists sur la competition (evenements) | agregat | 0 |
| `duels` | entier | nb | Total duels sur la competition (evenements) | agregat | 0 |
| `duels_won` | entier | nb | Total duels_won sur la competition (evenements) | agregat | 0 |
| `air_duels` | entier | nb | Total air_duels sur la competition (evenements) | agregat | 0 |
| `air_duels_won` | entier | nb | Total air_duels_won sur la competition (evenements) | agregat | 0 |
| `defending_duels` | entier | nb | Total defending_duels sur la competition (evenements) | agregat | 0 |
| `defending_duels_won` | entier | nb | Total defending_duels_won sur la competition (evenements) | agregat | 0 |
| `take_ons` | entier | nb | Total take_ons sur la competition (evenements) | agregat | 0 |
| `take_ons_won` | entier | nb | Total take_ons_won sur la competition (evenements) | agregat | 0 |
| `interceptions` | entier | nb | Total interceptions sur la competition (evenements) | agregat | 0 |
| `clearances` | entier | nb | Total clearances sur la competition (evenements) | agregat | 0 |
| `fouls` | entier | nb | Total fouls sur la competition (evenements) | agregat | 0 |
| `accelerations` | entier | nb | Total accelerations sur la competition (evenements) | agregat | 0 |
| `minutes` | entier | min | Minutes jouees (PlayeRank) | exposition | 0 |
| `matches` | entier | nb | Matchs notes dans la competition | exposition | 0 |
| `role` | categorie | GK/DF/MD/FW | Poste officiel Wyscout | variable d'entree | 0 |
| `passes_p90` | reel | par 90 min | passes x 90 / minutes | profilage / IPG | 0 |
| `passes_accurate_p90` | reel | par 90 min | passes_accurate x 90 / minutes | profilage / IPG | 0 |
| `key_passes_p90` | reel | par 90 min | key_passes x 90 / minutes | profilage / IPG | 0 |
| `crosses_p90` | reel | par 90 min | crosses x 90 / minutes | profilage / IPG | 0 |
| `smart_passes_p90` | reel | par 90 min | smart_passes x 90 / minutes | profilage / IPG | 0 |
| `shots_p90` | reel | par 90 min | shots x 90 / minutes | profilage / IPG | 0 |
| `goals_p90` | reel | par 90 min | goals x 90 / minutes | profilage / IPG | 0 |
| `assists_p90` | reel | par 90 min | assists x 90 / minutes | profilage / IPG | 0 |
| `duels_p90` | reel | par 90 min | duels x 90 / minutes | profilage / IPG | 0 |
| `duels_won_p90` | reel | par 90 min | duels_won x 90 / minutes | profilage / IPG | 0 |
| `air_duels_p90` | reel | par 90 min | air_duels x 90 / minutes | profilage / IPG | 0 |
| `air_duels_won_p90` | reel | par 90 min | air_duels_won x 90 / minutes | profilage / IPG | 0 |
| `defending_duels_p90` | reel | par 90 min | defending_duels x 90 / minutes | profilage / IPG | 0 |
| `defending_duels_won_p90` | reel | par 90 min | defending_duels_won x 90 / minutes | profilage / IPG | 0 |
| `take_ons_p90` | reel | par 90 min | take_ons x 90 / minutes | profilage / IPG | 0 |
| `take_ons_won_p90` | reel | par 90 min | take_ons_won x 90 / minutes | profilage / IPG | 0 |
| `interceptions_p90` | reel | par 90 min | interceptions x 90 / minutes | profilage / IPG | 0 |
| `clearances_p90` | reel | par 90 min | clearances x 90 / minutes | profilage / IPG | 0 |
| `fouls_p90` | reel | par 90 min | fouls x 90 / minutes | profilage / IPG | 0 |
| `accelerations_p90` | reel | par 90 min | accelerations x 90 / minutes | profilage / IPG | 0 |
| `pass_accuracy` | reel | % | Passes precises / passes | profilage / IPG | 0 |
| `duel_success` | reel | % | Duels gagnes / duels | profilage / IPG | 0 |
| `competition` | texte |  | Competition | groupe | 0 |

### `ipg_reference_percentiles` — 15 lignes × 13 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `role` | categorie | GK/DF/MD/FW | Poste Wyscout | groupe | 0 |
| `percentile` | reel | quantile | Centile (0,1 a 0,9) | reference | 0 |
| `passes_p90` | reel | valeur | Valeur de passes_p90 au centile | reference IPG | 0 |
| `key_passes_p90` | reel | valeur | Valeur de key_passes_p90 au centile | reference IPG | 0 |
| `shots_p90` | reel | valeur | Valeur de shots_p90 au centile | reference IPG | 0 |
| `goals_p90` | reel | valeur | Valeur de goals_p90 au centile | reference IPG | 0 |
| `assists_p90` | reel | valeur | Valeur de assists_p90 au centile | reference IPG | 0 |
| `duels_p90` | reel | valeur | Valeur de duels_p90 au centile | reference IPG | 0 |
| `interceptions_p90` | reel | valeur | Valeur de interceptions_p90 au centile | reference IPG | 0 |
| `take_ons_p90` | reel | valeur | Valeur de take_ons_p90 au centile | reference IPG | 0 |
| `pass_accuracy` | reel | valeur | Valeur de pass_accuracy au centile | reference IPG | 0 |
| `duel_success` | reel | valeur | Valeur de duel_success au centile | reference IPG | 0 |
| `n_players` | entier | nb | Joueurs du poste (>= 900 min en championnat) | effectif | 0 |

**Notes de préparation**

- Colonnes du match cible retirees de la base de prediction pour eviter toute fuite : minutes, goals, is_starter, role_cluster, yellow_cards, red_cards.
- Postes presents dans PlayeRank : DF, FW, MD ; aucun gardien (GK) : la note PlayeRank n'est pas fournie pour les gardiens, aucune reference IPG ni prediction n'est donc possible pour ce poste avec cette source.
- Un meme joueur peut figurer en entrainement (matchs anciens) et en test (matchs recents) : c'est voulu pour une prevision temporelle ; une validation par joueurs inconnus (GroupKFold) sera rapportee separement.

## skillcorner

Licence : MIT (LICENSE du depot) - crediter SkillCorner

### `player_physical` — 406 lignes × 20 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | int |  | Identifiant SkillCorner | cle | 0 |
| `player_birthdate` | date |  | Date de naissance | contexte | 0.25 |
| `team_name` | texte |  | Club | groupe | 0 |
| `position_group` | categorie |  | Groupe de postes SkillCorner | groupe | 0 |
| `matches` | entier | nb | Matchs agreges (> 60 min) | exposition | 0 |
| `minutes_per_match` | reel | min | Minutes moyennes par match | exposition | 0 |
| `footperf_positions` | texte |  | Postes FootPerf correspondants | correspondance | 0 |
| `is_main_position` | booleen |  | Ligne du poste le plus joue par ce joueur (pour un usage une-ligne-par-joueur) | filtre | 0 |
| `total_distance_p90` | reel | m | Distance totale par 90 min | dimension physique / reference IPG | 0 |
| `meters_per_minute` | reel | m/min | Distance par minute (deja normalisee) | dimension physique / reference IPG | 0 |
| `running_distance_p90` | reel | m | Distance de course par 90 min | dimension physique / reference IPG | 0 |
| `hsr_distance_p90` | reel | m | Distance a haute vitesse (HSR) par 90 min | dimension physique / reference IPG | 0 |
| `hsr_count_p90` | reel | nb | Actions HSR par 90 min | dimension physique / reference IPG | 0 |
| `sprint_distance_p90` | reel | m | Distance en sprint par 90 min | dimension physique / reference IPG | 0 |
| `sprint_count_p90` | reel | nb | Sprints par 90 min | dimension physique / reference IPG | 0 |
| `hi_distance_p90` | reel | m | Distance haute intensite (HSR + sprint) par 90 min | dimension physique / reference IPG | 0 |
| `high_accel_count_p90` | reel | nb | Accelerations fortes par 90 min | dimension physique / reference IPG | 0 |
| `high_decel_count_p90` | reel | nb | Decelerations fortes par 90 min | dimension physique / reference IPG | 0 |
| `psv99_kmh` | reel | km/h | Vitesse de pointe PSV-99 (deja une vitesse, non normalisee) | dimension physique / reference IPG | 0 |
| `outlier_flags` | texte |  | Signalements (physiologique / tukey) ; vide = aucun | qualite | 98.77 |

### `physical_reference_percentiles` — 25 lignes × 15 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `total_distance_p90` | reel | m | Distance totale au centile | reference | 0 |
| `meters_per_minute` | reel | m/min | Distance par minute (deja normalisee) au centile | reference | 0 |
| `running_distance_p90` | reel | m | Distance de course au centile | reference | 0 |
| `hsr_distance_p90` | reel | m | Distance a haute vitesse (HSR) au centile | reference | 0 |
| `hsr_count_p90` | reel | nb | Actions HSR au centile | reference | 0 |
| `sprint_distance_p90` | reel | m | Distance en sprint au centile | reference | 0 |
| `sprint_count_p90` | reel | nb | Sprints au centile | reference | 0 |
| `hi_distance_p90` | reel | m | Distance haute intensite (HSR + sprint) au centile | reference | 0 |
| `high_accel_count_p90` | reel | nb | Accelerations fortes au centile | reference | 0 |
| `high_decel_count_p90` | reel | nb | Decelerations fortes au centile | reference | 0 |
| `psv99_kmh` | reel | km/h | Vitesse de pointe PSV-99 (deja une vitesse, non normalisee) au centile | reference | 0 |
| `position_group` | categorie |  | Groupe de postes | reference | 0 |
| `percentile` | reel | quantile | Centile | reference | 0 |
| `footperf_positions` | texte |  | Postes FootPerf | reference | 0 |
| `n_rows` | entier | nb | Lignes joueur x club x poste utilisees | reference | 0 |

**Notes de préparation**

- Pas de gardiens dans le fichier physique ; tracking issu de la video televisee (precision inferieure au GPS) ; une seule ligue et une saison : references indicatives, a recalibrer sur les donnees du club.

## metrica

Licence : Aucune licence formelle (README : citer Metrica Sports) - aucune redistribution

### `player_match_physical` — 28 lignes × 14 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `team` | categorie | Home/Away | Equipe (anonyme) | groupe | 0 |
| `player` | texte |  | Joueur anonyme Metrica | cle | 0 |
| `minutes` | reel | min | Temps suivi sur le terrain | exposition | 0 |
| `distance_km_raw` | reel | km | Distance sans filtrage (comparaison) | validation | 0 |
| `distance_km` | reel | km | Distance apres filtrage | metrique physique | 0 |
| `vmax_kmh_raw` | reel | km/h | Vitesse maximale sans filtrage (comparaison) | validation | 0 |
| `vmax_kmh` | reel | km/h | Vitesse instantanee maximale apres filtrage (sensible au bruit residuel) | validation | 0 |
| `vmax_1s_kmh` | reel | km/h | Vitesse maximale soutenue : maximum de la vitesse filtree moyennee sur 1 s (25 images) | metrique physique (max_speed_kmh) | 0 |
| `hsr_distance_m` | reel | m | Distance a >= 19.8 km/h | metrique physique | 0 |
| `sprint_distance_m` | reel | m | Distance en sprint (>= 25.2 km/h pendant >= 1 s) | metrique physique | 0 |
| `sprints` | entier | nb | Sprints (>= 25.2 km/h pendant >= 1 s) | metrique physique | 0 |
| `high_accelerations` | entier | nb | Accelerations >= 3 m/s2 pendant >= 0,5 s | metrique physique | 0 |
| `raw_speed_samples_removed` | entier | images | Vitesses brutes > 12 m/s supprimees | qualite | 0 |
| `filtered_samples_over_36kmh` | entier | images | Vitesses filtrees encore > 36 km/h (signalees) | qualite | 0 |

### `speed_trace_sample` — 750 lignes × 5 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `time_s` | reel | s | Temps de match | illustration du filtrage | 0 |
| `raw_kmh` | reel | km/h | Vitesse brute | illustration du filtrage | 0 |
| `filtered_kmh` | reel | km/h | Vitesse filtree | illustration du filtrage | 1.6 |
| `team` | categorie |  | Equipe | illustration du filtrage | 0 |
| `player` | texte |  | Joueur | illustration du filtrage | 0 |

**Notes de préparation**

- Joueurs ayant joue tout le match (>= 90 min, gardiens compris) : distance filtree 3.75 a 11.26 km ; Vmax filtree 26.6 a 42.8 km/h (brute : jusqu'a 2005.3 km/h).

## soccermon

Licence : CC BY 4.0 - citer Midoglu et al., SoccerMon (Zenodo 10.5281/zenodo.10033832)

### `wellness_daily` — 18734 lignes × 14 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | texte |  | Identifiant anonymise (prefixe = equipe) | cle | 0 |
| `team` | categorie |  | Equipe (TeamA / TeamB) | groupe | 0 |
| `date` | date |  | Jour | cle | 0 |
| `fatigue` | reel | echelle 1-5 | Fatigue declaree (sens de l'echelle non documente, 3 = normal) | bien-etre brut | 9.3 |
| `mood` | reel | echelle 1-5 | Humeur declaree (sens non documente, 3 = normal) | bien-etre brut | 9.26 |
| `readiness` | reel | echelle 0-10 | Disponibilite a s'entrainer (0 = pas prete, 10 = au mieux) | bien-etre brut | 9.27 |
| `sleep_duration_h` | reel | h | Duree de sommeil declaree | bien-etre brut | 9.36 |
| `sleep_quality` | reel | echelle 1-5 | Qualite de sommeil declaree (sens non documente, 3 = normal) | bien-etre brut | 9.29 |
| `soreness` | reel | echelle 1-5 | Courbatures declarees (sens non documente, 3 = normal) | bien-etre brut | 9.26 |
| `stress` | reel | echelle 1-5 | Stress declare (sens non documente, 3 = normal) | bien-etre brut | 9.27 |
| `sleep_flag` | booleen |  | Sommeil < 3 h ou > 14 h (signalement) | qualite | 9.21 |
| `daily_load` | reel | UA | Charge du jour = somme sRPE (RPE x minutes) | charge | 24.23 |
| `n_sessions` | entier | nb | Seances retenues dans la journee | charge | 24.23 |
| `max_rpe` | reel | 0-10 | RPE maximal de la journee | charge | 24.23 |

### `sessions` — 16265 lignes × 12 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | texte |  | Identifiant anonymise (prefixe = equipe) | cle | 0 |
| `team` | categorie |  | Equipe (TeamA / TeamB) | groupe | 0 |
| `date` | date |  | Jour | cle | 0 |
| `rpe` | entier | 0-10 | Effort percu (CR-10) | charge | 0 |
| `duration` | entier | min | Duree de la seance | charge | 0 |
| `srpe` | entier | UA | Charge de seance RPE x duree | charge | 0 |
| `srpe_consistent` | booleen |  | srpe == rpe x duree | qualite | 0 |
| `zero_duration` | booleen |  | Duree nulle | qualite | 0 |
| `zero_rpe` | booleen |  | RPE nul | qualite | 0 |
| `rpe_out_of_range` | booleen |  | RPE hors 0-10 | qualite | 0 |
| `long_session` | booleen |  | Duree > 180 min (signalement) | qualite | 0 |
| `use_for_load` | booleen |  | Seance retenue dans la charge | qualite | 0 |

### `injury_reports` — 299 lignes × 6 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | texte |  | Identifiant anonymise (prefixe = equipe) | cle | 0 |
| `team` | categorie |  | Equipe (TeamA / TeamB) | groupe | 0 |
| `date` | date |  | Jour | cle | 0 |
| `body_area` | categorie |  | Zone douloureuse declaree | cible | 0 |
| `severity` | categorie |  | minor / major (auto-declare) | cible | 0 |
| `episode_id` | entier |  | Episode de rattachement | cle | 0 |

### `injury_episodes` — 101 lignes × 8 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `episode_id` | entier |  | Identifiant d'episode | cle | 0 |
| `player_id` | texte |  | Identifiant anonymise (prefixe = equipe) | cle | 0 |
| `team` | categorie |  | Equipe (TeamA / TeamB) | groupe | 0 |
| `body_area` | categorie |  | Zone | cible | 0 |
| `start_date` | date |  | Premiere declaration | cible | 0 |
| `end_date` | date |  | Derniere declaration | cible | 0 |
| `n_reports` | entier | nb | Declarations dans l'episode | cible | 0 |
| `any_major` | booleen |  | Au moins une declaration major | cible | 0 |

### `fatigue_features` — 17008 lignes × 31 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | texte |  | Identifiant anonymise (prefixe = equipe) | cle | 0 |
| `team` | categorie |  | Equipe (TeamA / TeamB) | groupe | 0 |
| `date` | date |  | Jour | cle | 0 |
| `split` | categorie |  | train (2020) / test (2021) | decoupage | 0 |
| `fatigue` | reel | echelle 1-5 | Fatigue declaree (sens de l'echelle non documente, 3 = normal) | bien-etre brut | 0.09 |
| `mood` | reel | echelle 1-5 | Humeur declaree (sens non documente, 3 = normal) | bien-etre brut | 0.05 |
| `readiness` | reel | echelle 0-10 | Disponibilite a s'entrainer (0 = pas prete, 10 = au mieux) | bien-etre brut | 0.06 |
| `sleep_duration_h` | reel | h | Duree de sommeil declaree | bien-etre brut | 0.16 |
| `sleep_quality` | reel | echelle 1-5 | Qualite de sommeil declaree (sens non documente, 3 = normal) | bien-etre brut | 0.08 |
| `soreness` | reel | echelle 1-5 | Courbatures declarees (sens non documente, 3 = normal) | bien-etre brut | 0.05 |
| `stress` | reel | echelle 1-5 | Stress declare (sens non documente, 3 = normal) | bien-etre brut | 0.06 |
| `daily_load` | reel | UA | Charge du jour | charge | 26.69 |
| `acute_load_7d` | reel | UA | Somme des charges des 7 jours precedents | variable ML | 1.55 |
| `chronic_load_28d` | reel | UA | Charge hebdomadaire moyenne des 28 jours precedents | variable ML | 5.82 |
| `acwr_prev` | reel | ratio | Charge aigue / chronique (jusqu'a la veille) | variable ML | 6.3 |
| `monotony_prev7` | reel | ratio | Monotonie de Foster sur les 7 jours precedents | variable ML | 3.82 |
| `fatigue_base_mean` | reel |  | Moyenne individuelle de fatigue sur les 28 jours precedents | variable ML | 4.44 |
| `mood_base_mean` | reel |  | Moyenne individuelle de mood sur les 28 jours precedents | variable ML | 4.44 |
| `readiness_base_mean` | reel |  | Moyenne individuelle de readiness sur les 28 jours precedents | variable ML | 4.46 |
| `sleep_duration_h_base_mean` | reel |  | Moyenne individuelle de sleep_duration_h sur les 28 jours precedents | variable ML | 4.44 |
| `sleep_quality_base_mean` | reel |  | Moyenne individuelle de sleep_quality sur les 28 jours precedents | variable ML | 4.44 |
| `soreness_base_mean` | reel |  | Moyenne individuelle de soreness sur les 28 jours precedents | variable ML | 4.44 |
| `stress_base_mean` | reel |  | Moyenne individuelle de stress sur les 28 jours precedents | variable ML | 4.44 |
| `fatigue_z` | reel | ecart-type | Ecart de fatigue a la reference individuelle passee | variable ML | 15.67 |
| `mood_z` | reel | ecart-type | Ecart de mood a la reference individuelle passee | variable ML | 31.97 |
| `readiness_z` | reel | ecart-type | Ecart de readiness a la reference individuelle passee | variable ML | 8.14 |
| `sleep_duration_h_z` | reel | ecart-type | Ecart de sleep_duration_h a la reference individuelle passee | variable ML | 5.59 |
| `sleep_quality_z` | reel | ecart-type | Ecart de sleep_quality a la reference individuelle passee | variable ML | 11.57 |
| `soreness_z` | reel | ecart-type | Ecart de soreness a la reference individuelle passee | variable ML | 10.68 |
| `stress_z` | reel | ecart-type | Ecart de stress a la reference individuelle passee | variable ML | 34.88 |
| `injury_report_same_day` | booleen |  | Douleur declaree le meme jour (evaluation uniquement, pas une entree) | evaluation | 0 |

### `scale_direction_hint` — 6 lignes × 3 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `variable` | texte |  | Variable de bien-etre | cle | 0 |
| `n` | entier | nb | Paires utilisees | qualite | 0 |
| `spearman_with_readiness` | reel | rho | Correlation de rang avec readiness | indice | 0 |

**Notes de préparation**

- Equipes feminines norvegiennes (TeamA, TeamB) : references non transposables telles quelles a une equipe masculine.
- Partie objective (GPS, ~99 Go) non telechargee : trop volumineuse pour le poste (16 Go RAM) et non indispensable.
- Blessures = douleurs auto-declarees, sans diagnostic ; un episode est une construction methodologique.
- Le sens des echelles 1-5 n'est pas documente : aucune inversion n'est appliquee.
- Decoupage 2020 / 2021 : une meme joueuse peut etre dans les deux periodes (prevision temporelle, pas generalisation a de nouvelles joueuses).

## tackle

Licence : CC BY 4.0 (Zenodo) - citer les auteurs TACKLE / A.Z. Picerno / Soccerment

### `sessions` — 230 lignes × 22 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `acwr_extreme` | booleen |  | ACWR > 2 (signalement, valeur conservee) | qualite | 0 |
| `player_id` | texte |  | Joueur anonymise | cle | 0 |
| `session_index` | entier | rang | Numero de seance (1-23), pas une date | cle | 0 |
| `label` | entier | 0/1 | Label source : 1 = participation impossible/incomplete | cible source | 0 |
| `injury_onset` | booleen |  | Premiere seance d'un episode | cible | 0 |
| `episode_id` | reel |  | Episode (vide si label 0) | cle | 91.3 |
| `in_ongoing_episode` | booleen |  | Seance d'un episode deja commence | qualite | 0 |
| `sprints` | entier | nb | Sprints > 21 km/h | variable ML | 22.17 |
| `dist_standing_m` | reel | m | Distance 0-0,3 km/h | variable ML | 22.17 |
| `dist_walking_m` | reel | m | Distance 0,3-3 km/h | variable ML | 22.17 |
| `dist_jogging_m` | reel | m | Distance 3-8 km/h | variable ML | 22.17 |
| `dist_running_medium_m` | reel | m | Distance 8-13 km/h | variable ML | 22.17 |
| `dist_running_high_m` | reel | m | Distance 13-18 km/h | variable ML | 22.17 |
| `tii` | reel | indice | Technical Intensity Index (Soccerment, proprietaire) | variable ML | 22.17 |
| `kicks_left` | entier | nb | Frappes pied gauche | variable ML | 22.17 |
| `kicks_right` | entier | nb | Frappes pied droit | variable ML | 22.17 |
| `total_distance_m` | reel | m | Somme des distances par intensite | variable ML | 22.17 |
| `kicks_total` | entier | nb | Frappes totales | variable ML | 22.17 |
| `acwr` | reel | ratio | ACWR (moyennes glissantes 7 j / 28 j, fourni) | variable ML | 0 |
| `past_contact_injuries` | entier | nb | Blessures de contact passees (questionnaire) | variable ML | 0 |
| `past_noncontact_injuries` | entier | nb | Blessures sans contact passees (questionnaire) | variable ML | 0 |
| `sensor_missing` | booleen |  | Aucune mesure capteur sur la seance | qualite | 0 |

### `injury_episodes` — 9 lignes × 5 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `episode_id` | entier |  | Episode | cle | 0 |
| `player_id` | texte |  | Joueur anonymise | cle | 0 |
| `first_session` | entier | rang | Premiere seance | cible | 0 |
| `last_session` | entier | rang | Derniere seance | cible | 0 |
| `n_sessions` | entier | nb | Seances labellisees 1 dans l'episode | cible | 0 |

### `players` — 11 lignes × 6 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | texte |  | Joueur anonymise | cle | 0 |
| `height_cm` | reel | cm | Taille | contexte | 0 |
| `weight_mean_kg` | reel | kg | Poids moyen (en-tete source errone '[cm]') | contexte | 0 |
| `weight_weeks_available` | entier | nb | Semaines de pesee disponibles | qualite | 0 |
| `left_footed` | booleen |  | Gaucher | contexte | 0 |
| `age_years` | entier | ans | Age | contexte | 0 |

### `risk_model_base` — 219 lignes × 29 colonnes

| Variable | Type | Unité | Description | Rôle | Manquants % |
|---|---|---|---|---|---|
| `player_id` | texte |  | Joueur anonymise | cle | 0 |
| `session_index` | entier | rang | Numero de seance (1-23), pas une date | cle | 0 |
| `target_onset` | entier | 0/1 | Cible : debut d'episode sur cette seance | cible | 0 |
| `sprints` | entier | nb | Sprints > 21 km/h | variable ML | 19.63 |
| `dist_standing_m` | reel | m | Distance 0-0,3 km/h | variable ML | 19.63 |
| `dist_walking_m` | reel | m | Distance 0,3-3 km/h | variable ML | 19.63 |
| `dist_jogging_m` | reel | m | Distance 3-8 km/h | variable ML | 19.63 |
| `dist_running_medium_m` | reel | m | Distance 8-13 km/h | variable ML | 19.63 |
| `dist_running_high_m` | reel | m | Distance 13-18 km/h | variable ML | 19.63 |
| `tii` | reel | indice | Technical Intensity Index (Soccerment, proprietaire) | variable ML | 19.63 |
| `kicks_left` | entier | nb | Frappes pied gauche | variable ML | 19.63 |
| `kicks_right` | entier | nb | Frappes pied droit | variable ML | 19.63 |
| `total_distance_m` | reel | m | Somme des distances par intensite | variable ML | 19.63 |
| `kicks_total` | entier | nb | Frappes totales | variable ML | 19.63 |
| `acwr` | reel | ratio | ACWR (moyennes glissantes 7 j / 28 j, fourni) | variable ML | 0 |
| `past_contact_injuries` | entier | nb | Blessures de contact passees (questionnaire) | variable ML | 0 |
| `past_noncontact_injuries` | entier | nb | Blessures sans contact passees (questionnaire) | variable ML | 0 |
| `sensor_missing` | booleen |  | Aucune mesure capteur sur la seance | qualite | 0 |
| `sessions_since_start` | entier | nb | Seances precedentes du joueur | variable ML | 0 |
| `total_distance_m_prev` | reel |  | total_distance_m a la seance precedente du joueur | variable ML | 22.83 |
| `dist_running_high_m_prev` | reel |  | dist_running_high_m a la seance precedente du joueur | variable ML | 22.83 |
| `sprints_prev` | reel |  | sprints a la seance precedente du joueur | variable ML | 22.83 |
| `tii_prev` | reel |  | tii a la seance precedente du joueur | variable ML | 22.83 |
| `kicks_total_prev` | reel |  | kicks_total a la seance precedente du joueur | variable ML | 22.83 |
| `acwr_prev` | reel |  | acwr a la seance precedente du joueur | variable ML | 5.02 |
| `height_cm` | reel | cm | Taille | variable ML | 0 |
| `weight_mean_kg` | reel | kg | Poids moyen | variable ML | 0 |
| `left_footed` | booleen |  | Gaucher | variable ML | 0 |
| `age_years` | entier | ans | Age | variable ML | 0 |

**Notes de préparation**

- 9 episodes seulement : volume INSUFFISANT pour toute validation clinique ou estimation fiable ; prototype pedagogique, sans valeur medicale.
- Evaluation possible uniquement en validation croisee groupee par joueur (leave-one-player-out), resultats tres instables.
- Le README cite accelerations, decelerations et vitesse maximale : absentes du fichier publie.
- Seuil de sprint TACKLE = 21 km/h (different des 25,2 km/h retenus ailleurs) : non comparable directement.
- Les colonnes 'past injuries' sont constantes par joueur (questionnaire) : risque de memorisation du joueur.
- ACWR > 2 observe surtout APRES un episode (reprise) : causalite inverse possible, a ne pas interpreter comme facteur de risque.
- Player07 remplace par Player11 a partir de la semaine 4 (blessure grave, README).

