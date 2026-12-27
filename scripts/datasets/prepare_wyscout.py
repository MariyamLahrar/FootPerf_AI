"""Wyscout (Pappalardo et al., 2019, CC BY 4.0) -> trois jeux prepares.

1. player_match_scores.csv  : note PlayeRank par joueur et par match + contexte connu avant le match.
2. performance_prediction_base.csv : base du futur modele de prediction de performance.
   Toutes les variables d'entree sont calculees UNIQUEMENT sur les matchs anterieurs du joueur
   (decalage d'un match) ou sont connues avant le coup d'envoi (domicile, age, forme des equipes
   sur leurs matchs precedents). Les statistiques du match cible ne sont jamais des entrees.
   Separation temporelle : les matchs de championnat posterieurs au 80e centile des dates forment
   le jeu de test (colonne split), afin qu'aucun match futur n'informe l'entrainement.
3. player_season_profiles.csv + ipg_reference_percentiles.csv : taux par 90 minutes derives des
   evenements (profilage, references de l'IPG par poste), joueurs avec au moins 900 minutes.

Economie de memoire : un seul fichier d'evenements (150-190 Mo) est charge a la fois.
"""
from __future__ import annotations

import gc
import json
import zipfile
from collections import defaultdict
from datetime import datetime

import numpy as np
import pandas as pd

from prep_common import PROCESSED, RAW, Report, require

CLUB = {524: "Italie", 364: "Angleterre", 795: "Espagne", 412: "France", 426: "Allemagne"}
TOURNAMENTS = {102: "Euro 2016", 28: "Coupe du monde 2018"}
EVENT_FILES = {"England": 364, "France": 412, "Germany": 426, "Italy": 524, "Spain": 795,
               "European_Championship": 102, "World_Cup": 28}
MIN_MINUTES_PROFILE = 900
METRICS = ["passes", "passes_accurate", "key_passes", "crosses", "smart_passes", "shots", "goals", "assists",
           "duels", "duels_won", "air_duels", "air_duels_won", "defending_duels", "defending_duels_won",
           "take_ons", "take_ons_won", "interceptions", "clearances", "fouls", "accelerations"]


def load_matches(rep: Report) -> tuple[pd.DataFrame, pd.DataFrame]:
    z = zipfile.ZipFile(require(RAW / "wyscout/matches.zip"))
    team_rows, membership = [], []
    for info in z.infolist():
        for m in json.loads(z.read(info.filename)):
            date = datetime.strptime(m["dateutc"], "%Y-%m-%d %H:%M:%S")
            teams = list(m["teamsData"].values())
            for t, o in ((teams[0], teams[1]), (teams[1], teams[0])):
                gf, ga = int(t["score"]), int(o["score"])
                team_rows.append({"match_id": m["wyId"], "competition_id": m["competitionId"], "date": date,
                                  "team_id": t["teamId"], "opponent_id": o["teamId"], "is_home": t["side"] == "home",
                                  "goals_for": gf, "goals_against": ga,
                                  "points": 3 if m["winner"] == t["teamId"] else (1 if m["winner"] == 0 else 0)})
                f = t["formation"]
                for group, starter in (("lineup", True), ("bench", False)):
                    for p in f.get(group) or []:
                        membership.append({"match_id": m["wyId"], "player_id": p["playerId"], "team_id": t["teamId"],
                                           "is_starter": starter, "yellow": int(p.get("yellowCards") or 0),
                                           "red": int(p.get("redCards") or 0)})
    teams = pd.DataFrame(team_rows).sort_values(["team_id", "date"])
    # Forme sur les 5 matchs PRECEDENTS de la meme competition (decalage : le match courant est exclu).
    teams["form_prev5"] = (teams.groupby(["team_id", "competition_id"]).points
                           .transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean()))
    rep.step("matchs et compositions", None, len(teams), "Deux lignes equipe par match ; forme = points moyens sur les 5 matchs "
             "precedents de la competition (au moins 3), calculee avant le match.", matchs=int(teams.match_id.nunique()))
    return teams, pd.DataFrame(membership).drop_duplicates(["match_id", "player_id"])


