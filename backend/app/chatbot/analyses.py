"""Analyses sportives deterministes du Coach Assistant (etape 14).

Tous les calculs sont faits ici, a partir des services existants ; le modele de langage ne fait que les
expliquer. Chaque resultat precise :
- la periode demandee et la periode reellement couverte par les donnees ;
- le critere explicite de tout classement ou de toute comparaison ;
- les donnees absentes (jamais remplacees par zero) et les limites d'interpretation.

Le perimetre (joueur, equipes affectees, capacites) est deja verifie par ``tools.run`` ; aucune fonction
n'ecrit en base ni ne lit de dossier medical ou de commentaire libre.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean, pstdev
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import tools as ai_tools
from app.chatbot.access import AssistantAccess
from app.chatbot.periods import Period, coverage_note, previous_period, season_start
from app.chatbot.tools import (ACWR_LABELS, LOW_GOOD, higher, name_of, num, result, signed, today_label)
from app.models.sport import (POSITION_GROUPS, Match, MatchPlayerStat, MatchStatus, Player, RecordStatus, Team, TeamStatus, TrainingAttendance,
                              TrainingSession, TrainingStatus)
from app.permissions.scopes import Capability
from app.services import ipg, player_space, staff_analytics, staff_space

_GROUP_CODE = {"Gardiens": "GK", "Défenseurs": "DF", "Milieux": "MD", "Attaquants": "FW"}
POSITION_GROUP = {pos: _GROUP_CODE[label] for pos, label in POSITION_GROUPS.items()}
GROUP_LABELS = {"GK": "Gardiens", "DF": "Défenseurs", "MD": "Milieux", "FW": "Attaquants"}
MIN_MINUTES_RANK = 180  # deux matchs complets : en dessous, un taux par 90 min n'est pas comparable
STRENGTH_PCT, WEAK_PCT = 65, 35  # centiles d'indicateur (referentiel du poste) : point fort / axe de progression
DEFAULT_DAYS = 45

# Pistes de travail par indicateur : prudentes, sans prescription ; a construire avec le staff.
IMPROVE_TIPS = {
    "pass_accuracy": "travail de passe sous pression et de prise d'information avant la réception (exercices de conservation)",
    "passes_p90": "participation au jeu : appels de balle et orientation du corps pour offrir des solutions",
    "dribbles_p90": "situations de 1 contre 1 à l'entraînement, choix du moment pour éliminer",
    "dribble_success": "qualité de la conduite et du premier contrôle en situation de 1 contre 1",
    "shots_p90": "présence dans la zone de finition et volume de frappes à l'entraînement",
    "duel_success": "placement du corps et anticipation dans les duels, avec le préparateur et l'entraîneur",
    "minutes_share": "temps de jeu : dépend des choix de l'entraîneur ; à aborder lors d'un échange avec le staff",
    "top_speed": "travail de vitesse uniquement si la récupération et la charge le permettent, avec le préparateur physique",
    "avg_distance": "volume de course : à ajuster avec le préparateur physique selon la charge récente",
    "avg_sprints": "répétition d'efforts intenses : à planifier avec le préparateur physique selon la charge récente",
    "training_attendance": "régularité de la présence aux séances",
    "card_free": "maîtrise des fautes et des contestations",
}
PHYSICAL_KPIS = {"top_speed", "avg_distance", "avg_sprints"}


# ------------------------------------------------------------------ periodes
def _window(periods: list[Period] | None, default_days: int = DEFAULT_DAYS) -> Period:
    if periods:
        return periods[0]
    today = date.today()
    return Period(today - timedelta(days=default_days - 1), today, f"{default_days} derniers jours (période par défaut)")


def _period_text(period: Period) -> str:
    return f"Période demandée : {period.label}"


# ------------------------------------------------------------------ donnees de match
def _ratio(part: float | None, whole: float | None) -> float | None:
    return round(100 * part / whole, 1) if part is not None and whole else None


def _player_rows(db: Session, player: Player, period: Period) -> list[dict]:
    """Lignes match par match du joueur (matchs joues uniquement), dans la periode ou les N derniers matchs."""
    stats = player_space._played_stats(db, player, date_from=period.start, date_to=period.end)
    stats.sort(key=lambda s: s.match.kickoff_at)
    if period.last_matches:
        stats = stats[-period.last_matches:]
    rows = []
    for s in stats:
        m = s.match
        result_code = None
        if m.goals_for is not None and m.goals_against is not None:
            result_code = "V" if m.goals_for > m.goals_against else "N" if m.goals_for == m.goals_against else "D"
        rows.append({
            "date": m.kickoff_at.date(), "opponent": m.opponent, "home": m.is_home, "result": result_code,
            "score": f"{m.goals_for}-{m.goals_against}" if m.goals_for is not None else None,
            "minutes": s.minutes, "goals": s.goals, "assists": s.assists, "decisive": s.goals + s.assists,
            "shots": s.shots, "shots_on_target": s.shots_on_target, "passes": s.passes_attempted,
            "pass_accuracy": _ratio(s.passes_completed, s.passes_attempted), "duel_success": _ratio(s.duels_won, s.duels),
            "dribble_success": _ratio(s.dribbles_completed, s.dribbles_attempted), "tackles": s.tackles,
            "interceptions": s.interceptions, "xg": s.xg, "xa": s.xa, "cards": s.yellow_cards + s.red_cards,
        })
    return rows


def _match_label(row: dict) -> str:
    venue = "domicile" if row["home"] else "extérieur"
    return f"{row['date']:%d/%m} {row['opponent']} ({venue})"


def _covered(period: Period, rows: list[dict]) -> list[str]:
    facts = [_period_text(period)]
    if rows:
        first, last = rows[0]["date"], rows[-1]["date"]
        facts.append(f"Données couvertes : {len(rows)} match(s) du {first:%d/%m/%Y} au {last:%d/%m/%Y}")
        note = coverage_note(period, first, last)
        if note:
            facts.append(note)
    return facts


def _mean(values: list) -> float | None:
    clean = [v for v in values if v is not None]
    return round(mean(clean), 1) if clean else None


def _sum(values: list) -> float | None:
    clean = [v for v in values if v is not None]
    return round(sum(clean), 2) if clean else None


MATCH_COLUMNS = ["Match", "Résultat", "Min", "Buts", "Passes déc.", "Tirs cadrés", "Passes (%)", "Duels (%)", "xG", "xA"]


def _match_table(rows: list[dict]) -> dict:
    return {"columns": MATCH_COLUMNS, "rows": [
        [_match_label(r), f"{r['result'] or ''} {r['score'] or ''}".strip() or None, r["minutes"], r["goals"], r["assists"],
         r["shots_on_target"], r["pass_accuracy"], r["duel_success"], r["xg"], r["xa"]] for r in rows]}


def _trend(rows: list[dict], key: str, label: str, unit: str = "") -> str:
    """Tendance d'un indicateur : moyenne de la premiere moitie des matchs contre la seconde (au moins 4 matchs)."""
    values = [r[key] for r in rows if r[key] is not None]
    if len(values) < 4:
        return f"Point clé : {label} — pas assez de matchs ({len(values)}) pour parler de tendance (au moins 4 requis)"
    half = len(values) // 2
    before, after = round(mean(values[:half]), 1), round(mean(values[-half:]), 1)
    gap = after - before
    word = "stable" if abs(gap) < 2 else "en hausse" if gap > 0 else "en baisse"
    return (f"Point clé : {label} {word} ({num(before)}{unit} en moyenne sur les {half} premiers matchs, "
            f"{num(after)}{unit} sur les {half} derniers ; seuil de stabilité ± 2)")


def match_log(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None,
              metric: str | None = None, **_: Any) -> dict:
    """Performances match par match d'un joueur (periode ou N derniers matchs), tendance et graphique."""
    period = _window(periods, default_days=365) if periods else Period(season_start(date.today()), date.today(),
                                                                        "depuis le début de la saison (période par défaut)")
    rows = _player_rows(db, player, period)
    subject = _subject(access, player)
    if not rows:
        return result("match_log", "Performances match par match", [f"Joueur : {name_of(player)}", _period_text(period),
                      "Aucun match joué enregistré sur cette période."], status="empty", subject=subject)
    facts = [f"Joueur : {name_of(player)}"] + _covered(period, rows)
    facts.append(f"Total : {sum(r['goals'] for r in rows)} but(s), {sum(r['assists'] for r in rows)} passe(s) décisive(s), "
                 f"{sum(r['shots_on_target'] for r in rows)} tir(s) cadré(s), {sum(r['minutes'] for r in rows)} minutes")
    facts.append(f"Moyennes par match : précision de passe {num(_mean([r['pass_accuracy'] for r in rows]))} %, "
                 f"duels gagnés {num(_mean([r['duel_success'] for r in rows]))} %")
    chosen = metric if metric in ("pass_accuracy", "duel_success", "dribble_success") else "pass_accuracy"
    labels = {"pass_accuracy": "Précision de passe", "duel_success": "Duels gagnés", "dribble_success": "Dribbles réussis"}
    if len(rows) == 1:
        r = rows[0]
        season = _player_rows(db, player, Period(season_start(date.today()), date.today(), "saison"))
        others = [x for x in season if x["date"] != r["date"]]
        facts.insert(1, f"Point clé : {_match_label(r)}, {r['result'] or ''} {r['score'] or ''} — {r['minutes']} min, {r['goals']} but(s), "
                        f"{r['assists']} passe(s) décisive(s), {r['shots_on_target']} tir(s) cadré(s), précision de passe {num(r['pass_accuracy'])} %, "
                        f"duels gagnés {num(r['duel_success'])} %")
        for key, label in (("pass_accuracy", "Précision de passe"), ("duel_success", "Duels gagnés")):
            avg = _mean([x[key] for x in others])
            if len(others) >= 3 and avg is not None and r[key] is not None:
                gap = round(r[key] - avg, 1)
                word = "proche de" if abs(gap) < 2 else "au-dessus de" if gap > 0 else "en dessous de"
                facts.append(f"Point clé : {label} {word} sa moyenne de la saison ({num(r[key])} % contre {num(avg)} % sur {len(others)} autres matchs)")
        facts.append("Un seul match : le graphique ne montre qu'un point, aucune évolution n'est mesurable.")
    else:
        facts.insert(1, _trend(rows, chosen, labels[chosen], " %"))
    xg_rows = [r for r in rows if r["xg"] is not None]
    facts.append(f"xG (buts attendus, en buts) renseignés pour {len(xg_rows)} match(s) sur {len(rows)}")
    if metric in ("goals", "assists", "decisive", "shots_on_target", "xg"):
        names = {"goals": "Buts", "assists": "Passes décisives", "decisive": "Buts + passes décisives",
                 "shots_on_target": "Tirs cadrés", "xg": "xG (buts attendus)"}
        chart = {"type": "bar", "title": f"{names[metric]} par match", "categories": [f"{r['date']:%d/%m}" for r in rows],
                 "series": [{"name": names[metric], "data": [r[metric] for r in rows]}]}
    else:
        chart = {"type": "line", "title": "Réussite par match (%)", "categories": [f"{r['date']:%d/%m}" for r in rows], "y_max": 100,
                 "series": [{"name": "Précision de passe", "data": [r["pass_accuracy"] for r in rows]},
                            {"name": "Duels gagnés", "data": [r["duel_success"] for r in rows]}]}
    return result("match_log", "Performances match par match", facts, chart=chart, table=_match_table(rows),
                  notes=["Valeurs saisies par le staff pour chaque match ; une case « non disponible » n'est pas un zéro."],
                  sources=["Statistiques individuelles des matchs joués"], subject=subject)


BEST_CRITERION = ("actions décisives (buts + passes décisives), puis buts attendus et passes attendues (xG + xA), "
                  "puis précision de passe")


def _best_key(r: dict) -> tuple:
    return (r["decisive"], (r["xg"] or 0) + (r["xa"] or 0), r["pass_accuracy"] or 0)


