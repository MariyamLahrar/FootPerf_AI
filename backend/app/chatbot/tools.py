"""Fonctions metier du Coach Assistant : predefinies, en lecture seule, controlees par profil.

Le modele de langage ne choisit jamais une requete : il ne recoit que le resultat de ces fonctions.
Chaque fonction reutilise les services existants (espace PLAYER, espace STAFF, couche IA de l'etape 12)
et renvoie un resultat structure :

``{tool, title, status, facts, notes, table, chart, sources, as_of}``

- ``facts`` : lignes factuelles transmises au modele (uniquement des donnees autorisees, jamais de
  commentaire libre, jamais de dossier medical) ;
- ``table`` / ``chart`` : valeurs exactes issues des services, affichees telles quelles par l'interface ;
- ``status`` : ``ok``, ``empty`` (aucune donnee), ``forbidden`` (refus explique).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import recommendations as ai_recommendations
from app.ai import runtime as ai_runtime
from app.ai import service as ai_service
from app.chatbot import definitions as D
from app.chatbot.access import AssistantAccess
from app.models.sport import POSITION_GROUPS, MatchStatus, Player, RecordStatus, Team, TeamStatus
from app.permissions.scopes import Capability
from app.services import player_space, staff_analytics, staff_space, training_load
from app.services.sport import match_result

PERF = Capability.VIEW_PERFORMANCE
LOAD = Capability.VIEW_LOAD
WELL = Capability.VIEW_WELLNESS

DIMENSIONS = {"technical": "technique", "tactical": "tactique", "physical": "physique", "physiological": "charge physiologique",
              "wellbeing": "bien-être et état mental", "medical": "disponibilité", "discipline": "discipline"}
RESULT_LABELS = {"W": "victoire", "D": "nul", "L": "défaite"}
ACWR_LABELS = {"low": "sous-charge", "optimal": "zone habituelle", "watch": "à surveiller", "high": "élevé",
               "insufficient": "historique insuffisant"}
FATIGUE_LABELS = {"habituel": "habituel", "ecart_inhabituel": "écart inhabituel", "ecart_marque": "écart marqué",
                  "ecart_favorable": "écart favorable"}
LOW_GOOD = "(échelle de 1 à 5 : 1 = très faible, 5 = très élevé ; une valeur basse est favorable)"
HIGH_GOOD = "(plus le score est élevé, meilleur est le bien-être)"
PRIORITY_LABELS = {"haute": "priorité haute", "moyenne": "priorité moyenne", "info": "information",
                   "attention": "priorité haute", "action": "action à réaliser"}
AI_STATUS_LABELS = {"ok": "calculé", "atypical": "calculé (joueur atypique)", "partial": "partiel", "insufficient_history": "historique insuffisant",
                    "no_upcoming_match": "aucun match à venir", "position_not_covered": "poste non couvert", "position_unknown": "poste inconnu",
                    "missing_values": "données manquantes", "no_wellness_today": "pas de questionnaire du jour", "no_data": "aucune donnée",
                    "model_unavailable": "modèle indisponible", "invalid_inputs": "données invalides"}
LEVEL_LABELS = {"critical": "prioritaire", "attention": "attention", "info": "information"}
MEDICAL_DATES_TOOLS = {"return_dates"}


# ------------------------------------------------------------------ formatage
def num(value: Any, digits: int = 1) -> str:
    if value is None:
        return "non disponible"
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else str(round(value))
        return text.replace(".", ",")
    return str(value)


def day(value: Any) -> str:
    if value is None:
        return "date inconnue"
    if isinstance(value, datetime):
        return value.astimezone(UTC).strftime("%d/%m/%Y") if value.tzinfo else value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def today_label() -> str:
    return date.today().strftime("%d/%m/%Y")


def result(tool: str, title: str, facts: list[str], *, status: str = "ok", notes: list[str] | None = None,
           table: dict | None = None, chart: dict | None = None, sources: list[str] | None = None,
           as_of: str | None = None, subject: str | None = None, exact_only: bool = False) -> dict:
    """``exact_only`` : agregats collectifs que le modele 3B lisait mal lors des essais (repartitions, bilans
    multi-periodes) ; la reponse est alors la synthese structuree exacte, sans redaction."""
    return {"tool": tool, "title": title, "status": status, "facts": facts, "notes": notes or [], "table": table,
            "chart": chart, "sources": sources or [], "as_of": as_of or today_label(), "subject": subject,
            "exact_only": exact_only}


def signed(value: float | None) -> str:
    if value is None:
        return "non calculable"
    text = num(round(value, 1))
    return text if text.startswith("-") else f"+{text}"


def direction(now, before) -> str:
    if now is None or before is None:
        return "évolution non calculable"
    return "en hausse" if now > before else "en baisse" if now < before else "stable"


def zones_text(z: dict) -> str:
    """Repartition ACWR en phrase simple : seules les zones non vides sont citees (le modele lisait mal les zeros)."""
    labels = [("low", "en sous-charge"), ("optimal", "en zone habituelle"), ("watch", "en zone à surveiller"), ("high", "en zone élevée")]
    present = [f"{z[k]} joueur(s) {label}" for k, label in labels if z.get(k)]
    empty = [label for k, label in labels if not z.get(k)]
    text = "Point clé : répartition ACWR — " + (", ".join(present) if present else "aucun joueur classé")
    if z.get("insufficient"):
        text += f", et {z['insufficient']} joueur(s) non classé(s) faute d'historique suffisant"
    if empty:
        text += " ; personne " + " ni ".join(empty)
    return text


def higher(label: str, names: list[str], values: list, unit: str = "") -> str:
    """Comparaison calculee par le backend (le modele ne compare rien lui-meme)."""
    if any(v is None for v in values):
        return f"Point clé : {label} non comparable (donnée manquante)"
    if values[0] == values[1]:
        return f"Point clé : {label} identique ({num(values[0], 2)}{unit})"
    i = 0 if values[0] > values[1] else 1
    return f"Point clé : {label} — valeur la plus élevée pour {names[i]} ({num(values[i], 2)}{unit} contre {num(values[1 - i], 2)}{unit})"


def refuse(tool: str, message: str) -> dict:
    return result(tool, "Accès refusé", [message], status="forbidden")


def name_of(player: Player) -> str:
    return f"{player.first_name} {player.last_name}"


def _subject(access: AssistantAccess, player: Player) -> str:
    return "vous" if access.role == "player" else name_of(player)


# ------------------------------------------------------------------ IPG et dimensions
def _performance(db: Session, access: AssistantAccess, player: Player) -> dict:
    return player_space.performance(db, player, visible=access.visible_dimensions)


def ipg(db: Session, access: AssistantAccess, player: Player, **_: Any) -> dict:
    perf = _performance(db, access, player)
    score = perf["ipg"]
    start, end = perf["periods"]["recent"]
    facts = [f"Joueur : {name_of(player)}",
             f"Période récente : du {day(start)} au {day(end)} ({perf['period_days']} jours)"]
    if score["value"] is not None:
        facts.append(f"IPG : {num(score['value'])} sur 100 (statut {score['status']}, confiance {score.get('confidence_label') or 'non précisée'}, "
                     f"couverture {num(score.get('coverage'))} %)")
    else:
        facts.append(f"IPG non calculé : {score.get('message') or 'données insuffisantes'}")
    facts.append(f"IPG de la période précédente : {num(score.get('previous_value'))}"
                 + (" sur 100" if score.get("previous_value") is not None else ""))
    if score["value"] is not None and score.get("previous_value") is not None:
        delta = score["value"] - score["previous_value"]
        word = "en hausse" if delta > 0 else "en baisse" if delta < 0 else "stable"
        facts.insert(0, f"Point clé : IPG {word}, de {num(score['previous_value'])} à {num(score['value'])} sur 100 ({signed(delta)} points, "
                        f"{perf['period_days']} jours contre les {perf['period_days']} jours précédents)")
    rows = []
    for dim in perf["dimensions"]:
        if dim["status"] == "restricted":
            continue
        rows.append([dim["label"], dim["score"], dim.get("previous_score")])
        facts.append(f"Dimension {dim['label']} : {num(dim['score'])}" + (" sur 100" if dim["score"] is not None else " (non évaluée)")
                     + f" ({direction(dim['score'], dim.get('previous_score'))} ; période précédente {num(dim.get('previous_score'))})")
    history = score.get("history") or []
    chart = None
    if any(h["value"] is not None for h in history):
        chart = {"type": "line", "title": f"IPG par fenêtre de {score.get('history_window_days', 30)} jours",
                 "categories": [day(h["end"]) for h in history], "y_max": 100,
                 "series": [{"name": "IPG", "data": [h["value"] for h in history]}]}
        known = [h for h in history if h["value"] is not None]
        facts.append("Historique (graphique, fenêtres glissantes de 30 jours, différentes de la période de 45 jours) : " + " ; ".join(f"au {day(h['end'])} : {num(h['value'])}" for h in known)
                     + (f" ({len(history) - len(known)} fenêtre(s) sans IPG faute de données)" if len(known) < len(history) else ""))
        # pas de second « point cle » sur l'historique : deux fenetres differentes (45 j / 30 j) induisaient le modele en erreur
    notes = [score.get("disclaimer") or "Pondérations provisoires."]
    if access.visible_dimensions is not None:
        notes.append("Calculé uniquement sur les dimensions autorisées pour votre profil.")
    return result("ipg", "IPG et sept dimensions", facts, notes=notes, chart=chart,
                  table={"columns": ["Dimension", "Score /100", "Période précédente"], "rows": rows},
                  sources=["Statistiques de match", "Charge et questionnaires (selon autorisation)", "Méthodologie IPG"],
                  subject=_subject(access, player))


def dimension(db: Session, access: AssistantAccess, player: Player, dimension_key: str | None = None, **_: Any) -> dict:
    if dimension_key is None:
        return result("dimension", "Dimension non précisée",
                      ["Dimension non précisée : technique, tactique, physique, charge physiologique, bien-être, disponibilité ou discipline."],
                      status="empty")
    visible = access.visible_dimensions
    if visible is not None and dimension_key not in visible:
        return refuse("dimension", f"La dimension {DIMENSIONS[dimension_key]} n'est pas accessible à votre profil.")
    perf = _performance(db, access, player)
    dim = next((d for d in perf["dimensions"] if d["key"] == dimension_key), None)
    if dim is None or dim["status"] == "restricted":
        return refuse("dimension", f"La dimension {DIMENSIONS[dimension_key]} n'est pas accessible.")
    recent, previous = perf["periods"]["recent"], perf["periods"]["previous"]
    facts = [f"Joueur : {name_of(player)}",
             f"Dimension {dim['label']} : {num(dim['score'])}" + (" sur 100" if dim["score"] is not None else " (non évaluée)")
             + f" du {day(recent[0])} au {day(recent[1])}",
             f"Période précédente (du {day(previous[0])} au {day(previous[1])}) : {num(dim.get('previous_score'))}"]
    if dim["score"] is not None and dim.get("previous_score") is not None:
        facts.append(f"Variation : {num(round(dim['score'] - dim['previous_score'], 1))} points")
    rows = []
    for ind in dim.get("indicators") or []:
        unit = f" {ind['unit']}" if ind.get("unit") else ""
        trend = {"up": "en hausse", "down": "en baisse", "stable": "stable"}.get(ind.get("trend"), "comparaison impossible")
        rows.append([ind["label"], ind.get("value"), ind.get("previous"), ind.get("unit") or "", trend])
        facts.append(f"Indicateur {ind['label']} : {num(ind.get('value'))}{unit} (précédent {num(ind.get('previous'))}{unit}, {trend})")
    down = [r[0] for r in rows if r[4] == "en baisse"]
    up = [r[0] for r in rows if r[4] == "en hausse"]
    facts.insert(1, "Point clé : indicateurs en baisse : " + (", ".join(down) or "aucun") + " ; en hausse : " + (", ".join(up) or "aucun"))
    history = perf["ipg"].get("history") or []
    chart = None
    values = [h["dimensions"].get(dimension_key) for h in history]
    known = [(h, v) for h, v in zip(history, values) if v is not None]
    if len(known) >= 2:
        facts.insert(1, f"Point clé : score de la dimension par fenêtre de 30 jours : {num(known[-2][1])} (au {day(known[-2][0]['end'])}) puis "
                        f"{num(known[-1][1])} (au {day(known[-1][0]['end'])}), soit {signed(known[-1][1] - known[-2][1])} points")
    if any(v is not None for v in values):
        chart = {"type": "line", "title": f"Dimension {dim['label']} par fenêtre de {perf['ipg'].get('history_window_days', 30)} jours",
                 "categories": [day(h["end"]) for h in history], "y_max": 100, "series": [{"name": dim["label"], "data": values}]}
    notes = ["Une variation s'explique par les indicateurs ci-dessus ; le score dépend aussi des références par poste.",
             "Seuils et pondérations provisoires (indicateur d'aide à l'analyse, sans valeur médicale)."]
    return result("dimension", f"Dimension {dim['label']}", facts, notes=notes, chart=chart,
                  table={"columns": ["Indicateur", "Récent", "Précédent", "Unité", "Tendance"], "rows": rows},
                  sources=["Méthodologie IPG", "Données de la dimension"], subject=_subject(access, player))


# ------------------------------------------------------------------ statistiques
STAT_ROWS = [("matches", "Matchs"), ("minutes", "Minutes"), ("goals", "Buts"), ("assists", "Passes décisives"),
             ("shots", "Tirs"), ("pass_accuracy", "Précision de passe (%)"), ("duel_success", "Duels gagnés (%)"),
             ("dribble_success", "Dribbles réussis (%)"), ("xg", "xG"), ("yellow_cards", "Cartons jaunes")]


def player_stats(db: Session, access: AssistantAccess, player: Player, **_: Any) -> dict:
    # memes calculs que l'espace PLAYER (perimetre STAFF deja verifie par ``run``)
    totals = player_space.statistics(db, player)["totals"] or {}
    if not totals.get("matches"):
        return result("player_stats", "Statistiques de match", [f"Joueur : {name_of(player)}", "Aucun match joué enregistré."],
                      status="empty", subject=_subject(access, player))
    facts = [f"Joueur : {name_of(player)}"] + [f"{label} : {num(totals.get(key))}" for key, label in STAT_ROWS]
    chart = {"type": "bar", "title": "Pourcentages de réussite", "categories": ["Passes", "Duels", "Dribbles"], "y_max": 100,
             "series": [{"name": name_of(player), "data": [totals.get("pass_accuracy"), totals.get("duel_success"), totals.get("dribble_success")]}]}
    return result("player_stats", "Statistiques de match", facts, chart=chart,
                  table={"columns": ["Indicateur", "Valeur"], "rows": [[label, totals.get(key)] for key, label in STAT_ROWS]},
                  sources=["Statistiques individuelles des matchs joués"], subject=_subject(access, player))


COMPARE_KEYS = [("minutes", "minutes jouées", ""), ("goals", "buts", ""), ("assists", "passes décisives", ""),
                ("pass_accuracy", "précision de passe", " %"), ("duel_success", "duels gagnés", " %"), ("xg", "xG (buts attendus)", ""),
                ("yellow_cards", "cartons jaunes", "")]


def compare(db: Session, access: AssistantAccess, players: list[Player], periods: list | None = None, **_: Any) -> dict:
    """Comparaison deterministe de deux joueurs : memes periode, filtres et methode pour le texte, le tableau et le graphique."""
    if len(players) != 2:
        return result("compare", "Comparaison", ["Indiquez deux joueurs de vos équipes affectées."], status="empty")
    period = periods[0] if periods else None
    data = staff_analytics.compare_players(db, access.staff, [p.id for p in players],
                                           period.start if period else None, period.end if period else None)
    rows_data = data["players"]
    names = [r["name"] for r in rows_data]
    start, end = data["period"]
    label = period.label if period else "90 derniers jours (période par défaut)"
    facts = [f"Période commune aux deux joueurs : {label}, du {day(start)} au {day(end)} (statistiques, IPG et dimensions)"]
    facts.append("Lecture : chaque indicateur est comparé séparément ; aucune conclusion globale sur le « meilleur » joueur n'est tirée de ces chiffres")
    ipgs = [r["ipg"].get("value") for r in rows_data]
    facts.append(higher("IPG sur cette période", names, ipgs, " sur 100") if None not in ipgs else
                 "Point clé : IPG non comparable sur cette période : " + ", ".join(
                     f"{n} {num(v) + ' sur 100' if v is not None else 'non publié (couverture insuffisante)'}" for n, v in zip(names, ipgs)))
    table_rows = [["IPG (sur 100)", *ipgs]]
    for key, row_label in STAT_ROWS:
        table_rows.append([row_label, *[(r["totals"] or {}).get(key) for r in rows_data]])
    for key, text, unit in COMPARE_KEYS:
        values = [(r["totals"] or {}).get(key) for r in rows_data]
        line = higher(text, names, values, unit)
        if key == "yellow_cards" and None not in values and values[0] != values[1]:
            line += " (moins de cartons = meilleure discipline)"
        facts.append(line)
    dims = [d for d in rows_data[0]["dimensions"] if d.get("status") != "restricted"]
    chart = None
    if dims:
        labels = [d["label"] for d in dims]
        series = []
        for r in rows_data:
            by_key = {d["key"]: d["score"] for d in r["dimensions"]}
            series.append({"name": r["name"], "data": [by_key.get(d["key"]) for d in dims]})
        chart = {"type": "bar", "title": f"Dimensions de l'IPG (sur 100, {label})", "categories": labels, "y_max": 100, "series": series}
        not_rated = []
        for i, dim_label in enumerate(labels):
            values = [s["data"][i] for s in series]
            table_rows.append([f"Dimension {dim_label} (sur 100)", *values])
            if None in values:
                not_rated.append(dim_label)
            else:
                facts.append(higher(f"dimension {dim_label}", names, values, " sur 100"))
        if not_rated:
            facts.append("Dimensions non évaluées pour au moins un joueur (données insuffisantes, jamais remplacées par zéro) : " + ", ".join(not_rated))
    for r in rows_data:
        if not r["totals"]:
            facts.append(f"{r['name']} : aucun match joué sur cette période (statistiques non disponibles, jamais remplacées par zéro)")
    notes = ["Même période, mêmes filtres et même méthode pour le texte, le tableau et le graphique. Comparer des joueurs de postes "
             "différents a une portée limitée : les références sont établies par poste."]
    if len({r.get("position_group") for r in rows_data}) > 1:
        notes.append("Les deux joueurs n'appartiennent pas au même groupe de postes.")
    return result("compare", "Comparaison de joueurs", facts, notes=notes, chart=chart, exact_only=True,
                  table={"columns": ["Indicateur", *names], "rows": table_rows}, sources=["Statistiques de match", "Méthodologie IPG"],
                  subject=" et ".join(names))


# ------------------------------------------------------------------ matchs
def _match_row(m) -> list:
    score = f"{m.goals_for}-{m.goals_against}" if m.goals_for is not None and m.goals_against is not None else "—"
    return [day(m.kickoff_at), m.team.name if m.team else "", m.opponent, "domicile" if m.is_home else "extérieur", score,
            RESULT_LABELS.get(match_result(m) or "", "à jouer" if m.status == MatchStatus.SCHEDULED else "—")]


def matches(db: Session, access: AssistantAccess, player: Player | None = None, scope: str = "both", **_: Any) -> dict:
    if access.role == "player":
        team_ids = [access.player.team_id] if access.player.team_id else []
    elif access.role == "staff":
        team_ids = list(access.team_ids)
    else:
        team_ids = list(db.scalars(select(Team.id).where(Team.status == TeamStatus.ACTIVE)))
    all_matches = staff_space.team_matches(db, team_ids)
    now = datetime.now(UTC)
    upcoming = [m for m in all_matches if m.status == MatchStatus.SCHEDULED and m.kickoff_at >= now][:5]
    played = [m for m in all_matches if m.status == MatchStatus.PLAYED][-5:]
    facts, rows = [], []
    if scope in ("upcoming", "both"):
        if upcoming:
            for m in upcoming:
                facts.append(f"Prochain match : {day(m.kickoff_at)} à {m.kickoff_at.astimezone(UTC).strftime('%H:%M')} UTC, "
                             f"{'à domicile' if m.is_home else 'à l’extérieur'} ({'domicile' if m.is_home else 'extérieur'}), "
                             f"{m.team.name if m.team else ''} contre {m.opponent}, {m.competition or ''}")
        else:
            facts.append("Aucun match programmé à venir.")
        rows += [_match_row(m) for m in upcoming]
    if scope in ("past", "both"):
        if played:
            for m in played:
                facts.append(f"Match joué le {day(m.kickoff_at)} : {m.team.name if m.team else ''} {m.goals_for}-{m.goals_against} "
                             f"contre {m.opponent} ({RESULT_LABELS.get(match_result(m) or '', 'score non saisi')})")
            wins = sum(match_result(m) == "W" for m in played)
            draws = sum(match_result(m) == "D" for m in played)
            losses = sum(match_result(m) == "L" for m in played)
            facts.append(f"Bilan des {len(played)} derniers matchs joués : {wins} victoire(s), {draws} nul(s), {losses} défaite(s)")
        else:
            facts.append("Aucun match joué enregistré.")
        rows += [_match_row(m) for m in reversed(played)]
    chart = None
    if scope in ("past", "both") and played:
        chart = {"type": "bar", "title": "Buts marqués et encaissés", "categories": [f"{day(m.kickoff_at)[:5]} {m.opponent}" for m in played],
                 "series": [{"name": "Marqués", "data": [m.goals_for for m in played]},
                            {"name": "Encaissés", "data": [m.goals_against for m in played]}]}
    status = "ok" if rows else "empty"
    return result("matches", "Matchs", facts, status=status, chart=chart,
                  table={"columns": ["Date", "Équipe", "Adversaire", "Lieu", "Score", "Résultat"], "rows": rows} if rows else None,
                  sources=["Calendrier et résultats des équipes " + ("du joueur" if access.role == "player" else "autorisées")])


# ------------------------------------------------------------------ charge
def training(db: Session, access: AssistantAccess, player: Player | None = None, **_: Any) -> dict:
    if access.role == "player":
        data = player_space.trainings(db, player)
        s = data["summary"]
        facts = [f"Point clé : charge aiguë de {num(s['acute_load'])} UA sur les 7 derniers jours ; charge chronique de "
                 f"{num(s['chronic_load'])} UA par semaine en moyenne sur 28 jours ; ACWR {num(s['acwr'], 2)} "
                 f"({ACWR_LABELS.get(s['acwr_zone'] or '', 'non calculé')})",
                 f"Séances réalisées : {num(s['completed'])}", f"Taux de présence : {num(s['attendance_rate'])} %",
                 f"RPE moyen : {num(s['avg_rpe'])}", f"Charge aiguë (7 jours, sRPE) : {num(s['acute_load'])} UA",
                 f"Charge chronique (28 jours, moyenne hebdomadaire) : {num(s['chronic_load'])} UA",
                 f"ACWR : {num(s['acwr'], 2)} ({ACWR_LABELS.get(s['acwr_zone'] or '', 'non calculé')})",
                 f"Monotonie (7 jours) : {D.read_monotony(s['monotony'])}", f"Séances chargées sur 28 jours : {num(s['sessions_28d'])}",
                 f"RPE en attente de saisie : {num(s['pending_rpe'])}"]
        weekly = data["weekly_load"]
        chart = {"type": "bar", "title": "Charge hebdomadaire (UA, sRPE)", "categories": [day(w["week"])[:5] for w in weekly],
                 "series": [{"name": "Charge", "data": [w["load"] for w in weekly]}]}
        return result("training", "Entraînements et charge", facts, chart=chart, notes=data["rules"][:2], exact_only=True,
                      sources=["Séances, présences et RPE"], subject="vous")
    data = staff_analytics.load_overview(db, access.staff)
    rows = data["players"]
    if player is not None:
        row = next((r for r in rows if str(r["player_id"]) == str(player.id)), None)
        if row is None:
            return result("training", "Charge", [f"Aucune donnée de charge pour {name_of(player)}."], status="empty")
        facts = [f"Joueur : {row['name']}", f"Charge aiguë (7 jours) : {num(row['acute_load'])} UA",
                 f"Charge chronique (moyenne hebdomadaire sur 28 jours) : {num(row['chronic_load'])} UA par semaine",
                 f"Point clé : ACWR (Acute:Chronic Workload Ratio, charge aiguë / charge chronique) {D.read_acwr(row['acwr'])}",
                 f"Point clé : monotonie sur 7 jours {D.read_monotony(row['monotony'])}",
                 f"Séances sur la période ({data['days']} jours) : {num(row['sessions'])}",
                 f"Distance totale : {num(row['distance_km'])} km",
                 f"RPE moyen : {num(row['avg_rpe'])} sur 10 (effort perçu ; FootPerf ne définit pas de RPE anormal)"]
        table = {"columns": ["Indicateur", "Valeur", "Lecture"],
                 "rows": [["Charge aiguë (7 j, UA)", row["acute_load"], "somme des sRPE des 7 derniers jours"],
                          ["Charge chronique (UA / semaine)", row["chronic_load"], "moyenne hebdomadaire sur 28 jours"],
                          ["ACWR", row["acwr"], ACWR_LABELS.get(row["acwr_zone"] or "", "non calculé")],
                          ["Monotonie (7 j)", row["monotony"], "élevée" if (row["monotony"] or 0) > D.MONOTONY_HIGH else "non élevée (≤ 2)" if row["monotony"] is not None else "non calculée"],
                          ["Séances", row["sessions"], f"{data['days']} derniers jours"]]}
        return result("training", "Charge d'entraînement", facts, table=table, notes=data["rules"][:2], exact_only=True,
                      sources=["Séances, présences et RPE"], subject=row["name"])
    z, s = data["zones"], data["summary"]
    facts = [f"Période : {data['days']} derniers jours, {len(rows)} joueurs",
             f"Séances sur les {data['days']} derniers jours : {num(s['sessions'])}", f"Distance totale sur la période : {num(s['total_distance_km'])} km",
             f"Charge hebdomadaire moyenne par joueur : {num(s['avg_week_load'])} UA",
             zones_text(z)]
    top = sorted([r for r in rows if r["acwr"] is not None], key=lambda r: -r["acwr"])[:5]
    if top:
        facts.insert(0, f"Point clé : ACWR le plus élevé de l'effectif : {top[0]['name']} ({num(top[0]['acwr'], 2)}, "
                        f"{ACWR_LABELS.get(top[0]['acwr_zone'] or '', 'zone inconnue')})")
    for r in top:
        facts.append(f"{r['name']} : ACWR {num(r['acwr'], 2)}, zone « {ACWR_LABELS.get(r['acwr_zone'] or '', 'inconnue')} »")
    monos = [r["monotony"] for r in rows if r.get("monotony") is not None]
    if monos:
        above = sorted((r for r in rows if (r.get("monotony") or 0) > D.MONOTONY_HIGH), key=lambda r: -r["monotony"])
        facts.append(f"Point clé : monotonie sur 7 jours calculée pour {len(monos)} joueur(s), de {num(min(monos), 2)} à {num(max(monos), 2)} ; "
                     + (f"au-dessus du seuil de 2 (monotonie élevée) : " + ", ".join(f"{r['name']} ({num(r['monotony'], 2)})" for r in above)
                        if above else "aucun joueur au-dessus du seuil de 2 (pas de monotonie élevée)"))
    weekly = data["weekly"]
    chart = {"type": "bar", "title": "Charge hebdomadaire de l'effectif (UA)", "categories": [day(w["week"])[:5] for w in weekly],
             "series": [{"name": "Charge", "data": [w["load"] for w in weekly]}]}
    table = {"columns": ["Joueur", "ACWR", "Zone", "Charge aiguë (UA)", "Séances"],
             "rows": [[r["name"], r["acwr"], ACWR_LABELS.get(r["acwr_zone"] or "", "—"), r["acute_load"], r["sessions"]] for r in top]}
    return result("training", "Charge de l'effectif", facts, chart=chart, table=table, notes=data["rules"][:2], exact_only=True,
                  sources=["Séances, présences et RPE des équipes affectées"])


# ------------------------------------------------------------------ bien-etre (sans commentaire libre)
def wellbeing(db: Session, access: AssistantAccess, player: Player | None = None, **_: Any) -> dict:
    if access.role == "player":
        data = player_space.wellness_overview(db, player, days=30)
        rec = player_space.recovery(db, player)
        a7, ap = data["averages_7d"], data["averages_period"]
        facts = [f"Questionnaires remplis sur {data['period_days']} jours : {num(data['completed_days'])}",
                 f"Questionnaire du jour : {'rempli' if data['today_entry'] else 'non rempli'}",
                 f"Score de bien-être moyen sur 7 jours : {num(a7.get('score'))} sur 25 {HIGH_GOOD} (sur 30 jours : {num(ap.get('score'))})",
                 f"Sommeil moyen sur 7 jours : {num(a7.get('sleep_hours'))} h", f"Fatigue moyenne sur 7 jours : {num(a7.get('fatigue'))} sur 5 {LOW_GOOD}",
                 f"Douleurs musculaires moyennes sur 7 jours : {num(a7.get('soreness'))} sur 5 {LOW_GOOD}", f"Stress moyen sur 7 jours : {num(a7.get('stress'))} sur 5 {LOW_GOOD}"]
        trend_labels = {"score": "score de bien-être", "sleep_hours": "durée du sommeil", "sleep_quality": "qualité du sommeil",
                        "fatigue": "fatigue", "soreness": "douleurs musculaires", "stress": "stress"}
        for key, trend in (rec.get("trends") or {}).items():
            facts.append(f"Tendance {trend_labels.get(key, key)} : récent {num(trend.get('recent'))}, précédent {num(trend.get('previous'))} ({trend.get('meaning') or trend.get('trend')})")
        series = [e for e in reversed(data["entries"])][-14:]
        chart = {"type": "line", "title": "Score de bien-être (sur 25)", "categories": [day(e["entry_date"])[:5] for e in series], "y_max": 25,
                 "series": [{"name": "Score", "data": [e["score"] for e in series]}]} if series else None
        return result("wellbeing", "Bien-être et récupération", facts, chart=chart, notes=[rec.get("disclaimer") or ""],
                      sources=["Vos questionnaires de bien-être"], status="ok" if data["completed_days"] else "empty", subject="vous")
    data = staff_analytics.wellness_overview(db, access.staff)
    if player is not None:
        row = next((r for r in data["players"] if str(r["player_id"]) == str(player.id)), None)
        if row is None:
            return result("wellbeing", "Bien-être", [f"Aucun questionnaire pour {name_of(player)}."], status="empty")
        facts = [f"Joueur : {row['name']}", f"Réponses sur 7 jours : {num(row['responses_7d'])}",
                 f"Score moyen sur 7 jours : {num(row['avg_7d'])} sur 25", f"Score moyen sur 30 jours : {num(row['avg_30d'])} sur 25"]
        entry = row.get("entry")
        if entry:
            facts.append(f"Questionnaire du jour : score {num(entry.get('score'))} sur 25, fatigue {num(entry.get('fatigue'))} sur 5, "
                         f"sommeil {num(entry.get('sleep_hours'))} h, douleurs {num(entry.get('soreness'))} sur 5")
        else:
            facts.append("Pas de questionnaire aujourd'hui.")
        return result("wellbeing", "Bien-être", facts, sources=["Questionnaires de bien-être (scores, sans commentaire)"], subject=row["name"])
    t7, p7 = data["trend_7d"], data["previous_7d"]
    facts = [f"Point clé : score moyen de bien-être {direction(t7.get('score'), p7.get('score'))} : {num(t7.get('score'))} sur 25 sur 7 jours "
             f"contre {num(p7.get('score'))} les 7 jours précédents {HIGH_GOOD}",
             f"Taux de réponse aujourd'hui : {num(data['response_rate'])} %", f"Participation sur 7 jours : {num(data['participation_7d'])} %",
             f"Joueurs sans questionnaire aujourd'hui : {len(data['missing'])}",
             f"Score moyen sur 7 jours : {num(t7.get('score'))} sur 25 {HIGH_GOOD} (7 jours précédents : {num(p7.get('score'))})",
             f"Fatigue moyenne sur 7 jours : {num(t7.get('fatigue'))} sur 5 {LOW_GOOD}", f"Sommeil moyen sur 7 jours : {num(t7.get('sleep_hours'))} h",
             f"Douleurs moyennes sur 7 jours : {num(t7.get('soreness'))} sur 5 {LOW_GOOD}"]
    series = [s for s in data["series"] if s.get("score") is not None]
    chart = {"type": "line", "title": "Score moyen de bien-être de l'effectif (sur 25)", "categories": [day(s["date"])[:5] for s in series],
             "y_max": 25, "series": [{"name": "Score moyen", "data": [s["score"] for s in series]}]} if series else None
    return result("wellbeing", "Bien-être de l'effectif", facts, chart=chart, notes=["Les commentaires libres ne sont jamais transmis à l'assistant."],
                  sources=["Questionnaires de bien-être des équipes affectées (scores, sans commentaire)"])


# ------------------------------------------------------------------ IA (etape 12)
def _insights(db: Session, access: AssistantAccess, player: Player) -> dict:
    insights = ai_service.player_insights(db, player, access.ai_capabilities)
    caps = access.ai_capabilities
    mods = insights["modules"]
    trend = []
    if "performance" in mods or "profile" in mods:
        trend = ai_recommendations.ipg_trend(db, player, datetime.fromisoformat(insights["computed_at"]).date(), access.visible_dimensions)
    rules = player_space.recommendations(db, player) if access.role == "player" else None
    insights["recommendations"] = ai_recommendations.build(insights, trend, caps, "player" if access.role == "player" else "staff", rules)
    return insights


def ai_results(db: Session, access: AssistantAccess, player: Player, **_: Any) -> dict:
    if not ai_service.allowed_modules(access.ai_capabilities):
        return refuse("ai_results", "Votre profil ne donne accès à aucun module IA.")
    insights = _insights(db, access, player)
    facts = [f"Joueur : {name_of(player)}", f"Calcul du {day(insights['computed_at'])}"]
    rows = []
    for name, mod in insights["modules"].items():
        d = mod["data"]
        if name == "performance":
            if mod["available"]:
                facts.append(f"Estimation expérimentale de performance (échelle PlayeRank, ni IPG ni note sur 100) : {num(d['prediction'], 4)}, "
                             f"{d['band']} de la moyenne d'apprentissage ; erreur absolue moyenne du modèle en test : "
                             f"{num(d['reference']['test_mae'], 4)} (moyenne des erreurs passées, pas un intervalle de confiance)")
                facts.append(f"Prochain match concerné : contre {d['match']['opponent']} le {day(d['match']['kickoff_at'])} ; "
                             f"{d['history']['previous_matches']} match(s) antérieur(s) utilisés")
            else:
                facts.append(f"Estimation de performance indisponible : {mod['message']}")
        elif name == "profile":
            if mod["available"]:
                group = {"DF": "défenseurs", "MD": "milieux", "FW": "attaquants"}.get(d.get("role") or "", "son groupe de postes")
                facts.append(f"Profil statistique le plus proche : « {d['profile']} »" + (" (joueur atypique, profil indicatif)" if mod["status"] == "atypical" else "")
                             + f" ; nom d'un des 3 profils appris parmi les {group} (regroupement K-Means expérimental, frontières floues). "
                             "Ce nom décrit un style statistique, pas le poste réel du joueur ; la distance au profil n'est pas une probabilité")
            else:
                facts.append(f"Profil de jeu indisponible : {mod['message']}")
        elif name == "vigilance":
            if mod["available"]:
                facts.append(f"Vigilance charge et récupération : niveau {d.get('level')}")
                for ind in d.get("indicators") or []:
                    facts.append(f"Indicateur {ind.get('label')} : {num(ind.get('value'), 2)}")
                for flag in d.get("flags") or []:
                    facts.append(f"Signal de vigilance : {flag.get('message')}")
                facts.append("Aucune probabilité de blessure n'est calculée (modèle non validé).")
            else:
                facts.append(f"Vigilance indisponible : {mod['message']}")
        elif name == "fatigue":
            if mod["available"]:
                facts.append(f"Écarts de fatigue et récupération (questionnaire du {day(d['evaluated_date'])}) : "
                             f"{FATIGUE_LABELS.get(d.get('level') or '', d.get('level'))}, score {num(d.get('score'), 2)} "
                             f"(seuils expérimentaux non validés cliniquement : {num((d.get('thresholds') or {}).get('unusual'), 2)} et {num((d.get('thresholds') or {}).get('marked'), 2)})")
                facts.append("Un écart à l'habitude n'est ni un diagnostic ni une mesure physiologique de la fatigue")
                for f in d.get("factors") or []:
                    if abs(f.get("z") or 0) >= 2:
                        facts.append(f"Facteur {f['label']} : écart z {num(f.get('z'), 1)} ({f.get('direction')})")
            else:
                facts.append(f"Écarts de fatigue indisponibles : {mod['message']}")
        rows.append([{"performance": "Estimation de performance", "profile": "Profil de jeu", "vigilance": "Vigilance",
                      "fatigue": "Écarts de fatigue"}[name], AI_STATUS_LABELS.get(mod["status"], mod["status"]), mod["message"]])
    hidden = [m for m in ai_service.MODULES if m not in insights["modules"]]
    notes = ["Modèles expérimentaux : aide à l'échange avec le staff, sans valeur médicale."]
    if hidden and access.role != "player":
        notes.append("Certains modules ne sont pas accessibles à votre profil.")
    return result("ai_results", "Résultats des modules IA", facts, notes=notes,
                  table={"columns": ["Module", "Statut", "Message"], "rows": rows},
                  sources=["Modules IA de l'étape 12 (" + ", ".join(insights["modules"]) + ")"],
                  as_of=day(insights["computed_at"]), subject=_subject(access, player))


def advice(db: Session, access: AssistantAccess, player: Player, **_: Any) -> dict:
    if not ai_service.allowed_modules(access.ai_capabilities):
        return refuse("recommendations", "Votre profil ne donne accès à aucun module IA.")
    insights = _insights(db, access, player)
    recs = insights["recommendations"]
    facts = [f"Joueur : {name_of(player)}"]
    rows = []
    for item in recs["items"]:
        facts.append(f"Recommandation ({PRIORITY_LABELS.get(item['priority'], item['priority'])}) : {item['title']}. {item['description']} Déclencheurs : {'; '.join(item['triggers'])}")
        rows.append([PRIORITY_LABELS.get(item["priority"], item["priority"]), item["title"], "; ".join(item["triggers"])])
    for rule in recs["rules"]:
        facts.append(f"Rappel par règle ({PRIORITY_LABELS.get(rule['priority'], rule['priority'])}) : {rule['title']}. {rule.get('message') or ''}")
        rows.append([PRIORITY_LABELS.get(rule["priority"], rule["priority"]), rule["title"], rule.get("rule") or ""])
    if not rows:
        facts.append("Aucune recommandation active : aucun signal ne le justifie pour le moment.")
    return result("recommendations", "Recommandations personnalisées", facts, status="ok" if rows else "empty",
                  notes=[recs["disclaimer"]], table={"columns": ["Priorité", "Recommandation", "Déclencheurs"], "rows": rows} if rows else None,
                  sources=["Moteur de recommandations déterministe", "Modules IA autorisés"], as_of=day(recs["computed_at"]),
                  subject=_subject(access, player))


# ------------------------------------------------------------------ STAFF : equipe
def attention(db: Session, access: AssistantAccess, **_: Any) -> dict:
    """Joueurs a suivre : chaque joueur recoit le niveau de son alerte la plus prioritaire (un joueur peut avoir
    plusieurs alertes de niveaux differents) ; nombre de joueurs et nombre d'alertes sont distingues."""
    data = staff_analytics.alerts(db, access.staff)
    items = [a for a in data["items"] if a["level"] in ("critical", "attention")]
    rank = {"critical": 0, "attention": 1}
    by_player: dict[str, list[dict]] = {}
    for a in items:
        by_player.setdefault(a["player_name"] or "Équipe", []).append(a)
    players = sorted(by_player.items(), key=lambda kv: (min(rank[a["level"]] for a in kv[1]), kv[0]))
    top = {name: min((a["level"] for a in alerts), key=rank.get) for name, alerts in players}
    crit = [n for n, lvl in top.items() if lvl == "critical"]
    att = [n for n, lvl in top.items() if lvl == "attention"]
    facts = [f"Point clé : {len(players)} joueur(s) à suivre, classés selon leur alerte la plus prioritaire — niveau prioritaire : "
             f"{', '.join(crit) if crit else 'aucun joueur'} ; niveau attention : {', '.join(att) if att else 'aucun joueur'}",
             f"Alertes (un joueur peut en avoir plusieurs) : {data['counts']['critical']} au niveau prioritaire, {data['counts']['attention']} "
             f"au niveau attention, {data['counts']['info']} au niveau information"]
    rows = []
    for name, alerts in players[:12]:
        alerts = sorted(alerts, key=lambda a: rank[a["level"]])
        facts.append(f"{name} (niveau global {LEVEL_LABELS[top[name]]}) : " + " ; ".join(
            f"{a['title']} ({a['detail']}, règle {a['rule']}, {LEVEL_LABELS[a['level']]})" for a in alerts))
        rows.append([name, LEVEL_LABELS[top[name]], len(alerts), " ; ".join(f"{a['title']} ({LEVEL_LABELS[a['level']]})" for a in alerts)])
    if not items:
        facts.append("Aucun joueur au niveau prioritaire ou attention selon les règles de votre profil.")
    return result("attention", "Joueurs à suivre", facts, status="ok", exact_only=True,
                  table={"columns": ["Joueur", "Niveau global", "Alertes", "Signaux"], "rows": rows} if rows else None,
                  notes=["Niveau global = alerte la plus prioritaire du joueur. Règles documentées de l'espace STAFF, filtrées selon votre profil ; "
                         "aucune décision automatique."],
                  sources=["Alertes de l'espace STAFF (charge, bien-être, disponibilité selon le profil)"])