def main() -> None:
    rep = Report("wyscout", "CC BY 4.0 (DataCite) - citer Pappalardo et al. 2019 (Scientific Data) et PlayeRank (ACM TIST)")
    players = pd.DataFrame(json.loads(require(RAW / "wyscout/players.json").read_text(encoding="utf-8")))
    players["role"] = players.role.map(lambda r: r.get("code2") if isinstance(r, dict) else None)
    players["birth_date"] = pd.to_datetime(players.birthDate, errors="coerce")
    players = players.rename(columns={"wyId": "player_id"})[["player_id", "role", "birth_date", "height", "weight", "foot"]]
    for col in ("height", "weight"):  # 0 code l'absence dans la source
        zeros = int((players[col] == 0).sum())
        players.loc[players[col] == 0, col] = np.nan
        rep.step(f"joueurs : {col} = 0 -> manquant", len(players), len(players), "La source code les valeurs inconnues par 0.", valeurs=zeros)
    players.loc[players.foot.isin(["", "null"]) | players.foot.isna(), "foot"] = np.nan

    teams, membership = load_matches(rep)
    rank = pd.DataFrame(json.loads(require(RAW / "wyscout/playerank.json").read_text(encoding="utf-8")))
    rank = rank.rename(columns={"matchId": "match_id", "playerId": "player_id", "playerankScore": "playerank_score",
                                "minutesPlayed": "minutes", "roleCluster": "role_cluster", "goalScored": "goals"})
    n0 = len(rank)
    rank = rank.drop_duplicates(["match_id", "player_id"])
    rep.step("PlayeRank : doublons (match, joueur)", n0, len(rank), "Cle naturelle ; une note par joueur et par match.")
    df = rank.merge(membership, on=["match_id", "player_id"], how="left")
    unmatched = int(df.team_id.isna().sum())
    df = df.dropna(subset=["team_id"])
    rep.step("rattachement a l'equipe du match", len(df) + unmatched, len(df),
             "Equipe et statut titulaire lus dans la composition ; une note sans joueur dans la composition est ecartee.",
             notes_sans_composition=unmatched)
    df["team_id"] = df.team_id.astype(int)
    df = df.merge(teams[["match_id", "team_id", "competition_id", "date", "opponent_id", "is_home", "form_prev5"]],
                  on=["match_id", "team_id"], how="left")
    opp = teams[["match_id", "team_id", "form_prev5"]].rename(columns={"team_id": "opponent_id", "form_prev5": "opponent_form_prev5"})
    df = df.merge(opp, on=["match_id", "opponent_id"], how="left").merge(players, on="player_id", how="left")
    df["age"] = ((df.date - df.birth_date).dt.days / 365.25).round(1)

    hi = int((df.minutes > 130).sum())
    zero = int((df.minutes <= 0).sum())
    rep.step("controle des minutes", len(df), len(df), "Minutes PlayeRank comprises entre 0 et 130 attendues.",
             minutes_sup_130=hi, minutes_nulles=zero)
    lo_b, hi_b = df.playerank_score.quantile([0.001, 0.999])
    rep.step("valeurs extremes de la note", len(df), len(df),
             "La note est la sortie d'un modele publie : les extremes sont conserves (aucune raison physique de les exclure), "
             "seulement documentes.", centile_0_1=round(float(lo_b), 4), centile_99_9=round(float(hi_b), 4))
    df = df.sort_values(["player_id", "date", "match_id"]).reset_index(drop=True)
    scores = df[["match_id", "date", "competition_id", "team_id", "opponent_id", "is_home", "player_id", "role", "role_cluster",
                 "is_starter", "minutes", "goals", "yellow", "red", "age", "height", "weight", "foot", "form_prev5",
                 "opponent_form_prev5", "playerank_score"]].rename(columns={"yellow": "yellow_cards", "red": "red_cards"})
    scores["competition"] = scores.competition_id.map({**CLUB, **TOURNAMENTS})
    rep.save_table(scores, "player_match_scores")

    # ------------------------------------------------------------ base de prediction (championnats seulement)
    club = scores[scores.competition_id.isin(CLUB)].copy().sort_values(["player_id", "date", "match_id"])
    g = club.groupby("player_id")
    club["prev_matches"] = g.cumcount()
    for k in (3, 5):
        club[f"score_mean_prev{k}"] = g.playerank_score.transform(lambda s: s.shift(1).rolling(k, min_periods=1).mean())
        club[f"minutes_mean_prev{k}"] = g.minutes.transform(lambda s: s.shift(1).rolling(k, min_periods=1).mean())
    club["goals_prev5"] = g.goals.transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum())
    club["starter_rate_prev5"] = g.is_starter.transform(lambda s: s.astype(float).shift(1).rolling(5, min_periods=1).mean())
    club["days_since_prev"] = g.date.diff().dt.days
    club["prev_role_cluster"] = g.role_cluster.shift(1)
    cutoff = club.date.quantile(0.8)
    club["split"] = np.where(club.date > cutoff, "test", "train")
    base = club[club.prev_matches >= 1].copy()  # au moins un match anterieur pour disposer d'un historique
    rep.step("base de prediction : historique minimal", len(club), len(base),
             "Premier match de chaque joueur exclu : aucune information anterieure disponible.")
    rep.step("separation temporelle", len(base), len(base),
             "Matchs posterieurs au 80e centile des dates en test ; caracteristiques calculees par decalage d'un match.",
             date_coupure=str(cutoff.date()), train=int((base.split == "train").sum()), test=int((base.split == "test").sum()))
    leak_cols = ["minutes", "goals", "is_starter", "role_cluster", "yellow_cards", "red_cards"]
    base = base.drop(columns=leak_cols)
    rep.notes.append("Colonnes du match cible retirees de la base de prediction pour eviter toute fuite : " + ", ".join(leak_cols) + ".")
    rep.notes.append("Postes presents dans PlayeRank : " + ", ".join(sorted(scores.role.dropna().unique())) +
                     " ; aucun gardien (GK) : la note PlayeRank n'est pas fournie pour les gardiens, aucune reference IPG "
                     "ni prediction n'est donc possible pour ce poste avec cette source.")
    rep.notes.append("Un meme joueur peut figurer en entrainement (matchs anciens) et en test (matchs recents) : "
                     "c'est voulu pour une prevision temporelle ; une validation par joueurs inconnus (GroupKFold) "
                     "sera rapportee separement.")
    rep.save_table(base[["match_id", "date", "competition", "player_id", "team_id", "opponent_id", "is_home", "role", "age",
                         "height", "weight", "prev_matches", "score_mean_prev3", "score_mean_prev5", "minutes_mean_prev3",
                         "minutes_mean_prev5", "goals_prev5", "starter_rate_prev5", "days_since_prev", "prev_role_cluster",
                         "form_prev5", "opponent_form_prev5", "playerank_score", "split"]], "performance_prediction_base")

    # ------------------------------------------------------------ profils par 90 minutes (evenements)
    counts: dict[tuple[int, int], dict[str, int]] = defaultdict(lambda: dict.fromkeys(METRICS, 0))
    ev_zip = zipfile.ZipFile(require(RAW / "wyscout/events.zip"))
    n_events = 0
    for name, comp in EVENT_FILES.items():
        events = json.loads(ev_zip.read(f"events_{name}.json"))
        n_events += len(events)
        for e in events:
            tags = {t["id"] for t in e["tags"]}
            c = counts[(e["playerId"], comp)]
            ev, sub = e["eventId"], e["subEventId"]
            if ev == 8:
                c["passes"] += 1
                c["passes_accurate"] += 1801 in tags
                c["crosses"] += sub == 80
                c["smart_passes"] += sub == 86
            if 302 in tags:
                c["key_passes"] += 1
            if 301 in tags:
                c["assists"] += 1
            if ev == 10 or sub in (33, 35):
                c["shots"] += 1
                c["goals"] += 101 in tags and 102 not in tags
            if ev == 1:
                won = 703 in tags
                c["duels"] += 1
                c["duels_won"] += won
                if sub == 10:
                    c["air_duels"] += 1
                    c["air_duels_won"] += won
                if sub == 12:
                    c["defending_duels"] += 1
                    c["defending_duels_won"] += won
                if sub == 11 and (503 in tags or 504 in tags):
                    c["take_ons"] += 1
                    c["take_ons_won"] += won
            c["interceptions"] += 1401 in tags
            c["clearances"] += sub == 71
            c["fouls"] += ev == 2
            c["accelerations"] += sub == 70
        del events
        gc.collect()
    rep.step("agregation des evenements", n_events, len(counts), "Comptages par joueur et par competition (tags documentes "
             "dans tags2name.csv ; buts contre son camp exclus).", evenements=n_events)
    prof = pd.DataFrame([{"player_id": p, "competition_id": c, **v} for (p, c), v in counts.items() if p != 0])
    mins = scores.groupby(["player_id", "competition_id"]).agg(minutes=("minutes", "sum"), matches=("match_id", "nunique")).reset_index()
    prof = prof.merge(mins, on=["player_id", "competition_id"], how="inner").merge(players[["player_id", "role"]], on="player_id", how="left")
    before = len(prof)
    prof = prof[prof.minutes >= MIN_MINUTES_PROFILE].copy()
    rep.step("profils : seuil de temps de jeu", before, len(prof),
             f"Taux par 90 min instables sous {MIN_MINUTES_PROFILE} min (environ 10 matchs complets) : joueurs exclus du profilage.")
    for m in METRICS:
        prof[f"{m}_p90"] = (prof[m] * 90 / prof.minutes).round(3)
    prof["pass_accuracy"] = (100 * prof.passes_accurate / prof.passes.where(prof.passes > 0)).round(1)
    prof["duel_success"] = (100 * prof.duels_won / prof.duels.where(prof.duels > 0)).round(1)
    prof["competition"] = prof.competition_id.map({**CLUB, **TOURNAMENTS})
    rep.save_table(prof, "player_season_profiles")

    ref_cols = ["passes_p90", "key_passes_p90", "shots_p90", "goals_p90", "assists_p90", "duels_p90", "interceptions_p90",
                "take_ons_p90", "pass_accuracy", "duel_success"]
    club_prof = prof[prof.competition_id.isin(CLUB)]
    q = club_prof.groupby("role")[ref_cols].quantile([0.1, 0.25, 0.5, 0.75, 0.9]).round(3)
    q.index.names = ["role", "percentile"]
    ref = q.reset_index()
    ref["n_players"] = ref.role.map(club_prof.groupby("role").size())
    rep.step("references IPG", len(club_prof), len(ref), "Centiles 10/25/50/75/90 par poste Wyscout (GK/DF/MD/FW), championnats uniquement.")
    rep.save_table(ref, "ipg_reference_percentiles")

    # ------------------------------------------------------------ dictionnaire
    common = {
        "match_id": ("int", "", "Identifiant Wyscout du match", "cle"), "date": ("datetime", "UTC", "Coup d'envoi", "ordre temporel"),
        "competition_id": ("int", "", "Identifiant de la competition", "groupe"), "competition": ("texte", "", "Competition", "groupe"),
        "team_id": ("int", "", "Equipe du joueur", "groupe"), "opponent_id": ("int", "", "Adversaire", "contexte"),
        "is_home": ("booleen", "", "Joue a domicile (connu avant le match)", "variable d'entree"),
        "player_id": ("int", "", "Identifiant Wyscout du joueur", "cle / groupe"),
        "role": ("categorie", "GK/DF/MD/FW", "Poste officiel Wyscout", "variable d'entree"),
        "role_cluster": ("categorie", "", "Role PlayeRank observe pendant le match (connu apres le match)", "contexte"),
        "is_starter": ("booleen", "", "Titulaire", "contexte"), "minutes": ("entier", "min", "Minutes jouees (PlayeRank)", "exposition"),
        "goals": ("entier", "nb", "Buts", "KPI"), "yellow_cards": ("entier", "min", "Minute du carton jaune dans la composition (0 = aucun ; pas un nombre)", "KPI"),
        "red_cards": ("entier", "min", "Minute du carton rouge dans la composition (0 = aucun ; pas un nombre)", "KPI"),
        "age": ("reel", "annees", "Age au jour du match", "variable d'entree"),
        "height": ("reel", "cm", "Taille (0 de la source -> manquant)", "variable d'entree"),
        "weight": ("reel", "kg", "Poids (0 de la source -> manquant)", "variable d'entree"),
        "foot": ("categorie", "", "Pied fort", "variable d'entree"),
        "form_prev5": ("reel", "points / match", "Points moyens de l'equipe sur ses 5 matchs precedents (>= 3)", "variable d'entree"),
        "opponent_form_prev5": ("reel", "points / match", "Idem pour l'adversaire", "variable d'entree"),
        "playerank_score": ("reel", "score", "Note PlayeRank du joueur pour ce match", "cible (prediction)"),
    }
    for col in scores.columns:
        rep.var("player_match_scores", col, *common[col])
    pred_extra = {
        "prev_matches": ("entier", "nb", "Matchs de championnat anterieurs du joueur", "variable d'entree"),
        "score_mean_prev3": ("reel", "score", "Note moyenne sur les 3 matchs precedents", "variable d'entree"),
        "score_mean_prev5": ("reel", "score", "Note moyenne sur les 5 matchs precedents", "variable d'entree"),
        "minutes_mean_prev3": ("reel", "min", "Minutes moyennes sur les 3 matchs precedents", "variable d'entree"),
        "minutes_mean_prev5": ("reel", "min", "Minutes moyennes sur les 5 matchs precedents", "variable d'entree"),
        "goals_prev5": ("entier", "nb", "Buts sur les 5 matchs precedents", "variable d'entree"),
        "starter_rate_prev5": ("reel", "proportion", "Part de titularisations sur les 5 matchs precedents", "variable d'entree"),
        "days_since_prev": ("entier", "jours", "Jours depuis le match precedent du joueur", "variable d'entree"),
        "prev_role_cluster": ("categorie", "", "Role PlayeRank du match precedent", "variable d'entree"),
        "split": ("categorie", "train/test", "Jeu attribue par la coupure temporelle", "separation"),
    }
    for col in pd.read_csv(PROCESSED / "wyscout/performance_prediction_base.csv", nrows=0).columns:
        rep.var("performance_prediction_base", col, *(pred_extra.get(col) or common[col]))
    for col in prof.columns:
        if col in common:
            rep.var("player_season_profiles", col, *common[col])
        elif col.endswith("_p90"):
            rep.var("player_season_profiles", col, "reel", "par 90 min", f"{col[:-4]} x 90 / minutes", "profilage / IPG")
        elif col in ("pass_accuracy", "duel_success"):
            rep.var("player_season_profiles", col, "reel", "%", "Passes precises / passes" if col == "pass_accuracy" else "Duels gagnes / duels", "profilage / IPG")
        elif col == "matches":
            rep.var("player_season_profiles", col, "entier", "nb", "Matchs notes dans la competition", "exposition")
        else:
            rep.var("player_season_profiles", col, "entier", "nb", f"Total {col} sur la competition (evenements)", "agregat")
    for col in ref.columns:
        desc = {"role": ("categorie", "GK/DF/MD/FW", "Poste Wyscout", "groupe"),
                "percentile": ("reel", "quantile", "Centile (0,1 a 0,9)", "reference"),
                "n_players": ("entier", "nb", "Joueurs du poste (>= 900 min en championnat)", "effectif")}.get(col)
        rep.var("ipg_reference_percentiles", col, *(desc or ("reel", "valeur", f"Valeur de {col} au centile", "reference IPG")))
    rep.write()


if __name__ == "__main__":
    main()
