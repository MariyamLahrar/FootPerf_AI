# ML 4 : détection d'écarts inhabituels de fatigue et de récupération (phase 11)

- **Code** : `ml/fatigue/` (`features.py`, `evaluate.py`, `figures.py`, `detect.py`).
- **Notebook exécuté** : `ml/notebooks/05_detection_fatigue.ipynb`.
- **Résultats** : `ml/reports/fatigue/`.
- **Figures** : `docs/ml/figures/fatigue_*.png`.
- **Tests** : `ml/tests/test_fatigue.py`.

> Une alerte signale un **écart statistique aux habitudes du joueur**, pas un état de fatigue physiologique.
> Elle ne pose aucun diagnostic, ne donne aucune probabilité de blessure et ne prend aucune décision de retour au jeu.

## 1. Données et variables

SoccerMon (CC BY 4.0, Midoglu et al. 2024) : 50 joueuses élites, questionnaires quotidiens et sRPE 2020-2021,
préparés en phase 6 sans nouveau téléchargement. Après la règle d'historique minimal, il reste 15 780 jours complets :

| Jeu | Jours | Joueuses |
|---|---|---|
| Apprentissage (2020) | 6 688 | 36 |
| Test (2021) | 9 092 | 48 |
| dont joueuses absentes de 2020 | 1 387 | 13 |

**Variables d'entrée, toutes relatives à la référence de la joueuse elle-même et calculées sur le passé seulement :**
- **récupération** (variables présentes à la fois dans SoccerMon et dans `WellnessEntry`) : fatigue, humeur, durée et
  qualité du sommeil, douleurs musculaires, stress. Chaque variable donne un écart robuste
  `z = (x − médiane) / max(1,4826 × MAD, plancher)`, calculé sur les 28 jours précédents avec au moins 7 réponses
  (la règle du z-score de bien-être FootPerf) ;
- **charge** :
  - écart du log de la sRPE de la veille aux jours d'entraînement des 28 jours précédents (au moins 5) ;
  - ACWR et monotonie arrêtés à la veille, avec les règles du backend (`training_load`), reprises par
    `ml/injury/vigilance.load_indicators`.

**Choix justifiés**

- **Fenêtre de 28 jours** : elle reprend le z-score de bien-être et la charge chronique de FootPerf (environ quatre
  microcycles). La sensibilité à cette fenêtre est mesurée au §3.
- **Plancher de 0,5 unité** (demi-cran, demi-heure de sommeil, 0,1 en log de charge). Sur les échelles 1-5, la MAD
  des 28 derniers jours est nulle dans **74 à 83 % des fenêtres** (réponses très répétitives) : sans plancher, le
  z-score est indéfini. Avec le plancher, un écart d'un cran chez une joueuse constante vaut |z| = 2.
- **Ordre de la charge et du questionnaire** : le questionnaire SoccerMon est rempli le matin, donc la charge du
  jour n'est jamais une entrée.
- **Sens des échelles** : il n'est pas documenté pour SoccerMon. Les écarts restent signés, mais aucun sens n'est
  supposé, et les détecteurs regardent les deux queues de la distribution.
- **Variables de contrôle, jamais utilisées en entrée** :
  - `readiness` (0 = pas prête, 10 = au mieux), seule échelle SoccerMon au sens documenté ;
  - les déclarations de douleur du même jour.

  Elles n'ont pas d'équivalent FootPerf.

## 2. Détecteurs comparés et validation

| Détecteur | Principe |
|---|---|
| **Z robuste (norme)** | norme euclidienne des 7 écarts individuels (additionne les écarts simultanés, comme le score de bien-être additionne les items) |
| Z robuste (max \|z\|) | plus grand écart individuel |
| Isolation Forest | 200 arbres, `max_samples = 256`, sur les 9 variables (écarts, log ACWR, monotonie) |
| LOF (novelty) | `n_neighbors = 35`, standardisation dans le pipeline |
| One-Class SVM | noyau RBF, `nu = 0,05` (ajustement en 1 à 2 s : coût raisonnable) |