def team_summary(db: Session, access: AssistantAccess, **_: Any) -> dict:
    data = staff_analytics.overview(db, access.staff)
    k = data["kpis"]
    facts = [f"Équipes affectées : {k['teams']}, joueurs : {k['players']}",
             f"Disponibilité : {k.get('available', 0)} disponible(s), {k.get('limited', 0)} limité(s), {k.get('unavailable', 0)} indisponible(s)",
             f"Calendrier des 30 derniers jours : {k['matches']} match(s) au calendrier, dont {k['matches_played']} déjà joué(s) ; {k['trainings']} séance(s)"]
    nm = data.get("next_match")
    facts.append(f"Prochain match : {nm['team_name']} contre {nm['title'].split(' ', 1)[-1]} ({'domicile' if nm['title'].startswith('vs') else 'extérieur'}) le {day(nm['starts_at'])}" if nm else "Aucun match programmé.")
    for r in data["recent_results"]:
        facts.append(f"Résultat du {day(r['date'])} : {r['team_name']} {r['goals_for']}-{r['goals_against']} contre {r['opponent']}")
    if "performance" in data:
        t = data["performance"]["team"]
        facts.append(f"Bilan depuis le début de la saison (toutes équipes affectées) : {t['played']} match(s) joué(s), {t['wins']} victoire(s), {t['draws']} nul(s), {t['losses']} défaite(s), "
                     f"{t['goals_for']} but(s) marqué(s), {t['goals_against']} encaissé(s), précision de passe {num(t['pass_accuracy'])} %")
    if "load" in data:
        z = data["load"]["zones"]
        facts.append(zones_text(z))
    if "wellness" in data:
        facts.append(f"Bien-être : taux de réponse du jour {num(data['wellness']['response_rate'])} %, score moyen 7 jours "
                     f"{num(data['wellness']['trend_7d'].get('score'))} sur 25")
    c = data["alerts"]["counts"]
    facts.append(f"Alertes : {c['critical']} au niveau prioritaire, {c['attention']} au niveau attention, {c['info']} au niveau information")
    positions = data["positions"]
    chart = {"type": "bar", "title": "Effectif par ligne", "categories": list(positions), "series": [{"name": "Joueurs", "data": list(positions.values())}]}
    return result("team_summary", "Synthèse de l'effectif", facts, chart=chart, exact_only=True,
                  sources=["Tableau de bord STAFF (sections autorisées par votre profil)"])


