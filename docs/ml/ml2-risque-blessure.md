# ML 2 : estimation exploratoire du risque de blessure (phase 9)

> **Prototype sans valeur médicale.** Il ne pose aucun diagnostic, ne donne aucune probabilité clinique, ne prend
> aucune décision médicale automatique et ne fait aucune recommandation de retour au jeu.

Code : `ml/injury/` (`tackle.py`, `soccermon_pain.py`, `vigilance.py`). Notebook exécuté :
`ml/notebooks/03_risque_blessure_exploratoire.ipynb`. Résultats : `ml/reports/injury/`. Figures :
`docs/ml/figures/injury_*.png`. Tests : `ml/tests/test_injury.py`.

## Conclusion

**Les données publiques ne permettent pas de construire un modèle prédictif fiable du risque de blessure.**

- Sur TACKLE (9 épisodes), aucun modèle ne se distingue du hasard. Le test de permutation donne p = 0,71 pour la
  régression logistique et p = 0,17 pour la forêt aléatoire.
- **Aucun modèle n'est sauvegardé.**
- Pour FootPerf, la phase 9 fournit à la place des **indicateurs de vigilance** charge / récupération, distincts
  d'une prédiction médicale.

## 1. Cible et horizon (TACKLE)

- **Données** : TACKLE (A.Z. Picerno, 11 joueurs professionnels, 23 séances, CC BY 4.0), préparé en phase 6.
- **Label publié** : `1` si le joueur est incapable de participer pleinement à la séance, ou le lendemain.
- **Cible** : `target` = **début d'un épisode** à la séance t, c'est-à-dire une première séance labellisée 1. Les
  séances suivantes d'un même épisode sont retirées : le joueur y est déjà blessé.
- **Horizon** : la séance suivante. TACKLE ne fournit qu'un numéro de séance (1 à 23), pas de date : aucun horizon
  calendaire (7 jours, 28 jours) n'est possible.
- **Base à risque** : 208 séances, 9 débuts d'épisode, 11 joueurs, dont 8 avec un épisode. Prévalence : 4,3 %.

## 2. Prévention de la fuite

- **Entrées** : uniquement des informations connues après la séance t−1.
- **Mesures de la séance t exclues** : distances, sprints, ACWR fourni, capteur manquant. Selon le README, le label
  peut traduire une participation incomplète à cette séance ; ces mesures en sont alors une conséquence. Un test
  vérifie que modifier la séance t ne change pas ses variables.
- **ACWR** : les valeurs supérieures à 2 surviennent **toutes** pendant ou après un épisode (13 valeurs, jusqu'à
  7,26, pendant la reprise). Avant un début d'épisode, l'ACWR reste entre 0,78 et 1,28 (figure
  `injury_tackle_acwr_episodes.png`). Il s'agit d'une causalité inverse : seul l'ACWR de t−1 est utilisé.
  - Analyse de sensibilité : retirer les 3 séances qui suivent chaque épisode ne change pas la conclusion
    (PR-AUC de la régression logistique : 0,038).
- **Épisodes et joueurs** : ceux d'un même joueur ne sont jamais répartis entre apprentissage et test, grâce au
  découpage leave-one-player-out (testé). Aucun SMOTE ni rééchantillonnage synthétique.

## 3. Variables

| Variable | Définition | Unité |
|---|---|---|
| `acwr_prev` | ACWR fourni par TACKLE à la séance t−1 (moyennes glissantes 7 j / 28 j, charge non précisée) | ratio |
| `distance_prev3` | distance totale moyenne des 3 séances précédentes | m |
| `high_speed_prev3` | distance à 13–18 km/h, moyenne des 3 séances précédentes | m |
| `sprints_prev3` | sprints de plus de 21 km/h, moyenne des 3 séances précédentes | nombre |
| `past_noncontact_injuries`, `past_contact_injuries` | antécédents déclarés au questionnaire initial, connus avant | nombre |