**Protocole de validation**

- Séparation temporelle : apprentissage sur 2020, test sur 2021.
- Contrôle sur 13 joueuses absentes de l'apprentissage.
- Le seuil de chaque détecteur est le quantile de ses scores 2020 qui donne 5 % d'alertes ; aucune donnée de 2021
  n'est utilisée pour l'ajuster.
- **Sans label de fatigue anormale**, aucune accuracy n'est calculée. On mesure :
  - le taux d'alertes ;
  - la stabilité : 5 réapprentissages sur 80 % des joueuses, avec des graines différentes ;
  - l'accord entre détecteurs ;
  - la persistance ;
  - l'explicabilité ;
  - la cohérence avec les variables de contrôle ;
  - la sensibilité aux paramètres.

### Résultats sur le test 2021

| Mesure | Z robuste (norme) | Z robuste (max) | Isolation Forest | LOF | One-Class SVM |
|---|---|---|---|---|---|
| Taux d'alertes, joueuses vues / jamais vues | 4,9 % / 5,8 % | 2,9 % / 3,0 % | 4,8 % / 6,5 % | 6,3 % / 7,6 % | 6,1 % / 8,3 % |
| Taux maximal d'une joueuse | 14 % | 10 % | 20 % | 23 % | 31 % |
| Stabilité (Jaccard moyen, minimum) | **0,98** (0,96) | 1,00 (1,00) | 0,78 (0,77) | 0,70 (0,63) | 0,90 (0,88) |
| Alerte au questionnaire suivant | 14 % | 8 % | 23 % | 21 % | 26 % |
| Readiness z moyen, jours d'alerte / sans alerte | **−1,25** / −0,17 | −0,99 / −0,20 | −1,06 / −0,18 | −0,45 / −0,20 | −0,76 / −0,18 |
| Readiness très basse (z ≤ −2), jours d'alerte / sans alerte | **36 %** / 14 % | 32 % / 15 % | 33 % / 15 % | 20 % / 15 % | 27 % / 15 % |
| Jours de douleur déclarée avec alerte (2020-2021, 109 jours) | 7 (6,4 %) | 4 (3,7 %) | 7 (6,4 %) | 7 (6,4 %) | 7 (6,4 %) |
| Alertes avec au moins un facteur \|z\| ≥ 2 | 100 % | 100 % | 99,8 % | 75,9 % | 99,1 % |

### Constats

- **Accord modéré entre détecteurs** (Jaccard de 0,11 à 0,53) : chaque méthode définit « l'inhabituel » à sa façon.
  Le plus fort accord relie Isolation Forest et One-Class SVM (0,53) ; la norme z s'accorde à 0,47 avec Isolation
  Forest et à 0,43 avec One-Class SVM.
- **Le max |z| est déséquilibré** : 90 % de ses alertes viennent de la durée de sommeil et de la charge, seules
  variables continues. Les échelles 1-5 évoluent par crans et produisent rarement un écart extrême isolé. La norme
  répartit les facteurs dominants : sommeil 29 %, qualité du sommeil 18 %, charge 18 %, fatigue 15 %, humeur 10 %.
- **Les modèles globaux sont moins personnalisés.** Isolation Forest, LOF et One-Class SVM utilisent l'ACWR et la
  monotonie sans référence individuelle. Ils concentrent les alertes sur certaines joueuses (jusqu'à 31 % de leurs
  jours) et alertent davantage chez les joueuses jamais vues.
- **Cohérence avec la readiness, sans en faire une validation.** Les jours d'alerte, la readiness déclarée est
  nettement plus basse (z moyen de −1,25 contre −0,17), alors qu'elle n'est pas une entrée. Les écarts détectés
  vont donc dans le sens d'un moins bon état déclaré.
