"""Rapports et exports de l'espace STAFF (PDF et CSV).

Les exports appliquent exactement les memes controles que les API : perimetre des equipes
affectees et capacites du profil. Aucun export ne contient de donnee medicale detaillee
(le rapport de disponibilite ne montre que l'information partageable).
"""
import csv
import io
import unicodedata
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from app.core.errors import AppError
from app.models.sport import POSITION_GROUPS, Team
from app.permissions.scopes import PROFILE_LABELS, Capability
from app.permissions.staff_context import StaffContext
from app.services import staff_analytics, staff_ops, staff_space
from app.services.activity import record_activity
from app.services.pdf import PdfDocument

RESULTS = {"W": "Victoire", "D": "Nul", "L": "Défaite"}
TYPES = {"technical": "Technique", "tactical": "Tactique", "physical": "Physique", "recovery": "Récupération", "match_prep": "Préparation match"}
ATTENDANCE = {"present": "Présent", "late": "Retard", "absent": "Absent", "excused": "Excusé"}


def fmt(value, unit: str = "", digits: int = 1) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, float):
        value = round(value, digits)
        text = f"{value:g}".replace(".", ",")
    else:
        text = str(value)
    return f"{text}{unit}"


def _slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return "".join(c if c.isalnum() else "-" for c in value).strip("-")[:40] or "rapport"