Variables indisponibles dans TACKLE, donc non utilisées (rien n'est fabriqué) :
- **RPE et sRPE** : absents ;
- **monotonie** : elle exige des charges quotidiennes datées ;
- **récupération** (sommeil, bien-être) : absente ;
- **accélérations et vitesse maximale** : annoncées par le README, mais absentes du fichier.

Les antécédents sont constants par joueur, ce qui crée un risque de mémoriser le joueur ; le découpage
leave-one-player-out l'évite. Valeurs manquantes : 6,2 % pour les moyennes de charge (capteur absent), imputées par la
médiane dans le pipeline de chaque pli.

## 4. Modèles et validation

- **Modèles** :
  - `DummyClassifier(prior)` ;
  - régression logistique régularisée (`alpha = 10`, soit C = 0,1, `class_weight="balanced"`) ;
  - forêt aléatoire peu profonde (100 arbres, profondeur 3, feuilles de 5 lignes au moins, `balanced_subsample`) ;
  - règle de référence sans apprentissage : ACWR(t−1) > 1,3.
- **Validation principale** : leave-one-player-out (11 plis : 3 plis sans positif, 7 avec 1 positif, 1 avec 2).
  Les scores hors échantillon sont regroupés pour calculer les métriques sur les 9 positifs. Seuil 0,5 pour les
  métriques à seuil.
- **Contrôle chronologique** : apprentissage sur les séances 1 à 12 (103 lignes, 6 positifs), test sur les séances
  13 à 23 (105 lignes, **3 positifs**).
- **Test de permutation** des étiquettes : 200 tirages pour la régression logistique, 100 pour la forêt. Il situe la
  PR-AUC par rapport au hasard.

## 5. Résultats réels

### Leave-one-player-out (208 séances, 9 positifs)

| Modèle | PR-AUC | ROC-AUC | Précision | Rappel | F1 | Balanced acc. | VP / FP / FN / VN |
|---|---|---|---|---|---|---|---|
| Hasard (prévalence) | 0,043 | 0,50 | — | — | — | — | — |
| Dummy (prior) | 0,033 | 0,28 * | 0 | 0 | 0 | 0,500 | 0 / 0 / 9 / 199 |
| Régression logistique | 0,040 | 0,38 | 0,024 | 0,111 | 0,039 | 0,453 | 1 / 41 / 8 / 158 |
| Forêt aléatoire (profondeur 3) | 0,078 | 0,44 | 0 | 0 | 0 | 0,497 | 0 / 1 / 9 / 198 |
| Règle ACWR(t−1) > 1,3 | 0,069 | 0,61 | 0 | 0 | 0 | 0,457 | 0 / 17 / 9 / 182 |

\* Le dummy prédit une constante par pli, mais cette constante varie d'un pli à l'autre (la prévalence change selon
le joueur exclu). Son ROC-AUC regroupé s'écarte donc de 0,5 : c'est un artefact.

**Test de permutation** :
- régression logistique : PR-AUC observée 0,040, médiane nulle 0,050, p = 0,71 ;
- forêt aléatoire : PR-AUC observée 0,078, médiane nulle 0,046, 95ᵉ centile nul 0,101, p = 0,17.

### Contrôle chronologique (test : 105 séances, 3 positifs)

| Modèle | PR-AUC | ROC-AUC | Rappel | Balanced acc. |
|---|---|---|---|---|
| Dummy | 0,029 | 0,50 | 0 | 0,500 |
| Régression logistique | 0,047 | 0,47 | 1 / 3 | 0,525 |
| Forêt aléatoire | 0,057 | 0,44 | 0 | 0,500 |
| Règle ACWR(t−1) > 1,3 | 0,075 | 0,70 | 0 | 0,451 |

Avec 3 positifs, chaque métrique repose sur une poignée de cas. Le ROC-AUC de 0,70 de la règle ACWR correspond
à un classement de 3 séances, sans signification statistique.

**Interprétation** :
- Aucun modèle n'est meilleur que la baseline ou que le hasard de façon défendable.
- Les écarts observés sont compatibles avec le bruit (permutation).
- Les probabilités ne sont pas calibrables avec 9 événements et ne doivent jamais être présentées comme des
  probabilités de blessure.

## 6. Analyse complémentaire SoccerMon (douleurs déclarées)

- **Données** : douleurs **auto-déclarées**, sans diagnostic ; joueuses norvégiennes ; analysées **séparément** (aucune
  fusion avec TACKLE).
- **Méthode** :
  - 95 débuts d'épisode de douleur, 14 joueuses ;
  - comparaison des valeurs connues avant le jour D (ACWR et monotonie jusqu'à la veille, questionnaire de la veille
    en z-score individuel) aux jours de référence de la même joueuse, hors fenêtre de ±14 jours autour de tout
    épisode ;
  - intervalle de confiance bootstrap regroupé par joueuse (2 000 tirages).
- **Résultat** : aucun intervalle à 95 % n'exclut 0.

| Variable | Épisodes | Différence intra-joueuse | IC 95 % |
|---|---|---|---|
| ACWR (veille) | 80 | −0,04 | [−0,17 ; 0,07] |
| Monotonie (7 j) | 85 | −0,05 | [−0,27 ; 0,01] |
| Fatigue, z-score veille | 72 | +0,27 | [−0,20 ; 0,53] |
| Courbatures, z-score veille | 65 | +0,16 | [−0,11 ; 0,62] |

Le sens des échelles SoccerMon n'est pas documenté (phase 6) : les signes sont décrits, pas interprétés.

## 7. Compatibilité FootPerf : indicateurs de vigilance

Le prototype TACKLE n'est pas transposable à FootPerf, pour trois raisons :
- **Variables** : FootPerf (`TrainingAttendance`) stocke `distance_km`, `sprints`, `max_speed_kmh`, `rpe` et `minutes`,
  mais ni zones de vitesse, ni frappes, ni TII.
- **ACWR** : celui de TACKLE porte sur une charge non précisée, alors que celui de FootPerf est calculé sur le sRPE.
- **Validation** : le modèle n'est pas validé.

`ml/injury/vigilance.py` fournit donc `assess_load_vigilance(sessions, wellness, as_of)` pour la phase 12 :

- **Règles** : ce sont **exactement celles du backend** (`training_load.py`, `wellness.py`).
  - Un test compare la charge aiguë, la charge chronique, l'ACWR, la monotonie et les zones à
    `training_load.load_summary` sur 30 historiques aléatoires.
  - Indicateurs : ACWR sRPE et ses zones (vigilance de 1,3 à 1,5, attention au-delà de 1,5), monotonie > 2,
    bien-être (score de 5 à 25, z ≤ −1 sur 28 jours, avec au moins 7 réponses), fatigue ou douleurs ≥ 4/5,
    sommeil < 6 h ou qualité ≤ 2.
- **Sortie** : `status`, `level`, `indicators`, `flags`, `missing`, `invalid_inputs`, `ignored_fields`, `warnings`, et
  `model = {"status": "not_validated", "probability": null}`.
  - Niveau `attention` : un drapeau « attention » ou au moins deux drapeaux « vigilance ».
  - Niveau `vigilance` : un drapeau.
  - Sinon : `normal`.

| Cas | Comportement |
|---|---|
| Aucune donnée | `status = "no_data"`, `level = null` |
| Moins de 3 séances chargées sur 28 jours | `insufficient_history`, ACWR listé dans `missing` |
| Historique de moins de 3 semaines | avertissement « ACWR peu fiable » |
| Pas de questionnaire du jour, ou moins de 7 réponses antérieures | indicateur listé dans `missing` |
| RPE, minutes ou échelles hors bornes, date invalide | entrée ignorée et listée dans `invalid_inputs` |
| Champs inconnus de FootPerf (`tii`, `kicks_total`…) | ignorés, listés dans `ignored_fields` |
| Données postérieures à `as_of` | ignorées |
| Modèle de risque | jamais appliqué : `not_validated`, aucune probabilité |

- **Antécédents de blessure** : la fonction ne les utilise pas. Ce sont des données médicales confidentielles,
  réservées au profil MEDICAL, et leur valeur prédictive n'est pas démontrée.
- **Phase 12** : à l'intégration, ces indicateurs devront respecter les capacités existantes (`VIEW_LOAD`,
  `VIEW_WELLNESS`), avec le texte « indicateurs de suivi, sans valeur médicale ».

## 8. Limites scientifiques

- **9 épisodes**, 11 joueurs, une seule équipe, 23 séances : aucune validation indépendante défendable, une variance
  des métriques énorme et une calibration impossible.
- **Label TACKLE** : « participation incomplète », ce qui n'est pas un diagnostic. Le type de blessure (contact ou
  non) n'est pas lié aux épisodes.
- **Pas de dates** : aucun horizon calendaire. L'ACWR est fourni sans définition de la charge et ne peut pas être
  recalculé.
- **Causalité inverse** démontrée pour l'ACWR extrême.
- **Antécédents** : déclaratifs (le README hésite entre 1 et 5 ans) et constants par joueur.
- **SoccerMon** : douleurs auto-déclarées, population féminine différente, sens des échelles non documenté.
- **Indicateurs de vigilance** : ils reposent sur des seuils de la littérature (Gabbett 2016, Foster 1998) dont la
  valeur prédictive individuelle est débattue. Ce sont des repères de suivi, pas des prédicteurs.
- **Vers un vrai modèle** : il faudrait des blessures **diagnostiquées** du club, en nombre suffisant (plusieurs
  dizaines d'événements au moins), avec des données de charge datées.