def best_match(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    period = periods[0] if periods else Period(season_start(date.today()), date.today(), "depuis le début de la saison")
    rows = _player_rows(db, player, period)
    subject = _subject(access, player)
    if not rows:
        return result("best_match", "Meilleur match", [_period_text(period), "Aucun match joué enregistré."], status="empty", subject=subject)
    ranked = sorted(rows, key=_best_key, reverse=True)
    best = ranked[0]
    avg_pass = _mean([r["pass_accuracy"] for r in rows])
    facts = [f"Point clé : meilleur match selon le critère explicite : {_match_label(best)}, "
             f"{best['goals']} but(s), {best['assists']} passe(s) décisive(s), {best['shots_on_target']} tir(s) cadré(s), "
             f"précision de passe {num(best['pass_accuracy'])} % (moyenne de la période : {num(avg_pass)} %)",
             f"Critère de classement : {BEST_CRITERION}", f"Joueur : {name_of(player)}"] + _covered(period, rows)
    if len(rows) > 1 and _best_key(ranked[0]) == _best_key(ranked[1]):
        facts.append(f"Égalité avec {_match_label(ranked[1])} selon ce critère")
    return result("best_match", "Meilleur match", facts, table=_match_table(ranked[:5]),
                  notes=["Il n'existe pas de note de match dans FootPerf : le critère ci-dessus est un choix explicite, "
                         "pas une évaluation globale de la performance."],
                  sources=["Statistiques individuelles des matchs joués"], subject=subject)


COMPARE_KEYS = [("minutes", "Minutes", ""), ("goals", "Buts", ""), ("assists", "Passes décisives", ""),
                ("shots_on_target", "Tirs cadrés", ""), ("pass_accuracy", "Précision de passe", " %"),
                ("duel_success", "Duels gagnés", " %"), ("dribble_success", "Dribbles réussis", " %"),
                ("xg", "xG (buts attendus)", ""), ("xa", "xA (passes attendues)", "")]


def compare_matches(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Compare deux matchs du joueur (par defaut ses deux derniers matchs joues)."""
    count = 2
    rows = _player_rows(db, player, Period(None, date.today(), "2 derniers matchs", last_matches=count))
    subject = _subject(access, player)
    if len(rows) < 2:
        return result("compare_matches", "Comparaison de matchs", ["Moins de deux matchs joués : comparaison impossible."],
                      status="empty", subject=subject)
    a, b = rows[-2], rows[-1]
    names = [_match_label(a), _match_label(b)]
    facts = [f"Joueur : {name_of(player)}", f"Matchs comparés : {names[0]} puis {names[1]}"]
    for key, label, unit in COMPARE_KEYS:
        if a[key] is None or b[key] is None:
            facts.append(f"{label} : non comparable (donnée manquante sur un des matchs)")
        elif a[key] == b[key]:
            facts.append(f"{label} : identique ({num(a[key], 2)}{unit})")
        else:
            word = "en hausse" if b[key] > a[key] else "en baisse"
            facts.append(f"Point clé : {label} {word} au dernier match ({num(a[key], 2)}{unit} puis {num(b[key], 2)}{unit})")
    chart = {"type": "bar", "title": "Réussite (%) sur les deux matchs", "categories": ["Passes", "Duels", "Dribbles"], "y_max": 100,
             "series": [{"name": n, "data": [r["pass_accuracy"], r["duel_success"], r["dribble_success"]]} for n, r in zip(names, (a, b))]}
    table = {"columns": ["Indicateur", names[0], names[1]], "rows": [[label + unit.replace(" %", " (%)"), a[key], b[key]]
                                                                    for key, label, unit in COMPARE_KEYS]}
    return result("compare_matches", "Comparaison de deux matchs", facts, chart=chart, table=table,
                  notes=["Deux matchs ne suffisent pas à établir une tendance : contexte, adversaire et temps de jeu diffèrent."],
                  sources=["Statistiques individuelles des matchs joués"], subject=subject)


def _agg(rows: list[dict]) -> dict:
    minutes = sum(r["minutes"] for r in rows)
    per90 = (lambda total: round(total * 90 / minutes, 2) if minutes else None)
    return {"matches": len(rows), "minutes": minutes, "goals": sum(r["goals"] for r in rows), "assists": sum(r["assists"] for r in rows),
            "decisive_p90": per90(sum(r["decisive"] for r in rows)), "shots_on_target": sum(r["shots_on_target"] for r in rows),
            "pass_accuracy": _mean([r["pass_accuracy"] for r in rows]), "duel_success": _mean([r["duel_success"] for r in rows]),
            "xg": _sum([r["xg"] for r in rows]), "xa": _sum([r["xa"] for r in rows])}


AGG_ROWS = [("matches", "Matchs joués", ""), ("minutes", "Minutes", ""), ("goals", "Buts", ""), ("assists", "Passes décisives", ""),
            ("decisive_p90", "Actions décisives par 90 min", ""), ("shots_on_target", "Tirs cadrés", ""),
            ("pass_accuracy", "Précision de passe moyenne", " %"), ("duel_success", "Duels gagnés moyens", " %"),
            ("xg", "xG cumulés (buts attendus)", ""), ("xa", "xA cumulés (passes attendues)", "")]


def compare_periods(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Compare deux periodes du joueur : statistiques de match et IPG de chaque periode (memes regles)."""
    subject = _subject(access, player)
    if periods and len(periods) == 1 and (before := previous_period(periods[0])) is not None:
        # une seule periode (« et le mois precedent ? ») : comparee a la periode precedente de meme duree
        periods = [before, periods[0]]
    if not periods or len(periods) < 2:
        return result("compare_periods", "Comparaison de périodes", ["Indiquez deux périodes, par exemple « novembre et décembre »."],
                      status="empty", subject=subject)
    p1, p2 = periods[0], periods[1]
    r1, r2 = _player_rows(db, player, p1), _player_rows(db, player, p2)
    a1, a2 = _agg(r1), _agg(r2)
    facts = [f"Joueur : {name_of(player)}", f"Périodes comparées : {p1.label} ({a1['matches']} match(s)) et {p2.label} ({a2['matches']} match(s))"]
    visible = access.visible_dimensions
    ipg_values = []
    for p in (p1, p2):
        _, res = player_space.player_ipg(db, player, p.start, p.end, visible)
        ipg_values.append(res["value"])
    if all(v is not None for v in ipg_values):
        word = "en hausse" if ipg_values[1] > ipg_values[0] else "en baisse" if ipg_values[1] < ipg_values[0] else "stable"
        facts.insert(0, f"Point clé : IPG {word} ({num(ipg_values[0])} sur {p1.label}, {num(ipg_values[1])} sur {p2.label}, sur 100)")
    else:
        facts.append("IPG : non calculable sur au moins une des deux périodes (données insuffisantes)")
    for key, label, unit in AGG_ROWS[2:]:
        v1, v2 = a1[key], a2[key]
        if v1 is None or v2 is None:
            facts.append(f"{label} : non comparable (donnée manquante)")
        elif v1 != v2:
            facts.append(f"Point clé : {label} {'en hausse' if v2 > v1 else 'en baisse'} ({num(v1, 2)}{unit} puis {num(v2, 2)}{unit})")
    if min(a1["matches"], a2["matches"]) < 2:
        facts.append("Au moins une période compte moins de deux matchs : comparaison très fragile")
    table = {"columns": ["Indicateur", p1.label, p2.label], "rows": [["IPG (sur 100)", ipg_values[0], ipg_values[1]]] +
             [[label + unit.replace(" %", " (%)"), a1[key], a2[key]] for key, label, unit in AGG_ROWS]}
    chart = {"type": "bar", "title": "Moyennes par période (%)", "categories": ["Passes", "Duels"], "y_max": 100,
             "series": [{"name": p.label, "data": [a["pass_accuracy"], a["duel_success"]]} for p, a in ((p1, a1), (p2, a2))]}
    return result("compare_periods", "Comparaison de deux périodes", facts, chart=chart, table=table,
                  notes=["IPG recalculé sur chaque période avec les mêmes règles ; pondérations provisoires."],
                  sources=["Statistiques individuelles des matchs joués", "Méthodologie IPG"], subject=subject)


def period_stats(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Totaux du joueur sur une periode (ou depuis le debut de la saison par defaut)."""
    period = periods[0] if periods else Period(season_start(date.today()), date.today(), "depuis le début de la saison (période par défaut)")
    rows = _player_rows(db, player, period)
    subject = _subject(access, player)
    if not rows:
        return result("period_stats", "Statistiques de match", [f"Joueur : {name_of(player)}", _period_text(period),
                      "Aucun match joué enregistré sur cette période."], status="empty", subject=subject)
    a = _agg(rows)
    facts = [f"Point clé : {a['goals']} but(s), {a['assists']} passe(s) décisive(s) et {a['shots_on_target']} tir(s) cadré(s) "
             f"en {a['matches']} match(s) ({a['minutes']} minutes)", f"Joueur : {name_of(player)}"] + _covered(period, rows)
    facts += [f"{label} : {num(a[key], 2)}{unit}" for key, label, unit in AGG_ROWS[4:]]
    chart = {"type": "bar", "title": "Buts et passes décisives par match", "categories": [f"{r['date']:%d/%m}" for r in rows],
             "series": [{"name": "Buts", "data": [r["goals"] for r in rows]}, {"name": "Passes décisives", "data": [r["assists"] for r in rows]}]}
    return result("period_stats", "Statistiques de match", facts, chart=chart, table=_match_table(rows),
                  notes=["xG et xA s'expriment en buts attendus ; ils ne sont pas saisis pour tous les matchs."],
                  sources=["Statistiques individuelles des matchs joués"], subject=subject)


# ------------------------------------------------------------------ points forts et axes de progression
def _subject(access: AssistantAccess, player: Player) -> str:
    return "vous" if access.role == "player" else name_of(player)


def _kpis(db: Session, access: AssistantAccess, player: Player, period: Period) -> tuple[list[dict], dict]:
    dims, res = player_space.player_ipg(db, player, period.start, period.end, access.visible_dimensions)
    return dims, res


def strengths(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Points forts et axes de progression : centiles des indicateurs dans le referentiel du poste (regle explicite)."""
    period = _window(periods, 90)
    dims, res = _kpis(db, access, player, period)
    subject = _subject(access, player)
    good, weak, field = [], [], []
    for d in dims:
        if d["status"] == "restricted":
            continue
        if d["key"] in ("technical", "tactical", "physical") and d["score"] is not None:
            field.append((d["score"], d["label"]))
        for k in d.get("kpis", []):
            if k.get("score") is None or d["key"] in ("medical", "physiological", "wellbeing"):
                continue
            item = (k["score"], f"{k['label']} ({num(k['value'])}{(' ' + k['unit']) if k['unit'] else ''}, centile {num(k['score'], 0)})", k["key"], d["label"])
            if k["score"] >= STRENGTH_PCT:
                good.append(item)
            elif k["score"] <= WEAK_PCT:
                weak.append(item)
    good.sort(reverse=True)
    weak.sort()
    facts = [f"Joueur : {name_of(player)} ({ipg.ROLE_LABELS.get(res.get('role'), 'poste non renseigné')})", _period_text(period)]
    facts.append("Point clé : points forts — " + ("; ".join(f"{t} [{dl}]" for _, t, _, dl in good[:4]) if good else "aucun indicateur au-dessus du seuil"))
    facts.append("Point clé : axes de progression — " + ("; ".join(f"{t} [{dl}]" for _, t, _, dl in weak[:4]) if weak else "aucun indicateur sous le seuil"))
    if field:
        low = min(field)
        facts.append(f"Point clé : dimension de terrain à travailler en priorité : {low[1]} ({num(low[0])} sur 100, "
                     f"la plus basse parmi {', '.join(f'{lbl} {num(sc)}' for sc, lbl in sorted(field))})")
    else:
        facts.append("Aucune dimension de terrain évaluée sur la période (données insuffisantes)")
    facts.append(f"Règle : point fort si centile ≥ {STRENGTH_PCT}, axe de progression si centile ≤ {WEAK_PCT}, dans le référentiel du poste")
    table = {"columns": ["Indicateur", "Dimension", "Centile (référentiel du poste)"],
             "rows": [[t.split(" (")[0], dl, round(sc)] for sc, t, _, dl in good + weak]}
    return result("strengths", "Points forts et axes de progression", facts, table=table,
                  notes=["Centiles calculés par rapport à des référentiels externes (expérimental) ; ce ne sont pas des notes."],
                  sources=["Méthodologie IPG (référentiels par poste)"], subject=subject)


def offense_defense(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Offensif ou defensif : ne conclut que si les deux volets disposent d'une reference comparable."""
    period = periods[0] if periods else Period(season_start(date.today()), date.today(), "depuis le début de la saison")
    rows = _player_rows(db, player, period)
    subject = _subject(access, player)
    if not rows:
        return result("offense_defense", "Profil offensif et défensif", [_period_text(period), "Aucun match joué enregistré."],
                      status="empty", subject=subject)
    minutes = sum(r["minutes"] for r in rows)
    per90 = (lambda key: round(sum((r[key] or 0) for r in rows) * 90 / minutes, 2) if minutes else None)
    dims, _ = _kpis(db, access, player, Period(period.start or date.today() - timedelta(days=364), period.end, period.label))
    offensive = [k for d in dims if d["status"] != "restricted" for k in d.get("kpis", []) if k["key"] in ("shots_p90", "dribbles_p90")
                 and k.get("score") is not None]
    facts = [
        "Point clé : comparaison offensif / défensif non concluante — FootPerf dispose de centiles de référence pour des indicateurs "
        "offensifs, mais d'aucun référentiel pour les actions défensives (tacles, interceptions) : les deux volets ne sont pas sur la même échelle",
        f"Joueur : {name_of(player)}", *_covered(period, rows),
        f"Offensif par 90 min : {num(per90('goals'), 2)} but(s), {num(per90('assists'), 2)} passe(s) décisive(s), "
        f"{num(per90('shots_on_target'), 2)} tir(s) cadré(s)",
        "Centiles offensifs (référentiel du poste) : " + (", ".join(f"{k['label']} {num(k['score'], 0)}" for k in offensive) or "non disponibles"),
        f"Défensif par 90 min (valeurs brutes, sans référence) : {num(per90('tackles'), 2)} tacle(s), {num(per90('interceptions'), 2)} interception(s), "
        f"duels gagnés {num(_mean([r['duel_success'] for r in rows]))} %",
    ]
    return result("offense_defense", "Profil offensif et défensif", facts,
                  notes=["Une conclusion exigerait des références défensives par poste, absentes des données actuelles."],
                  sources=["Statistiques individuelles des matchs joués", "Méthodologie IPG"], subject=subject)


def _recovery_flags(db: Session, access: AssistantAccess, player: Player) -> tuple[list[str], bool | None]:
    """Signaux de recuperation autorises (douleurs, fatigue declarees, ACWR) ; None si non consultable par ce profil."""
    if access.role != "player" and not (access.can(Capability.VIEW_WELLNESS) and access.can(Capability.VIEW_LOAD)):
        return [], None
    flags: list[str] = []
    entries = player_space._wellness_entries(db, player, since=date.today() - timedelta(days=6))
    if entries:
        last = entries[-1]
        if last.soreness >= 4:
            flags.append(f"douleurs musculaires déclarées élevées ({last.soreness}/5 le {last.entry_date:%d/%m})")
        if last.fatigue >= 4:
            flags.append(f"fatigue déclarée élevée ({last.fatigue}/5 le {last.entry_date:%d/%m})")
    load = player_space.trainings(db, player)["summary"]
    if load.get("acwr_zone") in ("watch", "high"):
        flags.append(f"ACWR {num(load['acwr'], 2)} ({ACWR_LABELS.get(load['acwr_zone'])})")
    return flags, bool(flags)


def improve(db: Session, access: AssistantAccess, player: Player, dimension_key: str | None = None,
            periods: list[Period] | None = None, **_: Any) -> dict:
    """Pistes de progression prudentes : indicateurs faibles de la dimension, sous reserve de l'etat de recuperation."""
    period = _window(periods, 90)
    dims, _ = _kpis(db, access, player, period)
    subject = _subject(access, player)
    candidates = [d for d in dims if d["status"] != "restricted" and d["key"] in ("technical", "tactical", "physical")]
    if dimension_key:
        candidates = [d for d in candidates if d["key"] == dimension_key]
        if not candidates:
            return result("improve", "Pistes de progression", ["Cette dimension n'est pas accessible ou pas évaluée pour ce joueur."],
                          status="empty", subject=subject)
    elif candidates:  # dimension la plus basse
        candidates = [min((d for d in candidates if d["score"] is not None), key=lambda d: d["score"], default=candidates[0])]
    flags, has_flags = _recovery_flags(db, access, player)
    facts = [f"Joueur : {name_of(player)}", _period_text(period)]
    rows = []
    for d in candidates:
        kpis = sorted((k for k in d.get("kpis", []) if k.get("score") is not None), key=lambda k: k["score"])
        facts.append(f"Dimension {d['label']} : {num(d['score'])} sur 100" if d["score"] is not None else f"Dimension {d['label']} : non évaluée")
        for k in kpis[:3]:
            tip = IMPROVE_TIPS.get(k["key"])
            if k["key"] in PHYSICAL_KPIS and has_flags:
                tip = "aucune intensification proposée tant que les signaux de récupération n'ont pas été évalués par le staff"
            if tip and k["score"] < STRENGTH_PCT:
                facts.append(f"Point clé : {k['label']} (centile {num(k['score'], 0)}) — piste : {tip}")
                rows.append([d["label"], k["label"], round(k["score"]), tip])
    if has_flags:
        facts.insert(0, "Point clé : priorité à l'échange avec le staff — signaux récents : " + "; ".join(flags) +
                     ". Aucune augmentation de charge n'est recommandée avant cette évaluation")
    elif has_flags is None:
        facts.append("État de récupération non consulté (non autorisé pour votre profil) : à vérifier avec le staff compétent")
    if not rows:
        facts.append("Aucun indicateur de cette dimension n'est sous le seuil de point fort : maintenir le travail actuel avec le staff")
    return result("improve", "Pistes de progression", facts,
                  table={"columns": ["Dimension", "Indicateur", "Centile", "Piste à discuter avec le staff"], "rows": rows} if rows else None,
                  notes=["Pistes générales à construire avec le staff : ni prescription, ni programme individualisé, ni avis médical."],
                  sources=["Méthodologie IPG", "Questionnaires et charge (si autorisés)"], subject=subject)


def prepare_match(db: Session, access: AssistantAccess, player: Player, **_: Any) -> dict:
    """Preparation du prochain match : calendrier, recuperation et charge (selon autorisation), pistes prudentes."""
    subject = _subject(access, player)
    upcoming = [m for m in staff_space.team_matches(db, [player.team_id] if player.team_id else [])
                if m.status == MatchStatus.SCHEDULED and m.kickoff_at.date() >= date.today()]
    facts = [f"Joueur : {name_of(player)}"]
    if upcoming:
        m = upcoming[0]
        facts.append(f"Point clé : prochain match le {m.kickoff_at:%d/%m/%Y à %H:%M} UTC, {'à domicile' if m.is_home else 'à l’extérieur'} "
                     f"({'domicile' if m.is_home else 'extérieur'}) contre {m.opponent}")
    else:
        facts.append("Aucun match programmé")
    flags, has_flags = _recovery_flags(db, access, player)
    if has_flags:
        facts.append("Point clé : signaux récents à présenter au staff avant le match : " + "; ".join(flags))
    elif has_flags is False:
        facts.append("Aucun signal récent de douleur ou de fatigue élevée déclarée, ACWR hors zone à surveiller")
    entries = player_space._wellness_entries(db, player, since=date.today())
    if access.role == "player" and not entries:
        facts.append("Questionnaire de bien-être du jour non rempli : le compléter aide le staff à suivre la récupération")
    facts += ["Pistes générales : sommeil régulier, hydratation, respect des consignes de récupération du staff, "
              "revue vidéo de l'adversaire si elle est proposée"]
    return result("prepare_match", "Préparation du prochain match", facts,
                  notes=["Conseils généraux, sans prescription ni décision de sélection ou de retour au jeu."],
                  sources=["Calendrier", "Questionnaires et charge (si autorisés)"], subject=subject)


# ------------------------------------------------------------------ analyses collectives (STAFF)
def _teams(access: AssistantAccess, team_id: UUID | None) -> list[UUID]:
    return list(access.staff.teams_filter(team_id))


def _team_rows(db: Session, team_ids: list[UUID], period: Period) -> list[dict]:
    """Matchs joues des equipes, avec les totaux d'equipe issus des statistiques individuelles."""
    matches = [m for m in staff_space.team_matches(db, team_ids, period.start, period.end) if m.status == MatchStatus.PLAYED
               and m.goals_for is not None]
    matches.sort(key=lambda m: m.kickoff_at)
    if period.last_matches:
        matches = matches[-period.last_matches:]
    ids = [m.id for m in matches]
    stats: dict[UUID, list[MatchPlayerStat]] = defaultdict(list)
    if ids:
        for s in db.scalars(select(MatchPlayerStat).where(MatchPlayerStat.match_id.in_(ids))):
            stats[s.match_id].append(s)
    rows = []
    for m in matches:
        st = stats[m.id]
        xg = [s.xg for s in st if s.xg is not None]
        rows.append({
            "match": m, "date": m.kickoff_at.date(), "opponent": m.opponent, "home": m.is_home, "team": m.team.name if m.team else "",
            "gf": m.goals_for, "ga": m.goals_against,
            "result": "V" if m.goals_for > m.goals_against else "N" if m.goals_for == m.goals_against else "D",
            "shots": sum(s.shots for s in st) if st else None, "sot": sum(s.shots_on_target for s in st) if st else None,
            "pass_accuracy": _ratio(sum(s.passes_completed for s in st), sum(s.passes_attempted for s in st)) if st else None,
            "duel_success": _ratio(sum(s.duels_won for s in st), sum(s.duels for s in st)) if st else None,
            "xg": round(sum(xg), 2) if xg else None, "stats": st,
        })
    return rows


TEAM_COLUMNS = ["Match", "Équipe", "Score", "Résultat", "Tirs", "Tirs cadrés", "Passes (%)", "Duels (%)", "xG"]


def _team_table(rows: list[dict]) -> dict:
    return {"columns": TEAM_COLUMNS, "rows": [[_match_label(r), r["team"], f"{r['gf']}-{r['ga']}", r["result"], r["shots"], r["sot"],
                                               r["pass_accuracy"], r["duel_success"], r["xg"]] for r in rows]}


def _team_agg(rows: list[dict]) -> dict:
    n = len(rows)
    return {"matches": n, "wins": sum(r["result"] == "V" for r in rows), "draws": sum(r["result"] == "N" for r in rows),
            "losses": sum(r["result"] == "D" for r in rows), "gf": sum(r["gf"] for r in rows), "ga": sum(r["ga"] for r in rows),
            "gf_pm": round(sum(r["gf"] for r in rows) / n, 2) if n else None, "ga_pm": round(sum(r["ga"] for r in rows) / n, 2) if n else None,
            "shots_pm": _mean([r["shots"] for r in rows]), "sot_pm": _mean([r["sot"] for r in rows]),
            "pass_accuracy": _mean([r["pass_accuracy"] for r in rows]), "duel_success": _mean([r["duel_success"] for r in rows]),
            "xg_pm": _mean([r["xg"] for r in rows])}


TEAM_AGG_ROWS = [("matches", "Matchs", ""), ("wins", "Victoires", ""), ("draws", "Nuls", ""), ("losses", "Défaites", ""),
                 ("gf_pm", "Buts marqués par match", ""), ("ga_pm", "Buts encaissés par match", ""),
                 ("shots_pm", "Tirs par match", ""), ("sot_pm", "Tirs cadrés par match", ""),
                 ("pass_accuracy", "Précision de passe", " %"), ("duel_success", "Duels gagnés", " %"), ("xg_pm", "xG par match", "")]


def _team_period(periods: list[Period] | None) -> Period:
    return periods[0] if periods else Period(season_start(date.today()), date.today(), "depuis le début de la saison (période par défaut)")


def _team_label(db: Session, team_ids: list[UUID]) -> str:
    names = [t.name for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))] if team_ids else []
    return ", ".join(sorted(names)) or "aucune équipe"


def team_performance(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None, **_: Any) -> dict:
    """Synthese des performances collectives sur une periode (resultats, tirs, passes, duels, xG, buteurs)."""
    period = _team_period(periods)
    team_ids = _teams(access, team_id)
    rows = _team_rows(db, team_ids, period)
    if not rows:
        return result("team_performance", "Performances collectives", [_period_text(period), "Aucun match joué sur cette période."], status="empty")
    a = _team_agg(rows)
    facts = [f"Point clé : bilan {a['wins']} victoire(s), {a['draws']} nul(s), {a['losses']} défaite(s) en {a['matches']} match(s) ; "
             f"{a['gf']} but(s) marqué(s) et {a['ga']} encaissé(s)", f"Équipe(s) : {_team_label(db, team_ids)}"] + _covered(period, rows)
    facts += [f"{label} : {num(a[key], 2)}{unit}" for key, label, unit in TEAM_AGG_ROWS[4:]]
    scorers = Counter()
    for r in rows:
        for s in r["stats"]:
            if s.goals:
                scorers[s.player_id] += s.goals
    if scorers:
        players = {p.id: p for p in db.scalars(select(Player).where(Player.id.in_(list(scorers))))}
        facts.append("Buteurs : " + ", ".join(f"{name_of(players[pid])} {g}" for pid, g in scorers.most_common(5)))
    chart = {"type": "bar", "title": "Buts marqués et encaissés par match", "categories": [f"{r['date']:%d/%m}" for r in rows],
             "series": [{"name": "Marqués", "data": [r["gf"] for r in rows]}, {"name": "Encaissés", "data": [r["ga"] for r in rows]}]}
    return result("team_performance", "Performances collectives", facts, chart=chart, table=_team_table(rows),
                  notes=["Totaux d'équipe = somme des statistiques individuelles saisies ; xG absents de certains matchs."],
                  sources=["Matchs et statistiques des équipes affectées"])


def compare_teams(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_ids: list[UUID] | None = None,
                  **_: Any) -> dict:
    """Comparaison de deux equipes sur une meme periode (agregats sportifs d'equipe, sans donnee individuelle sensible).

    ADMIN : toutes les equipes actives ; STAFF : uniquement ses equipes affectees."""
    period = _team_period(periods)
    if access.role == "admin":
        scope = list(db.scalars(select(Team.id).where(Team.status == TeamStatus.ACTIVE)))
    else:
        scope = list(access.staff.teams_filter(None))
    wanted = [t for t in (team_ids or []) if t in scope] or scope
    if len(wanted) < 2:
        return result("compare_teams", "Comparaison d'équipes", ["Indiquez deux équipes de votre périmètre (par exemple « Seniors et U19 »)."],
                      status="empty")
    teams = {t.id: t for t in db.scalars(select(Team).where(Team.id.in_(wanted[:2])))}
    ordered = [teams[t] for t in wanted[:2] if t in teams]
    aggs = []
    for team in ordered:
        rows = _team_rows(db, [team.id], period)
        aggs.append((team, rows, _team_agg(rows) if rows else None))
    names = [t.name for t, _, _ in aggs]
    facts = [_period_text(period) + (f" (du {period.start:%d/%m/%Y} au {period.end:%d/%m/%Y})" if period.start else ""),
             "Même période et même méthode pour les deux équipes : matchs joués avec score saisi ; moyennes par match"]
    table_rows = []
    keys = [("matches", "Matchs joués", ""), ("wins", "Victoires", ""), ("draws", "Nuls", ""), ("losses", "Défaites", ""),
            ("gf", "Buts marqués", ""), ("ga", "Buts encaissés", ""), ("gf_pm", "Buts marqués par match", ""),
            ("ga_pm", "Buts encaissés par match", ""), ("shots_pm", "Tirs par match", ""), ("sot_pm", "Tirs cadrés par match", ""),
            ("pass_accuracy", "Précision de passe (moyenne par match, %)", " %"), ("duel_success", "Duels gagnés (moyenne par match, %)", " %"),
            ("xg_pm", "xG par match", "")]
    detailed = access.role == "admin" or Capability.VIEW_PERFORMANCE in access.capabilities
    if not detailed:  # profil sans statistiques de performance : resultats et buts uniquement
        keys = keys[:8]
    for key, label, unit in keys:
        values = [a[key] if a else None for _, _, a in aggs]
        table_rows.append([label, *values])
    for (team, rows, a) in aggs:
        if a:
            facts.append(f"Point clé : {team.name} — {a['matches']} match(s) joué(s) : {a['wins']} victoire(s), {a['draws']} nul(s), "
                         f"{a['losses']} défaite(s) ; {a['gf']} but(s) marqué(s), {a['ga']} encaissé(s)")
        else:
            facts.append(f"Point clé : {team.name} — aucun match joué sur cette période")
    if all(a for _, _, a in aggs):
        for key, label, unit in [("wins", "victoires", ""), ("gf_pm", "buts marqués par match", ""), ("ga_pm", "buts encaissés par match", ""),
                                 ("pass_accuracy", "précision de passe moyenne", " %"), ("xg_pm", "xG par match", "")][:3 + 2 * detailed]:
            values = [a[key] for _, _, a in aggs]
            line = higher(label, names, values, unit)
            if key == "ga_pm" and None not in values and values[0] != values[1]:
                line += " (moins de buts encaissés = meilleur)"
            facts.append(line)
    chart = None
    if all(a for _, _, a in aggs):
        chart = {"type": "bar", "title": f"Bilan comparé ({period.label})", "categories": ["Victoires", "Nuls", "Défaites", "Buts marqués", "Buts encaissés"],
                 "series": [{"name": t.name, "data": [a["wins"], a["draws"], a["losses"], a["gf"], a["ga"]]} for t, _, a in aggs]}
    return result("compare_teams", "Comparaison d'équipes", facts, chart=chart, exact_only=True,
                  table={"columns": ["Indicateur", *names], "rows": table_rows},
                  notes=["Totaux d'équipe = somme des statistiques individuelles saisies ; un faible nombre de matchs limite la comparaison."],
                  sources=["Matchs et statistiques d'équipe"], subject=" et ".join(names))


def team_matches_analysis(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None,
                          match_filter: str | None = None, **_: Any) -> dict:
    """Analyse des matchs collectifs ; ``match_filter`` : ``defeat`` / ``win`` (dernier match de ce type),
    ``defeats`` / ``wins`` (tous les matchs de ce type sur la periode, saison par defaut)."""
    every = match_filter in ("defeats", "wins")
    if periods:
        period = periods[0]
    elif every:
        start = season_start(date.today())
        period = Period(start, date.today(), f"depuis le début de la saison ({start:%d/%m/%Y})")
    else:
        period = Period(None, date.today(), "5 derniers matchs", last_matches=5)
    team_ids = _teams(access, team_id)
    rows = _team_rows(db, team_ids, Period(period.start, period.end, period.label) if match_filter else period)
    if match_filter:
        code = {"defeat": "D", "win": "V", "defeats": "D", "wins": "V"}[match_filter]
        rows = [r for r in rows if r["result"] == code]
        if not every:
            rows = rows[-1:]
    if not rows:
        what = {"defeat": "Aucune défaite", "win": "Aucune victoire", "defeats": "Aucune défaite",
                "wins": "Aucune victoire"}.get(match_filter or "", "Aucun match joué")
        return result("team_matches", "Analyse de match", [_period_text(period), f"{what} sur cette période."], status="empty")
    title = "Analyse du match" if len(rows) == 1 else "Analyse des matchs"
    if len(rows) == 1:
        r = rows[0]
        top = sorted(r["stats"], key=lambda s: (s.goals + s.assists, s.shots_on_target), reverse=True)[:3]
        players = {p.id: p for p in db.scalars(select(Player).where(Player.id.in_([s.player_id for s in top])))} if top else {}
        facts = [f"Point clé : {r['team']} {r['gf']}-{r['ga']} contre {r['opponent']} le {r['date']:%d/%m/%Y} "
                 f"({'domicile' if r['home'] else 'extérieur'}), {dict(V='victoire', N='nul', D='défaite')[r['result']]}",
                 f"Tirs : {num(r['shots'])} dont {num(r['sot'])} cadrés ; précision de passe {num(r['pass_accuracy'])} % ; "
                 f"duels gagnés {num(r['duel_success'])} % ; xG {num(r['xg'], 2)}"]
        if r["xg"] is not None:
            gap = r["gf"] - r["xg"]
            facts.append(f"Point clé : buts marqués ({r['gf']}) {'au-dessus' if gap > 0 else 'en dessous' if gap < 0 else 'au niveau'} "
                         f"des buts attendus (xG {num(r['xg'], 2)})")
        if top:
            facts.append("Contributions individuelles (buts + passes décisives) : " +
                         ", ".join(f"{name_of(players[s.player_id])} {s.goals}+{s.assists}" for s in top if s.player_id in players))
        return result("team_matches", title, facts, table=_team_table(rows),
                      notes=["Analyse fondée sur les statistiques saisies : le contexte du match (adversaire, expulsions) n'est pas connu."],
                      sources=["Matchs et statistiques des équipes affectées"])
    a = _team_agg(rows)
    facts = [f"Point clé : {a['wins']} victoire(s), {a['draws']} nul(s), {a['losses']} défaite(s) ; "
             f"{num(a['gf_pm'], 2)} but(s) marqué(s) et {num(a['ga_pm'], 2)} encaissé(s) par match"] + _covered(period, rows)
    facts += [f"{label} : {num(a[key], 2)}{unit}" for key, label, unit in TEAM_AGG_ROWS[6:]]
    chart = {"type": "line", "title": "Réussite collective par match (%)", "categories": [f"{r['date']:%d/%m}" for r in rows], "y_max": 100,
             "series": [{"name": "Précision de passe", "data": [r["pass_accuracy"] for r in rows]},
                        {"name": "Duels gagnés", "data": [r["duel_success"] for r in rows]}]}
    return result("team_matches", title, facts, chart=chart, table=_team_table(rows),
                  sources=["Matchs et statistiques des équipes affectées"])


def _split_compare(rows_a: list[dict], rows_b: list[dict], names: tuple[str, str], tool: str, title: str, note: str) -> dict:
    a, b = _team_agg(rows_a), _team_agg(rows_b)
    facts = [f"{names[0]} : {a['matches']} match(s) ; {names[1]} : {b['matches']} match(s)"]
    for key, label, unit in TEAM_AGG_ROWS[4:]:
        if a[key] is None or b[key] is None:
            facts.append(f"{label} : non comparable (donnée manquante)")
        elif a[key] != b[key]:
            facts.append(higher(label, list(names), [a[key], b[key]], unit).replace("plus élevé(e)", "plus élevé(e)"))
        else:
            facts.append(f"{label} : identique ({num(a[key], 2)}{unit})")
    if min(a["matches"], b["matches"]) < 3:
        facts.append("Point clé : échantillon très réduit (moins de 3 matchs d'un côté) : différences à interpréter avec prudence")
    table = {"columns": ["Indicateur", names[0], names[1]], "rows": [[label + unit.replace(" %", " (%)"), a[key], b[key]] for key, label, unit in TEAM_AGG_ROWS]}
    chart = {"type": "bar", "title": "Buts par match", "categories": ["Marqués", "Encaissés"],
             "series": [{"name": names[0], "data": [a["gf_pm"], a["ga_pm"]]}, {"name": names[1], "data": [b["gf_pm"], b["ga_pm"]]}]}
    return result(tool, title, facts, chart=chart, table=table, notes=[note], sources=["Matchs et statistiques des équipes affectées"])


def home_away(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None, **_: Any) -> dict:
    period = _team_period(periods)
    rows = _team_rows(db, _teams(access, team_id), period)
    if not rows:
        return result("home_away", "Domicile et extérieur", [_period_text(period), "Aucun match joué."], status="empty")
    res = _split_compare([r for r in rows if r["home"]], [r for r in rows if not r["home"]], ("Domicile", "Extérieur"), "home_away",
                         "Domicile et extérieur", "Pour « buts encaissés », une valeur plus élevée est défavorable.")
    res["facts"].insert(0, _period_text(period))
    return res


def wins_losses(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None, **_: Any) -> dict:
    period = _team_period(periods)
    rows = _team_rows(db, _teams(access, team_id), period)
    if not rows:
        return result("wins_losses", "Victoires et défaites", [_period_text(period), "Aucun match joué."], status="empty")
    res = _split_compare([r for r in rows if r["result"] == "V"], [r for r in rows if r["result"] == "D"], ("Victoires", "Défaites"),
                         "wins_losses", "Matchs gagnés et perdus",
                         "Association descriptive : un écart observé ne prouve pas que l'indicateur explique le résultat.")
    res["facts"].insert(0, _period_text(period))
    return res


def finishing(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None, **_: Any) -> dict:
    """Efficacite devant le but : buts contre xG (matchs ou l'xG est saisi), conversion des tirs."""
    period = _team_period(periods)
    rows = _team_rows(db, _teams(access, team_id), period)
    with_xg = [r for r in rows if r["xg"] is not None]
    if not rows:
        return result("finishing", "Efficacité devant le but", [_period_text(period), "Aucun match joué."], status="empty")
    facts = [_period_text(period)]
    if with_xg:
        goals, xg = sum(r["gf"] for r in with_xg), round(sum(r["xg"] for r in with_xg), 2)
        diff = round(goals - xg, 2)
        facts.insert(0, f"Point clé : {goals} but(s) marqué(s) pour {num(xg, 2)} buts attendus (xG) sur {len(with_xg)} match(s) "
                        f"où l'xG est saisi : écart {signed(diff)} ({'au-dessus' if diff > 0 else 'en dessous' if diff < 0 else 'au niveau'} de l'attendu)")
    else:
        facts.append("xG non saisis : comparaison buts / xG impossible")
    shots, sot, goals_all = sum(r["shots"] or 0 for r in rows), sum(r["sot"] or 0 for r in rows), sum(r["gf"] for r in rows)
    facts.append(f"Conversion : {goals_all} but(s) pour {shots} tir(s) ({num(_ratio(goals_all, shots))} %), "
                 f"tirs cadrés {num(_ratio(sot, shots))} %")
    facts.append("Lecture : un écart buts – xG sur peu de matchs relève surtout de la variabilité, pas d'un manque d'efficacité établi")
    chart = {"type": "bar", "title": "Buts et xG par match", "categories": [f"{r['date']:%d/%m}" for r in rows],
             "series": [{"name": "Buts", "data": [r["gf"] for r in rows]}, {"name": "xG", "data": [r["xg"] for r in rows]}]}
    return result("finishing", "Efficacité devant le but", facts, chart=chart, table=_team_table(rows),
                  notes=["xG d'équipe = somme des xG individuels saisis (unité : buts attendus)."],
                  sources=["Matchs et statistiques des équipes affectées"])


def team_attack_defense(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None, **_: Any) -> dict:
    period = _team_period(periods)
    rows = _team_rows(db, _teams(access, team_id), period)
    if not rows:
        return result("attack_defense", "Attaque et défense", [_period_text(period), "Aucun match joué."], status="empty")
    a = _team_agg(rows)
    facts = [f"Point clé : {num(a['gf_pm'], 2)} but(s) marqué(s) et {num(a['ga_pm'], 2)} encaissé(s) par match en moyenne "
             f"({a['matches']} match(s))",
             "Point clé : aucune référence de championnat n'est disponible ; dire si l'équipe est « plus forte » offensivement ou "
             "défensivement n'est pas démontrable, seule la différence de buts est un fait",
             _period_text(period), f"Tirs par match : {num(a['shots_pm'])} ; tirs cadrés par match : {num(a['sot_pm'])} ; xG par match : {num(a['xg_pm'], 2)}"]
    return result("attack_defense", "Attaque et défense", facts, table=_team_table(rows),
                  sources=["Matchs et statistiques des équipes affectées"])


# ------------------------------------------------------------------ classements
RANKINGS = {
    "ipg": "IPG sur les 45 derniers jours (sur 100)",
    "offensive": f"buts + passes décisives par 90 min (au moins {MIN_MINUTES_RANK} min), puis xG + xA par 90 min",
    "creation": f"passes décisives + passes attendues (xA) par 90 min (au moins {MIN_MINUTES_RANK} min)",
    "progression": "variation de l'IPG : 45 derniers jours contre les 45 jours précédents (deux IPG calculés requis)",
    "decline": "baisse de l'IPG : 45 derniers jours contre les 45 jours précédents (deux IPG calculés requis)",
    "regularity": "écart-type de la précision de passe match par match (au moins 4 matchs de 10 passes ; plus faible = plus régulier)",
    "pass_improvement": "variation de la précision de passe : 45 derniers jours contre les 45 jours précédents (au moins 30 passes par période)",
    "physical": "distance moyenne par séance (GPS) sur 28 jours",
}


def ranking(db: Session, access: AssistantAccess, criterion: str = "ipg", top_n: int | None = None, position_group: str | None = None,
            team_id: UUID | None = None, by_position: bool = False, **_: Any) -> dict:
    criterion = criterion if criterion in RANKINGS else "ipg"
    if criterion == "physical" and not access.can(Capability.VIEW_LOAD):
        return result("ranking", "Classement", ["Votre profil ne permet pas d'accéder aux données physiques."], status="forbidden")
    roster = staff_space.team_players(db, _teams(access, team_id))
    if position_group:
        roster = [p for p in roster if POSITION_GROUP.get(p.primary_position) == position_group]
    today = date.today()
    recent, previous = (today - timedelta(days=44), today), (today - timedelta(days=89), today - timedelta(days=45))
    visible = access.visible_dimensions
    rows: list[tuple[float, Player, str]] = []
    excluded = 0
    for p in roster:
        if criterion in ("ipg", "progression", "decline"):
            _, now = player_space.player_ipg(db, p, *recent, visible)
            if criterion == "ipg":
                if now["value"] is None:
                    excluded += 1
                    continue
                rows.append((now["value"], p, f"{num(now['value'])}"))
                continue
            _, before = player_space.player_ipg(db, p, *previous, visible)
            if now["value"] is None or before["value"] is None:
                excluded += 1
                continue
            delta = round(now["value"] - before["value"], 1)
            if (criterion == "progression" and delta > 0) or (criterion == "decline" and delta < 0):
                rows.append((delta if criterion == "progression" else -delta, p, f"{signed(delta)} ({num(before['value'])} puis {num(now['value'])})"))
            continue
        if criterion == "physical":
            continue
        stats = _player_rows(db, p, Period(season_start(today), today, "saison"))
        minutes = sum(r["minutes"] for r in stats)
        if criterion in ("offensive", "creation"):
            if minutes < MIN_MINUTES_RANK:
                excluded += 1
                continue
            if criterion == "offensive":
                value = round(sum(r["decisive"] for r in stats) * 90 / minutes, 2)
                extra = round(sum((r["xg"] or 0) + (r["xa"] or 0) for r in stats) * 90 / minutes, 2)
                rows.append((value + extra / 1000, p, f"{num(value, 2)} action(s) décisive(s) / 90 min ; xG + xA / 90 : {num(extra, 2)}"))
            else:
                value = round(sum(r["assists"] + (r["xa"] or 0) for r in stats) * 90 / minutes, 2)
                rows.append((value, p, f"{num(value, 2)} / 90 min ({sum(r['assists'] for r in stats)} passe(s) décisive(s))"))
        elif criterion == "regularity":
            values = [r["pass_accuracy"] for r in stats if r["passes"] >= 10 and r["pass_accuracy"] is not None]
            if len(values) < 4:
                excluded += 1
                continue
            sd = round(pstdev(values), 1)
            rows.append((-sd, p, f"écart-type {num(sd)} point(s) sur {len(values)} matchs (moyenne {num(round(mean(values), 1))} %)"))
        elif criterion == "pass_improvement":
            def acc(start, end):
                rr = _player_rows(db, p, Period(start, end, ""))
                att = sum(r["passes"] for r in rr)
                done = sum(round((r["pass_accuracy"] or 0) * r["passes"] / 100) for r in rr)
                return (round(100 * done / att, 1) if att >= 30 else None)
            a1, a2 = acc(*previous), acc(*recent)
            if a1 is None or a2 is None:
                excluded += 1
                continue
            if a2 > a1:
                rows.append((a2 - a1, p, f"{signed(round(a2 - a1, 1))} point(s) ({num(a1)} % puis {num(a2)} %)"))
    if criterion == "physical":
        data = staff_analytics.load_overview(db, access.staff, team_id, days=28)
        for r in data["players"]:
            if r["sessions"] and r["distance_km"] is not None:
                avg = round(r["distance_km"] / r["sessions"], 2)
                rows.append((avg, next((p for p in roster if p.id == r["player_id"]), None), f"{num(avg, 2)} km par séance ({r['sessions']} séance(s), sprints : {num(r['sprints'])})"))
            else:
                excluded += 1
        rows = [r for r in rows if r[1] is not None]
    rows.sort(key=lambda x: x[0], reverse=True)
    titles = {"ipg": "Classement IPG", "offensive": "Meilleurs profils offensifs", "creation": "Création d'occasions",
              "progression": "Plus fortes progressions", "decline": "Baisses de performance", "regularity": "Joueurs les plus réguliers",
              "pass_improvement": "Progression de la précision de passe", "physical": "Volume de course (GPS)"}
    if by_position:
        groups: dict[str, list] = defaultdict(list)
        for row in rows:
            groups[POSITION_GROUP.get(row[1].primary_position, "?")].append(row)
        facts = [f"Critère : {RANKINGS[criterion]}"]
        table_rows = []
        for g in ("GK", "DF", "MD", "FW"):
            best = groups.get(g, [])[:top_n or 2]
            facts.append(f"Point clé : {GROUP_LABELS[g]} — " + (", ".join(f"{name_of(p)} ({txt})" for _, p, txt in best) if best else "aucun joueur classable"))
            table_rows += [[GROUP_LABELS[g], name_of(p), txt] for _, p, txt in best]
        facts.append(f"{excluded} joueur(s) non classé(s) faute de données suffisantes")
        return result("ranking", f"{titles[criterion]} par poste", facts, table={"columns": ["Poste", "Joueur", "Valeur"], "rows": table_rows},
                      notes=["Classement indicatif selon un critère unique ; il ne résume pas la valeur d'un joueur."],
                      sources=["Statistiques et IPG des équipes affectées"])
    shown = rows[: top_n or 5]
    facts = [f"Critère : {RANKINGS[criterion]}"]
    if shown:
        facts.insert(0, "Point clé : " + "; ".join(f"{i + 1}. {name_of(p)} ({txt})" for i, (_, p, txt) in enumerate(shown)))
    else:
        facts.insert(0, "Point clé : aucun joueur ne remplit les conditions de ce classement sur la période")
    facts.append(f"{len(rows)} joueur(s) classé(s), {excluded} non classé(s) faute de données suffisantes")
    chart = {"type": "bar", "title": titles[criterion], "categories": [name_of(p) for _, p, _ in shown],
             "series": [{"name": "Valeur du critère", "data": [round(v, 2) if criterion != "regularity" else round(-v, 2) for v, _, _ in shown]}]} if shown else None
    return result("ranking", titles[criterion], facts, chart=chart,
                  table={"columns": ["Rang", "Joueur", "Valeur"], "rows": [[i + 1, name_of(p), txt] for i, (_, p, txt) in enumerate(shown)]},
                  notes=["Classement indicatif selon un critère unique, sur les données disponibles ; il ne résume pas la valeur d'un joueur."],
                  sources=["Statistiques et IPG des équipes affectées"])


FORMATION_SLOTS = {"4-3-3": {"GK": 1, "DF": 4, "MD": 3, "FW": 3}, "4-4-2": {"GK": 1, "DF": 4, "MD": 4, "FW": 2},
                   "3-5-2": {"GK": 1, "DF": 3, "MD": 5, "FW": 2}, "4-2-3-1": {"GK": 1, "DF": 4, "MD": 5, "FW": 1},
                   "3-4-3": {"GK": 1, "DF": 3, "MD": 4, "FW": 3}, "5-3-2": {"GK": 1, "DF": 5, "MD": 3, "FW": 2}}


def lineup(db: Session, access: AssistantAccess, team_id: UUID | None = None, **_: Any) -> dict:
    """Composition INDICATIVE : joueurs disponibles (statut partageable), classes par IPG dans leur groupe de postes."""
    team_ids = _teams(access, team_id)
    upcoming = [m for m in staff_space.team_matches(db, team_ids) if m.status == MatchStatus.SCHEDULED and m.kickoff_at.date() >= date.today()]
    if not upcoming:
        return result("lineup", "Composition indicative", ["Aucun match programmé : pas de composition à proposer."], status="empty")
    match = upcoming[0]
    roster = staff_space.team_players(db, [match.team_id])
    played = [m for m in staff_space.team_matches(db, [match.team_id]) if m.status == MatchStatus.PLAYED and m.formation]
    formation = played[-1].formation if played and played[-1].formation in FORMATION_SLOTS else "4-3-3"
    availability = staff_space.availability_map(db, [p.id for p in roster])
    today = date.today()
    visible = access.visible_dimensions
    groups: dict[str, list] = defaultdict(list)
    unavailable = []
    for p in roster:
        if availability[p.id]["status"] != "available":
            unavailable.append(f"{name_of(p)} ({availability[p.id]['label']})")
            continue
        _, res = player_space.player_ipg(db, p, today - timedelta(days=44), today, visible)
        groups[POSITION_GROUP.get(p.primary_position, "?")].append((res["value"] if res["value"] is not None else -1, p, res["value"]))
    facts = [f"Point clé : composition indicative pour le match du {match.kickoff_at:%d/%m/%Y} contre {match.opponent} "
             f"({match.team.name if match.team else ''}), schéma {formation} "
             f"({'dernier schéma utilisé' if played else 'schéma par défaut, aucun schéma enregistré'})",
             "Critère : joueurs disponibles (statut partageable), classés par IPG des 45 derniers jours dans leur groupe de postes ; "
             "joueurs sans IPG placés après"]
    rows = []
    for g, count in FORMATION_SLOTS[formation].items():
        chosen = sorted(groups.get(g, []), key=lambda x: x[0], reverse=True)[:count]
        facts.append(f"{GROUP_LABELS[g]} ({count}) : " + (", ".join(f"{name_of(p)} ({num(v) if v is not None else 'IPG non calculé'})" for _, p, v in chosen) or "aucun joueur disponible"))
        if len(chosen) < count:
            facts.append(f"Point clé : {GROUP_LABELS[g].lower()} insuffisants ({len(chosen)} pour {count} places)")
        rows += [[GROUP_LABELS[g], name_of(p), v] for _, p, v in chosen]
    facts.append("Non retenus car indisponibles ou en reprise : " + (", ".join(unavailable) if unavailable else "aucun"))
    return result("lineup", "Composition indicative", facts, table={"columns": ["Poste", "Joueur", "IPG (45 j)"], "rows": rows},
                  notes=["Proposition indicative fondée sur un seul critère : elle ne remplace ni la décision de l'entraîneur, "
                         "ni l'avis du staff médical ; aucune information médicale n'est utilisée."],
                  sources=["Disponibilité partageable", "IPG des équipes affectées"])


# ------------------------------------------------------------------ suivi physique (STAFF)
def gps(db: Session, access: AssistantAccess, periods: list[Period] | None = None, team_id: UUID | None = None, **_: Any) -> dict:
    period = _window(periods, 28)
    days = max(7, min(180, period.days or 28))
    data = staff_analytics.load_overview(db, access.staff, team_id, days=days)
    rows = [r for r in data["players"] if r["distance_km"] is not None and r["sessions"]]
    if not rows:
        return result("gps", "Données GPS", [_period_text(period), "Aucune donnée GPS sur la période."], status="empty")
    rows.sort(key=lambda r: r["distance_km"] / r["sessions"], reverse=True)
    avg = round(mean(r["distance_km"] / r["sessions"] for r in rows), 2)
    facts = [f"Point clé : distance moyenne de {num(avg, 2)} km par séance et par joueur ({len(rows)} joueur(s) avec GPS)",
             f"Période : {days} derniers jours ({period.label})",
             f"Distance totale : {num(data['summary'].get('total_distance_km'))} km ; sprints cumulés : {num(data['summary'].get('total_sprints'))}",
             f"Plus grand volume par séance : {rows[0]['name']} ({num(round(rows[0]['distance_km'] / rows[0]['sessions'], 2), 2)} km)",
             f"Vitesse maximale relevée : {num(max((r['max_speed_kmh'] for r in rows if r['max_speed_kmh'] is not None), default=None))} km/h"]
    table = {"columns": ["Joueur", "Séances", "Distance (km)", "km / séance", "Sprints", "Vitesse max (km/h)"],
             "rows": [[r["name"], r["sessions"], r["distance_km"], round(r["distance_km"] / r["sessions"], 2), r["sprints"], r["max_speed_kmh"]] for r in rows]}
    chart = {"type": "bar", "title": "Distance moyenne par séance (km)", "categories": [r["name"] for r in rows[:12]],
             "series": [{"name": "km / séance", "data": [round(r["distance_km"] / r["sessions"], 2) for r in rows[:12]]}]}
    return result("gps", "Données GPS", facts, chart=chart, table=table,
                  notes=["Données saisies ou importées par le staff ; une séance sans GPS n'est pas comptée comme zéro."],
                  sources=["Données physiques des séances"])


def unusual_load(db: Session, access: AssistantAccess, team_id: UUID | None = None, **_: Any) -> dict:
    data = staff_analytics.load_overview(db, access.staff, team_id, days=28)
    flagged = [r for r in data["players"] if r["acwr_zone"] in ("watch", "high") or (r.get("monotony") or 0) > 2]
    low = [r for r in data["players"] if r["acwr_zone"] == "low"]
    facts = [("Point clé : charge inhabituelle (ACWR > 1,3 ou monotonie > 2) — " +
              (", ".join(f"{r['name']} (ACWR {num(r['acwr'], 2)}, monotonie {num(r.get('monotony'), 2)})" for r in flagged)
               if flagged else "aucun joueur")),
             f"Point clé : {len(low)} joueur(s) en sous-charge (ACWR < 0,8)" + (f" : {', '.join(r['name'] for r in low[:8])}" if low else ""),
             f"{data['zones']['insufficient']} joueur(s) sans historique suffisant pour un ACWR",
             "Règles : ACWR = charge aiguë (7 j) / charge chronique (moyenne hebdomadaire sur 28 j) ; zone habituelle 0,8 – 1,3 ; "
             "monotonie = moyenne / écart-type des charges quotidiennes sur 7 j"]
    return result("unusual_load", "Charges inhabituelles", facts,
                  table={"columns": ["Joueur", "ACWR", "Zone", "Monotonie"],
                         "rows": [[r["name"], r["acwr"], ACWR_LABELS.get(r["acwr_zone"] or "", "non calculé"), r.get("monotony")] for r in flagged + low]},
                  notes=["Indicateurs de charge, pas des prédictions de blessure."], sources=["Séances, présences et RPE"])


def load_performance(db: Session, access: AssistantAccess, team_id: UUID | None = None, **_: Any) -> dict:
    """Association charge / performance : rang de Spearman entre la charge des 7 jours precedant un match et la
    precision de passe de ce match, seulement avec au moins 20 couples ; jamais une causalite."""
    roster = staff_space.team_players(db, _teams(access, team_id))
    pairs = []
    for p in roster:
        loads = player_space._load_items(db, p, since=date.today() - timedelta(days=200))
        for r in _player_rows(db, p, Period(date.today() - timedelta(days=180), date.today(), "")):
            if r["passes"] < 10 or r["pass_accuracy"] is None:
                continue
            week = [load for d, load in loads if r["date"] - timedelta(days=7) <= d < r["date"]]
            if week:
                pairs.append((sum(week), r["pass_accuracy"]))
    facts = [f"Couples analysés (charge des 7 jours précédents, précision de passe du match) : {len(pairs)}"]
    if len(pairs) < 20:
        facts.insert(0, "Point clé : données insuffisantes pour étudier une association charge / performance "
                        f"({len(pairs)} couple(s) disponibles, au moins 20 requis)")
        return result("load_performance", "Charge et performance", facts,
                      notes=["Même avec assez de données, une corrélation ne démontrerait pas un lien de cause à effet."],
                      sources=["Séances, présences et RPE", "Statistiques de match"])

    def ranks(values):
        order = sorted(range(len(values)), key=lambda i: values[i])
        out = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return out
    rx, ry = ranks([a for a, _ in pairs]), ranks([b for _, b in pairs])
    mx, my = mean(rx), mean(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    rho = cov / ((sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5 or 1)
    strength = "négligeable" if abs(rho) < 0.1 else "faible" if abs(rho) < 0.3 else "modérée" if abs(rho) < 0.5 else "forte"
    facts.insert(0, f"Point clé : association {strength} (rho de Spearman {num(round(rho, 2) or 0.0, 2)}, {len(pairs)} couples) ; "
                    "une corrélation n'établit aucun lien de cause à effet")
    return result("load_performance", "Charge et performance", facts,
                  notes=["Analyse exploratoire, couples non indépendants (plusieurs matchs par joueur)."],
                  sources=["Séances, présences et RPE", "Statistiques de match"])


def availability(db: Session, access: AssistantAccess, team_id: UUID | None = None, **_: Any) -> dict:
    roster = staff_space.team_players(db, _teams(access, team_id))
    amap = staff_space.availability_map(db, [p.id for p in roster])
    out = [(p, amap[p.id]) for p in roster if amap[p.id]["status"] != "available"]
    counts = staff_space.availability_counts(amap.values())
    facts = [f"Point clé : {counts['unavailable']} indisponible(s), {counts['limited']} en reprise, {counts['available']} disponible(s) "
             f"sur {len(roster)} joueur(s)"]
    facts += [f"{name_of(p)} : {a['label']}" + (f" jusqu'au {a['until']:%d/%m/%Y}" if a.get("until") else "") for p, a in out]
    return result("availability", "Disponibilité", facts,
                  table={"columns": ["Joueur", "Statut", "Jusqu'au"], "rows": [[name_of(p), a["label"], f"{a['until']:%d/%m/%Y}" if a.get("until") else None] for p, a in out]} if out else None,
                  notes=["Disponibilité partageable : aucun détail médical (motif, diagnostic) n'est communiqué."],
                  sources=["Absences et disponibilité"])


def fatigue_signals(db: Session, access: AssistantAccess, team_id: UUID | None = None, **_: Any) -> dict:
    """Signaux de fatigue : module ML 4 (ecarts a l'habitude) et vigilance de charge, sur les equipes affectees."""
    overview = ai_tools.team_overview(db, access.staff, team_id)
    rows = overview["players"]
    marked = [r for r in rows if r.get("fatigue_level") in ("ecart_inhabituel", "ecart_marque")]
    vigil = [r for r in rows if r.get("vigilance_level") not in (None, "normal")]
    levels = {"ecart_inhabituel": "écart inhabituel", "ecart_marque": "écart marqué"}
    facts = [("Point clé : écarts de fatigue et de récupération par rapport à l'habitude du joueur — " +
              (", ".join(f"{r['player']['name']} ({levels[r['fatigue_level']]})" for r in marked) if marked else "aucun écart détecté")),
             ("Vigilance charge et récupération au-dessus du niveau normal : " +
              (", ".join(f"{r['player']['name']} ({r['vigilance_level']})" for r in vigil) if vigil else "aucun joueur")),
             f"Joueurs évalués : {sum(1 for r in rows if r.get('fatigue_status') == 'ok')} sur {len(rows)} (questionnaire du jour et historique requis)"]
    return result("fatigue_signals", "Signaux de fatigue", facts,
                  notes=["Écart statistique à l'habitude du joueur (seuils expérimentaux issus de SoccerMon) : ni diagnostic, "
                         "ni mesure physiologique de la fatigue."],
                  sources=["Module IA écarts de fatigue", "Module IA vigilance"])


def player_recovery(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Fatigue et recuperation d'UN joueur (staff habilite) : questionnaires, charge, ecarts statistiques.

    Valeurs lues en base au moment de la requete ; aucune autre personne n'est citee ; aucun diagnostic."""
    from app.ai import service as ai_service
    from app.chatbot import definitions as D
    from app.services import wellness as W
    from app.services.staff_analytics import wellness_by_player

    today = date.today()
    period = periods[0] if periods else Period(today - timedelta(days=6), today, "7 derniers jours (période par défaut)")
    start = period.start or season_start(today)
    entries = sorted(wellness_by_player(db, [player.id], start - timedelta(days=28)).get(player.id, []), key=lambda e: e.entry_date)
    in_period = [e for e in entries if start <= e.entry_date <= period.end]
    name = name_of(player)
    facts = [f"Joueur : {name} (analyse limitée à ce joueur)", _period_text(period) + f", du {start:%d/%m/%Y} au {period.end:%d/%m/%Y}"]
    rows: list[list] = []
    if in_period:
        avg = {f: W.average(in_period, f) for f in ("score", "fatigue", "sleep_hours", "sleep_quality", "soreness", "stress", "mood")}
        last = in_period[-1]
        read = W.entry_read(last, entries)
        facts += [f"Point clé : score de bien-être moyen {D.read_score(avg['score'])} ({len(in_period)} questionnaire(s) sur la période)",
                  "Moyenne de la période — " + D.read_low_good(avg["fatigue"], "fatigue"),
                  "Moyenne de la période — " + D.read_low_good(avg["soreness"], "courbatures / douleurs musculaires"),
                  "Moyenne de la période — " + D.read_low_good(avg["stress"], "stress"),
                  "Moyenne de la période — " + D.read_sleep(avg["sleep_hours"], avg["sleep_quality"]),
                  f"Dernier questionnaire ({last.entry_date:%d/%m/%Y}) : score {D.read_score(read['score'])} ; fatigue {last.fatigue}/5, "
                  f"courbatures {last.soreness}/5, stress {last.stress}/5, sommeil {num(last.sleep_hours)} h (qualité {last.sleep_quality}/5)",
                  f"Écart à son habitude (z-score du dernier score) : {D.read_z(read['z_score'])}"]
        rows += [["Score de bien-être (5-25)", avg["score"], read["score"], "plus élevé = meilleur"],
                 ["Fatigue (1-5)", avg["fatigue"], last.fatigue, "plus bas = favorable"],
                 ["Courbatures (1-5)", avg["soreness"], last.soreness, "plus bas = favorable"],
                 ["Stress (1-5)", avg["stress"], last.stress, "plus bas = favorable"],
                 ["Sommeil (h)", avg["sleep_hours"], last.sleep_hours, "moins de 6 h : à surveiller"],
                 ["Qualité du sommeil (1-5)", avg["sleep_quality"], last.sleep_quality, "plus élevé = meilleur"]]
    else:
        facts.append("Aucun questionnaire de bien-être sur la période : fatigue, sommeil et courbatures non disponibles.")
    if Capability.VIEW_LOAD in access.capabilities:
        load = next((r for r in staff_analytics.load_overview(db, access.staff)["players"] if str(r["player_id"]) == str(player.id)), None)
        if load:
            facts += [f"Charge (au {today:%d/%m/%Y}) : ACWR (Acute:Chronic Workload Ratio) {D.read_acwr(load['acwr'])}",
                      f"Monotonie sur 7 jours : {D.read_monotony(load['monotony'])}"]
            rows += [["ACWR (7 j / 28 j)", None, load["acwr"], ACWR_LABELS.get(load["acwr_zone"] or "", "non calculé")],
                     ["Monotonie (7 j)", None, load["monotony"], "élevée si > 2"]]
    mods = ai_service.player_insights(db, player, access.ai_capabilities, only=("fatigue",))["modules"]
    fat = mods.get("fatigue")
    if fat and fat["available"]:
        d = fat["data"]
        labels = {"habituel": "habituel", "ecart_inhabituel": "écart inhabituel", "ecart_marque": "écart marqué", "ecart_favorable": "écart favorable"}
        when = d.get("evaluated_date")
        when = f", questionnaire du {date.fromisoformat(when):%d/%m/%Y}" if isinstance(when, str) else ""
        facts.append(f"Écart statistique de fatigue (module expérimental{when}) : {labels.get(d.get('level') or '', d.get('level'))}, "
                     f"score {num(d.get('score'), 2)} (seuils expérimentaux {num(d['thresholds']['unusual'], 2)} et "
                     f"{num(d['thresholds']['marked'], 2)} ; un écart n'est pas un diagnostic)")
        for f in (d.get("factors") or [])[:4]:
            if f.get("contributing"):
                facts.append(f"Facteur contributif : {f['label']} {num(f.get('value'))} contre {num(f.get('reference_median'))} habituellement "
                             f"(z {num(f.get('z'), 1)}, {'défavorable' if f.get('direction') == 'defavorable' else 'favorable'})")
    elif fat:
        facts.append(f"Écart statistique de fatigue indisponible : {fat['message']}")
    chart = None
    # meme periode que le texte et le tableau (questionnaires de la periode demandee)
    if in_period:
        chart = {"type": "line", "title": f"{name} : score de bien-être et fatigue, du {start:%d/%m/%Y} au {period.end:%d/%m/%Y}",
                 "categories": [f"{e.entry_date:%d/%m}" for e in in_period],
                 "series": [{"name": "Score de bien-être (sur 25)", "data": [W.wellness_score(e) for e in in_period]},
                            {"name": "Fatigue (sur 5)", "data": [e.fatigue for e in in_period]}]}
    notes = ["Moyennes, tableau et graphique : même période (questionnaires du "
             f"{start:%d/%m/%Y} au {period.end:%d/%m/%Y}). Fenêtres fixes, indépendantes de la période : ACWR (7 jours / 28 jours) "
             "et monotonie (7 jours) décrivent la charge récente ; le z-score et le module d'écarts de fatigue comparent le dernier "
             "questionnaire aux 28 jours précédents du joueur.",
             "Données déclaratives : un indicateur isolé ne permet aucune conclusion médicale. Aucun diagnostic ni prescription ; "
             "toute décision relève du staff médical."]
    return result("player_recovery", "Fatigue et récupération", facts, status="ok" if len(facts) > 2 else "empty", chart=chart, exact_only=True,
                  table={"columns": ["Indicateur", "Moyenne de la période", "Dernière valeur", "Lecture"], "rows": rows} if rows else None,
                  notes=notes, sources=["Questionnaires de bien-être (scores, sans commentaire)", "Charge d'entraînement", "Module IA écarts de fatigue"],
                  subject=name)


def return_dates(db: Session, access: AssistantAccess, team_id: UUID | None = None, **_: Any) -> dict:
    """Echeances de retour ENREGISTREES par le staff medical (consultation tracee) ; aucune decision d'aptitude.

    Retard = jours depuis la date previsionnelle depassee d'un dossier encore ouvert ; duree d'absence =
    jours depuis la blessure (dossier ouvert) ou jusqu'au retour effectif (dossier clos)."""
    from app.services import medical

    data = medical.list_injuries(db, access.staff, team_id=team_id, status="active")  # trace dans le journal medical
    today = date.today()
    items = data["items"]
    overdue = sorted([i for i in items if i["overdue"]], key=lambda i: i["expected_return_date"])
    upcoming = sorted([i for i in items if i["expected_return_date"] and i["expected_return_date"] >= today], key=lambda i: i["expected_return_date"])
    undated = [i for i in items if not i["expected_return_date"]]
    facts = [f"Point clé : {len(items)} dossier(s) médical(aux) ouvert(s) ; date prévisionnelle de retour dépassée pour {len(overdue)} : "
             + ("; ".join(f"{i['player_name']} (prévue le {i['expected_return_date']:%d/%m/%Y}, dépassée de "
                          f"{(today - i['expected_return_date']).days} jour(s), statut « {i['status_label']} »)" for i in overdue) if overdue else "aucun"),
             "Prochaines échéances : " + ("; ".join(f"{i['player_name']} le {i['expected_return_date']:%d/%m/%Y} "
                                                  f"(dans {(i['expected_return_date'] - today).days} jour(s))" for i in upcoming[:5]) if upcoming else "aucune"),
             f"Dossiers sans date prévisionnelle : {len(undated)}",
             "Une date prévisionnelle dépassée signale un dossier à revoir ; elle ne signifie pas que le joueur est apte. "
             "La décision de retour reste celle du staff médical"]
    rows = [[i["player_name"], i["team_name"], i["status_label"], f"{i['injury_date']:%d/%m/%Y}",
             f"{i['expected_return_date']:%d/%m/%Y}" if i["expected_return_date"] else "non renseignée",
             (today - i["expected_return_date"]).days if i["overdue"] else 0, i["days_out"]]
            for i in overdue + upcoming + undated]
    return result("return_dates", "Échéances de retour enregistrées", facts, exact_only=True,
                  table={"columns": ["Joueur", "Équipe", "Statut", "Début", "Retour prévu", "Jours de retard", "Jours d'absence"], "rows": rows},
                  notes=[f"Dates saisies par le staff médical, au {today:%d/%m/%Y}. Consultation enregistrée dans le journal médical."],
                  sources=["Suivi médical (dossiers ouverts, dates uniquement)"])


def definition(db: Session, access: AssistantAccess, keys: list[str] | None = None, **_: Any) -> dict:
    """Definitions centralisees des indicateurs (aucune donnee personnelle)."""
    from app.chatbot import definitions as D

    keys = [k for k in (keys or []) if k in D.DEFINITIONS] or ["acwr"]
    facts = [D.fact(k) for k in keys]
    return result("definition", "Définition des indicateurs", facts, exact_only=True,
                  table={"columns": ["Indicateur", "Définition"], "rows": [[k.upper() if len(k) <= 5 else k.capitalize(), D.DEFINITIONS[k]] for k in keys]},
                  sources=["Règles documentées de FootPerf (charge, bien-être, modules IA)"])


def vigilance_limits(db: Session, access: AssistantAccess, **_: Any) -> dict:
    facts = ["Point clé : le module de vigilance applique des règles de charge (ACWR, monotonie) et de récupération déclarée ; "
             "il ne calcule aucune probabilité de blessure",
             "Aucun modèle prédictif de blessure n'a été validé : sur le jeu TACKLE, aucun modèle ne se distingue du hasard "
             "(PR-AUC 0,040 et 0,078 pour une prévalence de 0,043)",
             "Les écarts de fatigue sont des écarts statistiques à l'habitude du joueur (seuils p95 = 5,07 et p99 = 6,66 issus de SoccerMon, "
             "non validés cliniquement)",
             "Les questionnaires sont déclaratifs : un questionnaire manquant ou biaisé modifie le résultat",
             "Toute décision (repos, adaptation, retour au jeu) relève du staff médical"]
    return result("vigilance_limits", "Limites du module de vigilance", facts, sources=["docs/ml/ml2-risque-blessure.md", "docs/ml/ml4-detection-fatigue.md"])


def wellness_periods(db: Session, access: AssistantAccess, player: Player | None = None, periods: list[Period] | None = None,
                     team_id: UUID | None = None, **_: Any) -> dict:
    """Compare les indicateurs de bien-etre declares (scores uniquement) sur deux periodes."""
    if not periods or len(periods) < 2:
        today = date.today()
        periods = [Period(today - timedelta(days=27), today - timedelta(days=14), "du J-27 au J-14"),
                   Period(today - timedelta(days=13), today, "14 derniers jours")]
    players = [player] if player else staff_space.team_players(db, _teams(access, team_id))
    fields = [("score", "Score de bien-être (sur 25)"), ("sleep_hours", "Sommeil (h)"), ("fatigue", "Fatigue (1-5)"),
              ("soreness", "Douleurs musculaires (1-5)"), ("stress", "Stress (1-5)")]
    values: list[dict] = []
    from app.services import wellness as wellness_rules
    for p in periods[:2]:
        entries = [e for pl in players for e in player_space._wellness_entries(db, pl, since=p.start) if e.entry_date <= p.end]
        row = {"n": len(entries)}
        for key, _ in fields:
            row[key] = round(mean(wellness_rules.wellness_score(e) if key == "score" else getattr(e, key) for e in entries), 1) if entries else None
        values.append(row)
    who = name_of(player) if player else _team_label(db, _teams(access, team_id))
    facts = [f"Périmètre : {who}", f"Périodes : {periods[0].label} ({values[0]['n']} questionnaire(s)) et {periods[1].label} ({values[1]['n']} questionnaire(s))"]
    for key, label in fields:
        a, b = values[0][key], values[1][key]
        if a is None or b is None:
            facts.append(f"{label} : non comparable (questionnaires manquants)")
        elif a == b:
            facts.append(f"{label} : stable ({num(a)})")
        else:
            facts.append(f"Point clé : {label} {'en hausse' if b > a else 'en baisse'} ({num(a)} puis {num(b)})")
    facts.append("Sens des échelles : score de bien-être et sommeil élevés = favorables ; fatigue, douleurs et stress " + LOW_GOOD)
    return result("wellness_periods", "Bien-être sur deux périodes", facts,
                  table={"columns": ["Indicateur", periods[0].label, periods[1].label], "rows": [[label, values[0][k], values[1][k]] for k, label in fields]},
                  notes=["Moyennes des questionnaires déclarés (scores seulement, aucun commentaire) ; sans valeur de diagnostic."],
                  sources=["Questionnaires de bien-être"], subject=who)


# ------------------------------------------------------------------ ADMIN (agregats sans nom)
def platform_overview(db: Session, access: AssistantAccess, **_: Any) -> dict:
    from app.api.routes.dashboard import admin_dashboard
    data = admin_dashboard(access.user, db)
    k, scope = data["kpis"], data.get("scope", {})
    status = ai_tools.ai_status()
    present = sum(1 for m in status.get("modules", {}).values() if isinstance(m, dict) and m.get("present"))
    facts = [f"Point clé : {k['teams']} équipe(s) active(s) et {k['players']} joueur(s) actif(s) (effectif sportif) ; "
             f"{k['staff']} membre(s) du staff ; {k['active_accounts']} compte(s) utilisateur actif(s) (comptes de la plateforme, tous rôles)",
             "Période : toutes les données enregistrées (aucun filtre de date) ; disponibilité calculée pour aujourd'hui",
             f"Matchs : {k['matches']} enregistré(s), dont {k['matches_played']} joué(s) avec score saisi",
             f"Séances : {k['trainings']} enregistrée(s), dont {k.get('trainings_completed', 'non disponible')} réalisée(s), "
             f"{k.get('trainings_planned', 'non disponible')} planifiée(s) et {k.get('trainings_cancelled', 'non disponible')} annulée(s)",
             f"Disponibilité actuelle (aujourd'hui) : {num(k['availability_rate'])} % de l'effectif ; joueur(s) indisponible(s) : "
             f"{k['unavailable_players']} (motif non détaillé)",
             f"Modules IA : 4 modules (estimation de performance, profilage, vigilance par règles, écarts de fatigue) ; "
             f"{present} artefact(s) de modèle présent(s) sur {len(status.get('modules', {}))} (la vigilance n'utilise pas d'artefact)",
             f"Nature des données : {scope.get('data_label', 'non précisée')}"]
    charts_note = "Effectifs et activité sportive sont présentés séparément."
    table = {"columns": ["Indicateur", "Valeur", "Portée"],
             "rows": [["Équipes actives", k["teams"], "effectif sportif"], ["Joueurs actifs", k["players"], "effectif sportif"],
                      ["Membres du staff", k["staff"], "effectif"], ["Comptes actifs", k["active_accounts"], "plateforme (tous rôles)"],
                      ["Matchs enregistrés", k["matches"], "activité"], ["Matchs joués", k["matches_played"], "activité"],
                      ["Séances enregistrées", k["trainings"], "activité"], ["Séances réalisées", k.get("trainings_completed"), "activité"],
                      ["Disponibilité actuelle (%)", k["availability_rate"], "aujourd'hui"]]}
    return result("platform_overview", "Bilan de la plateforme", facts, exact_only=True, table=table,
                  chart={"type": "bar", "title": "Activité sportive enregistrée", "categories": ["Matchs enregistrés", "Matchs joués", "Séances enregistrées", "Séances réalisées"],
                         "series": [{"name": "Nombre", "data": [k["matches"], k["matches_played"], k["trainings"], k.get("trainings_completed")]}]},
                  notes=["Agrégats sans donnée nominative ; aucune donnée de bien-être individuelle. " + charts_note], sources=["Tableau de bord ADMIN"])


def positions(db: Session, access: AssistantAccess, **_: Any) -> dict:
    players = list(db.scalars(select(Player).where(Player.status == RecordStatus.ACTIVE)))
    counts = Counter(POSITION_GROUP.get(p.primary_position, "?") if p.primary_position else "?" for p in players)
    facts = [f"Point clé : {len(players)} joueur(s) actif(s) — " + ", ".join(f"{GROUP_LABELS[g]} {counts.get(g, 0)}" for g in ("GK", "DF", "MD", "FW"))]
    if counts.get("?"):
        facts.append(f"Poste non renseigné : {counts['?']} joueur(s)")
    return result("positions", "Répartition par poste", facts,
                  chart={"type": "bar", "title": "Joueurs par groupe de postes", "categories": [GROUP_LABELS[g] for g in ("GK", "DF", "MD", "FW")],
                         "series": [{"name": "Joueurs", "data": [counts.get(g, 0) for g in ("GK", "DF", "MD", "FW")]}]},
                  sources=["Joueurs actifs"])


def global_trends(db: Session, access: AssistantAccess, periods: list[Period] | None = None, **_: Any) -> dict:
    period = _team_period(periods)
    matches = [m for m in db.scalars(select(Match).where(Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None),
                                                         Match.goals_for.is_not(None)))
               if (period.start is None or m.kickoff_at.date() >= period.start) and m.kickoff_at.date() <= period.end]
    by_month: dict[str, list[Match]] = defaultdict(list)
    for m in sorted(matches, key=lambda m: m.kickoff_at):
        by_month[f"{m.kickoff_at:%m/%Y}"].append(m)
    if not by_month:
        return result("global_trends", "Tendances globales", [_period_text(period), "Aucun match joué."], status="empty")
    rows = []
    for month, ms in by_month.items():
        rows.append([month, len(ms), sum(m.goals_for > m.goals_against for m in ms), sum(m.goals_for == m.goals_against for m in ms),
                     sum(m.goals_for < m.goals_against for m in ms), round(mean(m.goals_for for m in ms), 2), round(mean(m.goals_against for m in ms), 2)])
    facts = [_period_text(period), f"Point clé : {len(matches)} match(s) joué(s) sur {len(rows)} mois, toutes équipes confondues"]
    facts += [f"{r[0]} : {r[1]} match(s), {r[2]} V / {r[3]} N / {r[4]} D, {num(r[5], 2)} but(s) marqué(s) et {num(r[6], 2)} encaissé(s) par match" for r in rows]
    return result("global_trends", "Tendances globales de performance", facts,
                  chart={"type": "bar", "title": "Buts par match et par mois", "categories": [r[0] for r in rows],
                         "series": [{"name": "Marqués", "data": [r[5] for r in rows]}, {"name": "Encaissés", "data": [r[6] for r in rows]}]},
                  table={"columns": ["Mois", "Matchs", "V", "N", "D", "Buts marqués / match", "Buts encaissés / match"], "rows": rows},
                  notes=["Agrégats collectifs sans donnée nominative."], sources=["Matchs de toutes les équipes"])


def admin_alerts(db: Session, access: AssistantAccess, **_: Any) -> dict:
    from app.api.routes.dashboard import admin_dashboard
    items = admin_dashboard(access.user, db)["attention"]
    overview = ai_tools.admin_overview(db)
    facts = ["Point clé : " + (f"{len(items)} point(s) d'attention opérationnel(s) : " + "; ".join(i["title"] for i in items) if items else "aucun point d'attention opérationnel")]
    vig, fat = overview.get("vigilance_levels", {}), overview.get("fatigue_levels", {})
    facts.append("Agrégats anonymes des modules IA (nombre de joueurs) — vigilance : " +
                 (", ".join(f"{k} {v}" for k, v in vig.items()) or "aucun résultat") + " ; écarts de fatigue : " +
                 (", ".join(f"{k} {v}" for k, v in fat.items()) or "aucun résultat"))
    facts.append("Les alertes individuelles (charge, bien-être) relèvent du staff des équipes concernées")
    return result("admin_alerts", "Alertes globales", facts,
                  notes=["Comptages sans nom ni équipe ; aucune donnée de bien-être individuelle n'est communiquée à l'administrateur."],
                  sources=["Tableau de bord ADMIN", "Modules IA (agrégats)"])


AI_MODULES = [  # (cle, nom, objectif, fonctionnement, donnees, limite) : conclusions des phases ML 8 a 11 (docs/ml/)
    ("performance", "Estimation expérimentale de performance (ML 1)",
     "Estimer la note PlayeRank du prochain match à partir des matchs précédents",
     "Modèle d'apprentissage (gradient boosting) entraîné sur des données publiques",
     "Statistiques des matchs précédents du joueur (hors gardiens)",
     "Capacité prédictive limitée (R² 0,023 sur le test) ; erreur absolue moyenne 0,0117 sur l'échelle PlayeRank, qui n'est ni l'IPG "
     "ni une note sur 100 et n'est pas un intervalle de confiance individuel"),
    ("profile", "Profilage statistique des joueurs (ML 3)",
     "Situer le style de jeu d'un joueur parmi 3 profils statistiques de son groupe de postes",
     "Regroupement non supervisé (KMeans, k = 3 par groupe de postes)",
     "Moyennes par 90 minutes sur au moins 10 matchs et 900 minutes (gardiens non couverts)",
     "Exploratoire : profils peu séparés (silhouettes 0,18 à 0,23) ; un profil n'est pas un poste ni une consigne tactique ; "
     "la distance au profil n'est pas une probabilité"),
    ("vigilance", "Vigilance liée à la charge et à la récupération (ML 2)",
     "Signaler les situations de charge ou de récupération à examiner par le staff",
     "Règles déterministes documentées (ACWR, monotonie, questionnaires), sans modèle prédictif",
     "Charge d'entraînement (sRPE) et questionnaires de bien-être",
     "Aucun modèle de probabilité de blessure n'a été validé (aucun modèle ne se distingue du hasard sur TACKLE) : aucune probabilité n'est affichée"),
    ("fatigue", "Détection statistique des écarts de fatigue (ML 4)",
     "Repérer un questionnaire du jour inhabituel par rapport aux habitudes du joueur",
     "Écart statistique (z robustes) avec des seuils issus du jeu public SoccerMon",
     "Questionnaire du jour et historique de questionnaires du joueur",
     "Seuils expérimentaux non validés cliniquement ; un écart n'est ni un diagnostic ni une mesure physiologique de la fatigue"),
]
STATUS_WORDS = {"ok": "évaluable", "position_not_covered": "poste non couvert", "insufficient_history": "historique insuffisant",
                "no_upcoming_match": "aucun match à venir", "no_wellness_today": "pas de questionnaire du jour", "atypical": "atypique",
                "model_unavailable": "modèle indisponible", "no_data": "aucune donnée", "missing_values": "données manquantes"}


def ai_modules(db: Session, access: AssistantAccess, technical: bool = False, **_: Any) -> dict:
    """Les quatre modules IA : objectif, etat reel, fonctionnement, donnees, limites (agregats sans nom).
    Les chemins d'artefacts et les versions ne sont donnes que sur demande technique."""
    overview = ai_tools.admin_overview(db)
    statuses = overview.get("statuses", {})
    artifacts = (overview.get("status") or {}).get("modules", {})
    n = overview.get("players_analysed", 0)
    art_key = {"performance": "performance", "profile": "profiling", "fatigue": "fatigue"}

    def state(key: str) -> str:
        if key == "vigilance":
            ok = statuses.get("vigilance", {}).get("ok", 0)
            return f"opérationnel (règles) — calculé pour {ok} joueur(s) sur {n}"
        art = artifacts.get(art_key[key], {})
        if not art.get("present"):
            return "indisponible (artefact absent)"
        if art.get("error"):
            return "indisponible (erreur de chargement)"
        counts = statuses.get(key, {})
        if key == "performance" and not counts:
            return "opérationnel à la demande (calcul par joueur, avant un match programmé)"
        detail = ", ".join(f"{STATUS_WORDS.get(k, k)} {v}" for k, v in sorted(counts.items()))
        return "opérationnel" + (f" — {detail}" if detail else "")

    rows, facts = [], ["Point clé : FootPerf comporte 4 modules d'aide à la décision ; seuls deux reposent sur un modèle appris "
                       "(estimation de performance et profilage), la vigilance applique des règles et les écarts de fatigue sont statistiques"]
    for key, name, goal, how, data, limit in AI_MODULES:
        st = state(key)
        rows.append([name, goal, st, how, data, limit])
        facts.append(f"{name} : {goal.lower()} — {how.lower()} ; état : {st}")
    facts.append("Limites : estimation à capacité prédictive limitée, profils exploratoires, aucune probabilité de blessure, écarts de fatigue "
                 "sans valeur de diagnostic (détail par module dans le tableau)")
    levels = overview.get("vigilance_levels") or {}
    if levels:
        facts.append("Niveaux de vigilance aujourd'hui (agrégat sans nom) : " + ", ".join(f"{k} {v}" for k, v in sorted(levels.items())))
    if technical:
        for name, art in artifacts.items():
            facts.append(f"Détail technique — artefact {name} : {art.get('artifact')} ({'chargé' if art.get('loaded') else 'présent, chargé à la demande' if art.get('present') else 'absent'})")
        versions = (overview.get("status") or {}).get("versions") or {}
        facts.append("Détail technique — versions : " + ", ".join(f"{k} {v}" for k, v in versions.items()))
    chart = None
    prof = overview.get("profiles") or {}
    if prof:
        chart = {"type": "bar", "title": "Répartition des profils statistiques (joueurs actifs évaluables)", "categories": list(prof),
                 "series": [{"name": "Joueurs", "data": list(prof.values())}]}
    return result("ai_modules", "Les quatre modules d'intelligence artificielle", facts, exact_only=True, chart=chart,
                  table={"columns": ["Module", "Objectif", "État actuel", "Fonctionnement", "Données utilisées", "Principales limites"], "rows": rows},
                  notes=["Résultats expérimentaux, d'aide à l'analyse uniquement ; les données de démonstration sont fictives et n'ont pas servi à "
                         "valider les modèles."], sources=["docs/ml/ (phases 8 à 11)", "Modules IA (agrégats sans nom)"])


def data_quality(db: Session, access: AssistantAccess, **_: Any) -> dict:
    players = list(db.scalars(select(Player).where(Player.status == RecordStatus.ACTIVE)))
    no_pos = sum(1 for p in players if p.primary_position is None)
    no_team = sum(1 for p in players if p.team_id is None)
    played = list(db.scalars(select(Match).where(Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None))))
    with_stats = set(db.scalars(select(MatchPlayerStat.match_id).distinct()))
    no_stats = sum(1 for m in played if m.id not in with_stats)
    no_score = sum(1 for m in played if m.goals_for is None)
    stat_rows = db.scalar(select(func.count()).select_from(MatchPlayerStat)) or 0
    no_xg = db.scalar(select(func.count()).select_from(MatchPlayerStat).where(MatchPlayerStat.xg.is_(None))) or 0
    since = date.today() - timedelta(days=28)
    sessions = list(db.scalars(select(TrainingSession).where(TrainingSession.status == TrainingStatus.COMPLETED,
                                                             TrainingSession.starts_at >= since)))
    att = list(db.scalars(select(TrainingAttendance).where(TrainingAttendance.session_id.in_([s.id for s in sessions])))) if sessions else []
    no_gps = sum(1 for a in att if a.distance_km is None)
    no_rpe = sum(1 for a in att if a.rpe is None and a.srpe is None)
    minutes = Counter()
    for s in db.scalars(select(MatchPlayerStat)):
        minutes[s.player_id] += s.minutes
    profiling_ok = sum(1 for p in players if minutes.get(p.id, 0) >= 900)
    facts = [f"Point clé : {profiling_ok} joueur(s) sur {len(players)} atteignent 900 minutes (seuil du profil de jeu)",
             f"Matchs joués sans statistiques individuelles : {no_stats} ; sans score : {no_score}",
             f"Lignes de statistiques sans xG : {no_xg} sur {stat_rows}",
             f"Présences des 28 derniers jours sans GPS : {no_gps} sur {len(att)} ; sans RPE officiel : {no_rpe} sur {len(att)}",
             f"Joueurs sans poste : {no_pos} ; sans équipe : {no_team}"]
    return result("data_quality", "Qualité des données", facts,
                  table={"columns": ["Contrôle", "Nombre", "Total"], "rows": [
                      ["Joueurs ≥ 900 min", profiling_ok, len(players)], ["Matchs sans statistiques", no_stats, len(played)],
                      ["Statistiques sans xG", no_xg, stat_rows], ["Présences sans GPS (28 j)", no_gps, len(att)],
                      ["Présences sans RPE officiel (28 j)", no_rpe, len(att)], ["Joueurs sans poste", no_pos, len(players)]]},
                  notes=["Comptages sans donnée nominative."], sources=["Base FootPerf (lecture seule)"])


def scientific_limits(db: Session, access: AssistantAccess, **_: Any) -> dict:
    facts = ["Point clé : FootPerf est un outil d'aide à l'analyse ; aucun résultat ne constitue un avis médical ou une décision sportive automatique",
             "IPG : pondérations provisoires et seuils expérimentaux, référentiels externes (Wyscout, SkillCorner) à recalibrer sur l'effectif",
             "ML 1 : faible pouvoir explicatif (R² 0,023) ; une erreur absolue moyenne n'est pas un intervalle de confiance individuel",
             "ML 2 : données de blessure insuffisantes (9 épisodes TACKLE) : aucune probabilité de blessure",
             "ML 3 : styles en continuum (silhouettes 0,18 à 0,23) ; aucune variable défensive dans la variante FootPerf",
             "ML 4 : seuils issus d'une autre population (SoccerMon) ; un écart statistique n'est pas une fatigue physiologique",
             "Coach Assistant : modèle local de 3 milliards de paramètres ; les chiffres sont contrôlés, mais une interprétation peut être imparfaite",
             "Données de démonstration fictives : elles illustrent les fonctionnalités et ne servent à aucune évaluation scientifique"]
    return result("scientific_limits", "Limites scientifiques", facts, sources=["docs/ml/", "docs/kpi-ipg.md", "docs/coach-assistant.md"])


# ------------------------------------------------------------------ IPG et charge sur une periode demandee
def ipg_period(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """IPG calcule sur la periode demandee ; evolution par fenetres de 30 jours a l'interieur de cette periode
    (le texte et le graphique viennent du meme calcul)."""
    period = _window(periods, 90)
    start = period.start or season_start(date.today())
    subject = _subject(access, player)
    dims, res = player_space.player_ipg(db, player, start, period.end, access.visible_dimensions)
    facts = [f"Joueur : {name_of(player)}", f"Période demandée : {period.label} (du {start:%d/%m/%Y} au {period.end:%d/%m/%Y})"]
    if res["value"] is not None:
        facts.insert(0, f"Point clé : IPG de {num(res['value'])} sur 100 sur l'ensemble de la période (statut {res['status']}, "
                        f"couverture {num(res.get('coverage'))} %)")
    else:
        facts.insert(0, f"Point clé : IPG non calculable sur cette période ({res.get('message') or 'données insuffisantes'})")
    windows, cursor = [], period.end
    while cursor - timedelta(days=29) >= start and len(windows) < 12:
        w_start = cursor - timedelta(days=29)
        _, w = player_space.player_ipg(db, player, w_start, cursor, access.visible_dimensions)
        windows.append((w_start, cursor, w["value"]))
        cursor = w_start - timedelta(days=1)
    windows.reverse()
    known = [w for w in windows if w[2] is not None]
    chart = None
    if len(known) >= 2:
        delta = known[-1][2] - known[0][2]
        word = "stable" if abs(delta) < 2 else "en hausse" if delta > 0 else "en baisse"
        facts.insert(1, f"Point clé : évolution {word} par fenêtres de 30 jours ({num(known[0][2])} au {known[0][1]:%d/%m} puis "
                        f"{num(known[-1][2])} au {known[-1][1]:%d/%m}, {signed(round(delta, 1))} points ; seuil de stabilité ± 2)")
        chart = {"type": "line", "title": "IPG par fenêtre de 30 jours (sur 100)", "categories": [f"{w[1]:%d/%m}" for w in windows],
                 "y_max": 100, "series": [{"name": "IPG", "data": [w[2] for w in windows]}]}
    elif windows:
        facts.append(f"Évolution non mesurable : {len(known)} fenêtre(s) de 30 jours avec un IPG calculé sur {len(windows)}")
    else:
        facts.append("Période plus courte que 30 jours : pas d'évolution par fenêtre, seul l'IPG global est donné")
    for d in dims:
        if d["status"] != "restricted":
            facts.append(f"Dimension {d['label']} : " + (f"{num(d['score'])} sur 100" if d["score"] is not None else "non évaluée"))
    return result("ipg_period", "IPG sur la période", facts, chart=chart,
                  notes=["Pondérations provisoires et référentiels externes (expérimental) ; une fenêtre exige au moins 180 minutes jouées."],
                  sources=["Méthodologie IPG"], subject=subject)


def load_evolution(db: Session, access: AssistantAccess, player: Player, periods: list[Period] | None = None, **_: Any) -> dict:
    """Evolution de la charge (sRPE) d'un joueur sur une periode : semaines, tendance, charges aigue et chronique actuelles."""
    from app.services import training_load
    period = _window(periods, 56)
    start = period.start or season_start(date.today())
    items = [(d, load) for d, load in player_space._load_items(db, player, since=start) if d <= period.end]
    subject = _subject(access, player)
    facts = [f"Joueur : {name_of(player)}", f"Période demandée : {period.label} (du {start:%d/%m/%Y} au {period.end:%d/%m/%Y})"]
    if not items:
        facts.append("Aucune séance avec une charge calculable (RPE et durée) sur cette période")
        return result("load_evolution", "Évolution de la charge", facts, status="empty", subject=subject)
    weeks: dict[date, float] = defaultdict(float)
    for d, load in items:
        weeks[d - timedelta(days=d.weekday())] += load
    monday = start - timedelta(days=start.weekday())
    series = []
    while monday <= period.end:
        series.append((monday, round(weeks.get(monday, 0))))
        monday += timedelta(days=7)
    facts.append(f"Données couvertes : {len(items)} séance(s) chargée(s) du {items[0][0]:%d/%m/%Y} au {items[-1][0]:%d/%m/%Y}")
    note = coverage_note(period, items[0][0], items[-1][0])
    if note:
        facts.append(note)
    values = [v for _, v in series]
    if len(values) >= 4:
        half = len(values) // 2
        a, b = mean(values[:half]), mean(values[-half:])
        word = "stable" if abs(b - a) < 0.1 * max(a, 1) else "en hausse" if b > a else "en baisse"
        facts.insert(0, f"Point clé : charge hebdomadaire {word} ({num(round(a))} UA par semaine en moyenne sur les {half} premières semaines, "
                        f"{num(round(b))} UA sur les {half} dernières ; seuil de stabilité ± 10 %)")
    else:
        facts.append(f"Moins de 4 semaines ({len(values)}) : pas de tendance calculée")
    summary = training_load.load_summary(items, min(period.end, date.today()))
    facts += [f"Charge aiguë (7 derniers jours de la période) : {num(summary['acute_load'])} UA",
              f"Charge chronique (moyenne hebdomadaire sur 28 jours) : {num(summary['chronic_load'])} UA",
              f"ACWR : {num(summary['acwr'], 2)} ({ACWR_LABELS.get(summary['acwr_zone'] or '', 'non calculé')})",
              "Lecture : l'ACWR compare la charge des 7 derniers jours à la charge hebdomadaire moyenne des 28 jours ; "
              "zone habituelle 0,8 – 1,3, au-delà de 1,5 la hausse est rapide. C'est un indicateur de charge, pas une prédiction de blessure"]
    chart = {"type": "bar", "title": "Charge hebdomadaire (UA, sRPE)", "categories": [f"{m:%d/%m}" for m, _ in series],
             "series": [{"name": "Charge", "data": values}]}
    return result("load_evolution", "Évolution de la charge", facts, chart=chart,
                  table={"columns": ["Semaine du", "Charge (UA)"], "rows": [[f"{m:%d/%m/%Y}", v] for m, v in series]},
                  notes=["sRPE = RPE × durée ; une semaine à 0 UA signifie aucune séance chargée enregistrée."],
                  sources=["Séances, présences et RPE"], subject=subject)


# ------------------------------------------------------------------ enregistrement dans le catalogue des outils
def _register() -> None:
    """Ajoute les analyses au catalogue ``tools.TOOLS`` (roles et capacites controles par ``tools.run``)."""
    from app.chatbot import tools as catalog

    perf, load, well = Capability.VIEW_PERFORMANCE, Capability.VIEW_LOAD, Capability.VIEW_WELLNESS
    me_or_staff = ("player", "staff")
    specs = [
        ("match_log", "Match par match", "Performances match par match d'un joueur, sur une période ou les N derniers matchs", me_or_staff, (perf,), "required", match_log),
        ("best_match", "Meilleur match", "Meilleur match d'un joueur selon un critère explicite", me_or_staff, (perf,), "required", best_match),
        ("compare_matches", "Comparaison de matchs", "Compare les deux derniers matchs d'un joueur", me_or_staff, (perf,), "required", compare_matches),
        ("compare_periods", "Comparaison de périodes", "Compare deux périodes d'un joueur (statistiques et IPG)", me_or_staff, (perf,), "required", compare_periods),
        ("period_stats", "Statistiques sur une période", "Statistiques de match d'un joueur sur une période donnée", me_or_staff, (perf,), "required", period_stats),
        ("strengths", "Points forts", "Points forts et axes de progression d'un joueur", me_or_staff, (perf,), "required", strengths),
        ("offense_defense", "Offensif et défensif", "Volet offensif et défensif d'un joueur (avec ses limites)", me_or_staff, (perf,), "required", offense_defense),
        ("improve", "Progression", "Pistes de progression prudentes sur une dimension", me_or_staff, (perf,), "required", improve),
        ("ipg_period", "IPG sur une période", "IPG d'un joueur sur une période demandée et son évolution", me_or_staff, (perf,), "required", ipg_period),
        ("load_evolution", "Évolution de la charge", "Évolution de la charge d'entraînement d'un joueur sur une période", me_or_staff, (load,), "required", load_evolution),
        ("prepare_match", "Préparation du match", "Préparation du prochain match", me_or_staff, (), "required", prepare_match),
        ("wellness_periods", "Bien-être sur deux périodes", "Compare le bien-être déclaré sur deux périodes", me_or_staff, (well,), "optional", wellness_periods),
        ("team_performance", "Performances collectives", "Synthèse des performances collectives sur une période", ("staff",), (perf,), "none", team_performance),
        ("team_matches", "Analyse de match", "Analyse des derniers matchs, du dernier match ou de la dernière défaite", ("staff",), (perf,), "none", team_matches_analysis),
        ("compare_teams", "Comparaison d'équipes", "Compare deux équipes sur une même période (résultats, buts, statistiques d'équipe)", ("staff", "admin"), (), "none", compare_teams),
        ("home_away", "Domicile / extérieur", "Compare les matchs à domicile et à l'extérieur", ("staff",), (perf,), "none", home_away),
        ("wins_losses", "Victoires / défaites", "Compare les matchs gagnés et perdus", ("staff",), (perf,), "none", wins_losses),
        ("finishing", "Efficacité devant le but", "Buts marqués et buts attendus (xG), conversion des tirs", ("staff",), (perf,), "none", finishing),
        ("attack_defense", "Attaque et défense", "Attaque et défense de l'équipe", ("staff",), (perf,), "none", team_attack_defense),
        ("ranking", "Classement", "Classement des joueurs selon un critère explicite", ("staff",), (perf,), "none", ranking),
        ("lineup", "Composition indicative", "Composition indicative pour le prochain match (sans décision médicale)", ("staff",), (perf, Capability.VIEW_AVAILABILITY), "none", lineup),
        ("gps", "Données GPS", "Distances, sprints et vitesses issues du GPS", ("staff",), (load,), "none", gps),
        ("unusual_load", "Charges inhabituelles", "Joueurs avec une charge inhabituelle (ACWR, monotonie)", ("staff",), (load,), "none", unusual_load),
        ("load_performance", "Charge et performance", "Association charge / performance (si les données suffisent)", ("staff",), (load, perf), "none", load_performance),
        ("availability", "Disponibilité", "Disponibilité partageable de l'effectif", ("staff",), (Capability.VIEW_AVAILABILITY,), "none", availability),
        ("fatigue_signals", "Signaux de fatigue", "Écarts de fatigue et vigilance de l'effectif", ("staff",), (load, well), "none", fatigue_signals),
        ("player_recovery", "Fatigue et récupération", "Fatigue, sommeil, courbatures, charge et écarts de fatigue d'un joueur", ("staff",), (well,), "required", player_recovery),
        ("return_dates", "Échéances de retour", "Dates prévisionnelles de retour enregistrées, retards et dossiers à revoir", ("staff",), (), "none", return_dates),
        ("definition", "Définitions", "Définition des indicateurs (ACWR, monotonie, sRPE, RPE, bien-être, z-score)", ("player", "staff", "admin"), (), "none", definition),
        ("vigilance_limits", "Limites de la vigilance", "Limites du module de vigilance et des écarts de fatigue", ("staff", "admin"), (), "none", vigilance_limits),
        ("platform_overview", "Bilan de la plateforme", "Bilan global de la plateforme", ("admin",), (), "none", platform_overview),
        ("positions", "Répartition par poste", "Répartition des joueurs par poste", ("admin",), (), "none", positions),
        ("global_trends", "Tendances globales", "Tendances globales de performance par mois", ("admin",), (), "none", global_trends),
        ("admin_alerts", "Alertes globales", "Alertes globales sans donnée individuelle", ("admin",), (), "none", admin_alerts),
        ("ai_modules", "Modules IA", "Objectif, état, données et limites des 4 modules IA", ("admin",), (), "none", ai_modules),
        ("ai_status", "État IA", "État des modules IA (quatre modules, détails techniques sur demande)", ("admin",), (), "none", ai_modules),
        ("data_quality", "Qualité des données", "Qualité et complétude des données", ("admin",), (), "none", data_quality),
        ("scientific_limits", "Limites scientifiques", "Limites scientifiques de la plateforme", ("player", "staff", "admin"), (), "none", scientific_limits),
    ]
    for name, label, description, roles, caps, mode, handler in specs:
        catalog.TOOLS[name] = catalog._t(name, label, description, roles, caps, mode, handler)


_register()
