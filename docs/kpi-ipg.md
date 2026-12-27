# KPI, sept dimensions et IPG (étape 7)

Moteur : `backend/app/services/ipg.py` (fonctions pures, testées par `backend/tests/test_kpi_ipg.py`).
Agrégation des données PostgreSQL : `backend/app/services/player_space.py` (`_dimensions`,
`player_ipg`, `ipg_ranking`, `ipg_history`). Référentiels agrégés :
`backend/app/services/references/ipg_references.json`, produit par
`scripts/datasets/export_ipg_references.py` (seuls des quantiles agrégés sont versionnés, aucune
donnée brute de dataset).

> **Statut.** Le cahier des charges ne fournit ni les pondérations ni les seuils chiffrés : les
> pondérations ci-dessous sont **provisoires** et les seuils marqués *expérimental* doivent être
> validés par le staff. L'IPG est un indicateur d'aide à l'analyse, sans valeur médicale.

## 1. Principes

- Chaque KPI est calculé sur la **période** demandée (45 jours par défaut) à partir des données
  réelles : statistiques de match, présences et GPS d'entraînement, sRPE, questionnaires de
  bien-être, absences.
- Chaque KPI est ramené sur **0–100** par l'une de quatre méthodes :

| Méthode | Règle | Usage |
|---|---|---|
| `reference` | Centile interpolé linéairement entre les quantiles p10/p25/p50/p75/p90 d'un référentiel public **du même poste** ; au-delà, la pente voisine est prolongée puis bornée à 0–100 ; sur un plateau, rang moyen | Technique, vitesse max |
| `team` | Centile dans l'effectif : (inférieurs + égaux/2) / n × 100 ; exige ≥ 5 joueurs de champ comparables | Distance, sprints |
| `absolute` | Pourcentage déjà borné à 0–100 | Taux (duels, présence…) |
| `zone` | Score 100 dans la zone recommandée, décroissance linéaire jusqu'à 0 | ACWR, monotonie |

- **Aucune donnée inventée.** Un KPI sans volume minimal n'a pas de score. Une dimension n'est
  évaluée que si au moins la moitié (arrondie au supérieur) de ses KPI ont un score. Sinon elle
  est « Non évaluée » (score `null`, jamais 0).
- **Pas de mélange de populations.** Un référentiel n'est utilisé que si la définition et l'unité
  du KPI sont identiques à celles de FootPerf. Les KPI dont la définition diffère sont exclus du
  référentiel (§3).
- Valeurs non finies (NaN, infini) ou divisions par zéro : KPI non noté. Valeurs aberrantes :
  bornées à 0–100 après interpolation.

## 2. Les sept dimensions et leurs KPI

Rôles : **GK** gardien ; **DF** = CB, LB, RB ; **MD** = DM, CM, AM ; **FW** = LW, RW, ST.

