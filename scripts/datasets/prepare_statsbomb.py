"""StatsBomb Open Data -> statistiques joueur-match au format de match_player_stats (FootPerf).

Entree : data/raw/statsbomb/{matches/43_106.json, events/<id>.json, lineups/<id>.json}
         (Coupe du monde 2022, 64 matchs ; telecharger avec --with-statsbomb-wc2022).
Sortie : data/processed/statsbomb/player_match_stats.csv, matches.csv, dictionary.csv,
         preparation_report.json.

Licence : StatsBomb Public Data User Agreement -> aucune redistribution : les sorties restent
dans data/processed (ignore par Git) ; seules des statistiques agregees creditees peuvent etre publiees.

Regles d'agregation (documentees dans le dictionnaire) :
- seance de tirs au but (periode 5) exclue : ce n'est pas du temps de jeu ;
- minutes = somme des intervalles from -> to des postes occupes (compositions) ; une fin absente
  vaut la fin du match (dernier evenement hors periode 5) ;
- passe reussie = evenement Pass sans attribut outcome ; touches et degagements sur blessure
  (outcome « Injury Clearance ») exclus des passes ;
- tir cadre = issue Goal, Saved ou Saved To Post ; buts contre son camp non credites ;
- xA = somme des xG StatsBomb des tirs dont la passe cle (key_pass_id) est celle du joueur ;
- duels = evenements Duel + duels aeriens gagnes (attribut aerial_won) ; duels gagnes = issues
  Won / Success* + duels aeriens gagnes ; tacles = Duel de type Tackle ;
- cartons lus dans les compositions (Yellow Card ; Second Yellow et Red Card comptes en rouge).
"""
from __future__ import annotations

import json
from collections import defaultdict

import pandas as pd

from prep_common import RAW, Report, require

POSITIONS = {
    "Goalkeeper": "GK", "Right Back": "RB", "Right Wing Back": "RB", "Left Back": "LB", "Left Wing Back": "LB",
    "Center Back": "CB", "Left Center Back": "CB", "Right Center Back": "CB",
    "Defensive Midfield": "DM", "Left Defensive Midfield": "DM", "Right Defensive Midfield": "DM",
    "Center Defensive Midfield": "DM", "Center Midfield": "CM", "Left Center Midfield": "CM",
    "Right Center Midfield": "CM", "Left Midfield": "LW", "Right Midfield": "RW",
    "Center Attacking Midfield": "AM", "Left Attacking Midfield": "AM", "Right Attacking Midfield": "AM",
    "Left Wing": "LW", "Right Wing": "RW", "Center Forward": "ST", "Left Center Forward": "ST",
    "Right Center Forward": "ST", "Secondary Striker": "ST",
}
ON_TARGET = {"Goal", "Saved", "Saved To Post"}
DUEL_WON = {"Won", "Success", "Success In Play", "Success Out"}
ANOMALIES: dict[str, int] = defaultdict(int)
STAT_COLUMNS = ["goals", "assists", "shots", "shots_on_target", "passes_attempted", "passes_completed",
                "dribbles_attempted", "dribbles_completed", "duels", "duels_won", "tackles", "interceptions",
                "fouls", "yellow_cards", "red_cards"]


def clock(value: str) -> float:
    minutes, seconds = value.split(":")
    return int(minutes) + int(seconds) / 60


