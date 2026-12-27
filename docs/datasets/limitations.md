# Rapport des limites (phase 6)

Synthèse des limites constatées pendant la préparation, avec les chiffres mesurés par les scripts.
Les limites transversales de la recherche initiale restent valables
([`recherche-datasets.md` §6](recherche-datasets.md#6-limites-scientifiques-transversales)).

## 1. Limites de population et de domaine

| Limite | Sources | Conséquence |
|---|---|---|
| Populations différentes : sélections nationales, championnats européens, A-League, Serie C, joueuses norvégiennes | Toutes | Aucun individu n'est fusionné entre sources ; chaque modèle utilise une seule source ; les références servent de point de départ, à recalibrer sur le club |
| Seules données longitudinales de charge, bien-être et douleur : **femmes** | SoccerMon | Méthode (écarts individuels) transposable ; seuils et niveaux absolus non transposables à une équipe masculine |
| Pas de gardiens | PlayeRank, SkillCorner | Pas de prédiction PlayeRank ni de référence physique pour les gardiens ; StatsBomb en contient 130 lignes (références techniques seulement) |
| Une seule saison ou un seul tournoi par source | StatsBomb, Wyscout, SkillCorner | Pas d'étude de dérive entre saisons |

## 2. Limites de mesure

| Limite | Chiffre mesuré | Traitement |
|---|---|---|
| Tracking vidéo bruité | Metrica : 434 vitesses brutes > 43,2 km/h, pic à 2 005 km/h ; 54 échantillons filtrés encore > 36 km/h | Filtrage justifié ; vitesse maximale soutenue sur 1 s retenue |
| Seuils de sprint différents | 21 km/h (TACKLE), 25,2 km/h (Metrica), glossaire SkillCorner | Pas de comparaison directe sans harmonisation |
| Sens des échelles de bien-être non documenté | SoccerMon : seul « 3 = normal » est documenté ; corrélations avec readiness toutes positives (0,18 à 0,48) | Échelles conservées brutes, aucune conversion vers le score FootPerf |
| Données manquantes structurelles | SoccerMon : 53,5 % de cellules vides ; TACKLE : 51 lignes sans capteur sur 230 | Aucune imputation dans la préparation |
| ACWR fourni non recalculable | TACKLE : méthode décrite, charges sources absentes ; 11 valeurs > 2 (max 7,26) | Signalé ; causalité inverse documentée |
| Intervalles de poste incohérents | StatsBomb : 17 intervalles inversés, 21 lignes corrigées | Union des intervalles |
| Unité erronée | TACKLE : en-tête « Weight [cm] » | Interprété en kg (valeurs 67-90, README) |

## 3. Limites des labels

| Label | Volume | Limite |
|---|---|---|
| Blessure TACKLE | 20 lignes, **9 épisodes**, 8 joueurs | Insuffisant pour toute validation clinique ; prototype seulement |
| Douleur SoccerMon | 299 zones déclarées, 101 épisodes (règle : même zone, ≤ 7 jours), 15 joueuses | Auto-déclaré, sans diagnostic ; épisodes construits par une règle méthodologique ; 89 épisodes en 2020 contre 12 en 2021 (changement probable de pratique de déclaration) |
| Performance PlayeRank | 46 897 notes | Modèle publié par des chercheurs, pas une vérité terrain |
| Fatigue anormale | aucun | Aucun label n'existe ; il n'en est pas fabriqué : détection non supervisée et évaluation indirecte |

## 4. Dimensions FootPerf sans données suffisantes

| Dimension / donnée | État |
|---|---|
| Discipline : présence, ponctualité | Aucune donnée publique |
| Médicale : disponibilité, durée d'absence, diagnostic, gravité au sens FootPerf (jours d'absence) | Aucune donnée publique |
| Charge physiologique : fréquence cardiaque, HRV | Aucune source footballistique ouverte (PMData : non footballeurs, sans HRV) |
| Bien-être : motivation | Absente de SoccerMon |
| Physique : références d'entraînement | Uniquement matchs (SkillCorner, Metrica) et 23 séances TACKLE |

## 5. Limites de licence

- StatsBomb : redistribution interdite. Les données brutes et les tables préparées restent dans `data/` (ignoré par Git). Seuls des agrégats crédités apparaissent dans le notebook et les figures.
- Metrica : aucune licence formelle. Même règle, avec citation de Metrica Sports.
- Wyscout, SoccerMon, TACKLE (CC BY 4.0) et SkillCorner (MIT) : citation obligatoire. Les tables préparées ne sont pas versionnées non plus, par cohérence et pour limiter la taille du dépôt ; elles se régénèrent par script.

## 6. Limites matérielles

- Partie objective de SoccerMon (GPS, 99 Go) non téléchargée : incompatible avec le poste (i5-8350U, 16 Go de RAM).
- Tracking SkillCorner (Git LFS) non téléchargé : les agrégats suffisent pour les références.
- Wyscout est traité un fichier d'événements à la fois (≈ 35 s).
