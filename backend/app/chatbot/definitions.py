"""Definitions et seuils des indicateurs sportifs (source unique pour le Coach Assistant).

Les seuils sont ceux reellement implementes dans les services (aucun seuil invente) :
- ACWR : ``training_load.acwr_zone`` (< 0,8 ; 0,8-1,3 ; 1,3-1,5 ; > 1,5) ;
- monotonie : regle > 2 de ``unusual_load`` et du module de vigilance (Foster, 1998) ;
- bien-etre : ``wellness`` (score 5-25, zones 20 et 15, z <= -1, valeurs 4-5 elevees, sommeil < 6 h) ;
- ecarts de fatigue : seuils experimentaux du module ML 4.

Chaque fonction ``read_*`` renvoie une lecture en mots simples d'une valeur, jamais une conclusion
medicale ni causale.
"""
from __future__ import annotations

import re

from app.services import training_load, wellness

MONOTONY_HIGH = 2.0  # regle utilisee par unusual_load et la vigilance (Foster, 1998)

DEFINITIONS: dict[str, str] = {
    "acwr": ("ACWR (Acute:Chronic Workload Ratio) : ratio entre la charge aiguë (somme des 7 derniers jours) et la charge "
             "chronique (moyenne hebdomadaire des 28 derniers jours), calculé avec au moins 3 séances chargées sur 28 jours. "
             "Zones indicatives : moins de 0,8 sous-charge ; 0,8 à 1,3 zone habituelle ; 1,3 à 1,5 vigilance ; au-delà de 1,5 hausse marquée. "
             "C'est un indicateur de charge, pas une prédiction de blessure."),
    "monotonie": ("Monotonie : moyenne des charges quotidiennes des 7 derniers jours divisée par leur écart-type. Une valeur élevée signifie "
                  "des charges très semblables d'un jour à l'autre, sans jour léger. Règle utilisée dans FootPerf : monotonie supérieure à 2 = "
                  "monotonie élevée (Foster, 1998) ; une valeur inférieure ou égale à 2 n'est pas considérée comme élevée."),
    "srpe": ("sRPE : charge interne d'une séance = RPE (effort perçu, de 1 à 10) × durée en minutes, exprimée en unités arbitraires (UA). "
             "Le RPE officiel du staff est prioritaire, sinon le RPE déclaré par le joueur."),
    "rpe": ("RPE (Rating of Perceived Exertion) : effort perçu de la séance, de 1 (très facile) à 10 (maximal). C'est une perception : "
            "elle se lit avec la durée (sRPE) et l'historique du joueur ; FootPerf ne définit pas de RPE « anormal »."),
    "contrainte": "Contrainte (strain) : charge hebdomadaire × monotonie ; elle augmente quand une charge forte est répétée sans variation.",
    "bien-etre": ("Score de bien-être : qualité du sommeil + humeur + (6 − fatigue) + (6 − stress) + (6 − douleurs), de 5 à 25 ; plus il est "
                  "élevé, meilleur est l'état déclaré. Zones : 20 à 25 bon état, 15 à 19 vigilance, 5 à 14 attention."),
    "echelles": ("Échelles du questionnaire (1 à 5) : fatigue, stress et douleurs musculaires — 1 très faible, 5 très élevé (une valeur basse "
                 "est favorable, 4 ou 5 = valeur déclarée élevée) ; qualité du sommeil et humeur — 1 très mauvaise, 5 excellente."),
    "z-score": ("z-score de bien-être : écart du score du jour à la moyenne des 28 jours précédents du joueur, en écarts-types "
                "(au moins 7 réponses). z ≤ −1 signale une baisse inhabituelle par rapport à son habitude ; ce n'est pas un diagnostic."),
    "ecart-fatigue": ("Écart de fatigue (module ML 4) : distance statistique entre le questionnaire du jour et l'habitude du joueur "
                      "(z robustes) ; seuils expérimentaux issus de SoccerMon, non validés cliniquement. Un écart n'est pas un diagnostic."),
    "ipg": ("IPG : indicateur composite expérimental de performance sur 100, calculé sur sept dimensions avec des pondérations provisoires ; "
            "il compare le joueur à des références de son poste."),
    "mae": ("Erreur absolue moyenne (MAE) : moyenne des écarts observés sur le jeu de test entre l'estimation et la valeur réelle ; "
            "ce n'est pas un intervalle de confiance individuel."),
    "playerank": "PlayeRank : note de performance de la littérature (échelle propre, valeurs proches de 0), ni IPG ni note sur 100.",
}
WORDS = {"acwr": r"\bacwr\b|ratio (de )?charge|aigue.*chronique", "monotonie": r"monotonie", "srpe": r"\bsrpe\b", "rpe": r"\brpe\b",
         "contrainte": r"contrainte|\bstrain\b", "bien-etre": r"score de bien[- ]etre", "z-score": r"z[- ]?score",
         "ecart-fatigue": r"ecarts? de fatigue", "ipg": r"\bipg\b", "mae": r"erreur absolue|\bmae\b", "playerank": r"playerank"}