def player_rows(match: dict, events: list[dict], lineups: list[dict]) -> list[dict]:
    play = [e for e in events if e.get("period", 0) != 5]
    end = max(e["minute"] + e["second"] / 60 for e in play)
    stats: dict[int, dict] = defaultdict(lambda: defaultdict(float))
    shot_xg = {}
    for e in play:
        pid = e.get("player", {}).get("id")
        kind = e["type"]["name"]
        if pid is None:
            continue
        s = stats[pid]
        if kind == "Pass":
            p = e["pass"]
            ptype = p.get("type", {}).get("name")
            outcome = p.get("outcome", {}).get("name")
            if ptype != "Throw-in" and outcome != "Injury Clearance":
                s["passes_attempted"] += 1
                s["passes_completed"] += outcome is None
            s["assists"] += bool(p.get("goal_assist"))
            s["duels"] += bool(p.get("aerial_won"))
            s["duels_won"] += bool(p.get("aerial_won"))
        elif kind == "Shot":
            sh = e["shot"]
            outcome = sh["outcome"]["name"]
            s["shots"] += 1
            s["shots_on_target"] += outcome in ON_TARGET
            s["goals"] += outcome == "Goal"
            s["xg"] += sh.get("statsbomb_xg", 0.0)
            s["xg_count"] += "statsbomb_xg" in sh
            s["duels"] += bool(sh.get("aerial_won"))
            s["duels_won"] += bool(sh.get("aerial_won"))
            if sh.get("key_pass_id"):
                shot_xg[sh["key_pass_id"]] = sh.get("statsbomb_xg", 0.0)
        elif kind == "Dribble":
            s["dribbles_attempted"] += 1
            s["dribbles_completed"] += e["dribble"].get("outcome", {}).get("name") == "Complete"
        elif kind == "Duel":
            d = e.get("duel", {})
            s["duels"] += 1
            s["duels_won"] += d.get("outcome", {}).get("name") in DUEL_WON
            s["tackles"] += d.get("type", {}).get("name") == "Tackle"
        elif kind == "Interception":
            s["interceptions"] += 1
        elif kind == "Foul Committed":
            s["fouls"] += 1
        elif kind == "Clearance" and e.get("clearance", {}).get("aerial_won"):
            s["duels"] += 1
            s["duels_won"] += 1
    # xA : credite au passeur
    for e in play:
        if e["type"]["name"] == "Pass" and e["id"] in shot_xg and e.get("player"):
            stats[e["player"]["id"]]["xa"] += shot_xg[e["id"]]
    rows = []
    for team in lineups:
        for p in team["lineup"]:
            spans = [(clock(x["from"]), min(clock(x["to"]), end) if x.get("to") else end, x["position"]) for x in p["positions"]]
            ANOMALIES["intervalles_inverses"] += sum(b < a for a, b, _ in spans)
            spans = [(a, b, pos) for a, b, pos in spans if b >= a]
            # Union des intervalles : la source contient des intervalles qui se chevauchent
            # (ex. sortie temporaire codee « to_period 1 » apres la periode 4) ; la somme simple double-compte.
            minutes, cur_a, cur_b = 0.0, None, None
            for a, b, _ in sorted(spans):
                if cur_b is None or a > cur_b:
                    minutes += (cur_b - cur_a) if cur_b is not None else 0.0
                    cur_a, cur_b = a, b
                else:
                    cur_b = max(cur_b, b)
            minutes += (cur_b - cur_a) if cur_b is not None else 0.0
            if minutes <= 0:
                continue  # remplacant non entre : aucune ligne (comme FootPerf, une ligne = un joueur ayant joue)
            by_pos = defaultdict(float)
            for a, b, pos in spans:
                by_pos[pos] += b - a
            main_pos = max(by_pos, key=by_pos.get)
            cards = [c["card_type"] for c in p.get("cards", [])]
            s = stats.get(p["player_id"], {})
            row = {
                "match_id": match["match_id"], "match_date": match["match_date"], "team": team["team_name"],
                "player_id": p["player_id"], "player_name": p["player_name"],
                "statsbomb_position": main_pos, "position": POSITIONS.get(main_pos),
                "is_starter": any(x.get("start_reason") == "Starting XI" for x in p["positions"]),
                "minutes": round(minutes, 1),
            }
            for col in STAT_COLUMNS:
                row[col] = int(s.get(col, 0))
            row["yellow_cards"] = cards.count("Yellow Card")
            row["red_cards"] = cards.count("Red Card") + cards.count("Second Yellow")
            row["xg"] = round(s.get("xg", 0.0), 3)
            row["xa"] = round(s.get("xa", 0.0), 3)
            rows.append(row)
    return rows


