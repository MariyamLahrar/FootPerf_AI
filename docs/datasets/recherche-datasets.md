# Recherche et vérification des datasets publics — bloc IA de FootPerf AI

Phase 6 (recherche, analyse et préparation des données). Aucun modèle n'est entraîné ici.
Vérifications effectuées le **27/12/2026** : liens ouverts, licences lues à la source, fichiers
téléchargés et contrôlés (taille, MD5 quand la source le publie), puis profilés par script.

- Téléchargement reproductible : `scripts/datasets/download_open_datasets.py`
  (écrit dans `data/raw/`, ignoré par Git ; aucun accès à PostgreSQL).
- Profilage reproductible : `scripts/datasets/profile_datasets.py`
  (résultat dans `data/processed/dataset_profiles.json`, ignoré par Git).
- Tous les chiffres marqués **mesuré** proviennent de ces scripts ; les chiffres marqués
  **source** viennent de la documentation officielle et n'ont pas été recalculés.

> Les données de démonstration de FootPerf AI (`seed_demo_data`, colonnes `is_demo = true`)
> sont **synthétiques**. Elles ne sont jamais mélangées avec les données ci-dessous et ne
> servent ni à entraîner ni à évaluer un modèle.

## 1. Synthèse

Aucun dataset public ne réunit à la fois performance en match, charge physique, bien-être et
blessures pour une même population. La couverture n'est possible qu'en combinant des sources,
**sans jamais fusionner leurs individus** (populations, pays, sexes et périodes différents).