def team_stats(db: Session, access: AssistantAccess, **_: Any) -> dict:
    data = staff_analytics.statistics(db, access.staff)
    t = data["team"]
    facts = [f"Matchs joués : {t['played']} ({t['wins']} victoire(s), {t['draws']} nul(s), {t['losses']} défaite(s))",
             f"Buts marqués : {t['goals_for']}, encaissés : {t['goals_against']}",
             f"Précision de passe collective : {num(t['pass_accuracy'])} %", f"Duels gagnés : {num(t['duel_success'])} %"]
    top = sorted(data["players"], key=lambda p: (-(p["goals"] or 0), -(p["assists"] or 0)))[:5]
    for p in top:
        facts.append(f"{p['name']} : {p['goals']} but(s), {p['assists']} passe(s) décisive(s), {p['minutes']} min")
    groups = data["by_position"]
    chart = {"type": "bar", "title": "Précision de passe par ligne (%)", "categories": [g["group"] for g in groups], "y_max": 100,
             "series": [{"name": "Précision de passe", "data": [g["pass_accuracy"] for g in groups]}]} if groups else None
    return result("team_stats", "Statistiques collectives", facts, chart=chart,
                  table={"columns": ["Joueur", "Buts", "Passes déc.", "Minutes"], "rows": [[p["name"], p["goals"], p["assists"], p["minutes"]] for p in top]},
                  sources=["Statistiques des matchs joués des équipes affectées"])