- **Aucun lien avec les douleurs déclarées** : 6,4 % des 109 jours de douleur ont une alerte, pour un taux de base
  d'environ 5 %. Ce résultat est négatif et documenté.
- **Faible persistance** (14 %) : les alertes sont surtout des écarts ponctuels d'un jour.

## 3. Sensibilité (détecteur retenu)

| Variation | Taux test | Jaccard avec le réglage par défaut |
|---|---|---|
| Fenêtre de 14 jours, 5 réponses minimum | 5,6 % | 0,46 |
| Fenêtre de 42 jours, 7 réponses minimum | 5,2 % | 0,63 |
| Fenêtre de 28 jours, 14 réponses minimum | 5,1 % | 0,96 |
| Taux cible 2,5 % / 10 % | 2,8 % / 9,4 % | alertes emboîtées (seuils croissants) |

- **Ce qui est robuste** : le taux d'alertes, et donc la charge de travail du staff.
- **Ce qui ne l'est pas** : les jours alertés dépendent de la longueur de la référence (Jaccard 0,46 à 14 jours).
  28 jours reste le choix de FootPerf, et toute modification de cette fenêtre doit être documentée.
- **Hyperparamètres des autres détecteurs** : Jaccard de 0,64 à 0,78 pour LOF et Isolation Forest, de 0,82 à 0,87
  pour One-Class SVM.

## 4. Approche retenue

**Norme des écarts individuels robustes**, avec deux seuils calculés sur 2020 :
- **écart inhabituel** : ≥ 5,07 (p95) ;
- **écart marqué** : ≥ 6,66 (p99).

Facteur contributif : |z| ≥ 2. Configuration : `ml/reports/fatigue/detector_config.json`, dont un test vérifie la
concordance avec le code.

**Raisons du choix**
1. Stabilité la plus élevée parmi les détecteurs non triviaux (0,98).
2. Taux d'alertes proche de la cible chez les joueuses jamais vues.
3. Meilleure cohérence avec la readiness.
4. Alertes toujours expliquées par des facteurs nommés et chiffrés.
5. **Rien d'appris sur les échelles SoccerMon n'est transféré** : seuls les seuils, sans unité, sont repris.

**Modèles non sauvegardés.** Isolation Forest et One-Class SVM sont proches en cohérence, mais moins stables, non
personnalisés et peu explicables : leur sauvegarde n'est pas justifiée. Le détecteur retenu n'a pas de paramètre
appris hormis ses seuils.

## 5. Compatibilité FootPerf : `detect_fatigue_anomaly(sessions, wellness, as_of, scale="footperf")`

### Entrées

| Entrée FootPerf | Modèle SQLAlchemy | Usage |
|---|---|---|
| `date`, `rpe`, `minutes` | `TrainingAttendance.rpe` / `PlayerRpeReport.rpe`, `minutes` (sinon `TrainingSession.duration_min`) | sRPE = RPE × minutes, comme `training_load` |
| `entry_date`, `sleep_hours`, `sleep_quality`, `fatigue`, `stress`, `mood`, `soreness` | `WellnessEntry` | écarts individuels ; `motivation` est ignorée (absente de SoccerMon) |

### Fonctions réutilisées de la phase 9

- `load_indicators` et `acwr_zone` (règles identiques au backend) ;
- `wellness_score` (5 à 25) ;
- `MONOTONY_HIGH`.

### Équivalence avec le pipeline

La fonction reproduit le score du pipeline d'évaluation sur 400 journées SoccerMon réelles (0 divergence), dont 60
sont vérifiées par les tests.

### Échelles

| Valeur de `scale` | Comportement |
|---|---|
| `footperf` | Sens documenté dans `app/services/wellness.py` : chaque facteur est qualifié de défavorable ou favorable. Si tous les facteurs contributifs sont favorables, le niveau devient `ecart_favorable` (pas une alerte). |
| `unknown` | Écarts signalés sans interprétation de leur sens (cas de SoccerMon). |