def _csv(headers: list[str], rows: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def _doc(ctx: StaffContext, title: str, subtitle: str) -> PdfDocument:
    doc = PdfDocument(title=title)
    doc.header(title, f"{subtitle} · {staff_space.full_name(ctx.member)} ({PROFILE_LABELS[ctx.member.profile]}) · "
                      f"{datetime.now(UTC):%d/%m/%Y %H:%M} UTC")
    return doc


def _finish(db, ctx: StaffContext, doc_or_csv, name: str, kind: str, entity_id=None) -> tuple[bytes, str, str]:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    record_activity(db, ctx.user, "exported", "report", entity_id, f"Export {kind.upper()} : {name}")
    db.commit()
    if kind == "pdf":
        return doc_or_csv.render(f"FootPerf AI - {name} - données réelles PostgreSQL"), f"{_slug(name)}-{stamp}.pdf", "application/pdf"
    return doc_or_csv, f"{_slug(name)}-{stamp}.csv", "text/csv; charset=utf-8"


# ======================================================================= joueur
def player_report(db, ctx: StaffContext, player_id: UUID, kind: str) -> tuple[bytes, str, str]:
    ctx.require(Capability.VIEW_REPORTS)
    detail = staff_space.player_detail(db, ctx, player_id)
    p = detail["player"]
    name = f"{p['first_name']} {p['last_name']}"
    stats = detail.get("statistics")
    if kind == "csv":
        if stats:
            rows = [[m["kickoff_at"].date(), m["opponent"], m["competition"], "Oui" if m["is_starter"] else "Non", m["minutes"], m["goals"],
                     m["assists"], m["shots"], m["shots_on_target"], m["derived"]["pass_accuracy"], m["derived"]["duel_success"],
                     m["tackles"], m["interceptions"], m["yellow_cards"], m["red_cards"], m["xg"]] for m in stats["matches"]]
            content = _csv(["date", "adversaire", "competition", "titulaire", "minutes", "buts", "passes_decisives", "tirs",
                            "tirs_cadres", "precision_passes_pct", "duels_gagnes_pct", "tacles", "interceptions", "cartons_jaunes",
                            "cartons_rouges", "xg"], rows)
        else:
            items = detail["trainings"]["items"]
            content = _csv(["date", "type", "duree_min", "statut_presence", "minutes"],
                           [[i["starts_at"].date(), TYPES.get(i["type"], i["type"]), i["duration_min"],
                             ATTENDANCE.get((i["attendance"] or {}).get("status"), "—"), (i["attendance"] or {}).get("minutes")] for i in items])
        return _finish(db, ctx, content, f"joueur {name}", "csv", player_id)
    doc = _doc(ctx, f"Rapport individuel : {name}", f"{p['team_name'] or 'Sans équipe'} · {p['primary_position']}")
    doc.key_values([("Équipe", p["team_name"] or "—"), ("Poste", f"{p['primary_position']} ({p['position_group']})"),
                    ("Numéro", fmt(p["jersey_number"])), ("Âge", fmt(p["age"], " ans")),
                    ("Disponibilité", detail["availability"]["label"]), ("Pied fort", fmt(p["strong_foot"]))])
    if stats:
        t = stats["totals"] or {}
        doc.heading("Statistiques (matchs joués)")
        doc.key_values([("Matchs", fmt(t.get("matches"))), ("Minutes", fmt(t.get("minutes"))), ("Buts", fmt(t.get("goals"))),
                        ("Passes décisives", fmt(t.get("assists"))), ("Précision des passes", fmt(t.get("pass_accuracy"), " %")),
                        ("Duels gagnés", fmt(t.get("duel_success"), " %"))])
        dims = detail["performance"]["dimensions"]
        doc.bar_chart("Sept dimensions de la performance (score /100, « — » sans données)",
                      [d["label"] for d in dims], [d["score"] for d in dims], reference=None)
        doc.table(["Date", "Adversaire", "Min", "Buts", "PD", "Passes %", "Duels %"],
                  [[f"{m['kickoff_at']:%d/%m/%Y}", m["opponent"], fmt(m["minutes"]), fmt(m["goals"]), fmt(m["assists"]),
                    fmt(m["derived"]["pass_accuracy"]), fmt(m["derived"]["duel_success"])] for m in stats["matches"][:15]],
                  [70, 150, 40, 40, 40, 60, 60])
    summary = detail["trainings"]["summary"]
    doc.heading("Entraînements")
    pairs = [("Séances réalisées", fmt(summary.get("completed"))), ("Présence", fmt(summary.get("attendance_rate"), " %"))]
    if ctx.can(Capability.VIEW_LOAD):
        pairs += [("Charge 7 j (UA)", fmt(summary.get("acute_load"))), ("ACWR", fmt(summary.get("acwr"))),
                  ("Distance moy.", fmt(summary.get("avg_distance_km"), " km")), ("Vitesse max.", fmt(summary.get("top_speed_kmh"), " km/h"))]
    doc.key_values(pairs)
    if "wellness" in detail:
        avg = detail["wellness"]["averages_7d"]
        doc.heading("Bien-être (déclaratif, 7 derniers jours)")
        doc.key_values([("Score moyen (5-25)", fmt(avg.get("score"))), ("Sommeil", fmt(avg.get("sleep_hours"), " h")),
                        ("Fatigue (1-5)", fmt(avg.get("fatigue"))), ("Stress (1-5)", fmt(avg.get("stress"))),
                        ("Douleurs (1-5)", fmt(avg.get("soreness"))), ("Questionnaires", fmt(detail["wellness"]["completed_days"]))])
        doc.paragraph("Indicateurs déclaratifs : ils ne constituent pas un diagnostic médical.")
    return _finish(db, ctx, doc, f"joueur {name}", "pdf", player_id)


# ======================================================================= equipe
def team_report(db, ctx: StaffContext, team_id: UUID, kind: str) -> tuple[bytes, str, str]:
    ctx.require(Capability.VIEW_REPORTS)
    detail = staff_space.team_detail(db, ctx, team_id)
    if kind == "csv":
        rows = [[r["jersey_number"], f"{r['first_name']} {r['last_name']}", r["primary_position"], r["age"], r["availability"]["label"],
                 *((r["stats"] or {}).get(k) for k in ("matches", "minutes", "goals", "assists", "pass_accuracy"))] for r in detail["roster"]]
        headers = ["numero", "joueur", "poste", "age", "disponibilite", "matchs", "minutes", "buts", "passes_decisives", "precision_passes_pct"]
        if not ctx.can(Capability.VIEW_PERFORMANCE):
            rows, headers = [r[:5] for r in rows], headers[:5]
        return _finish(db, ctx, _csv(headers, rows), f"equipe {detail['name']}", "csv", team_id)
    doc = _doc(ctx, f"Rapport collectif : {detail['name']}", f"{detail['category']} · saison {detail['season']}")
    record = detail["record"]
    av = detail["availability"]
    doc.key_values([("Effectif", fmt(detail["players_count"])), ("Disponibles", fmt(av["available"])),
                    ("Indisponibles / reprise", fmt(av["unavailable"] + av["limited"])), ("Matchs joués", fmt(record["played"])),
                    ("Bilan V-N-D", f"{record['wins']}-{record['draws']}-{record['losses']}"), ("Compétition", detail["competition"] or "—")])
    perf = detail["performance"]
    if perf:
        doc.heading("Performance collective")
        doc.key_values([("Buts marqués", fmt(perf["goals_for"])), ("Buts encaissés", fmt(perf["goals_against"])),
                        ("Précision des passes", fmt(perf["pass_accuracy"], " %"))])
        doc.bar_chart("Contributions (buts + passes décisives)", [c["name"] for c in perf["top_contributors"]],
                      [c["goals"] + c["assists"] for c in perf["top_contributors"]])
        doc.table(["Date", "Adversaire", "Score", "Résultat"],
                  [[f"{s['date']:%d/%m/%Y}", s["opponent"], f"{s['goals_for']}-{s['goals_against']}", RESULTS.get(s["result"], "—")]
                   for s in perf["series"]], [80, 200, 60, 80])
    doc.heading("Effectif et disponibilité")
    doc.table(["N°", "Joueur", "Poste", "Âge", "Disponibilité"],
              [[fmt(r["jersey_number"]), f"{r['first_name']} {r['last_name']}", r["primary_position"], fmt(r["age"]), r["availability"]["label"]]
               for r in detail["roster"]], [30, 170, 50, 40, 130])
    doc.heading("Staff affecté")
    doc.table(["Nom", "Profil"], [[s["name"], s["profile_label"]] for s in detail["staff"]], [220, 200])
    return _finish(db, ctx, doc, f"equipe {detail['name']}", "pdf", team_id)


# ======================================================================= match
def match_report(db, ctx: StaffContext, match_id: UUID, kind: str) -> tuple[bytes, str, str]:
    ctx.require(Capability.VIEW_REPORTS)
    match = ctx.match(db, match_id)
    detail = staff_ops.match_detail(db, ctx, match)
    name = f"match {detail['team_name']} {detail['opponent']} {match.kickoff_at:%Y-%m-%d}"
    full = ctx.can(Capability.VIEW_PERFORMANCE)
    if kind == "csv":
        headers = ["numero", "joueur", "titulaire", "poste", "minutes"]
        rows = [[s["jersey_number"], s["player_name"], "Oui" if s["is_starter"] else "Non", s["position"], s["minutes"]] for s in detail["stats"]]
        if full:
            headers += ["buts", "passes_decisives", "tirs", "tirs_cadres", "precision_passes_pct", "duels_gagnes_pct", "tacles", "interceptions", "xg"]
            rows = [r + [s["goals"], s["assists"], s["shots"], s["shots_on_target"], s["derived"]["pass_accuracy"],
                         s["derived"]["duel_success"], s["tackles"], s["interceptions"], s["xg"]] for r, s in zip(rows, detail["stats"], strict=True)]
        return _finish(db, ctx, _csv(headers, rows), name, "csv", match_id)
    score = f"{detail['goals_for']}-{detail['goals_against']}" if detail["goals_for"] is not None else "à jouer"
    doc = _doc(ctx, f"Rapport de match : {detail['team_name']} – {detail['opponent']}", f"{match.kickoff_at:%d/%m/%Y %H:%M} · {detail['competition'] or 'Match'}")
    doc.key_values([("Score", score), ("Résultat", RESULTS.get(detail["result"], "—")), ("Lieu", "Domicile" if detail["is_home"] else "Extérieur"),
                    ("Schéma", detail["formation"] or "—"), ("Participants", fmt(detail["participants"])), ("Saison", detail["season"])])
    if full and detail["totals"]:
        t = detail["totals"]
        doc.heading("Statistiques collectives")
        doc.key_values([("Tirs (cadrés)", f"{t['shots']} ({t['shots_on_target']})"), ("Précision des passes", fmt(t.get("pass_accuracy"), " %")),
                        ("Duels gagnés", fmt(t.get("duel_success"), " %")), ("Tacles", fmt(t["tackles"])),
                        ("Interceptions", fmt(t["interceptions"])), ("xG", fmt(t.get("xg")))])
        played = [s for s in detail["stats"] if s["minutes"]]
        doc.bar_chart("Minutes jouées", [s["player_name"] for s in played], [s["minutes"] for s in played], " min", reference=90)
    doc.heading("Composition et statistiques individuelles")
    if full:
        doc.table(["N°", "Joueur", "Tit.", "Min", "B", "PD", "Tirs", "Passes %", "Duels %"],
                  [[fmt(s["jersey_number"]), s["player_name"], "Oui" if s["is_starter"] else "", fmt(s["minutes"]), fmt(s["goals"]),
                    fmt(s["assists"]), fmt(s["shots"]), fmt(s["derived"]["pass_accuracy"]), fmt(s["derived"]["duel_success"])]
                   for s in detail["stats"]], [28, 140, 30, 34, 26, 26, 32, 50, 50])
    else:
        doc.table(["N°", "Joueur", "Titulaire", "Minutes"], [[fmt(s["jersey_number"]), s["player_name"], "Oui" if s["is_starter"] else "Non",
                                                              fmt(s["minutes"])] for s in detail["stats"]], [30, 200, 80, 60])
    return _finish(db, ctx, doc, name, "pdf", match_id)


# ======================================================================= entrainement
def training_report(db, ctx: StaffContext, session_id: UUID, kind: str) -> tuple[bytes, str, str]:
    ctx.require(Capability.VIEW_REPORTS)
    session = ctx.training(db, session_id)
    detail = staff_ops.training_detail(db, ctx, session)
    name = f"seance {detail['team_name']} {session.starts_at:%Y-%m-%d}"
    load = ctx.can(Capability.VIEW_LOAD)
    rows = [p for p in detail["players"] if p["attendance"]]
    if kind == "csv":
        headers = ["numero", "joueur", "presence", "minutes"]
        data = [[p["jersey_number"], f"{p['first_name']} {p['last_name']}", ATTENDANCE[p["attendance"]["status"]], p["attendance"]["minutes"]] for p in rows]
        if load:
            headers += ["distance_km", "vitesse_max_kmh", "sprints", "accelerations", "rpe", "fc_moyenne", "fc_max", "srpe"]
            data = [d + [p["attendance"].get(k) for k in ("distance_km", "max_speed_kmh", "sprints", "accelerations", "rpe", "avg_heart_rate",
                                                         "max_heart_rate", "srpe")] for d, p in zip(data, rows, strict=True)]
        return _finish(db, ctx, _csv(headers, data), name, "csv", session_id)
    doc = _doc(ctx, f"Rapport d'entraînement : {detail['team_name']}", f"{session.starts_at:%d/%m/%Y %H:%M} · {TYPES.get(detail['type'], detail['type'])}")
    s = detail["summary"]
    doc.key_values([("Durée", fmt(detail["duration_min"], " min")), ("Intensité", detail["intensity"]), ("Objectif", detail["objective"] or "—"),
                    ("Présents", fmt(s["present"])), ("Absents", fmt(s["absent"])), ("Présence", fmt(s["attendance_rate"], " %"))])
    if detail.get("exercises"):
        doc.heading("Exercices")
        doc.table(["Exercice", "Durée", "Intensité", "Notes"], [[e["name"], fmt(e.get("duration_min"), " min"), e.get("intensity") or "—",
                                                                e.get("notes") or ""] for e in detail["exercises"]], [170, 60, 60, 160])
    if load:
        doc.heading("Données physiques")
        doc.key_values([("Distance moyenne", fmt(s.get("avg_distance_km"), " km")), ("Vitesse max.", fmt(s.get("max_speed_kmh"), " km/h")),
                        ("Sprints (total)", fmt(s.get("total_sprints"))), ("RPE moyen", fmt(s.get("avg_rpe"))),
                        ("Charge totale (UA)", fmt(s.get("total_load"))), ("FC moyenne", fmt(s.get("avg_heart_rate"), " bpm"))])
        with_load = [p for p in rows if p["attendance"].get("srpe")]
        doc.bar_chart("Charge sRPE par joueur (UA)", [f"{p['first_name']} {p['last_name']}" for p in with_load],
                      [p["attendance"]["srpe"] for p in with_load])
        doc.table(["Joueur", "Présence", "Min", "Dist. km", "Vmax", "Sprints", "RPE", "sRPE"],
                  [[f"{p['first_name']} {p['last_name']}", ATTENDANCE[p["attendance"]["status"]], fmt(p["attendance"]["minutes"]),
                    fmt(p["attendance"].get("distance_km")), fmt(p["attendance"].get("max_speed_kmh")), fmt(p["attendance"].get("sprints")),
                    fmt(p["attendance"].get("rpe")), fmt(p["attendance"].get("srpe"))] for p in rows], [140, 60, 34, 46, 40, 44, 34, 40])
    else:
        doc.table(["Joueur", "Présence", "Minutes"], [[f"{p['first_name']} {p['last_name']}", ATTENDANCE[p["attendance"]["status"]],
                                                     fmt(p["attendance"]["minutes"])] for p in rows], [220, 100, 80])
    return _finish(db, ctx, doc, name, "pdf", session_id)


# ======================================================================= charge
def load_report(db, ctx: StaffContext, team_id: UUID | None, days: int, kind: str) -> tuple[bytes, str, str]:
    ctx.require(Capability.VIEW_REPORTS)
    data = staff_analytics.load_overview(db, ctx, team_id, days)
    scope = db.get(Team, team_id).name if team_id else "équipes affectées"
    name = f"charge {scope} {days}j"
    players = data["players"]
    if kind == "csv":
        return _finish(db, ctx, _csv(
            ["joueur", "equipe", "seances", "charge_periode_ua", "charge_aigue_7j", "charge_chronique_hebdo", "acwr", "zone_acwr", "monotonie",
             "contrainte", "distance_km", "sprints", "vitesse_max_kmh", "fc_moyenne", "rpe_moyen"],
            [[p["name"], p["team_name"], p["sessions"], p["period_load"], p["acute_load"], p["chronic_load"], p["acwr"], p["acwr_zone"],
              p["monotony"], p["strain"], p["distance_km"], p["sprints"], p["max_speed_kmh"], p["avg_heart_rate"], p["avg_rpe"]] for p in players]),
            name, "csv")
    doc = _doc(ctx, f"Rapport de charge physique : {scope}", f"{days} derniers jours")
    z = data["zones"]
    doc.key_values([("Séances réalisées", fmt(data["summary"]["sessions"])), ("ACWR moyen", fmt(data["summary"]["avg_acwr"])),
                    ("Distance totale", fmt(data["summary"]["total_distance_km"], " km")), ("Zone > 1,5", fmt(z["high"])),
                    ("Zone 1,3-1,5", fmt(z["watch"])), ("Historique insuffisant", fmt(z["insufficient"]))])
    doc.bar_chart("ACWR par joueur (ligne rouge : 1,5)", [p["name"] for p in players], [p["acwr"] for p in players],
                  color=(0.06, 0.09, 0.16), reference=1.5)
    doc.bar_chart("Charge de la période (UA)", [p["name"] for p in players], [p["period_load"] for p in players])
    doc.table(["Joueur", "Séances", "Aiguë", "Chron.", "ACWR", "Distance", "Sprints", "Vmax"],
              [[p["name"], fmt(p["sessions"]), fmt(p["acute_load"]), fmt(p["chronic_load"]), fmt(p["acwr"]), fmt(p["distance_km"], " km"),
                fmt(p["sprints"]), fmt(p["max_speed_kmh"])] for p in players], [140, 44, 44, 44, 40, 60, 44, 40])
    for rule in data["rules"]:
        doc.paragraph(rule, 8.5)
    return _finish(db, ctx, doc, name, "pdf")


# ======================================================================= disponibilite
def availability_report(db, ctx: StaffContext, team_id: UUID | None, kind: str) -> tuple[bytes, str, str]:
    ctx.require(Capability.VIEW_AVAILABILITY)
    team_ids = ctx.teams_filter(team_id)
    roster = staff_space.team_players(db, team_ids)
    avail = staff_space.availability_map(db, [p.id for p in roster])
    scope = db.get(Team, team_id).name if team_id else "équipes affectées"
    name = f"disponibilite {scope}"

    def back(state):
        return state["until"] + timedelta(days=1) if state["until"] else None

    if kind == "csv":
        return _finish(db, ctx, _csv(["numero", "joueur", "equipe", "poste", "statut", "motif", "depuis", "retour_prevu"],
                                     [[p.jersey_number, staff_space.full_name(p), p.team.name, p.primary_position, avail[p.id]["status"],
                                       avail[p.id]["label"], avail[p.id]["since"], back(avail[p.id])] for p in roster]), name, "csv")
    counts = staff_space.availability_counts(avail.values())
    doc = _doc(ctx, f"Rapport de disponibilité : {scope}", f"Situation au {date.today():%d/%m/%Y}")
    doc.key_values([("Effectif", fmt(len(roster))), ("Disponibles", fmt(counts["available"])), ("En reprise", fmt(counts["limited"])),
                    ("Indisponibles", fmt(counts["unavailable"])),
                    ("Taux de disponibilité", fmt(round(100 * counts["available"] / len(roster), 1) if roster else None, " %"))])
    groups = {}
    for p in roster:
        group = POSITION_GROUPS[p.primary_position]
        groups.setdefault(group, [0, 0])
        groups[group][0] += 1
        groups[group][1] += avail[p.id]["status"] == "available"
    doc.bar_chart("Joueurs disponibles par ligne", list(groups), [v[1] for v in groups.values()])
    doc.table(["N°", "Joueur", "Équipe", "Statut", "Depuis", "Retour prévu"],
              [[fmt(p.jersey_number), staff_space.full_name(p), p.team.name, avail[p.id]["label"],
                f"{avail[p.id]['since']:%d/%m}" if avail[p.id]["since"] else "—",
                f"{back(avail[p.id]):%d/%m}" if back(avail[p.id]) else "—"] for p in roster], [28, 150, 120, 100, 50, 60])
    doc.paragraph("Information partageable uniquement : les motifs et dossiers médicaux détaillés ne figurent pas dans ce rapport.")
    return _finish(db, ctx, doc, name, "pdf")


def require_kind(kind: str) -> str:
    if kind not in ("pdf", "csv"):
        raise AppError(422, "validation_error", "Format attendu : pdf ou csv")
    return kind