# ------------------------------------------------------------------ ADMIN : agregats sans nom
def ai_status(db: Session, access: AssistantAccess, **_: Any) -> dict:
    status = ai_runtime.status()
    facts, rows = [], []
    for name, art in (status.get("modules") or {}).items():
        state = "chargé" if art.get("loaded") else "indisponible" if art.get("error") else "présent, non chargé" if art.get("present") else "absent"
        facts.append(f"Module {name} : {state} (artefact {art.get('artifact')})")
        rows.append([name, state, art.get("artifact")])
    versions = status.get("versions") or {}
    facts.append("Versions : " + ", ".join(f"{k} {v}" for k, v in versions.items()))
    facts.append("Aucune probabilité de blessure : le modèle prédictif de blessure n'est pas validé.")
    facts.append("Vigilance : règles déterministes, sans artefact.")
    return result("ai_status", "État des modules IA", facts, table={"columns": ["Module", "État", "Artefact"], "rows": rows},
                  sources=["État des artefacts IA (sans chargement)"])


def evaluable(db: Session, access: AssistantAccess, **_: Any) -> dict:
    players = list(db.scalars(select(Player).where(Player.status == RecordStatus.ACTIVE)))
    end = date.today()
    ranking = player_space.ipg_ranking(db, players, end - timedelta(days=44), end, access.visible_dimensions)
    with_ipg = sum(r["ipg"] is not None for r in ranking)
    computed_at = ai_service.now()
    statuses: dict[str, dict[str, int]] = {"performance": {}, "profile": {}}
    for p in players:
        mods = ai_service.player_insights(db, p, access.ai_capabilities, computed_at, only=("performance", "profile"))["modules"]
        for name, mod in mods.items():
            statuses[name][mod["status"]] = statuses[name].get(mod["status"], 0) + 1
    labels = {"ok": "évaluable", "atypical": "atypique", "insufficient_history": "historique insuffisant",
              "position_not_covered": "poste non couvert", "no_upcoming_match": "aucun match programmé",
              "model_unavailable": "modèle indisponible", "error": "erreur"}
    perf_ok = statuses["performance"].get("ok", 0)
    prof_ok = statuses["profile"].get("ok", 0) + statuses["profile"].get("atypical", 0)
    facts = [f"Point clé : sur {len(players)} joueurs actifs, IPG publié pour {with_ipg}, estimation de performance pour {perf_ok}, "
             f"profil de jeu pour {prof_ok}",
             f"Joueurs actifs : {len(players)}", f"IPG publié (45 derniers jours, dimensions autorisées) : {with_ipg} joueur(s)"]
    rows = [["IPG", "publié", with_ipg], ["IPG", "non publié", len(players) - with_ipg]]
    for module, counts in statuses.items():
        title = "Estimation de performance" if module == "performance" else "Profil de jeu"
        facts.append(f"{title} : " + ", ".join(f"{labels.get(k, k)} {v}" for k, v in sorted(counts.items())))
        rows += [[title, labels.get(k, k), v] for k, v in sorted(counts.items())]
    chart = {"type": "bar", "title": "Joueurs évaluables", "categories": ["IPG", "Performance estimée", "Profil de jeu"],
             "series": [{"name": "Évaluables", "data": [with_ipg, statuses["performance"].get("ok", 0),
                                                         statuses["profile"].get("ok", 0) + statuses["profile"].get("atypical", 0)]},
                        {"name": "Non évaluables", "data": [len(players) - with_ipg,
                                                            len(players) - statuses["performance"].get("ok", 0),
                                                            len(players) - statuses["profile"].get("ok", 0) - statuses["profile"].get("atypical", 0)]}]}
    return result("evaluable", "Joueurs évaluables", facts, chart=chart, table={"columns": ["Indicateur", "Statut", "Joueurs"], "rows": rows},
                  notes=["Agrégats sans nom. Les écarts de fatigue et la vigilance (données déclaratives) ne sont pas fournis à l'ADMIN par l'assistant."],
                  sources=["Joueurs actifs", "Méthodologie IPG", "Modules IA performance et profil"])


