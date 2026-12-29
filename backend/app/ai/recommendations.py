"""Moteur de recommandations déterministe et explicable (phase 12, sans LLM).

Entrees : resultats IA deja autorises (``service.player_insights``), evolution des dimensions de l'IPG
(dimensions visibles du role uniquement) et, pour le joueur, les rappels par regles existants.

Principes :
- une recommandation par **theme** (charge, sommeil, fatigue, douleurs, stress / humeur, performance,
  profil) : les signaux de la vigilance (regles absolues) et de la detection d'ecarts (habitudes du
  joueur) sur un meme theme sont fusionnes, jamais repetes ;
- si les deux signaux divergent (valeur elevee mais habituelle, ou ecart favorable), la recommandation
  le dit et sa priorite baisse : pas d'alertes contradictoires ;
- priorite justifiee (``priority_reason``) : haute = deux signaux concordants ou ecart marque ;
  moyenne = un signal ; info = element de contexte ;
- chaque recommandation liste ses facteurs declencheurs et ses sources ; une source non autorisee au
  role (``SOURCE_CAPABILITIES``) fait ecarter la recommandation ;
- l'estimation de performance (R² 0,02) ne declenche aucune recommandation ;
- aucun diagnostic, aucune prescription, aucune decision de retour au jeu.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.models.sport import Player
from app.permissions.scopes import Capability

SOURCE_CAPABILITIES: dict[str, Capability] = {
    "load": Capability.VIEW_LOAD,
    "wellness": Capability.VIEW_WELLNESS,
    "match_stats": Capability.VIEW_PERFORMANCE,
    "ipg": Capability.VIEW_PERFORMANCE,
    "profiling": Capability.VIEW_PERFORMANCE,
}
SOURCE_LABELS = {"load": "Charge d'entraînement (sRPE)", "wellness": "Questionnaires de bien-être",
                 "match_stats": "Statistiques de match", "ipg": "Dimensions de l'IPG", "profiling": "Profilage K-Means"}
PRIORITY_ORDER = {"haute": 0, "moyenne": 1, "info": 2}
IPG_DELTA = 10.0          # variation minimale d'une dimension (points sur 100) entre deux periodes
IPG_PERIOD_DAYS = 30
IPG_RECOMMENDED = ("technical", "tactical", "physical", "discipline")
DIMENSION_LABELS = {"technical": "technique", "tactical": "tactique", "physical": "physique", "physiological": "charge physiologique",
                    "wellbeing": "bien-être", "medical": "disponibilité", "discipline": "discipline"}
# themes de recuperation : variables de la detection d'ecarts et drapeaux de la vigilance
RECOVERY_TOPICS = {
    "sommeil": {"factors": ("sleep_hours", "sleep_quality"), "flags": ("sleep",), "category": "sommeil",
                "player": ("Votre sommeil s'écarte de vos habitudes", "Parlez de votre sommeil avec le staff : il peut vous accompagner sur ce point."),
                "staff": ("Signaler une baisse inhabituelle du sommeil", "Échanger avec le joueur sur son sommeil récent avant d'ajuster la séance.")},
    "fatigue": {"factors": ("fatigue",), "flags": ("fatigue",), "category": "recuperation",
                "player": ("Fatigue déclarée à surveiller", "Signalez votre niveau de fatigue au préparateur physique avant les prochaines séances."),
                "staff": ("Vérifier la qualité de récupération", "Faire le point avec le joueur sur sa fatigue déclarée avant la prochaine séance.")},
    "douleurs": {"factors": ("soreness",), "flags": ("soreness",), "category": "recuperation",
                 "player": ("Douleurs musculaires à signaler", "Signalez ces douleurs au staff médical : il est seul habilité à évaluer la situation."),
                 "staff": ("Douleurs musculaires déclarées", "Orienter le joueur vers le staff médical si les douleurs persistent (aucune évaluation automatique).")},
    "etat": {"factors": ("stress", "mood"), "flags": (), "category": "recuperation",
             "player": ("Stress ou humeur inhabituels", "Si vous le souhaitez, échangez avec le staff sur votre état du moment."),
             "staff": ("Stress ou humeur inhabituels", "Prendre des nouvelles du joueur ; aucune interprétation automatique n'est faite.")},
}
RULE_TOPICS = {"fatigue-high": "fatigue", "soreness-high": "douleurs", "sleep": "sommeil", "acwr-high": "charge"}


def _rec(key: str, category: str, priority: str, reason: str, title: str, description: str,
         triggers: list[str], sources: set[str], computed_at: str) -> dict:
    return {"id": key, "category": category, "priority": priority, "priority_reason": reason, "title": title,
            "description": description, "triggers": triggers, "sources": sorted(sources),
            "source_labels": [SOURCE_LABELS[s] for s in sorted(sources)], "computed_at": computed_at}


def _load_recommendation(vig: dict | None, fat: dict | None, audience: str, at: str) -> dict | None:
    triggers, sources, signals = [], set(), 0
    zone = acwr = monotony = None
    if vig and vig.get("available"):
        for ind in vig["data"].get("indicators") or []:
            if ind["key"] == "acwr":
                zone, acwr = ind.get("zone"), ind.get("value")
            if ind["key"] == "monotony" and ind.get("zone") == "high":
                monotony = ind.get("value")
        if zone in ("watch", "high"):
            triggers.append(f"ACWR {acwr} (zone {'hausse marquée' if zone == 'high' else 'vigilance'}, règle > 1,3)")
            sources.add("load"); signals += 1
        if monotony is not None:
            triggers.append(f"Monotonie {monotony} sur 7 jours (règle > 2)")
            sources.add("load"); signals += 1
    if fat and fat.get("available"):
        load = next((f for f in fat["data"].get("factors") or [] if f["variable"] == "load" and f["contributing"] and f["z"] > 0), None)
        if load:
            triggers.append(f"Charge de la veille inhabituellement élevée pour ce joueur (z = {load['z']:+.1f})")
            sources.add("load"); signals += 1
    if not triggers:
        return None
    priority = "haute" if zone == "high" or signals >= 2 else "moyenne"
    reason = ("Hausse marquée de l'ACWR ou plusieurs signaux de charge concordants" if priority == "haute"
              else "Un seul signal de charge")
    if audience == "player":
        title, text = "Charge récente en hausse", "Échangez avec le préparateur physique sur la planification de vos prochaines séances."
    else:
        title, text = "Surveiller une hausse inhabituelle de charge", "Vérifier la planification des prochaines séances au regard de la charge récente."
    return _rec("charge", "charge", priority, reason, title, text, triggers, sources, at)


def _recovery_recommendations(vig: dict | None, fat: dict | None, audience: str, at: str) -> list[dict]:
    flags = {f["key"]: f for f in (vig["data"].get("flags") or [])} if vig and vig.get("available") else {}
    factors = {f["variable"]: f for f in (fat["data"].get("factors") or [])} if fat and fat.get("available") else {}
    level = fat["data"].get("level") if fat and fat.get("available") else None
    recs = []
    for topic, spec in RECOVERY_TOPICS.items():
        flag = next((flags[k] for k in spec["flags"] if k in flags), None)
        devs = [factors[v] for v in spec["factors"] if v in factors and factors[v]["contributing"]]
        unfav = [d for d in devs if d["direction"] == "defavorable"]
        fav = [d for d in devs if d["direction"] == "favorable"]
        if not flag and not unfav:
            continue
        triggers, sources = [], set()
        if flag:
            triggers.append(f"Règle : {flag['message']}")
            sources.add("wellness")
        when = "" if not fat or fat["data"].get("evaluated_today", True) else f"Questionnaire du {fat['data']['evaluated_date']} : "
        for d in unfav:
            triggers.append(when + d["explanation"])
            sources.add("wellness")
        if flag and unfav:
            priority, reason = "haute", "Valeur déclarée élevée et écart défavorable aux habitudes du joueur"
        elif unfav and level == "ecart_marque":
            priority, reason = "haute", "Écart marqué aux habitudes du joueur (au-delà du seuil p99 expérimental)"
        elif flag and fav:
            priority, reason = "info", "Valeur déclarée élevée, mais en amélioration par rapport aux habitudes du joueur"
            triggers.append(fav[0]["explanation"])
        elif flag and not factors:
            priority, reason = "moyenne", "Règle de vigilance seule (écarts aux habitudes non calculables)"
        elif flag:
            priority, reason = "info", "Valeur déclarée élevée mais habituelle pour ce joueur (aucun écart à ses habitudes)"
        else:
            priority, reason = "moyenne", "Écart défavorable aux habitudes du joueur"
        title, text = spec[audience]
        recs.append(_rec(topic, spec["category"], priority, reason, title, text, triggers, sources, at))
    if not recs and vig and vig.get("available"):
        wz = next((f for f in vig["data"].get("flags") or [] if f["key"] == "wellness_z"), None)
        if wz:
            title = "Bien-être inférieur à vos habitudes" if audience == "player" else "Vérifier la qualité de récupération"
            text = ("Prenez le temps de compléter vos questionnaires ; le staff peut en discuter avec vous." if audience == "player"
                    else "Le score de bien-être est inhabituellement bas : échanger avec le joueur.")
            recs.append(_rec("recuperation", "recuperation", "moyenne", "Score de bien-être z ≤ −1 (règle FootPerf)", title, text,
                             [f"Règle : {wz['message']}"], {"wellness"}, at))
    return recs


def _ipg_recommendations(trend: list[dict], audience: str, at: str) -> list[dict]:
    recs = []
    # charge, bien-etre et disponibilite sont deja couverts par la vigilance et les ecarts (pas de doublon)
    for item in sorted((t for t in trend if t["key"] in IPG_RECOMMENDED), key=lambda t: t["delta"]):
        label = DIMENSION_LABELS.get(item["key"], item["key"])
        trig = [f"Dimension {label} : {item['previous']:.0f} → {item['recent']:.0f} sur 100 ({item['delta']:+.0f} points, {IPG_PERIOD_DAYS} j contre les {IPG_PERIOD_DAYS} j précédents)"]
        if item["delta"] <= -IPG_DELTA:
            title = f"Examiner l'évolution {('de votre dimension ' if audience == 'player' else 'de la dimension ')}{label}"
            text = ("Regardez avec le staff ce qui a changé sur vos derniers matchs." if audience == "player"
                    else "Revoir les derniers matchs et séances du joueur sur cette dimension.")
            recs.append(_rec(f"ipg-{item['key']}", "performance", "moyenne", f"Baisse d'au moins {IPG_DELTA:.0f} points entre deux périodes",
                             title, text, trig, {"ipg"}, at))
        elif item["delta"] >= IPG_DELTA:
            title = f"Progression {'de votre' if audience == 'player' else 'de la'} dimension {label}"
            text = "Point fort récent à consolider." if audience == "player" else "Progression récente à valoriser auprès du joueur."
            recs.append(_rec(f"ipg-{item['key']}", "performance", "info", f"Hausse d'au moins {IPG_DELTA:.0f} points entre deux périodes",
                             title, text, trig, {"ipg"}, at))
    return recs[:3]


def _profile_recommendation(prof: dict | None, audience: str, at: str) -> dict | None:
    if not prof or not prof.get("available"):
        return None
    d = prof["data"]
    traits = [t["text"] for t in d.get("traits", [])[:3]]
    if prof["status"] == "atypical":
        return _rec("profil", "profil", "info", "Joueur éloigné des profils appris (au-delà du 99e centile)",
                    "Profil de jeu atypique", f"Profil le plus proche : {d['profile']}, indiqué à titre indicatif.",
                    traits + [f"Distance au profil type au {d['distance_percentile']:.0f}e rang centile"], {"profiling", "match_stats"}, at)
    group = {"DF": "défenseurs", "MD": "milieux", "FW": "attaquants"}.get(d.get("role") or "", "joueurs du même groupe de postes")
    return _rec("profil", "profil", "info", "Caractéristiques descriptives (style statistique, pas une évaluation)",
                f"Profil statistique le plus proche : {d['profile']}",
                (f"Style statistique proche du profil type « {d['profile']} » appris chez les {group}. "
                 "Ce nom ne remplace pas le poste enregistré ; tendances ci-dessous : celles du profil type.") if audience == "staff"
                else (f"Votre style statistique des 12 derniers mois est proche du profil type « {d['profile']} » appris chez les {group}. "
                      "Ce nom ne remplace pas votre poste ; tendances ci-dessous : celles du profil type."),
                [f"Profil type : {t[0].lower()}{t[1:]}" for t in traits] + [f"{d['matches']} matchs, {round(d['minutes'])} minutes analysés"],
                {"profiling", "match_stats"}, at)


def ipg_trend(db: Session, player: Player, today: date, visible: frozenset[str] | None) -> list[dict]:
    """Dimensions (visibles) calculees sur les 30 derniers jours et les 30 jours precedents."""
    from app.services.player_space import player_ipg

    recent, _ = player_ipg(db, player, today - timedelta(days=IPG_PERIOD_DAYS - 1), today, visible)
    previous, _ = player_ipg(db, player, today - timedelta(days=2 * IPG_PERIOD_DAYS - 1), today - timedelta(days=IPG_PERIOD_DAYS), visible)
    before = {d["key"]: d["score"] for d in previous}
    out = []
    for dim in recent:
        old = before.get(dim["key"])
        if dim["score"] is not None and old is not None:
            out.append({"key": dim["key"], "recent": dim["score"], "previous": old, "delta": round(dim["score"] - old, 1)})
    return out


def build(insights: dict, trend: list[dict], capabilities: frozenset[Capability] | None, audience: str,
          rules: list[dict] | None = None) -> dict:
    """Recommandations deduplicees et ordonnees ; ``rules`` = rappels existants du joueur (absorbes si meme theme)."""
    at = insights["computed_at"]
    mods = insights["modules"]
    vig, fat = mods.get("vigilance"), mods.get("fatigue")
    recs: list[dict] = []
    load = _load_recommendation(vig, fat, audience, at)
    if load:
        recs.append(load)
    recs += _recovery_recommendations(vig, fat, audience, at)
    if "performance" in mods or "profile" in mods:  # meme capacite (view_performance) que l'IPG technique
        recs += _ipg_recommendations(trend, audience, at)
    prof = _profile_recommendation(mods.get("profile"), audience, at)
    if prof:
        recs.append(prof)
    # defense en profondeur : toute source non autorisee ecarte la recommandation
    if capabilities is not None:
        recs = [r for r in recs if all(SOURCE_CAPABILITIES[s] in capabilities for s in r["sources"])]
    covered = {r["id"] for r in recs}
    remaining_rules = []
    for rule in rules or []:
        topic = RULE_TOPICS.get(rule["id"])
        if topic and topic in covered:
            continue  # deja couvert par une recommandation plus complete (pas de doublon)
        remaining_rules.append(rule)
    recs.sort(key=lambda r: (PRIORITY_ORDER[r["priority"]], r["category"]))
    return {"computed_at": at, "items": recs, "rules": remaining_rules,
            "absorbed_rules": [r["id"] for r in rules or [] if r not in remaining_rules],
            "engine": "déterministe (règles documentées sur les résultats IA)",
            "disclaimer": "Recommandations d'accompagnement : aucun diagnostic médical, aucune prescription, aucune décision automatique de retour au jeu."}
