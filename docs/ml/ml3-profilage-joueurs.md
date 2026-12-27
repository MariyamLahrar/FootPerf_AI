# ML 3 : profilage non supervisé des joueurs (phase 10)

Code : `ml/profiling/` (`features.py`, `evaluate.py`, `train.py`, `assign.py`). Notebook exécuté :
`ml/notebooks/04_profilage_joueurs.ipynb`. Résultats : `ml/reports/profiling/`. Figures :
`docs/ml/figures/profiling_*.png`. Tests : `ml/tests/test_profiling.py`.

> Un profil décrit un **style statistique** sur une période. Ce n'est ni une évaluation du talent, ni un classement.

## 1. Données et variables

- **Population** : 1 487 profils Wyscout 2017/18, préparés en phase 6. Une ligne = un joueur dans un championnat
  (5 grands championnats européens). Répartition : DF 598, MD 584, FW 305, sans gardiens. Aucun autre dataset n'est
  mélangé.
- **Volume minimal** : 900 minutes et 10 matchs (seuil de la phase 6). En dessous, les taux par 90 minutes sont
  instables.
- **Variables** : taux par 90 minutes et pourcentages ; ni identifiant, ni poste, ni championnat en entrée.
- **Redondances retirées** (Spearman > 0,8) : passes réussies /90 (ρ = 0,99 avec les passes), dribbles réussis /90,
  duels gagnés /90, dégagements /90 (ρ = 0,84 avec les interceptions).

| Variante | Variables | Usage |
|---|---|---|
| **`footperf`** (7) | passes /90, précision de passe (%), tirs /90, buts /90, passes décisives /90, dribbles tentés /90, fautes /90 | **modèle retenu**, champs présents dans `MatchPlayerStat` |
| `full` (13) | les 7 précédentes, plus passes clés, centres, duels, duels aériens, interceptions /90 et duels gagnés (%) | recherche et comparaison |

Les duels et interceptions Wyscout sont exclus de la variante FootPerf, comme en phase 7 : leur définition diffère
des saisies FootPerf (Wyscout compte notamment les duels neutres).

**Prétraitement**, ajusté sur la population d'apprentissage dans un `Pipeline` :
1. `log1p` sur les taux /90 : leurs distributions sont asymétriques (asymétrie de 0,7 à 2,1 pour les taux FootPerf, 31 à 35 % de zéros
   pour les buts et les passes décisives) ;
2. bornage aux quantiles 0,5 % et 99,5 % (valeurs aberrantes) ;
3. `StandardScaler`.

Aucune valeur manquante dans la base.

## 2. Comparaison des méthodes

**Grille** : 2 variantes × 4 périmètres (global, DF, MD, FW) × 3 algorithmes (KMeans, agglomératif Ward, mélange
gaussien diagonal) × k de 2 à 8, soit 168 configurations (199 s, 2 cœurs).

**Métriques** :
- silhouette, Davies-Bouldin, Calinski-Harabasz ;
- taille du plus petit cluster ;
- stabilité : ARI moyen entre la partition de référence et 15 réapprentissages sur des sous-échantillons de 80 %,
  avec affectation au centroïde le plus proche ;
- ARI avec le poste (périmètre global seulement).

**Règle fixée avant lecture des résultats**. Sont admissibles les configurations dont le plus petit cluster dépasse
5 %, la stabilité dépasse 0,60 et k vaut au moins 3. Parmi elles, on retient le meilleur rang moyen des quatre
métriques ; à égalité, le plus petit k. Le choix est ensuite vérifié par l'interprétation footballistique.

### Configurations retenues par la règle

| Variante | Périmètre | Algorithme | k | Silhouette | Davies-Bouldin | Calinski-Harabasz | Stabilité (ARI) | ARI avec le poste |
|---|---|---|---|---|---|---|---|---|
| footperf | global | KMeans | 3 | 0,285 | 1,55 | 535 | 0,958 | 0,298 |
| **footperf** | **DF** | **KMeans** | **3** | 0,175 | 1,68 | 139 | 0,846 | — |
| **footperf** | **MD** | **KMeans** | **3** | 0,226 | 1,64 | 166 | 0,853 | — |
| **footperf** | **FW** | **KMeans** | **3** | 0,193 | 1,67 | 86 | 0,890 | — |
| full | global | KMeans | 3 | 0,252 | 1,50 | 491 | 0,963 | 0,252 |
| full | DF | KMeans | 3 | 0,206 | 1,91 | 159 | 0,965 | — |
| full | MD | GMM | 3 | 0,154 | 1,83 | 132 | 0,628 | — |
| full | FW | KMeans | 3 | 0,171 | 1,84 | 79 | 0,894 | — |

### Constats

- **Clusters peu séparés.** Les silhouettes vont de 0,15 à 0,29 : les styles forment un continuum. Les profils sont
  des régions d'un nuage de points, pas des groupes naturellement distincts. C'est la principale limite.