def global_stats(db: Session, access: AssistantAccess, **_: Any) -> dict:
    from app.api.routes.dashboard import admin_dashboard  # agregats ADMIN existants (lecture seule)

    data = admin_dashboard(access.user, db)
    k = data["kpis"]
    facts = [f"Joueurs : {k['players']}", f"Équipes actives : {k['teams']}", f"Membres du staff : {k['staff']}",
             f"Comptes actifs : {k['active_accounts']}", f"Matchs : {k['matches']} dont {k['matches_played']} joué(s)",
             f"Séances : {k['trainings']}", f"Taux de disponibilité : {num(k['availability_rate'])} %",
             f"Joueurs indisponibles : {k['unavailable_players']} (motif non détaillé)"]
    positions = data["charts"]["positions"]
    chart = {"type": "bar", "title": "Joueurs par ligne", "categories": [p["label"] for p in positions],
             "series": [{"name": "Joueurs", "data": [p["value"] for p in positions]}]}
    return result("global_stats", "Statistiques globales", facts, chart=chart, sources=["Tableau de bord ADMIN (agrégats)"])


# ------------------------------------------------------------------ catalogue
@dataclass(frozen=True)
class Tool:
    name: str
    label: str
    description: str
    roles: frozenset[str]
    capabilities: tuple[Capability, ...]  # STAFF / ADMIN : toutes requises (le joueur : ses propres donnees)
    player: str  # "none" | "required" | "optional" | "pair"
    handler: Callable[..., dict]