def main() -> None:
    rep = Report("statsbomb", "StatsBomb Public Data User Agreement (redistribution interdite, credit + logo obligatoires)")
    matches = json.loads(require(RAW / "statsbomb/matches/43_106.json").read_text(encoding="utf-8"))
    rows, missing_files = [], []
    for m in sorted(matches, key=lambda x: (x["match_date"], x["match_id"])):  # sequentiel : un match en memoire
        ev = RAW / f"statsbomb/events/{m['match_id']}.json"
        lu = RAW / f"statsbomb/lineups/{m['match_id']}.json"
        if not ev.exists() or not lu.exists():
            missing_files.append(m["match_id"])
            continue
        rows += player_rows(m, json.loads(ev.read_text(encoding="utf-8")), json.loads(lu.read_text(encoding="utf-8")))
    if missing_files:
        raise SystemExit(f"Fichiers d'evenements absents pour {len(missing_files)} match(s) : --with-statsbomb-wc2022")
    df = pd.DataFrame(rows)
    rep.step("agregation des evenements", None, len(df),
             "Une ligne par joueur et par match avec au moins une minute jouee (format match_player_stats).",
             matchs=len(matches), joueurs=int(df.player_id.nunique()))
    rep.step("minutes : union des intervalles de poste", len(df), len(df),
             "Des intervalles de la source remontent dans le temps ou se chevauchent (erreurs de codage des "
             "sorties temporaires) ; les intervalles inverses sont ignores et les autres fusionnes, bornes a la fin du match.",
             intervalles_inverses=ANOMALIES["intervalles_inverses"])

    before = len(df)
    df = df.drop_duplicates(["match_id", "player_id"])
    rep.step("doublons (match, joueur)", before, len(df), "Cle naturelle d'une ligne de statistiques ; aucun doublon attendu.")

    unmapped = sorted(df.loc[df.position.isna(), "statsbomb_position"].unique())
    rep.step("conversion des postes", len(df), len(df), "Postes StatsBomb convertis vers l'enumeration Position de FootPerf.",
             postes_non_convertis=unmapped)

    # Controles de coherence (aucune ligne supprimee : on verifie, on ne corrige pas a l'aveugle).
    checks = {
        "passes_reussies>tentees": int((df.passes_completed > df.passes_attempted).sum()),
        "tirs_cadres>tirs": int((df.shots_on_target > df.shots).sum()),
        "buts>tirs_cadres": int((df.goals > df.shots_on_target).sum()),
        "duels_gagnes>duels": int((df.duels_won > df.duels).sum()),
        "dribbles_reussis>tentes": int((df.dribbles_completed > df.dribbles_attempted).sum()),
        "minutes>130": int((df.minutes > 130).sum()),
    }
    rep.step("controles de coherence", len(df), len(df), "Violations logiques recherchees ; toute violation est signalee, pas corrigee.",
             violations=checks)
    long_matches = df.groupby("match_id").minutes.max()
    rep.notes.append(f"Minutes maximales par match : de {long_matches.min():.1f} a {long_matches.max():.1f} "
                     "(temps additionnel et prolongations inclus, tirs au but exclus).")

    # Variables derivees identiques aux formules de FootPerf (services/sport.py : derived_indicators).
    def ratio(a, b):
        return (100 * df[a] / df[b]).where(df[b] > 0).round(1)

    def per90(col):
        return (df[col] * 90 / df.minutes).where(df.minutes >= 30).round(3)  # < 30 min : taux trop instables

    df["pass_accuracy"] = ratio("passes_completed", "passes_attempted")
    df["shot_accuracy"] = ratio("shots_on_target", "shots")
    df["dribble_success"] = ratio("dribbles_completed", "dribbles_attempted")
    df["duel_success"] = ratio("duels_won", "duels")
    df["xg_per90"] = per90("xg")
    df["xa_per90"] = per90("xa")
    df["defensive_actions_per90"] = ((df.tackles + df.interceptions) * 90 / df.minutes).where(df.minutes >= 30).round(3)
    rep.step("indicateurs derives", len(df), len(df),
             "Memes formules que FootPerf ; taux par 90 min laisses vides sous 30 min jouees (instabilite des petits denominateurs).")
    rep.save_table(df, "player_match_stats")

    mt = pd.DataFrame([{ "match_id": m["match_id"], "match_date": m["match_date"], "stage": m["competition_stage"]["name"],
                         "home_team": m["home_team"]["home_team_name"], "away_team": m["away_team"]["away_team_name"],
                         "home_score": m["home_score"], "away_score": m["away_score"]} for m in matches])
    rep.save_table(mt, "matches")

    t = "player_match_stats"
    for name, dtype, unit, desc, role in [
        ("match_id", "int", "", "Identifiant StatsBomb du match", "cle"),
        ("match_date", "date", "AAAA-MM-JJ", "Date du match", "ordre temporel"),
        ("team", "texte", "", "Equipe (selection nationale)", "groupe"),
        ("player_id", "int", "", "Identifiant StatsBomb du joueur", "cle / groupe"),
        ("player_name", "texte", "", "Nom du joueur (donnee publique StatsBomb, non redistribuee)", "affichage"),
        ("statsbomb_position", "texte", "", "Poste StatsBomb occupe le plus longtemps", "contexte"),
        ("position", "categorie", "GK/CB/LB/RB/DM/CM/AM/LW/RW/ST", "Poste converti vers l'enumeration FootPerf", "variable d'entree"),
        ("is_starter", "booleen", "", "Titulaire (Starting XI)", "variable d'entree"),
        ("minutes", "reel", "min", "Minutes jouees (hors tirs au but)", "exposition"),
        ("goals", "entier", "nb", "Buts (hors contre son camp)", "KPI"),
        ("assists", "entier", "nb", "Passes decisives (goal_assist)", "KPI"),
        ("shots", "entier", "nb", "Tirs", "KPI"),
        ("shots_on_target", "entier", "nb", "Tirs cadres (Goal, Saved, Saved To Post)", "KPI"),
        ("passes_attempted", "entier", "nb", "Passes tentees (hors touches et Injury Clearance)", "KPI"),
        ("passes_completed", "entier", "nb", "Passes reussies (sans attribut outcome)", "KPI"),
        ("dribbles_attempted", "entier", "nb", "Dribbles tentes", "KPI"),
        ("dribbles_completed", "entier", "nb", "Dribbles reussis (outcome Complete)", "KPI"),
        ("duels", "entier", "nb", "Duels au sol + duels aeriens gagnes", "KPI"),
        ("duels_won", "entier", "nb", "Duels gagnes (Won/Success*) + duels aeriens gagnes", "KPI"),
        ("tackles", "entier", "nb", "Tacles (Duel de type Tackle)", "KPI"),
        ("interceptions", "entier", "nb", "Interceptions", "KPI"),
        ("fouls", "entier", "nb", "Fautes commises", "KPI"),
        ("yellow_cards", "entier", "nb", "Cartons jaunes", "KPI discipline"),
        ("red_cards", "entier", "nb", "Cartons rouges (dont second jaune)", "KPI discipline"),
        ("xg", "reel", "buts attendus", "Somme des xG StatsBomb des tirs du joueur", "KPI"),
        ("xa", "reel", "buts attendus", "Somme des xG des tirs issus de ses passes cles", "KPI"),
        ("pass_accuracy", "reel", "%", "100 x passes reussies / tentees (vide si 0 tentee)", "dimension technique"),
        ("shot_accuracy", "reel", "%", "100 x tirs cadres / tirs (vide si 0 tir)", "dimension technique"),
        ("dribble_success", "reel", "%", "100 x dribbles reussis / tentes (vide si 0)", "dimension technique"),
        ("duel_success", "reel", "%", "100 x duels gagnes / duels (vide si 0)", "dimension tactique"),
        ("xg_per90", "reel", "par 90 min", "xG x 90 / minutes (vide sous 30 min)", "dimension technique"),
        ("xa_per90", "reel", "par 90 min", "xA x 90 / minutes (vide sous 30 min)", "dimension technique"),
        ("defensive_actions_per90", "reel", "par 90 min", "(tacles + interceptions) x 90 / minutes (vide sous 30 min)", "dimension tactique"),
    ]:
        rep.var(t, name, dtype, unit, desc, role)
    for name, dtype, desc in [("match_id", "int", "Identifiant du match"), ("match_date", "date", "Date"),
                              ("stage", "texte", "Phase du tournoi"), ("home_team", "texte", "Equipe a domicile (designation StatsBomb)"),
                              ("away_team", "texte", "Equipe a l'exterieur"), ("home_score", "entier", "Score domicile (hors tirs au but)"),
                              ("away_score", "entier", "Score exterieur (hors tirs au but)")]:
        rep.var("matches", name, dtype, "", desc, "contexte")
    rep.write()


if __name__ == "__main__":
    main()