| # | Dimension | KPI (unité) | Formule | Méthode / source | Volume minimal |
|---|---|---|---|---|---|
| 1 | Technique (joueurs de champ) | Précision de passe (%) | passes réussies / tentées × 100 | `reference` Wyscout par rôle — *expérimental* | ≥ 30 passes |
| | | Passes /90 | passes tentées × 90 / minutes | idem | ≥ 180 min |
| | | Dribbles /90 | dribbles tentés × 90 / minutes | idem (Wyscout *take-ons*) | ≥ 180 min |
| | | Tirs /90 | tirs × 90 / minutes | idem | ≥ 180 min |
| 2 | Tactique | Duels gagnés (%) | duels gagnés / duels × 100 | `absolute` | ≥ 15 duels |
| | | Part du temps de jeu (%) | minutes / (matchs joués par l'équipe × 90) × 100 | `absolute` | ≥ 1 match d'équipe |
| 3 | Physique (joueurs de champ) | Vitesse max (km/h) | max des séances | `reference` SkillCorner PSV-99 par poste — *expérimental* | ≥ 1 mesure |
| | | Distance moyenne (km/séance) | moyenne des séances présentes | `team` | ≥ 3 séances, ≥ 5 pairs |
| | | Sprints moyens (/séance) | idem | `team` | ≥ 3 séances, ≥ 5 pairs |
| 4 | Charge physiologique | ACWR | charge 7 j / (charge 28 j / 4), sRPE = RPE × durée | `zone` 0,8–1,3 → 100 ; 0 à ≤ 0,4 et ≥ 2,0 (Gabbett 2016) — *expérimental* | ≥ 3 séances / 28 j |
| | | Monotonie | moyenne / écart-type des charges quotidiennes sur 7 j | `zone` ≤ 1,5 → 100 ; 0 à ≥ 2,5 (Foster 1998) — *expérimental* | charge 7 j > 0 |
| 5 | Bien-être et état mental | Score de bien-être (/25) | (moyenne − 5) / 20 × 100 (5 items notés de 1 à 5) | `absolute` | ≥ 3 questionnaires |
| 6 | État médical et disponibilité | Disponibilité (%) | jours sans absence / jours de la période × 100, **tous motifs confondus** | `absolute` | activité sur la période |
| 7 | Discipline | Présence (%) | présent / convoqué × 100 | `absolute` | ≥ 3 séances |
| | | Ponctualité (%) | à l'heure / présent × 100 | `absolute` | ≥ 3 séances |
| | | Matchs sans carton (%) | matchs sans carton / matchs × 100 | `absolute` | ≥ 2 matchs |

Gardiens : les dimensions Technique et Physique ne sont pas évaluées. Aucun référentiel public
compatible n'existe pour leurs actions spécifiques, et les KPI de joueurs de champ ne
s'appliquent pas aux gardiens.

## 3. Référentiels (`ipg_references.json`)

| Source | Population | Licence | Utilisation |
|---|---|---|---|
| Wyscout / PlayeRank (Pappalardo et al., 2019) | Hommes, 5 grands championnats 2017/18, joueurs ≥ 900 min : DF 598, MD 584, FW 305 | CC BY 4.0 | Technique |
| SkillCorner Open Data | Hommes, A-League 2024/25, lignes joueur × poste ≥ 3 matchs (46 à 59 lignes par groupe) | MIT | Vitesse max (PSV-99) |

Quantiles p10 / p25 / p50 / p75 / p90 :

| KPI | DF | MD | FW |
|---|---|---|---|
| Précision de passe (%) | 74,4 / 78,7 / 83,1 / 87,0 / 90,4 | 74,0 / 78,6 / 83,1 / 86,8 / 89,4 | 69,6 / 72,7 / 76,0 / 80,0 / 82,2 |
| Passes /90 | 32,3 / 36,3 / 42,2 / 50,3 / 62,1 | 29,4 / 34,9 / 42,9 / 52,4 / 63,6 | 16,2 / 19,0 / 24,1 / 31,0 / 40,7 |
| Dribbles /90 | 0,09 / 0,23 / 0,52 / 1,02 / 1,61 | 0,46 / 0,79 / 1,31 / 2,13 / 2,91 | 0,70 / 1,12 / 1,78 / 2,56 / 3,61 |
| Tirs /90 | 0,14 / 0,24 / 0,40 / 0,59 / 0,81 | 0,49 / 0,77 / 1,16 / 1,75 / 2,22 | 1,41 / 1,87 / 2,33 / 2,78 / 3,24 |

Vitesse max PSV-99 (km/h, p10 → p90) :

| Groupe SkillCorner | Postes FootPerf | Quantiles |
|---|---|---|
| Central Defender | CB | 26,9 / 27,5 / 28,1 / 28,8 / 29,3 |
| Full Back | LB, RB | 27,9 / 28,4 / 28,8 / 29,7 / 30,1 |
| Midfield | DM, CM, AM | 25,8 / 26,5 / 26,9 / 27,6 / 28,3 |
| Wide Attacker | LW, RW | 27,4 / 28,2 / 28,8 / 29,6 / 30,0 |
| Center Forward | ST | 26,5 / 27,7 / 28,3 / 29,3 / 30,3 |

**Pourquoi « expérimental ».** Ces populations sont des professionnels masculins de haut niveau,
alors qu'un effectif FootPerf peut être amateur, jeune ou féminin. Le centile mesure donc une
position relative à l'élite, pas un niveau absolu. De plus, la PSV-99 est mesurée en match,
alors que la vitesse FootPerf vient de l'entraînement. Les seuils doivent être recalibrés sur
l'effectif dès que l'historique suffit.

**KPI écartés du référentiel**, car leur définition diffère :

- Wyscout compte les duels neutres, d'où une médiane de 36 à 41 % : le taux de duels gagnés
  reste donc en `absolute`.
- Duels /90 et interceptions /90 (médiane DF 5,6) ne sont pas comparables aux saisies FootPerf.
- La distance et les sprints SkillCorner sont mesurés en match, selon d'autres seuils de
  vitesse : FootPerf les note par centile interne à l'effectif.

## 4. Pondérations provisoires par rôle

| Rôle | Technique | Tactique | Physique | Charge | Bien-être | Médical | Discipline |
|---|---|---|---|---|---|---|---|
| DF | 15 | 25 | 20 | 10 | 10 | 10 | 10 |
| MD | 25 | 20 | 15 | 10 | 10 | 10 | 10 |
| FW | 25 | 15 | 20 | 10 | 10 | 10 | 10 |
| GK | 15 | 15 | 10 | 15 | 15 | 15 | 15 |

Justification :

- Pour les joueurs de champ, 60 % du poids va à la performance sur le terrain (dimensions 1 à 3)
  et 40 % à la préparation et au comportement (dimensions 4 à 7, 10 chacune).
- Les défenseurs privilégient la tactique (placement, duels).
- Les milieux privilégient la technique (volume et qualité de passe).
- Les attaquants privilégient la technique et la physique (dribbles, tirs, vitesse).
- Pour les gardiens, faute de KPI de terrain notés, le poids est reporté sur les dimensions
  mesurables.
- Somme = 100 pour chaque rôle (testé).

## 5. Calcul de l'IPG

```
IPG = Σ (poids_d × score_d) / Σ poids_d      sur les seules dimensions évaluées et visibles
couverture = Σ poids_d évalués (%)            (poids du rôle, total = 100)
```

- **Renormalisation.** Les dimensions manquantes sont retirées du numérateur **et** du
  dénominateur : elles ne comptent jamais pour 0.
- **Seuils de calcul.** L'IPG n'est calculé que si la couverture est ≥ 60 % **et** si au moins
  2 des 3 dimensions de terrain (Technique, Tactique, Physique) sont évaluées. Sinon son statut
  est `not_computed` et sa valeur est absente.
- **Statut.** `complete` (couverture de 100 %), `partial` (couverture de 60 à 99 %, affiché
  « IPG partiel » avec la liste des dimensions exclues) ou `not_computed`. Un IPG partiel n'est
  jamais présenté comme complet.
- **Confiance.** Élevée si la couverture est ≥ 90 %, moyenne si ≥ 75 %, faible si ≥ 60 %.
- **Gardiens.** La règle des dimensions de terrain fait que l'IPG des gardiens n'est pas
  calculé tant que des KPI spécifiques au poste n'existent pas. Les dimensions mesurables restent
  affichées.
- **Évolution.** L'historique couvre 6 fenêtres consécutives de 30 jours (`ipg.history`), chaque
  fenêtre recalculée avec les mêmes règles. Une fenêtre peut donc être partielle ou non calculée.
  La valeur précédente sert au delta.
- **Comparaison par poste.** Dans le classement, la moyenne du groupe de poste n'est affichée
  qu'à partir de 3 joueurs évalués dans ce groupe. Les KPI `reference` et `team` sont présentés
  en centiles (50 = médiane).

## 6. Exemples chiffrés reproductibles

### 6.1 Exemple de référence (test `test_reference_example_ipg`)

Milieu central (CM, rôle MD), 6 matchs, 12 séances.

Entrées :

- Matchs : 540 minutes, 300 passes dont 246 réussies, 9 dribbles, 6 tirs, 60 duels dont 33
  gagnés, 630 minutes d'équipe possibles.
- Séances : vitesse max 29,4 km/h, distance moyenne 5,6 km, 11 sprints, 8 séances GPS.
- Effectif : distances 4,8 / 5,0 / 5,2 / 5,6 / 5,9 / 6,1 ; sprints 6 / 8 / 9 / 11 / 12 / 14.
- Charge : ACWR 1,42, monotonie 1,3.
- Bien-être : 18,5 en moyenne sur 12 questionnaires.
- Disponibilité : 93,3 %.
- Discipline : 11 présences sur 12, 10 fois à l'heure, 5 matchs sur 6 sans carton.

| Dimension | Score | Poids MD | Produit |
|---|---|---|---|
| Technique (précision 82 → 43,9 ; passes 50/90 → 68,7 ; dribbles 1,5/90 → 55,8 ; tirs 1,0/90 → 39,8) | 52,0 | 25 | 1 300,0 |
| Tactique (duels 55 % ; temps de jeu 85,7 %) | 70,3 | 20 | 1 406,0 |
| Physique (vitesse → 100 ; distance → 58,3 ; sprints → 58,3) | 72,2 | 15 | 1 083,0 |
| Charge (ACWR 1,42 → 82,9 ; monotonie 1,3 → 100) | 91,5 | 10 | 915,0 |
| Bien-être ((18,5 − 5)/20) | 67,5 | 10 | 675,0 |
| Médical | 93,3 | 10 | 933,0 |
| Discipline (91,7 ; 90,9 ; 83,3) | 88,6 | 10 | 886,0 |
| **Total** | | **100** | **7 198,0** |

IPG = 7 198 / 100 = **72,0**, statut complet, couverture 100 %, confiance élevée.

Variante testée (`test_missing_dimension_renormalises_weights_and_flags_partial`) : sans
questionnaire ni charge, Bien-être et Charge ne sont pas évalués. La couverture tombe à 80 % et
l'IPG est renormalisé : (1 300 + 1 406 + 1 083 + 933 + 886) / 80 = **70,1**. Le statut devient
`partial`, avec une confiance moyenne.

### 6.2 Exemple réel (base de test `footperf_ai_test`, période de 45 jours au 27/12/2026)

Défenseur central (CB, rôle DF), données de démonstration de la base de test.

| Dimension | KPI notés | Score | Poids DF | Contribution |
|---|---|---|---|---|
| Technique | précision 76,8 % → 18,4 ; passes 41,0/90 → 44,9 ; dribbles 0/90 → 1,2 ; tirs 0/90 → 0 | 16,1 | 15 | 2,4 |
| Tactique | duels 50 % ; temps de jeu 100 % | 75,0 | 25 | 18,8 |
| Physique | vitesse 33,4 km/h → 100 ; distance 3,7 km → 100 (centile effectif) ; sprints 7,8 → 36,4 | 78,8 | 20 | 15,8 |
| Charge | ACWR 0,0 → 0 ; monotonie non calculable | 0,0 | 10 | 0,0 |
| Bien-être | 18,6/25 | 68,0 | 10 | 6,8 |
| Médical | disponibilité 100 % | 100,0 | 10 | 10,0 |
| Discipline | 100 / 100 / 100 | 100,0 | 10 | 10,0 |

IPG = **63,7**, statut complet, couverture 100 %, confiance élevée. La fenêtre précédente de
30 jours donnait 75,5 (partiel).

L'ACWR nul vient de l'absence de séance chargée sur les 7 derniers jours (les données de
démonstration s'arrêtent mi-décembre) : c'est un signal de sous-charge conforme à la zone de
Gabbett, pas une erreur (voir §9).

## 7. Confidentialité et visibilité (RBAC)

- **PLAYER** : uniquement ses propres données (`/api/player/me/performance`). Toutes les
  dimensions sont visibles.
- **STAFF** : uniquement les joueurs des équipes affectées (`teams_filter`). Les dimensions
  visibles dépendent des capacités du profil :

| Dimension | Condition de visibilité |
|---|---|
| Technique, Tactique, Physique, Discipline | toujours (VIEW_PERFORMANCE requis pour les écrans de performance) |
| Charge physiologique | VIEW_LOAD |
| Bien-être | VIEW_WELLNESS |
| Médical | VIEW_AVAILABILITY |

- Une dimension non autorisée a le statut `restricted` : score, KPI et indicateurs sont
  retirés, et elle est **exclue de l'IPG**. Cela empêche de déduire la valeur masquée à partir
  de l'IPG et des autres scores : le profil voit un IPG partiel calculé sur ce qu'il peut voir.
  Exemple : l'analyste de performance n'a ni la charge ni le bien-être.
- **Médical** : la disponibilité est calculée tous motifs d'absence confondus. Ni le type
  d'absence, ni la blessure, ni les notes ne sont lus par le moteur ou renvoyés. Un test injecte
  une absence médicale avec une note et vérifie qu'aucune trace n'apparaît dans les réponses des
  autres profils.
- Le profil médical n'a pas VIEW_PERFORMANCE et n'accède pas aux écrans IPG.
- **ADMIN** : selon ses capacités existantes (toutes sauf le dossier médical et les
  commentaires de bien-être). La disponibilité agrégée reste visible.

## 8. Endpoints

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| GET | `/api/player/me/performance` | PLAYER | 7 dimensions, KPI, IPG, historique (modifié) |
| GET | `/api/player/me/dashboard` | PLAYER | `kpis.ipg` et statut des dimensions (modifié) |
| GET | `/api/staff-space/performance/players/{id}` | STAFF avec VIEW_PERFORMANCE | dimensions et IPG masqués selon le profil (modifié) |
| GET | `/api/staff-space/performance/ipg?team_id&position_group&period_days` | STAFF avec VIEW_PERFORMANCE | classement IPG des joueurs affectés (nouveau) |
| GET | `/api/staff-space/performance/compare` | STAFF | résumé IPG par joueur, masquage (modifié) |
| GET | `/api/staff-space/players/{id}` | STAFF | fiche 360, section performance masquée (modifié) |
| GET | `/api/performance/ipg` | ADMIN | classement de tous les joueurs actifs (nouveau) |
| GET | `/api/performance/players/{id}` | ADMIN | 7 dimensions et IPG d'un joueur (nouveau) |
| GET | `/api/performance/ipg/methodology` | ADMIN | pondérations, seuils, référentiels (nouveau) |

Aucune migration : l'IPG est calculé à la volée à partir des tables existantes.

## 9. Limites et données manquantes

- **Pondérations et seuils provisoires.** Ils sont absents du cahier des charges disponible et
  doivent être validés par le staff.
- **Référentiels d'élite masculine**, voir §3. Aucun référentiel féminin, jeune ou amateur
  compatible n'a été trouvé.
- **Gardiens** : pas de KPI spécifiques (arrêts, sorties, jeu au pied) dans le modèle de données,
  donc pas d'IPG.
- **Tactique** limitée à deux KPI. Pas de données de positionnement, de pressing ou de tracking
  en match dans FootPerf.
- **Physique** mesurée à l'entraînement seulement, et en centile interne (dépend de la taille
  de l'effectif : au moins 5 pairs).
- **Charge** : l'ACWR ne gère pas les périodes de repos. Une coupure de 7 jours donne un ACWR
  proche de 0 et un score bas. À contextualiser par le staff, ou à neutraliser hors saison dans
  une version ultérieure.
- **Bien-être** dépend du taux de réponse au questionnaire (au moins 3 réponses).
- Les dimensions s'appuient sur une **période** (45 jours par défaut). Peu de matchs peut rendre
  la Technique non évaluée (moins de 180 minutes ou moins de 30 passes).
- **Pas d'apprentissage automatique** : l'étape 7 est entièrement déterministe et explicable.
