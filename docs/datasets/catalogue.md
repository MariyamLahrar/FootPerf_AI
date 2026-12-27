# Catalogue des datasets retenus et matrice comparative

Phase 6, suite et finalisation. Les fiches détaillées (liens, vérification des licences, tailles, MD5) sont dans
[`recherche-datasets.md`](recherche-datasets.md) ; ce document résume l'état **après préparation**.
Tous les chiffres proviennent des rapports `data/processed/<source>/preparation_report.json` produits par les scripts.

## 1. Rôle de chaque source dans FootPerf

| Source | Rôle retenu | Script de préparation | Tables produites (`data/processed/<source>/`) |
|---|---|---|---|
| StatsBomb Open Data, Coupe du monde 2022 | Statistiques de match et KPI au format `match_player_stats` | `prepare_statsbomb.py` | `player_match_stats` (1 995 × 33), `matches` (64 × 7) |
| Wyscout / PlayeRank (Pappalardo et al., 2019) | Prédiction de performance, profilage, références IPG | `prepare_wyscout.py` | `player_match_scores` (46 897 × 22), `performance_prediction_base` (41 820 × 24), `player_season_profiles` (1 487 × 48), `ipg_reference_percentiles` (15 × 13) |
| SkillCorner Open Data, A-League 2024/25 | Références physiques par poste | `prepare_skillcorner.py` | `player_physical` (406 × 20), `physical_reference_percentiles` (25 × 15) |
| Metrica Sports, match 1 | Validation des calculs physiques à partir de positions | `prepare_metrica.py` | `player_match_physical` (28 × 14), `speed_trace_sample` (750 × 5) |
| SoccerMon, partie subjective | Bien-être, charge interne, anomalies de fatigue | `prepare_soccermon.py` | `wellness_daily` (18 734 × 14), `sessions` (16 265 × 12), `injury_reports` (299 × 6), `injury_episodes` (101 × 8), `fatigue_features` (17 008 × 31), `scale_direction_hint` (6 × 3) |
| TACKLE v1.1 | Prototype exploratoire de risque de blessure | `prepare_tackle.py` | `sessions` (230 × 22), `injury_episodes` (9 × 5), `risk_model_base` (219 × 29), `players` (11 × 6) |