Plus de 20 % de questionnaires hors des bornes FootPerf donnent le statut `incompatible_scale`. Les bornes ne
suffisent pas à détecter une échelle de même plage mais de sens inverse : l'appelant doit déclarer `scale`.

### Cas particuliers

| Cas | Comportement |
|---|---|
| Historique insuffisant (moins de 4 variables avec 7 réponses sur 28 jours) | `insufficient_history` |
| Pas de questionnaire le jour demandé | `no_wellness_today` (contexte de charge fourni quand même) |
| Valeur manquante | variable écartée et listée dans `missing`, avertissement sur la comparabilité |
| Valeur aberrante ou séance incohérente (RPE hors 0-10, minutes hors 0-300) | ignorée et listée dans `invalid_inputs` ; références médiane/MAD robustes ; z borné à ±6 |
| Pas de séance la veille | écart de charge nul ; plus de 7 jours sans séance : avertissement, l'absence n'est pas traitée comme une anomalie |
| Données postérieures à `as_of` | exclues et comptées ; les séances du jour aussi (questionnaire du matin) |
| Plusieurs questionnaires le même jour | le dernier est utilisé, avec un avertissement |

### Sortie

- `status`, `level` (`habituel`, `ecart_inhabituel`, `ecart_marque` ou `ecart_favorable`), `score` (norme, **pas
  une probabilité**) et `thresholds` ;
- `factors` : pour chaque variable, valeur, médiane de référence, z, part de la contribution, sens et phrase
  explicative ;
- `load_context` : ACWR, zone, monotonie ;
- `wellness_score` ;
- `probability: None`, `medical: False` et l'avertissement.

**Exemple** (notebook 05). Historique stable de 28 jours, puis un jour avec 5 h de sommeil, qualité 2/5, fatigue 5/5
et douleurs 4/5. Résultat : `ecart_marque`, score 9,09, score de bien-être 13. Facteurs :
- durée de sommeil plus basse que d'habitude (z = −6,0, défavorable) ;
- qualité du sommeil plus basse (z = −4,0) ;
- douleurs plus élevées (z = +4,0) ;
- fatigue plus élevée (z = +3,4).

Sur une journée SoccerMon réelle (joueuse jamais vue, `scale="unknown"`), le score vaut 8,07, porté par les
douleurs (z = −6), la qualité du sommeil (−4), la durée du sommeil (−3) et la fatigue (−2). La readiness de contrôle
était basse (z = −1,35).

**Phase 12** :
- appeler la fonction depuis le service de bien-être, sur les données du joueur jusqu'à la date demandée ;
- afficher les facteurs et l'avertissement, sans aucune décision automatique ;
- respecter le RBAC existant.

## 6. Limites scientifiques

- **Pas de vérité terrain** : la cohérence avec la readiness est indirecte (même questionnaire, même joueuse) et ne
  valide pas une fatigue physiologique. Aucun lien n'a été observé avec les douleurs déclarées.
- **Seuils et population** : les seuils p95 et p99 viennent d'une population féminine élite norvégienne
  (2020-2021). Le taux d'alertes d'un effectif FootPerf, dont la régularité de réponse diffère, peut s'écarter de 5 %
  et doit être suivi.
- **Plancher et échelles discrètes** : ils rendent les scores discrets ; un cran d'écart chez une joueuse constante
  pèse lourd.
- **Fenêtre de référence** : les jours alertés en dépendent (§3).
- **Référence contaminée** : une période anormale prolongée finit par faire partie de la référence et n'est alors
  plus signalée (fenêtre glissante).
- **Jours sans séance** : ils sont comptés à charge nulle ; un oubli de saisie est indiscernable d'un repos.
- **Aucune mesure physiologique** (fréquence cardiaque, HRV, GPS) : la fatigue est seulement déclarée.