def _t(name, label, description, roles, caps, player, handler) -> Tool:
    return Tool(name, label, description, frozenset(roles), tuple(caps), player, handler)


TOOLS: dict[str, Tool] = {t.name: t for t in [
    _t("ipg", "IPG", "Évolution de l'IPG et des sept dimensions d'un joueur", ("player", "staff"), (PERF,), "required", ipg),
    _t("dimension", "Dimension", "Explique la variation d'une dimension (indicateurs récents et précédents)", ("player", "staff"), (PERF,), "required", dimension),
    _t("player_stats", "Statistiques", "Statistiques de match d'un joueur (buts, passes, minutes)", ("player", "staff"), (PERF,), "required", player_stats),
    _t("compare", "Comparaison", "Compare deux joueurs des équipes affectées", ("staff",), (PERF,), "pair", compare),
    _t("matches", "Matchs", "Matchs passés (résultats) et prochains matchs", ("player", "staff", "admin"), (), "none", matches),
    _t("training", "Charge", "Entraînements et charge (sRPE, ACWR) d'un joueur ou de l'effectif", ("player", "staff"), (LOAD,), "optional", training),
    _t("wellbeing", "Bien-être", "Bien-être et récupération déclarés (scores, sans commentaire)", ("player", "staff"), (WELL,), "optional", wellbeing),
    _t("ai_results", "Résultats IA", "Résultats des modules IA d'un joueur", ("player", "staff"), (), "required", ai_results),
    _t("recommendations", "Recommandations", "Recommandations personnalisées d'un joueur", ("player", "staff"), (), "required", advice),
    _t("attention", "Joueurs à suivre", "Joueurs nécessitant une attention particulière", ("staff",), (), "none", attention),
    _t("team_summary", "Synthèse", "Synthèse de l'effectif", ("staff",), (), "none", team_summary),
    _t("team_stats", "Statistiques collectives", "Statistiques collectives de l'équipe", ("staff",), (PERF,), "none", team_stats),
    _t("ai_status", "État IA", "État des modules IA", ("admin",), (), "none", ai_status),
    _t("evaluable", "Évaluables", "Nombre de joueurs évaluables par l'IPG et les modules IA", ("admin",), (), "none", evaluable),
    _t("global_stats", "Statistiques globales", "Statistiques globales de la plateforme", ("admin",), (), "none", global_stats),
]}