Exécution complète : `ml/.venv/Scripts/python.exe scripts/datasets/prepare_all.py` (≈ 50 s, séquentiel,
un seul fichier d'événements Wyscout en mémoire à la fois). Deux exécutions successives produisent des
fichiers identiques (sommes MD5 comparées sur les 20 tables).

## 2. Matrice comparative

| Critère | StatsBomb | Wyscout | SkillCorner | Metrica | SoccerMon | TACKLE |
|---|---|---|---|---|---|---|
| Licence | Non redistribuable, logo | CC BY 4.0 | MIT | Aucune licence formelle | CC BY 4.0 | CC BY 4.0 |
| Versionnable sur GitHub | Non | Données brutes non (taille), résultats agrégés oui | Agrégés oui | Non | Agrégés oui | Agrégés oui |
| Population | Hommes, sélections nationales | Hommes, 5 championnats européens | Hommes, Australie | Anonyme | **Femmes**, Norvège | Hommes, Serie C italienne |
| Période | Nov.-déc. 2022 | Saison 2017/18 | Saison 2024/25 | 1 match | 2020-2021 | 23 séances |
| Granularité | Joueur × match | Joueur × match, joueur × saison | Joueur × club × poste (moyennes saison) | Image (25 Hz) | Joueuse × jour, séance | Joueur × séance |
| Individus | 680 joueurs | 2 185 joueurs (base de prédiction) | 268 joueurs | 28 joueurs | 50 joueuses | 11 joueurs |
| Performance technique | ●●● | ●●● | – | – | auto-évaluation | frappes, TII |
| Physique | – | accélérations (balises) | ●●● (match) | ●●● (brut) | – (GPS non téléchargé) | ●● (séance) |
| Charge interne (RPE) | – | – | – | – | ●●● | ACWR fourni |
| Bien-être | – | – | – | – | ●●● | – |
| Blessure | – | – | – | – | douleurs déclarées (101 épisodes) | 9 épisodes |
| Gardiens | Oui (130 lignes) | **Non** (pas de note PlayeRank) | Non | Oui | Non renseigné | Non renseigné |
| Valeurs manquantes principales | per90 < 30 min (voulues) | forme d'équipe des premiers matchs (4,8 %) | date de naissance (0,25 %) | segments non suivis | 53,5 % de cellules vides dans la source | 51 lignes sans capteur (22 %) |
| Qualité | Annotation professionnelle | Double annotation, contrôle algorithmique | Tracking vidéo TV | Tracking bruité (pics à 2 000 km/h) | Collecte réelle PmSys, auto-déclaratif | Capteur commercial, labels peu nombreux |
| Fiabilité pour un modèle | Élevée (descriptif) | Élevée | Élevée (références) | Validation seulement | Moyenne (auto-déclaratif) | **Insuffisante** (démonstration) |

●●● couverture complète · ●● partielle · – absente.

## 3. Corrections principales appliquées (détail dans les rapports JSON)

| Source | Anomalie détectée | Traitement | Justification |
|---|---|---|---|
| StatsBomb | Intervalles de poste chevauchants ou inversés : somme naïve jusqu'à 203 min, 21 lignes touchées | Union des intervalles ; 17 intervalles inversés ignorés et comptés | Un joueur ne peut pas jouer plus que la durée du match (max après correction : 124,1 min, prolongations incluses) |
| Wyscout | Taille / poids à 0 (77 et 93 joueurs) | Remplacés par NaN | 0 cm / 0 kg est un code d'absence, pas une mesure |
| Wyscout | Colonnes du match cible (minutes, buts, titularisation, rôle, cartons) | Retirées de la base de prédiction | Fuite d'information : inconnues avant le match |
| SkillCorner | 138 lignes partageant un `player_id` | **Conservées** | Ce sont des lignes joueur × club × poste distinctes (0 ligne identique, clé naturelle unique), pas des doublons |
| SkillCorner | 5 lignes hors bornes de Tukey (k = 3) par poste | Signalées (`outlier_flags`), conservées | Valeur extrême ≠ erreur prouvée ; 0 valeur hors bornes physiologiques |
| Metrica | 434 vitesses brutes > 12 m/s (jusqu'à 2 005 km/h) | NaN puis filtre de Savitzky-Golay (7 images, ordre 1) par segment ; Vmax soutenue sur 1 s | Bruit de suivi ; Vmax soutenue 21,8-33,1 km/h (gardiens compris), du même ordre que le PSV-99 SkillCorner (24,3-32,3 km/h, joueurs de champ) |
| SoccerMon | 76 séances identiques le même jour | Conservées | La charge quotidienne publiée par les auteurs les additionne (99,2 % des jours concordent) |
| SoccerMon | 2 séances de durée nulle | Exclues du calcul de charge, gardées et signalées | Aucune charge mesurable |
| SoccerMon | 7 zones douloureuses citées deux fois le même jour | Doublons retirés | Même déclaration répétée |
| TACKLE | 51 lignes sans capteur | Signalées, **non imputées** | L'imputation, si retenue, sera ajustée sur l'apprentissage seul |
| TACKLE | En-tête « Weight [cm] » | Renommé en kg | Valeurs 67-90 et README : masse en kg |
| TACKLE | 11 ACWR > 2 (max 7,26) | Signalés (`acwr_extreme`), conservés | Observés pendant ou après un épisode (reprise) : causalité inverse possible |

## 4. Crédits obligatoires

StatsBomb (logo), Pappalardo et al. 2019 (*Scientific Data*) et PlayeRank (*ACM TIST*), SkillCorner,
Metrica Sports, Midoglu et al. 2024 (SoccerMon, *Scientific Data*), auteurs de TACKLE (Zenodo 16962280).