ASK = r"explique|c'est quoi|qu'est[- ]ce (que|qu)|definition|defini|signifie|veut dire|comment (se calcule|est calcule|lire|interpreter)|a quoi correspond"


def wanted(n: str) -> list[str]:
    """Definitions explicitement demandees (texte normalise)."""
    return [key for key, pattern in WORDS.items() if re.search(pattern, n)] if re.search(ASK, n) else []


def mentioned(n: str) -> list[str]:
    return [key for key, pattern in WORDS.items() if re.search(pattern, n)]


def fact(key: str) -> str:
    return "Définition : " + DEFINITIONS[key]


# ------------------------------------------------------------------ lectures de valeurs
def read_acwr(value: float | None) -> str:
    zone = training_load.acwr_zone(value)
    if zone is None:
        return "non calculé (moins de 3 séances chargées sur 28 jours)"
    text = {"low": "sous 0,8 : charge récente inférieure à l'habitude (sous-charge)",
            "optimal": "entre 0,8 et 1,3 : zone habituelle",
            "watch": "entre 1,3 et 1,5 : hausse à surveiller",
            "high": "au-delà de 1,5 : hausse marquée de la charge récente"}[zone]
    return f"{_n(value)}, {text}"


def read_monotony(value: float | None) -> str:
    if value is None:
        return "non calculée (pas assez de séances sur 7 jours)"
    if value > MONOTONY_HIGH:
        return f"{_n(value)}, supérieure au seuil de 2 : monotonie élevée (charges peu variées)"
    return f"{_n(value)}, inférieure ou égale au seuil de 2 : pas de monotonie élevée"


def read_score(value: float | None) -> str:
    zone = wellness.score_zone(value)
    if zone is None:
        return "non disponible"
    label = {"good": "zone « bon état » (20 à 25)", "watch": "zone « vigilance » (15 à 19)", "alert": "zone « attention » (5 à 14)"}[zone]
    return f"{_n(value)} sur 25, {label}"


def read_low_good(value: float | None, label: str) -> str:
    """Fatigue, stress, douleurs : 1 tres faible -> 5 tres eleve (bas = favorable)."""
    if value is None:
        return f"{label} : non disponible"
    level = "valeur élevée (seuil 4)" if value >= wellness.HIGH else "sous le seuil « élevé » de 4"
    return f"{label} : {_n(value)} sur 5 ({level} ; 1 = très faible, 5 = très élevé)"


def read_sleep(hours: float | None, quality: float | None = None) -> str:
    parts = []
    if hours is not None:
        parts.append(f"{_n(hours)} h" + (" (moins de 6 h : récupération à surveiller)" if hours < wellness.SHORT_SLEEP_HOURS else ""))
    if quality is not None:
        parts.append(f"qualité {_n(quality)} sur 5" + (" (1 ou 2 : à surveiller)" if quality <= 2 else ""))
    return "sommeil : " + (", ".join(parts) if parts else "non disponible")


def read_z(value: float | None) -> str:
    if value is None:
        return "non calculé (moins de 7 réponses sur 28 jours)"
    return f"{_n(value)}" + (" (≤ −1 : baisse inhabituelle par rapport à son habitude)" if value <= wellness.Z_ALERT else " (dans son habitude)")


def _n(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    return text.replace(".", ",")