def allowed_tools(access: AssistantAccess) -> list[Tool]:
    out = []
    for tool in TOOLS.values():
        if access.role not in tool.roles:
            continue
        if access.role != "player" and not all(c in access.capabilities for c in tool.capabilities):
            continue
        if tool.name in ("ai_results", "recommendations") and not ai_service.allowed_modules(access.ai_capabilities):
            continue
        if tool.name in MEDICAL_DATES_TOOLS and not (access.role == "staff" and access.staff.can(Capability.VIEW_MEDICAL)):
            continue  # dates de retour enregistrees : capacite applicative view_medical requise (staff medical)
        out.append(tool)
    return out


def forbidden_reason(access: AssistantAccess, name: str) -> str | None:
    """Motif de refus explicite (``None`` si l'outil est autorise)."""
    tool = TOOLS.get(name)
    if tool is None:
        return "Cette demande ne correspond à aucune fonction de l'assistant."
    if tool in allowed_tools(access):
        return None
    if access.role == "admin" and name in ("training", "wellbeing"):
        return ("L'assistant ne fournit pas à l'administrateur les données individuelles de charge ni de bien-être déclaré "
                "(douleurs, fatigue, sommeil) : seuls des agrégats sans nom sont disponibles.")
    if access.role == "admin":
        return "L'assistant ADMIN fournit des agrégats de la plateforme ; consultez la fiche joueur pour le détail autorisé."
    if name in MEDICAL_DATES_TOOLS:
        return ("Les échéances de retour enregistrées dans le suivi médical sont réservées au staff médical. "
                "La disponibilité partageable (indisponible ou non, avec les dates) reste consultable.")
    if access.role == "staff" and PERF in tool.capabilities and PERF not in access.capabilities:
        return ("Les indicateurs de performance (IPG, classements, statistiques de match, comparaisons) ne sont pas accessibles "
                "à votre profil.")
    if access.role == "staff" and (LOAD in tool.capabilities or WELL in tool.capabilities):
        return ("Les données individuelles de charge et de bien-être ne sont pas accessibles à votre profil "
                "(seuls les profils entraîneur, préparateur physique et médical y ont accès).")
    if access.role == "player":
        if name == "compare":
            return ("La comparaison entre deux joueurs est réservée au staff. Je peux comparer vos propres matchs "
                    "(« Compare mes deux derniers matchs ») ou deux périodes (« Compare novembre et décembre »).")
        return ("Les analyses collectives, classements et données des autres joueurs sont réservés au staff. "
                "Je peux analyser vos propres performances, matchs, charge, bien-être et recommandations.")
    return "Votre profil ne permet pas d'accéder à ces données."