- **KMeans est stable** : ARI de 0,85 à 0,96 pour k = 3. L'agglomératif Ward est instable (0,29 à 0,58) et le mélange
  gaussien se dégrade dès k ≥ 4.
- **k = 2 a toujours la meilleure silhouette** (0,23 à 0,32). Il est exclu par la règle k ≥ 3 : une opposition binaire
  (impliqué ou non, par exemple) n'apporte pas de profil exploitable. Au-delà de 3, la silhouette baisse et la
  stabilité chute (par exemple 0,74 pour DF avec k = 4).
- **Global ou par poste.** Le clustering global retrouve en partie le poste (ARI de 0,25 à 0,30) : il mélange une
  question de poste et une question de style. FootPerf connaissant le poste, le clustering **par poste** répond à la
  question utile (« quel type de défenseur ? »). Il est retenu.
- **Variante complète contre variante FootPerf.** Sur les mêmes joueurs, l'accord n'est que modéré (ARI de 0,33 pour
  DF, 0,34 pour MD et 0,57 pour FW). Les variables défensives (duels, interceptions, duels aériens) déplacent nettement
  les frontières. La variante FootPerf décrit donc surtout le style **offensif et de possession**.

**Modèle retenu** : variante `footperf`, un KMeans k = 3 par poste (`n_init = 10`, graine 42). Les clusters sont
numérotés par volume de passes croissant, ce qui rend la numérotation déterministe.

## 3. Profils identifiés

Les noms ont été attribués **après** lecture des moyennes. Chaque nom est protégé par un contrôle de son trait
distinctif (`NAME_CHECKS`) : l'entraînement échoue si les clusters changent. Les variables marquées * ne sont pas
utilisées par le modèle et servent seulement à l'interprétation.

### Défenseurs (598)

| Profil | n | Passes /90 | Précision | Tirs /90 | Passes déc. /90 | Dribbles /90 | Centres /90 * | Postes PlayeRank dominants |
|---|---|---|---|---|---|---|---|---|
| Défenseur sobre | 263 | 37,3 | 80,3 % | 0,32 | 0,02 | 0,64 | 1,4 | axiaux et latéraux mêlés |
| Latéral offensif | 132 | 44,8 | 78,4 % | 0,74 | 0,12 | 1,49 | 3,6 | couloirs gauche et droit (127 sur 132) |
| Défenseur relanceur | 203 | 53,7 | 88,5 % | 0,43 | 0,02 | 0,36 | 0,5 | défenseurs centraux (170 sur 203) |

Points distinctifs et limites :
- **Défenseur sobre** : faible volume de jeu dans tous les domaines. Ce profil peut refléter un rôle défensif
  strict, mais aussi le style de l'équipe (peu de possession). Ce n'est pas une faiblesse individuelle.
- **Latéral offensif** : contribution offensive maximale du poste (centres, passes décisives, dribbles).
- **Défenseur relanceur** : relance volumineuse et sûre (88,5 % de réussite), peu de prise de risque balle au pied.

### Milieux (584)

| Profil | n | Passes /90 | Précision | Tirs /90 | Buts /90 | Passes déc. /90 | Dribbles /90 | Interceptions /90 * | Postes dominants |
|---|---|---|---|---|---|---|---|---|---|
| Milieu excentré percuteur | 161 | 32,4 | 75,8 % | 1,58 | 0,12 | 0,12 | 2,39 | 3,3 | ailiers (84) et milieux axiaux (46) |
| Milieu de construction | 293 | 49,0 | 85,3 % | 0,85 | 0,05 | 0,05 | 0,97 | 5,0 | milieux axiaux (263 sur 293) |
| Milieu offensif décisif | 130 | 51,6 | 83,8 % | 1,94 | 0,23 | 0,21 | 1,83 | 3,2 | milieux axiaux (68), attaquants (60) |

Points distinctifs et limites :
- **Milieu excentré percuteur** : dribbles et centres, au prix d'une précision de passe plus faible.
- **Milieu de construction** : passes sûres et récupérations (le récupérateur relanceur classique).
- **Milieu offensif décisif** : buts, passes décisives et tirs les plus élevés du poste.
- Le « milieu » Wyscout inclut des joueurs de couloir : les profils reflètent aussi des sous-postes.

### Attaquants (305)

| Profil | n | Passes /90 | Précision | Tirs /90 | Buts /90 | Passes déc. /90 | Dribbles /90 | Duels aériens /90 * | Postes dominants |
|---|---|---|---|---|---|---|---|---|---|
| Avant-centre finisseur | 130 | 19,5 | 74,0 % | 2,53 | 0,44 | 0,08 | 1,26 | 8,3 | avant-centres (120 sur 130) |
| Attaquant de soutien | 100 | 27,0 | 75,5 % | 1,75 | 0,17 | 0,10 | 2,36 | 5,0 | avant-centres (45), ailiers (40) |
| Attaquant créateur | 75 | 37,1 | 79,9 % | 2,93 | 0,46 | 0,24 | 2,77 | 2,4 | avant-centres (30), ailiers (42) |