| Besoin (§3 du cahier) | Meilleure source vérifiée | Population | Couverture |
|---|---|---|---|
| A. Performance en match (passes, tirs, duels, xG, minutes) | StatsBomb Open Data, Wyscout (Pappalardo) | Hommes et femmes, élite | Bonne |
| A. Note de performance documentée | Wyscout PlayeRank (46 897 notes joueur-match) | Hommes, élite 2016-2018 | Bonne |
| B. Charge externe en match (distance, HSR, sprints, Vmax, accélérations) | SkillCorner (agrégats saison), Metrica (tracking brut) | Hommes, élite | Moyenne (pas de séances d'entraînement) |
| B. Charge interne longitudinale (RPE, sRPE, ACWR) | SoccerMon | Femmes, élite norvégienne 2020-2021 | Bonne |
| C. Blessures datées | SoccerMon (douleurs déclarées), TACKLE (label par séance) | Femmes / hommes | Faible : labels subjectifs ou très peu nombreux |
| D. Bien-être quotidien (sommeil, fatigue, stress, douleurs, humeur) | SoccerMon | Femmes, élite | Bonne |
| D. Fréquence cardiaque / HRV | PMData (FC Fitbit, pas de HRV) | 16 personnes non footballeuses | Faible ; **aucune HRV** trouvée en accès libre |

## 2. Datasets retenus — fiches vérifiées

### 2.1 StatsBomb Open Data

| Élément | Valeur |
|---|---|
| Nom exact | StatsBomb Open Data |
| Lien | https://github.com/statsbomb/open-data → redirige vers https://github.com/hudl/open-data (vérifié) |
| Licence | *StatsBomb Public Data User Agreement* (LICENSE.pdf, version du 08/09/2023, lue) : usage gratuit pour l'analyse et la recherche ; **interdiction de redistribuer, reproduire ou fournir les données à un tiers** (art. 1.2.1) ; pas d'usage commercial (1.2.2) ; toute publication doit créditer StatsBomb avec son logo (1.4) ; enregistrement demandé sur statsbomb.com/resource-centre (2.2) |
| Taille | Dépôt complet ≈ 7,3 Go (API GitHub : 7 643 135 Ko) ; non cloné. Échantillon téléchargé : ≈ 4,2 Mo |
| Volume | **Mesuré** : 80 couples compétition-saison (13 féminins, 12 avec données 360) ; Premier League 2015/16 : 380 matchs ; Coupe du monde 2022 : 64 matchs |
| Granularité | Un fichier d'événements par match (JSON). Match témoin 3754097 : **3 780 événements**, 37 attributs distincts, 36 joueurs sur la feuille de match, 18 tirs tous dotés d'un `statsbomb_xg` |
| Période | Saisons de 1958 à 2025 selon les compétitions (mesuré) ; saisons complètes pour plusieurs ligues 2015/16 |
| Variables | Passes (longueur, angle, destinataire, issue), tirs (xG, issue, partie du corps), duels, tacles, interceptions, dribbles, pressions, fautes, cartons (feuilles de match), postes et minutes (champs `from`/`to` des compositions), coordonnées sur terrain 120 × 80 |
| Unités | Coordonnées en unités StatsBomb (120 × 80), temps en minutes/secondes, xG en probabilité |
| Manquants | Pas de valeurs manquantes structurelles : un attribut absent signifie « non applicable » (ex. `pass.outcome` absent = passe réussie) |
| Qualité | Données professionnelles annotées manuellement, documentées (`doc/`) ; très fiables pour les événements |
| Compatible avec | KPI et dimensions technique / tactique / discipline, distributions de référence par poste pour l'IPG, prédiction de performance (variables de match) |
| Limites | Aucune donnée physique, de bien-être ou de blessure ; échantillon biaisé (compétitions choisies par StatsBomb, beaucoup de matchs d'une même équipe) ; redistribution interdite : les données restent dans `data/raw/` et ne sont jamais publiées sur GitHub |

### 2.2 Wyscout — *Soccer match event dataset* (Pappalardo et al., 2019)

| Élément | Valeur |
|---|---|
| Nom exact | Soccer match event dataset (collection figshare 4415000, version 5) |
| Lien | https://figshare.com/collections/Soccer_match_event_dataset/4415000 ; article : https://doi.org/10.1038/s41597-019-0247-7 |
| Licence | **CC BY 4.0** pour chacun des fichiers (champ `rightsList` de DataCite, vérifié pour les 8 fichiers ; l'API figshare renvoie un champ licence vide) ; citer l'article de *Scientific Data* et, pour PlayeRank, l'article ACM TIST |
| Taille | 86,0 Mo compressés (events.zip 77,3 Mo, MD5 vérifié pour les 8 fichiers) ; événements décompressés : 23 à 190 Mo par compétition |
| Volume | **Mesuré** : 1 941 matchs (7 compétitions : 5 championnats 2017/18, Coupe du monde 2018, Euro 2016) ; 3 603 joueurs dans `players.json` ; Euro 2016 : 78 140 événements, 12 attributs. **Source** : 3 251 294 événements et 4 299 joueurs (l'écart avec `players.json` n'est pas expliqué par la documentation) |
| PlayeRank | **Mesuré** : 46 897 notes joueur-match (2 719 joueurs, 1 941 matchs), colonnes `playerankScore`, `minutesPlayed`, `roleCluster`, `goalScored` ; score compris entre −0,119 et 0,173 |
| Variables joueurs | Taille, poids, date de naissance, pied fort, rôle ; manquants mesurés : taille 77, poids 93, pied 48, naissance 0 (sur 3 603) |
| Unités | Positions en pourcentage du terrain (0-100), temps en secondes, taille en cm, poids en kg |
| Qualité | Données collectées par Wyscout avec double annotation et contrôle algorithmique (décrit dans l'article) |
| Compatible avec | Distributions de référence par poste et percentiles (IPG), validation de l'IPG contre une note publiée (PlayeRank), prédiction de performance, profilage (clustering de rôles) |
| Limites | Une seule saison de club (2017/18) plus deux tournois (Euro 2016, Coupe du monde 2018) ; hommes uniquement ; pas de xG fourni ; pas de données physiques ni médicales ; la note PlayeRank est un modèle publié, pas une vérité terrain |

### 2.3 Metrica Sports Sample Data

| Élément | Valeur |
|---|---|
| Nom exact | Metrica Sports Sample Data |
| Lien | https://github.com/metrica-sports/sample-data (dernière mise à jour 15/04/2021) |
| Licence | **Aucune licence formelle** (aucun fichier LICENSE). README : « Please be responsible with the use of this data » et « If you use it for anything public, please acknowledge the source ». Usage académique avec citation ; pas de droit de redistribution explicite |
| Taille | Dépôt 58 Mo ; match 1 téléchargé : 65,7 Mo (deux fichiers de tracking + événements) |
| Volume | 3 matchs anonymisés (source) ; **mesuré** sur le match 1 : 145 006 images à 25 Hz (96,7 min), 14 joueurs à domicile |
| Variables | Positions x/y normalisées (0-1) de tous les joueurs et du ballon, événements synchronisés (passes, tirs, récupérations…) |
| Métriques dérivées (**mesuré**, exploration) | Joueurs de champ ayant joué tout le match : distance 9,60 à 11,23 km, distance > 19,8 km/h de 332 à 1 366 m, 4 à 20 sprints (≥ 25,2 km/h pendant ≥ 1 s) |
| Qualité | Distances plausibles ; **vitesses maximales non plausibles** (jusqu'à 43,2 km/h) : bruit de position, il faudra un filtrage plus strict (par exemple Savitzky-Golay, plafond de 10 m/s) |
| Compatible avec | Démonstration du calcul des métriques physiques de match à partir de positions (même formules que l'import GPS du préparateur) |
| Limites | 3 matchs seulement, équipes et joueurs anonymes, aucun entraînement, aucune blessure ; pas de licence explicite |

### 2.4 SkillCorner Open Data

| Élément | Valeur |
|---|---|
| Nom exact | SkillCorner Open Data |
| Lien | https://github.com/SkillCorner/opendata (mis à jour le 14/09/2026) |
| Licence | **MIT** (fichier LICENSE lu) ; SkillCorner demande d'être crédité |
| Taille | Dépôt 181 Mo (tracking `.jsonl` stocké via Git LFS, non téléchargé) ; agrégats téléchargés : 0,3 Mo |
| Volume | **Mesuré** : agrégats physiques A-League 2024/25 : **406 lignes × 65 colonnes** (une ligne par joueur × club × groupe de postes, soit 268 joueurs distincts ; vérifié lors de la préparation), 13 équipes ; agrégats de passes : 407 × 48. **Source** : 10 matchs de tracking (10 images/s) et événements dynamiques |
| Variables physiques | Distance totale, mètres par minute, distance de course, distance et nombre d'actions HSR, sprints, haute intensité, accélérations et décélérations moyennes et fortes, PSV-99 (vitesse de pointe), séparés en « tout », « avec ballon » (TIP) et « sans ballon » (OTIP) |
| Unités | Mètres, nombres d'actions, km/h ; valeurs moyennes par match, calculées sur les matchs de plus de 60 min (README) |
| Manquants | **Mesuré** : `timetohsr_top3` 147 / 406, `timetosprint_top3` 217 / 406, date de naissance 1 ; colonnes de distance complètes |
| Valeurs | **Mesuré** : distance moyenne par match 9 997 m (6 746 à 13 173) ; sprints 8,7 (1 à 22) ; PSV-99 28,2 km/h (24,3 à 32,3) |
| Compatible avec | Normes de référence par poste pour la dimension « Physique » et l'IPG (percentiles), contrôle de plausibilité des données GPS saisies dans FootPerf |
| Limites | Tracking extrait de la vidéo télévisée (moins précis que le GPS) ; une seule ligue et une seule saison ; agrégats par saison, sans série longitudinale ; matchs seulement |

### 2.5 SoccerMon (Midoglu et al., 2024)

| Élément | Valeur |
|---|---|
| Nom exact | SoccerMon: A Large-Scale Multivariate Soccer Athlete Health, Performance, and Position Monitoring Dataset |
| Lien | https://zenodo.org/records/10033832 (DOI 10.5281/zenodo.10033832) ; article : https://doi.org/10.1038/s41597-024-03386-x ; page : https://datasets.simula.no/soccermon/ |
| Licence | **CC BY 4.0** (Zenodo) ; citer l'article |
| Taille | Partie subjective 0,7 Mo (MD5 vérifié) ; partie objective GPS : 4 archives de 16,4 à 31,0 Go (99 Go au total), **non téléchargées** (trop lourdes pour la machine de développement) |
| Population | 50 joueuses (27 équipe A, 23 équipe B), championnat norvégien féminin d'élite |
| Période | **Mesuré** : 01/01/2020 → 31/12/2021 (731 jours) |
| Bien-être (**mesuré**) | Fichiers « jours × joueuses » : fatigue, humeur, sommeil (qualité, durée), douleurs, stress (1-5), disponibilité à s'entraîner (1-10). 16 981 à 16 999 réponses par variable. Article : 17 002 rapports |
| Charge (**mesuré**) | 16 265 rapports de séance (`rpe` 0-10, `duration` 0-190 min, `srpe`) ; ACWR, ATL, CTL 28/42, monotonie, contrainte, charge quotidienne et hebdomadaire précalculées. Article : 16 261 rapports (écart de 4 non expliqué) |
| Blessures (**mesuré**) | 162 rapports pour 15 joueuses, 306 zones déclarées (230 mineures, 76 majeures ; genou droit 66, genou gauche 50, pied droit 49) ; environ **101 épisodes** en regroupant une même zone déclarée à 7 jours d'intervalle au plus (règle indicative) |
| Autres | 248 auto-évaluations de match (équipe, offensive, défensive) ; 15 rapports de maladie |
| Manquants | **Mesuré** : 53,5 % de cellules vides dans les fichiers de bien-être (jours sans réponse, hors saison, joueuses arrivées ou parties) |
| Qualité | Collecte réelle par l'application PmSys, publication évaluée par les pairs, données réutilisées dans plusieurs articles (SoccerGuard, arXiv 2411.08901) |
| Compatible avec | Détection d'anomalies de fatigue, prédiction de la disponibilité à s'entraîner, relation charge-bien-être, étude exploratoire du risque de blessure |
| Limites | Uniquement des **femmes** (FootPerf vise des équipes masculines) ; une « blessure » est une **douleur déclarée sans diagnostic**, répétée chaque jour sans fusion par la source ; les rapports de jours consécutifs doivent être regroupés en épisodes ; le sens des échelles 1-5 (1 = bon ou mauvais) n'est pas précisé dans l'article et doit être vérifié dans la documentation PmSys avant toute harmonisation avec FootPerf (où 1 = aucune fatigue et 5 = épuisé) ; l'article indique « Stress (1–10) » dans son tableau 1 alors que le texte et les données mesurées sont sur 1-5 |

### 2.6 TACKLE (Zenodo, 2025)

| Élément | Valeur |
|---|---|
| Nom exact | TACKLE — Tracking Athletes with Commercial devices and Kinematic data for Limiting Exposure to injury (v1.1) |
| Lien | https://zenodo.org/records/16962280 (DOI 10.5281/zenodo.16962280) |
| Licence | **CC BY 4.0** |
| Taille | 45 Ko (deux fichiers xlsx et un README ; MD5 vérifiés) |
| Population | 11 joueurs professionnels masculins (A.Z. Picerno, Italie), 23 séances d'entraînement |
| Volume (**mesuré**) | 230 lignes joueur-séance × 15 colonnes ; dépistage : 11 joueurs × 10 colonnes |
| Variables | Sprints (> 21 km/h), distance par zone de vitesse (arrêt, marche, footing, course moyenne et rapide, en m), indice technique propriétaire (TII), frappes pied gauche / droit, ACWR, antécédents de blessures avec et sans contact (5 ans), **label de blessure** (1 = joueur incapable de participer pleinement à la séance ou au lendemain) |
| Manquants (**mesuré**) | 51 lignes sur 230 sans données capteur (défaillances signalées par le README) ; ACWR et label toujours renseignés |
| Labels (**mesuré**) | 20 lignes « blessure » contre 210, soit **9 épisodes** de jours consécutifs (Player07 en concentre 6 lignes) |
| Compatible avec | Démonstration d'un pipeline de risque de blessure sur des données réelles masculines, contrôle de cohérence de l'ACWR |
| Limites | Échantillon minuscule (9 épisodes) : aucun modèle fiable ne peut en être tiré ; le README annonce accélérations et vitesse maximale, absentes du fichier ; l'en-tête du dépistage indique « Weight [cm] » (erreur d'unité, il s'agit de kg) ; indicateur TII propriétaire |

### 2.7 PMData (Thambawita et al., 2020) — métadonnées vérifiées, non téléchargé

| Élément | Valeur |
|---|---|
| Lien | https://datasets.simula.no/pmdata/ ; https://osf.io/vx4bk/ ; article : https://doi.org/10.1145/3339825.3394926 |
| Licence | **CC BY 4.0** (page Simula et licence du projet OSF vérifiées ; une source secondaire indiquait à tort « NC ») |
| Taille | 1,4 Go (archive unique) |
| Contenu (**source**) | 16 personnes pendant 5 mois : Fitbit (fréquence cardiaque, pas, sommeil, calories), PMSys (bien-être, sRPE, blessures), formulaires Google |
| Intérêt / limites | Seule source ouverte trouvée associant fréquence cardiaque, bien-être et sRPE ; participants **non footballeurs**, pas de HRV ; à télécharger uniquement si la fréquence cardiaque devient nécessaire |

## 3. Sources examinées et écartées

| Source | Vérification | Motif |
|---|---|---|
| SoccerNet (soccer-net.org) | README du kit de développement | Vidéos et annotations d'actions ; vidéos soumises à un accord de confidentialité (NDA) ; aucune statistique individuelle ni donnée physique |
| Kaggle *Football Data from Transfermarkt* (davidcariboo/player-scores) | API Kaggle : CC0 déclaré, 914,8 Mo, 12 CSV, mises à jour suspendues | Données **collectées par scraping** de Transfermarkt : licence CC0 déclarée par le déposant mais provenance soumise aux conditions d'utilisation du site ; statut juridique incertain. Utilisable au mieux comme source secondaire non redistribuée (minutes, buts, passes décisives, cartons) |
| Kaggle *European Soccer Database* (hugomathien/soccer) | API Kaggle : « Database: ODbL, Contents: © Original Authors », 313 Mo, figé en 2016 | Attributs de joueurs issus du jeu vidéo EA FIFA (pas des mesures réelles) ; usage commercial interdit par l'auteur ; contenus protégés |
| IEEE DataPort *Player-Season Data on Match Congestion and Injury Risk* | Page vérifiée : CC BY, CSV, auteur unique, 2025 | Téléchargement réservé aux comptes IEEE ; provenance et méthode de collecte non documentées sur la page ; non retenu sans vérification du contenu |
| UCI Machine Learning Repository | API de recherche (« soccer », « football ») | Aucun résultat |
| Frontiers 2026, *non-contact lower limb injury risk… Belgian club* (figshare 35323585) | Archive téléchargée et ouverte | Contient **uniquement le code** ; les données sont retenues car sensibles (README de l'archive) |
| Georgiadis et al., biomarqueurs en pré-saison (figshare 29435828) | API figshare | Aucune licence ; 13 joueurs amateurs ; biomarqueurs sanguins hors périmètre |
| *Game Density… Elite U17* (Zenodo 18886595) | Téléchargé : 454 lignes × 13 colonnes, 23 joueurs, CC BY 4.0 | Charge externe par minute en petits jeux réduits uniquement ; libellés en tchèque ; intérêt marginal |
| *Sports injury detection dataset — 1,000 synthetic training sessions* (Zenodo 24077378) | Titre et description | **Données synthétiques** : exclues par principe |
| SoccerMon, partie objective GPS | Métadonnées Zenodo | Accessible (CC BY 4.0) mais 99 Go : incompatible avec la machine de développement (i5, 16 Go de RAM) ; seule la partie subjective est utilisée |

## 4. Correspondance avec le schéma FootPerf

| Table FootPerf | Colonnes | Source publique compatible | Remarque |
|---|---|---|---|
| `match_player_stats` | minutes, buts, passes décisives, tirs (cadrés), passes tentées / réussies, dribbles, duels, tacles, interceptions, fautes, cartons, xG, xA | StatsBomb (toutes, xA via le xG du tir après la passe clé), Wyscout (toutes sauf xG / xA, déductibles des balises) | Correspondance directe après agrégation des événements |
| `training_attendance` | distance, vitesse max, sprints, accélérations, minutes, RPE, FC moy. / max | SkillCorner (match, agrégé), Metrica (match, brut), TACKLE (séances), SoccerMon (RPE et durée) | Seuils de sprint différents selon la source (TACKLE > 21 km/h, exploration Metrica ≥ 25,2 km/h, SkillCorner selon son glossaire) : les harmoniser avant toute comparaison |
| `wellness_entries` | sommeil (h, qualité), fatigue, stress, humeur, douleurs, motivation | SoccerMon (toutes sauf motivation ; disponibilité à s'entraîner sur 1-10 en plus) | Sens des échelles à vérifier ; aucune source pour « motivation » |
| `player_rpe_reports` | rpe | SoccerMon (`rpe`, `duration`, `srpe`) | Échelle 0-10 dans les données, 1-10 dans FootPerf |
| `injuries` | date, zone, gravité, statut, retour prévu / effectif | SoccerMon (date, zone, mineure / majeure), TACKLE (label par séance) | Aucune source publique n'a de diagnostic, de durée d'indisponibilité ni de date de retour |
| `players` | poste, taille, poids, pied fort, date de naissance | Wyscout, SkillCorner, TACKLE | — |

## 5. Faisabilité des fonctionnalités IA

| Fonctionnalité | Données publiques utilisables | Faisabilité | Réserve principale |
|---|---|---|---|
| 1. KPI et 7 dimensions | Normes par poste : Wyscout, StatsBomb (technique / tactique), SkillCorner (physique) | **Élevée** | Les dimensions bien-être et médicale reposent sur les données propres au club (aucune norme publique masculine) |
| 2. Indice de performance global (IPG) | Percentiles par poste (Wyscout 1 941 matchs, StatsBomb), validation externe contre PlayeRank | **Élevée** | Pondérations à justifier (littérature ou analyse factorielle), pas à inventer |
| 3. Prédiction de la performance | Wyscout / StatsBomb (séries de matchs par joueur), cible : note PlayeRank ou indicateur du match suivant | **Moyenne** | Pas de variables de charge ni de bien-être pour ces mêmes joueurs |
| 4. Risque de blessure | SoccerMon (charge + bien-être + douleurs déclarées), TACKLE (9 épisodes) | **Faible à moyenne** | Labels subjectifs (SoccerMon) ou trop rares (TACKLE) ; population féminine ; à présenter comme estimation exploratoire, jamais comme diagnostic |
| 5. Profilage automatique | Wyscout (événements + `roleCluster` de PlayeRank comme référence), StatsBomb, SkillCorner | **Élevée** | Profils à interpréter avec le staff |
| 6. Anomalies de fatigue | SoccerMon (17 000 réponses quotidiennes, 50 joueuses, 2 ans) | **Élevée** | Écarts individuels (score z par joueuse) plutôt que seuils absolus, car les populations diffèrent |
| 7. Recommandations personnalisées | Résultats des fonctionnalités 1 à 6 + règles documentées | Dépend des précédentes | Aucun dataset de « recommandations » n'existe : à construire par règles explicables |
| 8. Coach Assistant | Données PostgreSQL de l'application (pas de dataset externe) | Dépend de l'intégration | Ollama `qwen2.5:3b` : les réponses doivent citer les données réelles du club |

## 6. Limites scientifiques transversales

1. **Décalage de domaine** : les sources publiques portent sur l'élite (européenne, norvégienne,
   australienne) ; un modèle appris sur elles doit être réévalué sur les données du club avant tout usage.
2. **Sexe** : les seules données longitudinales charge, bien-être et blessures (SoccerMon) concernent
   des joueuses ; leur transposition à des équipes masculines n'est pas validée.
3. **Labels de blessure** : aucune source ouverte ne fournit de blessures diagnostiquées avec durée
   d'indisponibilité ; tout « risque de blessure » sera une estimation exploratoire.
4. **Hétérogénéité des définitions** : seuils de sprint et de HSR, échelles de bien-être (1-5, 1-10,
   sens), RPE (0-10 ou 1-10) diffèrent selon les sources et doivent être harmonisés explicitement.
5. **Petits effectifs** : TACKLE (11 joueurs), Metrica (3 matchs) ne permettent aucune
   généralisation ; ils servent à valider des calculs, pas à entraîner des modèles.
6. **Aucune HRV** en accès libre exploitable ; la fréquence cardiaque n'existe que dans PMData
   (non footballeurs).
7. **Licences** : StatsBomb interdit la redistribution ; Metrica n'a pas de licence formelle. Les
   fichiers bruts restent dans `data/raw/` (ignoré par Git) ; seuls des résultats agrégés et
   crédités peuvent apparaître dans le rapport du PFA.

## 7. Reproduire

```powershell
.\.venv\Scripts\python.exe scripts\datasets\download_open_datasets.py --with-statsbomb-wc2022   # ~340 Mo, vérifie tailles et MD5
.\.venv\Scripts\python.exe scripts\datasets\profile_datasets.py         # mesures -> data\processed\dataset_profiles.json
.\ml\.venv\Scripts\python.exe scripts\datasets\prepare_all.py          # préparation -> data\processed\<source>\
.\ml\.venv\Scripts\python.exe scripts\datasets\build_dictionary_doc.py # -> docs\datasets\dictionnaire-variables.md
.\ml\.venv\Scripts\python.exe ml\notebooks\build_01_exploration.py     # notebook exécuté + figures
```

## 8. Suite de la phase 6 (préparation)

- [`catalogue.md`](catalogue.md) : catalogue après préparation et matrice comparative.
- [`dictionnaire-variables.md`](dictionnaire-variables.md) : dictionnaire des variables préparées (généré).
- [`correspondance-footperf.md`](correspondance-footperf.md) : correspondance avec PostgreSQL, KPI, 7 dimensions, variables ML.
- [`modeles-faisabilite.md`](modeles-faisabilite.md) : conception et faisabilité des 4 modèles.
- [`limitations.md`](limitations.md) : rapport des limites.
- [`../../ml/notebooks/01_exploration_datasets.ipynb`](../../ml/notebooks/01_exploration_datasets.ipynb) : notebook exploratoire exécuté ; figures dans [`figures/`](figures/).

Crédits obligatoires dans toute publication : StatsBomb (logo), Wyscout / Pappalardo et al. (2019),
SkillCorner, Metrica Sports, Midoglu et al. (2024, SoccerMon), auteurs de TACKLE (Zenodo 16962280),
Thambawita et al. (2020, PMData) si utilisé.