def players_in_scope(db: Session, access: AssistantAccess) -> list[Player]:
    if access.role == "player":
        return [access.player]
    if access.role == "staff":
        return staff_space.team_players(db, access.team_ids)
    return []


def run(db: Session, access: AssistantAccess, name: str, *, players: list[Player] | None = None, **args: Any) -> dict:
    """Execute un outil apres controle du role, des capacites et du perimetre (defense en profondeur)."""
    reason = forbidden_reason(access, name)
    if reason:
        return refuse(name, reason)
    tool = TOOLS[name]
    players = players or []
    if access.role == "player":
        players = [access.player]  # jamais un autre joueur, quel que soit le message
    elif access.role == "staff":
        for p in players:
            access.staff.player(db, p.id)  # 403 hors equipes affectees
    if tool.player == "required":
        if not players:
            return result(name, "Joueur non précisé", ["Précisez le joueur (nom tel qu'il apparaît dans vos équipes affectées)."], status="empty")
        return tool.handler(db, access, players[0], **args)
    if tool.player == "pair":
        return tool.handler(db, access, players[:2], **args)
    if tool.player == "optional":
        return tool.handler(db, access, players[0] if players else (access.player if access.role == "player" else None), **args)
    return tool.handler(db, access, **args)


__all__ = ["TOOLS", "Tool", "allowed_tools", "forbidden_reason", "players_in_scope", "run", "DIMENSIONS", "POSITION_GROUPS"]

# Analyses deterministes de l'etape 14 : elles s'enregistrent dans TOOLS a l'import.
import app.chatbot.analyses  # noqa: E402,F401
