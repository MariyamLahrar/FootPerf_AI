"""Analyses de l'espace STAFF : statistiques, comparaisons, charge, bien-etre, alertes, tableau de bord.

Principes :
- toutes les valeurs proviennent de PostgreSQL (aucune valeur simulee) ;
- une donnee absente reste ``None`` (affichee « — »), jamais remplacee par zero ;
- les alertes sont issues de regles explicites (``ALERT_RULES``), sans valeur de diagnostic
  medical ni prediction (les modeles d'IA viendront dans le bloc IA) ;
- chaque bloc n'est calcule que si le profil dispose de la capacite correspondante.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean
from uuid import UUID

from sqlalchemy import select

from app.core.errors import AppError
from app.models.medical import Injury, InjuryStatus
from app.models.sport import POSITION_GROUPS, ActivityLog, MatchStatus, Player, TrainingStatus
from app.permissions.scopes import Capability
from app.permissions.staff_context import StaffContext
from app.services import ipg, player_space, training_load, wellness
from app.services.sport import aggregate_player_stats, match_result, ratio
from app.services.staff_space import (
    _event,
    availability_counts,
    availability_map,
    full_name,
    load_items_by_player,
    mean_or_none,
    now_utc,
    played_stats,
    team_matches,
    team_players,
    team_sessions,
    wellness_by_player,
)

ALERT_RULES = [
    "ACWR > 1,5 : critique ; 1,3 à 1,5 : attention ; < 0,8 avec au moins 3 séances sur 28 jours : sous-charge (info).",
    "Bien-être : z-score ≤ −1,5 : critique ; entre −1,5 et −1 : attention (au moins 7 réponses antérieures).",
    "Sommeil : moins de 6 h sur les 3 dernières nuits déclarées : critique ; moyenne 7 jours entre 6 et 7 h : attention.",
    "Fatigue déclarée ≥ 4/5 sur les 3 dernières réponses : attention.",
    "Vitesse maximale de la dernière séance < 90 % du maximum des 60 derniers jours : attention (90-95 % : info).",
    "Aucun questionnaire depuis 3 jours : info (taux de réponse).",
    "Retour prévisionnel dépassé sans décision du staff médical : rappel de suivi (profil médical).",
    "Ces alertes décrivent des données déclarées ou mesurées : elles ne constituent ni un diagnostic ni une prédiction.",
]
LEVEL_ORDER = {"critical": 0, "attention": 1, "info": 2}


def _period(days: int, date_to: date | None = None) -> tuple[date, date]:
    end = date_to or date.today()
    return end - timedelta(days=days - 1), end


# ======================================================================= statistiques
def statistics(db, ctx: StaffContext, team_id: UUID | None = None, season: str | None = None, competition: str | None = None,
               position: str | None = None, date_from: date | None = None, date_to: date | None = None) -> dict:
    ctx.require(Capability.VIEW_PERFORMANCE)
    team_ids = ctx.teams_filter(team_id)
    rows = played_stats(db, team_ids, date_from, date_to, season, competition)
    all_rows = played_stats(db, team_ids)
    totals = aggregate_player_stats(rows)
    roster = {p.id: p for p in team_players(db, team_ids)} | {r.player_id: r.player for r in rows}
    players = []
    for player_id, stats in totals.items():
        player = roster[player_id]
        if position and player.primary_position != position and POSITION_GROUPS[player.primary_position] != position:
            continue
        stats["cards"] = stats["yellow_cards"] + stats["red_cards"]
        stats["shots_per90"] = round(stats["shots"] * 90 / stats["minutes"], 2) if stats["minutes"] else None
        players.append({"player_id": player_id, "name": full_name(player), "jersey_number": player.jersey_number,
                        "position": player.primary_position, "position_group": POSITION_GROUPS[player.primary_position],
                        "team_name": player.team.name if player.team else None, "photo": player.photo, **stats})
    players.sort(key=lambda p: (-p["minutes"], p["name"]))
    by_match: dict[UUID, list] = defaultdict(list)
    for row in rows:
        by_match[row.match_id].append(row)
    series = []
    for match_rows in by_match.values():
        match = match_rows[0].match
        agg = {f: sum(getattr(r, f) for r in match_rows) for f in ("shots", "shots_on_target", "passes_attempted", "passes_completed", "duels", "duels_won", "tackles", "interceptions")}
        xg = [r.xg for r in match_rows if r.xg is not None]
        series.append({"match_id": match.id, "date": match.kickoff_at, "opponent": match.opponent, "team_name": match.team.name,
                       "competition": match.competition, "goals_for": match.goals_for, "goals_against": match.goals_against,
                       "result": match_result(match), "shots": agg["shots"], "shots_on_target": agg["shots_on_target"],
                       "pass_accuracy": ratio(agg["passes_completed"], agg["passes_attempted"]),
                       "duel_success": ratio(agg["duels_won"], agg["duels"]),
                       "defensive_actions": agg["tackles"] + agg["interceptions"],
                       "xg": round(sum(xg), 2) if xg else None})
    series.sort(key=lambda s: s["date"])
    groups = defaultdict(list)
    for p in players:
        groups[p["position_group"]].append(p)
    by_group = []
    for group, members in groups.items():
        minutes = sum(m["minutes"] for m in members)
        by_group.append({
            "group": group, "players": len(members), "minutes": minutes,
            "goals": sum(m["goals"] for m in members), "assists": sum(m["assists"] for m in members),
            "goals_per90": round(sum(m["goals"] for m in members) * 90 / minutes, 2) if minutes else None,
            "pass_accuracy": ratio(sum(m["passes_completed"] for m in members), sum(m["passes_attempted"] for m in members)),
            "duel_success": ratio(sum(m["duels_won"] for m in members), sum(m["duels"] for m in members)),
            "defensive_actions_per90": round(sum(m["tackles"] + m["interceptions"] for m in members) * 90 / minutes, 2) if minutes else None,
        })
    results = [s["result"] for s in series]
    return {
        "players": players,
        "matches": series,
        "by_position": sorted(by_group, key=lambda g: ["Gardiens", "Défenseurs", "Milieux", "Attaquants"].index(g["group"])),
        "team": {"played": len(series), "wins": results.count("W"), "draws": results.count("D"), "losses": results.count("L"),
                 "goals_for": sum(s["goals_for"] or 0 for s in series), "goals_against": sum(s["goals_against"] or 0 for s in series),
                 "pass_accuracy": mean_or_none(s["pass_accuracy"] for s in series),
                 "duel_success": mean_or_none(s["duel_success"] for s in series)},
        "filters": {"seasons": sorted({r.match.season for r in all_rows}, reverse=True),
                    "competitions": sorted({r.match.competition for r in all_rows if r.match.competition})},
    }


def _aggregate_period(db, player: Player, start: date, end: date) -> dict | None:
    rows = player_space._played_stats(db, player, date_from=start, date_to=end)
    totals = aggregate_player_stats(rows).get(player.id)
    if totals:
        totals["cards"] = totals["yellow_cards"] + totals["red_cards"]
    return totals


def compare_players(db, ctx: StaffContext, player_ids: list[UUID], date_from: date | None, date_to: date | None) -> dict:
    ctx.require(Capability.VIEW_PERFORMANCE)
    if not 2 <= len(set(player_ids)) <= 4:
        raise AppError(422, "validation_error", "Selectionnez de 2 a 4 joueurs differents")
    end = date_to or date.today()
    start = date_from or end - timedelta(days=89)
    if start > end:
        raise AppError(422, "validation_error", "La date de debut doit preceder la date de fin")
    items = []
    for player_id in dict.fromkeys(player_ids):
        player = ctx.player(db, player_id, Capability.VIEW_PERFORMANCE)
        dims, ipg_result = player_space.player_ipg(db, player, start, end, player_space.visible_dimensions(ctx.capabilities))
        items.append({
            "player_id": player.id, "name": full_name(player), "position": player.primary_position,
            "position_group": POSITION_GROUPS[player.primary_position], "team_name": player.team.name if player.team else None,
            "photo": player.photo, "jersey_number": player.jersey_number,
            "totals": _aggregate_period(db, player, start, end),
            "dimensions": [{"key": d["key"], "label": d["label"], "score": d["score"], "status": d["status"],
                            "score_rule": d["rule"], "indicators": d["indicators"] if d["status"] != "restricted" else []}
                           for d in dims],
            "ipg": {k: ipg_result[k] for k in ("status", "value", "coverage", "confidence", "confidence_label", "message")},
        })
    return {"period": [start, end], "players": items,
            "rules": ["Scores de dimension sur 100 calculés comme dans l'espace joueur ; une dimension sans données "
                      "suffisantes est « Non évaluée ».",
                      "IPG : moyenne pondérée des dimensions évaluées (pondérations provisoires par rôle), publiée à partir "
                      "de 60 % de couverture ; dimensions non accessibles à votre profil exclues."]}


def ipg_ranking(db, ctx: StaffContext, team_id: UUID | None = None, position_group: str | None = None,
                period_days: int = 45) -> dict:
    """Classement IPG des joueurs des equipes affectees (dimensions masquees selon le profil)."""
    ctx.require(Capability.VIEW_PERFORMANCE)
    roster = team_players(db, ctx.teams_filter(team_id))
    if position_group:
        roster = [p for p in roster if POSITION_GROUPS[p.primary_position] == position_group]
    end = date.today()
    start = end - timedelta(days=period_days - 1)
    visible = player_space.visible_dimensions(ctx.capabilities)
    return {"period": [start, end], "players": player_space.ipg_ranking(db, roster, start, end, visible),
            "visible_dimensions": sorted(visible), "methodology": ipg.methodology()}


def compare_periods(db, ctx: StaffContext, a_from: date, a_to: date, b_from: date, b_to: date,
                    team_id: UUID | None = None, player_id: UUID | None = None) -> dict:
    ctx.require(Capability.VIEW_PERFORMANCE)
    for start, end in ((a_from, a_to), (b_from, b_to)):
        if start > end:
            raise AppError(422, "validation_error", "Chaque periode doit commencer avant de finir")
    if player_id:
        player = ctx.player(db, player_id, Capability.VIEW_PERFORMANCE)
        a, b = _aggregate_period(db, player, a_from, a_to), _aggregate_period(db, player, b_from, b_to)
        subject = full_name(player)
    else:
        team_ids = ctx.teams_filter(team_id)

        def collective(start, end):
            rows = played_stats(db, team_ids, start, end)
            if not rows:
                return None
            data = aggregate_player_stats([_Collective(r) for r in rows]).get("team")
            matches = {r.match_id: r.match for r in rows}
            data["matches"] = len(matches)
            data["goals_against"] = sum(m.goals_against or 0 for m in matches.values())
            data["cards"] = data["yellow_cards"] + data["red_cards"]
            return data

        a, b = collective(a_from, a_to), collective(b_from, b_to)
        subject = "Collectif"
    keys = ["matches", "minutes", "goals", "assists", "shots", "pass_accuracy", "shot_accuracy", "dribble_success",
            "duel_success", "tackles", "interceptions", "cards", "goals_against"]
    rows = []
    for key in keys:
        va, vb = (a or {}).get(key), (b or {}).get(key)
        if va is None and vb is None:
            continue
        delta = round(vb - va, 2) if va is not None and vb is not None else None
        rows.append({"key": key, "a": va, "b": vb, "delta": delta})
    return {"subject": subject, "periods": {"a": [a_from, a_to], "b": [b_from, b_to]}, "rows": rows}


class _Collective:
    def __init__(self, row):
        self._row = row
        self.player_id = "team"
        self.is_starter = False

    def __getattr__(self, name):
        return getattr(self._row, name)


# ======================================================================= charge physique
def load_overview(db, ctx: StaffContext, team_id: UUID | None = None, days: int = 28) -> dict:
    ctx.require(Capability.VIEW_LOAD)
    team_ids = ctx.teams_filter(team_id)
    today = date.today()
    start = today - timedelta(days=max(days, 28) + 28)
    sessions = [s for s in team_sessions(db, team_ids, start, today) if s.status != TrainingStatus.CANCELLED]
    items = load_items_by_player(db, sessions)
    roster = team_players(db, team_ids)
    period_start = today - timedelta(days=days - 1)
    players = []
    for player in roster:
        player_items = items.get(player.id, [])
        summary = training_load.load_summary(player_items, today)
        rows = [a for s in sessions if s.starts_at.date() >= period_start for a in s.attendance
                if a.player_id == player.id and a.status in player_space.PRESENT]
        players.append({
            "player_id": player.id, "name": full_name(player), "jersey_number": player.jersey_number,
            "position": player.primary_position, "team_name": player.team.name if player.team else None,
            **summary,
            "period_load": round(sum(l for d, l in player_items if d >= period_start)) if player_items else None,
            "sessions": len(rows),
            "distance_km": round(sum(a.distance_km for a in rows if a.distance_km is not None), 1) if any(a.distance_km is not None for a in rows) else None,
            "sprints": sum(a.sprints for a in rows if a.sprints is not None) if any(a.sprints is not None for a in rows) else None,
            "accelerations": sum(a.accelerations for a in rows if a.accelerations is not None) if any(a.accelerations is not None for a in rows) else None,
            "max_speed_kmh": max((a.max_speed_kmh for a in rows if a.max_speed_kmh is not None), default=None),
            "avg_heart_rate": mean_or_none(a.avg_heart_rate for a in rows),
            "avg_rpe": mean_or_none(a.rpe for a in rows),
        })
    # Courbes collectives : moyenne des joueurs ayant une charge, jour par jour.
    daily = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        summaries = [training_load.load_summary(items[p.id], day) for p in roster if items.get(p.id)]
        acute = [s["acute_load"] for s in summaries]
        chronic = [s["chronic_load"] for s in summaries if s["chronic_load"] is not None]
        acwr = [s["acwr"] for s in summaries if s["acwr"] is not None]
        day_loads = [l for p in roster for d, l in items.get(p.id, []) if d == day]
        daily.append({"date": day, "acute": mean_or_none(acute, 0), "chronic": mean_or_none(chronic, 0),
                      "acwr": mean_or_none(acwr, 2), "load": round(mean(day_loads)) if day_loads else None})
    all_items = [item for p in roster for item in items.get(p.id, [])]
    weekly = training_load.weekly_series(all_items, today, weeks=8)
    heat_days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    heatmap = [{"player_id": p.id, "name": full_name(p),
                "values": [round(sum(l for d, l in items.get(p.id, []) if d == day)) or None for day in heat_days]} for p in roster]
    zones = Counter(p["acwr_zone"] for p in players)
    return {
        "days": days,
        "players": players,
        "daily": daily,
        "weekly": weekly,
        "heatmap": {"days": heat_days, "rows": heatmap},
        "zones": {"low": zones["low"], "optimal": zones["optimal"], "watch": zones["watch"], "high": zones["high"],
                  "insufficient": zones[None]},
        "summary": {
            "sessions": len([s for s in sessions if s.starts_at.date() >= period_start and s.status == TrainingStatus.COMPLETED]),
            "avg_acwr": mean_or_none((p["acwr"] for p in players), 2),
            "total_distance_km": round(sum(p["distance_km"] or 0 for p in players), 1) if any(p["distance_km"] for p in players) else None,
            "total_sprints": sum(p["sprints"] or 0 for p in players) if any(p["sprints"] for p in players) else None,
            "avg_week_load": mean_or_none((w["load"] / max(1, len(roster)) for w in weekly[-4:] if w["sessions"]), 0),
        },
        "rules": training_load.LOAD_RULES,
    }


# ======================================================================= bien-etre / fatigue / recuperation
def wellness_overview(db, ctx: StaffContext, team_id: UUID | None = None, day: date | None = None, days: int = 30) -> dict:
    ctx.require(Capability.VIEW_WELLNESS)
    team_ids = ctx.teams_filter(team_id)
    day = day or date.today()
    roster = team_players(db, team_ids)
    entries = wellness_by_player(db, [p.id for p in roster], day - timedelta(days=days + 28))
    comments = ctx.can(Capability.VIEW_WELLNESS_COMMENTS)
    rows, missing = [], []
    for player in roster:
        history = [e for e in entries.get(player.id, []) if e.entry_date <= day]
        entry = next((e for e in history if e.entry_date == day), None)
        last7 = [e for e in history if e.entry_date > day - timedelta(days=7)]
        last30 = [e for e in history if e.entry_date > day - timedelta(days=30)]
        read = wellness.entry_read(entry, history) if entry else None
        if read and not comments:
            read["comment"] = None
        if entry is None:
            missing.append({"player_id": player.id, "name": full_name(player),
                            "last_answer": history[-1].entry_date if history else None})
        rows.append({
            "player_id": player.id, "name": full_name(player), "jersey_number": player.jersey_number,
            "position": player.primary_position, "team_name": player.team.name if player.team else None,
            "entry": read,
            "avg_7d": {f: wellness.average(last7, f) for f in ("score", "fatigue", "sleep_hours", "soreness", "stress", "mood", "motivation")},
            "avg_30d": {f: wellness.average(last30, f) for f in ("score", "fatigue", "sleep_hours")},
            "responses_7d": len(last7),
        })
    series = []
    for offset in range(days - 1, -1, -1):
        current = day - timedelta(days=offset)
        day_entries = [e for p in roster for e in entries.get(p.id, []) if e.entry_date == current]
        series.append({"date": current, "responses": len(day_entries),
                       "score": wellness.average(day_entries, "score"), "fatigue": wellness.average(day_entries, "fatigue"),
                       "sleep_hours": wellness.average(day_entries, "sleep_hours"), "soreness": wellness.average(day_entries, "soreness"),
                       "stress": wellness.average(day_entries, "stress"), "mood": wellness.average(day_entries, "mood")})

    def window(n):
        chunk = [s for s in series[-n:] if s["score"] is not None]
        return {f: mean_or_none(s[f] for s in chunk) for f in ("score", "fatigue", "sleep_hours", "soreness", "stress")}

    previous = [s for s in series[-14:-7] if s["score"] is not None]
    answered = len(roster) - len(missing)
    return {
        "date": day,
        "players": rows,
        "missing": missing,
        "response_rate": ratio(answered, len(roster)),
        "participation_7d": ratio(sum(r["responses_7d"] for r in rows), len(roster) * 7),
        "series": series,
        "trend_7d": window(7),
        "trend_30d": window(days),
        "previous_7d": {f: mean_or_none(s[f] for s in previous) for f in ("score", "fatigue", "sleep_hours", "soreness", "stress")},
        "comments_visible": comments,
        "rules": wellness.WELLNESS_RULES,
    }


def recovery_overview(db, ctx: StaffContext, team_id: UUID | None = None) -> dict:
    ctx.require(Capability.VIEW_WELLNESS)
    team_ids = ctx.teams_filter(team_id)
    today = date.today()
    roster = team_players(db, team_ids)
    entries = wellness_by_player(db, [p.id for p in roster], today - timedelta(days=42))
    loads = load_items_by_player(db, team_sessions(db, team_ids, today - timedelta(days=56), today)) if ctx.can(Capability.VIEW_LOAD) else {}
    avail = availability_map(db, [p.id for p in roster])
    players = []
    for player in roster:
        history = entries.get(player.id, [])
        last = history[-1] if history else None
        last7 = [e for e in history if e.entry_date > today - timedelta(days=7)]
        prev7 = [e for e in history if today - timedelta(days=14) < e.entry_date <= today - timedelta(days=7)]
        load = training_load.load_summary(loads.get(player.id, []), today) if loads else None
        z = wellness.z_score(last, history) if last else None
        score = wellness.wellness_score(last) if last else None
        signals = []
        if z is not None and z <= wellness.Z_ALERT:
            signals.append("Bien-être sous la normale")
        if last and last.fatigue >= wellness.HIGH:
            signals.append("Fatigue élevée")
        if last and last.soreness >= wellness.HIGH:
            signals.append("Douleurs élevées")
        avg_sleep = wellness.average(last7, "sleep_hours")
        if avg_sleep is not None and avg_sleep < 7:
            signals.append("Sommeil < 7 h")
        if load and load["acwr_zone"] == "high":
            signals.append("ACWR > 1,5")
        status = "insufficient" if last is None else ("watch" if len(signals) >= 2 else "attention" if signals else "good")
        players.append({
            "player_id": player.id, "name": full_name(player), "jersey_number": player.jersey_number,
            "position": player.primary_position, "availability": avail[player.id],
            "last_date": last.entry_date if last else None, "score": score, "zone": wellness.score_zone(score), "z_score": z,
            "sleep_7d": avg_sleep, "fatigue_7d": wellness.average(last7, "fatigue"), "fatigue_prev_7d": wellness.average(prev7, "fatigue"),
            "soreness_7d": wellness.average(last7, "soreness"),
            "acwr": load["acwr"] if load else None, "acwr_zone": load["acwr_zone"] if load else None,
            "signals": signals, "status": status,
        })
    order = {"watch": 0, "attention": 1, "good": 2, "insufficient": 3}
    players.sort(key=lambda p: (order[p["status"]], p["name"]))
    return {"players": players, "counts": dict(Counter(p["status"] for p in players)),
            "rules": ["Statut « à surveiller » : au moins deux signaux ; « attention » : un signal ; « bon » : aucun signal.",
                      "Signaux : z-score ≤ −1, fatigue ou douleurs ≥ 4/5 (dernière réponse), sommeil moyen < 7 h, ACWR > 1,5."],
            "disclaimer": "Indicateurs déclaratifs et descriptifs : ils ne constituent pas un diagnostic médical."}


# ======================================================================= alertes
def alerts(db, ctx: StaffContext, team_id: UUID | None = None) -> dict:
    team_ids = ctx.teams_filter(team_id)
    today = date.today()
    roster = team_players(db, team_ids)
    items: list[dict] = []

    def add(level, category, player, title, detail, rule, link=None):
        items.append({"level": level, "category": category, "player_id": player.id if player else None,
                      "player_name": full_name(player) if player else None, "title": title, "detail": detail,
                      "rule": rule, "link": link or (f"/staff/joueurs/{player.id}" if player else None)})

    if ctx.can(Capability.VIEW_LOAD):
        sessions = team_sessions(db, team_ids, today - timedelta(days=60), today)
        loads = load_items_by_player(db, sessions)
        for player in roster:
            summary = training_load.load_summary(loads.get(player.id, []), today)
            if summary["acwr"] is not None:
                if summary["acwr"] > 1.5:
                    add("critical", "load", player, "Hausse marquée de la charge", f"ACWR {summary['acwr']}", "ACWR > 1,5")
                elif summary["acwr"] > 1.3:
                    add("attention", "load", player, "Charge en hausse", f"ACWR {summary['acwr']}", "ACWR entre 1,3 et 1,5")
                elif summary["acwr"] < 0.8:
                    add("info", "load", player, "Sous-charge relative", f"ACWR {summary['acwr']}", "ACWR < 0,8")
            speeds = [(s.starts_at, a.max_speed_kmh) for s in sessions for a in s.attendance
                      if a.player_id == player.id and a.max_speed_kmh is not None and s.status == TrainingStatus.COMPLETED]
            if len(speeds) >= 3:
                speeds.sort()
                last = speeds[-1][1]
                best = max(v for _, v in speeds)
                share = round(100 * last / best, 1) if best else None
                if share is not None and share < 90:
                    add("attention", "load", player, "Vitesse maximale en baisse", f"{last} km/h ({share} % du max. 60 j)",
                        "Vmax dernière séance < 90 % du max. 60 jours")
                elif share is not None and share < 95:
                    add("info", "load", player, "Vitesse maximale légèrement en baisse", f"{last} km/h ({share} % du max. 60 j)",
                        "Vmax dernière séance entre 90 et 95 %")
    if ctx.can(Capability.VIEW_WELLNESS):
        entries = wellness_by_player(db, [p.id for p in roster], today - timedelta(days=40))
        for player in roster:
            history = entries.get(player.id, [])
            if not history:
                add("info", "wellness", player, "Aucun questionnaire récent", "Aucune réponse sur 40 jours", "Pas de questionnaire depuis 3 jours")
                continue
            last = history[-1]
            if last.entry_date < today - timedelta(days=2):
                add("info", "wellness", player, "Questionnaire non complété", f"Dernière réponse le {last.entry_date:%d/%m}",
                    "Pas de questionnaire depuis 3 jours")
            z = wellness.z_score(last, history)
            if last.entry_date >= today - timedelta(days=1) and z is not None:
                if z <= -1.5:
                    add("critical", "wellness", player, "Bien-être nettement sous la normale", f"z-score {z}", "z ≤ −1,5")
                elif z <= -1:
                    add("attention", "wellness", player, "Bien-être sous la normale", f"z-score {z}", "−1,5 < z ≤ −1")
            recent = history[-3:]
            if len(recent) == 3 and all(e.sleep_hours < 6 for e in recent):
                add("critical", "wellness", player, "Sommeil insuffisant", "Moins de 6 h sur les 3 dernières nuits", "Sommeil < 6 h, 3 nuits")
            else:
                week = [e for e in history if e.entry_date > today - timedelta(days=7)]
                avg = wellness.average(week, "sleep_hours")
                if avg is not None and 6 <= avg < 7:
                    add("attention", "wellness", player, "Sommeil moyen inférieur à 7 h", f"{avg} h sur 7 jours", "Moyenne 7 j entre 6 et 7 h")
            if len(recent) == 3 and all(e.fatigue >= wellness.HIGH for e in recent):
                add("attention", "wellness", player, "Fatigue élevée persistante", "Fatigue ≥ 4/5 sur les 3 dernières réponses",
                    "Fatigue ≥ 4 sur 3 réponses")
    if ctx.can(Capability.VIEW_MEDICAL):
        for injury in db.scalars(select(Injury).join(Player).where(Player.team_id.in_(team_ids), Injury.status != InjuryStatus.FIT)):
            if injury.expected_return_date and injury.expected_return_date < today:
                add("attention", "medical", injury.player, "Suivi médical à actualiser",
                    f"Retour prévisionnel dépassé ({injury.expected_return_date:%d/%m})", "Retour prévisionnel dépassé",
                    f"/staff/suivi-medical?dossier={injury.id}")
    avail = availability_map(db, [p.id for p in roster])
    for player in roster:
        state = avail[player.id]
        if state["status"] == "unavailable" and state["since"] and state["since"] >= today - timedelta(days=2):
            add("info", "availability", player, "Nouvelle indisponibilité", f"{state['label']} depuis le {state['since']:%d/%m}",
                "Changement de disponibilité < 3 jours")
    items.sort(key=lambda a: (LEVEL_ORDER[a["level"]], a["category"], a["player_name"] or ""))
    counts = Counter(a["level"] for a in items)
    return {"items": items, "counts": {"critical": counts["critical"], "attention": counts["attention"], "info": counts["info"]},
            "rules": ALERT_RULES}


# ======================================================================= tableau de bord
def overview(db, ctx: StaffContext, team_id: UUID | None = None, season: str | None = None, days: int = 30,
             date_from: date | None = None, date_to: date | None = None, whole_history: bool = False) -> dict:
    """Tableau de bord STAFF. Deux familles d'indicateurs :
    - situation actuelle (effectif disponible, absences en cours, prochaines echeances) : toujours a la date du jour ;
    - statistiques historiques (bilan, buts, precision, resultats, graphiques) : periode selectionnee
      (fenetre glissante de ``days`` jours se terminant aujourd'hui, ou bornes ``date_from`` / ``date_to``) et saison.
    ``whole_history`` : bilan et resultats sur tout l'historique filtre par saison (synthese du Coach Assistant)."""
    team_ids = ctx.teams_filter(team_id)
    today = date.today()
    if date_from and date_to:
        start, end = date_from, date_to
    else:
        start, end = today - timedelta(days=days - 1), today
    roster = team_players(db, team_ids)
    avail = availability_map(db, [p.id for p in roster])
    matches = team_matches(db, team_ids, season=season)
    sessions = team_sessions(db, team_ids)
    moment = now_utc()
    next_match = next((m for m in matches if m.status == MatchStatus.SCHEDULED and m.kickoff_at >= moment), None)
    next_session = next((s for s in sessions if s.status == TrainingStatus.PLANNED and s.starts_at >= moment), None)
    played = [m for m in matches if m.status == MatchStatus.PLAYED]
    period_matches = [m for m in matches if start <= m.kickoff_at.date() <= end and m.status != MatchStatus.CANCELLED]
    period_played = [m for m in played if start <= m.kickoff_at.date() <= end]
    period_sessions = [s for s in sessions if start <= s.starts_at.date() <= end and s.status != TrainingStatus.CANCELLED]
    data: dict = {
        "filters": {"team_id": team_id, "season": season, "days": days},
        "period": {"date_from": start, "date_to": end, "days": (end - start).days + 1, "custom": bool(date_from and date_to)},
        "kpis": {
            "teams": len(team_ids),
            "players": len(roster),
            **availability_counts(avail.values()),
            "matches": len(period_matches),
            "matches_played": len(period_played),
            # planifies sur la periode mais sans score saisi (a venir, reportes ou non renseignes) ; annules exclus
            "matches_planned": len([m for m in period_matches if m.status in (MatchStatus.SCHEDULED, MatchStatus.POSTPONED)]),
            "trainings": len(period_sessions),
            "season_matches": len(matches),
        },
        "next_match": _event("match", next_match) if next_match else None,
        "next_training": _event("training", next_session) if next_session else None,
        "upcoming": sorted([_event("match", m) for m in matches if m.kickoff_at >= moment and m.status == MatchStatus.SCHEDULED][:4]
                           + [_event("training", s) for s in sessions if s.starts_at >= moment and s.status == TrainingStatus.PLANNED][:4],
                           key=lambda e: e["starts_at"])[:6],
        "positions": dict(Counter(POSITION_GROUPS[p.primary_position] for p in roster)),
        "unavailable": [{"player_id": p.id, "name": full_name(p), "team_name": p.team.name if p.team else None, **avail[p.id]}
                        for p in roster if avail[p.id]["status"] != "available"],
        "recent_results": [{"match_id": m.id, "date": m.kickoff_at, "opponent": m.opponent, "team_name": m.team.name,
                            "goals_for": m.goals_for, "goals_against": m.goals_against, "result": match_result(m)}
                           for m in (played if whole_history else period_played)[-5:]],
        "activities": _activities(db, team_ids, roster, matches, sessions),
        "sections": ["kpis", "availability", "calendar"],
    }
    if ctx.can(Capability.VIEW_PERFORMANCE):
        # meme definition que le tableau de bord Analyste : matchs joues avec statistiques saisies sur la periode
        stats = (statistics(db, ctx, team_id=team_id, season=season) if whole_history
                 else statistics(db, ctx, team_id=team_id, season=season, date_from=start, date_to=end))
        data["performance"] = {"team": stats["team"], "matches": stats["matches"][-10:]}
        data["sections"].append("performance")
    if ctx.can(Capability.VIEW_LOAD):
        load = load_overview(db, ctx, team_id=team_id, days=min(days, 56))
        data["load"] = {"weekly": load["weekly"], "daily": load["daily"], "zones": load["zones"], "summary": load["summary"]}
        data["sections"].append("load")
    if ctx.can(Capability.VIEW_WELLNESS):
        well = wellness_overview(db, ctx, team_id=team_id, days=min(days, 30))
        data["wellness"] = {"series": well["series"], "response_rate": well["response_rate"], "trend_7d": well["trend_7d"],
                            "previous_7d": well["previous_7d"], "missing": len(well["missing"])}
        data["sections"].append("wellness")
    alert = alerts(db, ctx, team_id=team_id)
    data["alerts"] = {"counts": alert["counts"], "items": alert["items"][:6]}
    return data


def _activities(db, team_ids, roster, matches, sessions) -> list[dict]:
    ids = {str(x.id) for x in roster} | {str(m.id) for m in matches} | {str(s.id) for s in sessions}
    if not ids:
        return []
    logs = db.scalars(select(ActivityLog).where(ActivityLog.entity_id.in_(ids)).order_by(ActivityLog.created_at.desc()).limit(8))
    return [{"id": log.id, "action": log.action, "entity_type": log.entity_type, "summary": log.summary,
             "created_at": log.created_at} for log in logs]