Points distinctifs et limites :
- **Avant-centre finisseur** : peu impliqué dans le jeu, mais efficace dans la surface et dans les airs.
- **Attaquant de soutien** : moins décisif statistiquement, actif en dribble. Ce profil peut correspondre à un rôle
  de pressing ou de couverture que les données de match ne mesurent pas.
- **Attaquant créateur** : complet (passes, passes décisives, tirs, buts) ; c'est le plus petit profil (75).

## 4. Attribution d'un profil (FootPerf)

`ml/profiling/assign.py` fournit `assign_profile(model, position, history)`.

- **Entrée** : `history` = matchs du joueur avec les champs de `MatchPlayerStat` (`minutes`, `goals`, `assists`,
  `shots`, `passes_attempted`, `passes_completed`, `dribbles_attempted`, `fouls`) ; `position` = code FootPerf.
- **Calcul** :
  - agrégation de la période : taux par 90 minutes, précision = passes réussies / tentées ;
  - prétraitement du poste ;
  - **centroïde KMeans le plus proche** (euclidien, `KMeans.predict`).
- **Équivalence vérifiée** : la voie FootPerf attribue exactement le cluster d'entraînement aux 1 487 profils réels,
  avec 0 divergence (testé sur 120 profils en continu, vérifié une fois sur les 1 487).
- **Distance** : elle n'est **pas** une probabilité. Elle est seulement située par rapport aux distances des joueurs
  d'apprentissage du poste (`distance_percentile`). Seuils dans l'espace normalisé :

| Poste | Seuil p95 | Seuil p99 |
|---|---|---|
| DF | 3,49 | 4,19 |
| MD | 3,12 | 3,80 |
| FW | 3,07 | 3,57 |

- Au-delà du p95, avertissement « profil peu marqué ». Au-delà du p99, statut `atypical`, avec le profil le plus
  proche donné à titre indicatif : 17 des 1 487 profils (1,1 %) sont dans ce cas.

| Cas | Statut |
|---|---|
| Gardien | `position_not_covered` |
| Poste absent ou inconnu | `position_unknown` |
| Champ requis absent ou non numérique | `incompatible_data` (champs listés, rien n'est inventé) |
| Moins de 900 minutes ou moins de 10 matchs joués | `insufficient_history` |
| Aucune passe tentée (précision incalculable) | `missing_values` |
| Match incohérent (minutes > 130, valeurs négatives, passes réussies > tentées) | ignoré, avec avertissement |
| Distance supérieure au p99 | `atypical` |

**Exemple** (profil Wyscout de test, milieu, 1 415 min, 18 matchs) : 52,2 passes /90, 84,5 % de précision, 0,64 tir
/90. Résultat : **Milieu de construction**, distance 1,62, 28ᵉ centile des distances d'apprentissage, statut `ok`.

**Artefact** : `ml/models/profiling_footperf.joblib` (16 Ko, non versionné comme les autres modèles, régénérable par
`ml.profiling.train`). Il contient les prétraitements, les KMeans et les noms des profils par poste, les seuils de
distance et la fiche `model_card_profiling.json` (ordre des variables, versions : Python 3.12.7, scikit-learn 1.10.0,
numpy 2.5.5, pandas 3.1.2, joblib 1.6.0).

**Phase 12** :
- installer ces versions dans le venv backend ;
- agréger les `MatchPlayerStat` d'une saison ou d'une période ;
- afficher le nom du profil avec la mention « style statistique, pas une évaluation » ;
- respecter le RBAC existant : ce sont des statistiques de performance, sans donnée médicale.

## 5. Limites scientifiques

- **Séparation faible** (silhouette < 0,3) : les frontières entre profils sont arbitraires dans un continuum. Un
  joueur proche d'une frontière peut changer de profil d'une saison à l'autre.
- **Variante FootPerf sans dimension défensive.** Elle ne mesure ni duels, ni interceptions, ni duels aériens, et
  son accord avec la variante complète est modéré (ARI de 0,33 à 0,57).
- **Effets d'équipe** : les taux par 90 minutes dépendent du style collectif (possession, niveau de l'adversaire).
  Un profil mêle style individuel et contexte d'équipe.
- **Population** : élite masculine européenne, une seule saison. Les niveaux absolus d'un effectif FootPerf
  (amateur, jeune, féminin) peuvent tomber hors des profils appris ; c'est la raison du statut `atypical`.
- **Statistiques saisies à la main** dans FootPerf : les définitions des passes tentées et des dribbles peuvent
  différer de celles des événements Wyscout.
- **Postes** : `role` Wyscout n'a que 3 catégories. Les sous-postes (rôle PlayeRank modal) ne servent qu'à décrire
  les profils.
- **Noms** : ils résument des moyennes, et chaque joueur d'un profil ne présente pas tous les traits du nom.
- **Gardiens non couverts.**
