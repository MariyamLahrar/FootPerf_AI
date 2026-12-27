"""TACKLE (CC BY 4.0, A.Z. Picerno, 11 joueurs, 23 seances) -> prototype EXPLORATOIRE de risque de blessure.

Entrees : data/raw/tackle/Dataset.xlsx, Screening.xlsx (lus avec le lecteur xlsx stdlib de profile_datasets).
Sorties (data/processed/tackle/) :
  sessions.csv          une ligne par joueur x seance (observation individuelle), valeurs brutes + indicateurs
  injury_episodes.csv   suites de seances consecutives labellisees 1 pour un meme joueur = un episode
  risk_model_base.csv   base de modelisation : variables de la seance et de la seance precedente, cible = debut
                        d'episode ; les seances pendant un episode deja commence sont exclues (joueur deja blesse)
  players.csv           screening (meme population : jointure autorisee)

Avertissement : ~9 episodes pour 11 joueurs. Ce volume ne permet AUCUNE validation clinique ni estimation
fiable de performance ; seule une demonstration de chaine de traitement (validation croisee groupee par
joueur) est envisageable. Aucune imputation n'est faite ici (elle se fera sur l'apprentissage uniquement).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from prep_common import RAW, Report, require
from profile_datasets import read_xlsx

SENSOR = ["Sprints", "Standing", "Walking", "Jogging", "Running Medium", "Running High", "TII", "kicks-left", "kicks-right"]
RENAME = {"player": "player_id", "Day": "session_index", "Sprints": "sprints", "Standing": "dist_standing_m",
          "Walking": "dist_walking_m", "Jogging": "dist_jogging_m", "Running Medium": "dist_running_medium_m",
          "Running High": "dist_running_high_m", "TII": "tii", "kicks-left": "kicks_left", "kicks-right": "kicks_right",
          "ACWR": "acwr", "Past contact injuries": "past_contact_injuries",
          "Past non-contact injuries": "past_noncontact_injuries", "Label": "label"}


def table(rows: list[list], header_row: int = 0) -> pd.DataFrame:
    head = rows[header_row]
    return pd.DataFrame(rows[header_row + 1:], columns=head)


def main() -> None:
    rep = Report("tackle", "CC BY 4.0 (Zenodo) - citer les auteurs TACKLE / A.Z. Picerno / Soccerment")
    raw = table(read_xlsx(require(RAW / "tackle/Dataset.xlsx")))
    rep.step("lecture", None, len(raw), "Une ligne = un joueur sur une seance (observation individuelle).",
             colonnes=raw.shape[1], joueurs=int(raw.player.nunique()), seances=int(raw.Day.nunique()))
    df = raw.rename(columns=RENAME)
    num = [c for c in df.columns if c != "player_id"]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    dup = int(df.duplicated(["player_id", "session_index"]).sum())
    if dup:
        raise SystemExit(f"{dup} doublons joueur x seance")
    rep.step("types et doublons", len(df), len(df), "Conversion numerique ; cle joueur x seance unique.", doublons=dup)

    sensors = [RENAME[c] for c in SENSOR]
    df["sensor_missing"] = df[sensors].isna().all(axis=1)
    partial = int((df[sensors].isna().any(axis=1) & ~df.sensor_missing).sum())
    rep.step("donnees capteur manquantes", len(df), len(df),
             "Lignes sans aucune mesure capteur (probleme d'appareil selon le README) : conservees et signalees, "
             "NON imputees (l'imputation, si elle est retenue, sera ajustee sur l'apprentissage seul).",
             lignes_sans_capteur=int(df.sensor_missing.sum()), lignes_partielles=partial,
             label1_sans_capteur=int((df.sensor_missing & df.label.eq(1)).sum()))
    dists = [c for c in sensors if c.startswith("dist_")]
    df["total_distance_m"] = df[dists].sum(axis=1, min_count=len(dists))
    df["kicks_total"] = df.kicks_left + df.kicks_right
    neg = int((df[sensors] < 0).sum().sum())
    rep.step("controles de plausibilite", len(df), len(df),
             "Aucune valeur negative attendue ; distances totales comparees a une seance d'entrainement (< 12 km).",
             valeurs_negatives=neg, distance_totale_max_m=float(df.total_distance_m.max()),
             acwr_min=float(df.acwr.min()), acwr_max=float(df.acwr.max()), acwr_sup_2=int(df.acwr.gt(2).sum()))
    df["acwr_extreme"] = df.acwr.gt(2)  # > 2 : observe juste apres un episode (reprise apres absence), signale, conserve

    # ----- episodes : seances consecutives labellisees 1 pour un meme joueur -----
    df = df.sort_values(["player_id", "session_index"]).reset_index(drop=True)
    prev_label = df.groupby("player_id").label.shift(1).fillna(0)
    prev_idx = df.groupby("player_id").session_index.shift(1)
    onset = df.label.eq(1) & (prev_label.eq(0) | (df.session_index - prev_idx).ne(1))
    df["injury_onset"] = onset
    df["episode_id"] = np.where(df.label.eq(1), onset.cumsum(), np.nan)
    df["in_ongoing_episode"] = df.label.eq(1) & ~onset
    episodes = (df[df.label.eq(1)].groupby("episode_id")
                .agg(player_id=("player_id", "first"), first_session=("session_index", "min"),
                     last_session=("session_index", "max"), n_sessions=("session_index", "size")).reset_index())
    episodes["episode_id"] = episodes.episode_id.astype(int)
    rep.step("observations -> episodes", len(df), len(episodes),
             "Label 1 = joueur incapable de participer pleinement (README). Seances consecutives labellisees 1 pour un "
             "meme joueur = un seul episode : compter les lignes surestimerait le nombre de blessures.",
             lignes_label1=int(df.label.eq(1).sum()), lignes_label0=int(df.label.eq(0).sum()),
             episodes=len(episodes), joueurs_blesses=int(episodes.player_id.nunique()),
             max_lignes_par_joueur=int(df[df.label.eq(1)].player_id.value_counts().max()))

    # ----- variables de la seance precedente (pas de fuite : uniquement le passe du joueur) -----
    lag_cols = ["total_distance_m", "dist_running_high_m", "sprints", "tii", "kicks_total", "acwr"]
    g = df.groupby("player_id")
    for c in lag_cols:
        df[f"{c}_prev"] = g[c].shift(1)
    df["sessions_since_start"] = g.cumcount()

    # ----- screening (memes joueurs : jointure autorisee) -----
    scr = table(read_xlsx(require(RAW / "tackle/Screening.xlsx")), header_row=1)
    scr = scr.replace("NA", None)
    wcols = [c for c in scr.columns if c.startswith("Weight-week")]
    scr[scr.columns[1:]] = scr[scr.columns[1:]].apply(pd.to_numeric, errors="coerce")
    players = pd.DataFrame({"player_id": scr.Player, "height_cm": scr["Height [cm]"],
                            "weight_mean_kg": scr[wcols].mean(axis=1).round(2),
                            "weight_weeks_available": scr[wcols].notna().sum(axis=1),
                            "left_footed": scr["Preferred-foot (1=Left)"].eq(1), "age_years": scr["Age [y.o.]"]})
    rep.step("screening", len(scr), len(players),
             "Les en-tetes indiquent 'Weight [cm]' : erreur d'unite manifeste (valeurs 67-90 = kg, README : body mass "
             "en kg) ; renomme en kg. Le lien seance -> semaine n'est pas fourni : poids moyen sur les semaines "
             "disponibles plutot qu'une affectation inventee.", poids_manquants=int(scr[wcols].isna().sum().sum()))
    rep.save_table(players, "players")
    df = df.merge(players, on="player_id", how="left")

    keep = (["player_id", "session_index", "label", "injury_onset", "episode_id", "in_ongoing_episode", "sensor_missing"]
            + sensors + ["total_distance_m", "kicks_total", "acwr", "acwr_extreme", "past_contact_injuries", "past_noncontact_injuries"])
    rep.save_table(df[keep], "sessions")
    rep.save_table(episodes, "injury_episodes")

    base = df[~df.in_ongoing_episode].copy()
    base["target_onset"] = base.injury_onset.astype(int)
    base_cols = (["player_id", "session_index", "target_onset", "sensor_missing"] + sensors
                 + ["total_distance_m", "kicks_total", "acwr", "past_contact_injuries", "past_noncontact_injuries",
                    "sessions_since_start"] + [f"{c}_prev" for c in lag_cols]
                 + ["height_cm", "weight_mean_kg", "left_footed", "age_years"])
    base = base[base_cols]
    rep.step("base de modelisation", len(df), len(base),
             "Seances d'un episode deja commence retirees (le joueur est deja blesse : la question n'est plus le risque). "
             "Cible = debut d'episode.", positifs=int(base.target_onset.sum()), negatifs=int((base.target_onset == 0).sum()),
             positifs_sans_capteur=int((base.target_onset.eq(1) & base.sensor_missing).sum()))
    rep.save_table(base, "risk_model_base")

    rep.notes += [
        f"{len(episodes)} episodes seulement : volume INSUFFISANT pour toute validation clinique ou estimation fiable ; "
        "prototype pedagogique, sans valeur medicale.",
        "Evaluation possible uniquement en validation croisee groupee par joueur (leave-one-player-out), resultats tres instables.",
        "Le README cite accelerations, decelerations et vitesse maximale : absentes du fichier publie.",
        "Seuil de sprint TACKLE = 21 km/h (different des 25,2 km/h retenus ailleurs) : non comparable directement.",
        "Les colonnes 'past injuries' sont constantes par joueur (questionnaire) : risque de memorisation du joueur.",
        "ACWR > 2 observe surtout APRES un episode (reprise) : causalite inverse possible, a ne pas interpreter comme facteur de risque.",
        "Player07 remplace par Player11 a partir de la semaine 4 (blessure grave, README).",
    ]

    pid = ("player_id", "texte", "", "Joueur anonymise", "cle")
    si = ("session_index", "entier", "rang", "Numero de seance (1-23), pas une date", "cle")
    sens = [("sprints", "entier", "nb", "Sprints > 21 km/h"), ("dist_standing_m", "reel", "m", "Distance 0-0,3 km/h"),
            ("dist_walking_m", "reel", "m", "Distance 0,3-3 km/h"), ("dist_jogging_m", "reel", "m", "Distance 3-8 km/h"),
            ("dist_running_medium_m", "reel", "m", "Distance 8-13 km/h"), ("dist_running_high_m", "reel", "m", "Distance 13-18 km/h"),
            ("tii", "reel", "indice", "Technical Intensity Index (Soccerment, proprietaire)"),
            ("kicks_left", "entier", "nb", "Frappes pied gauche"), ("kicks_right", "entier", "nb", "Frappes pied droit")]
    common = [("total_distance_m", "reel", "m", "Somme des distances par intensite", "variable ML"),
              ("kicks_total", "entier", "nb", "Frappes totales", "variable ML"),
              ("acwr", "reel", "ratio", "ACWR (moyennes glissantes 7 j / 28 j, fourni)", "variable ML"),
              ("past_contact_injuries", "entier", "nb", "Blessures de contact passees (questionnaire)", "variable ML"),
              ("past_noncontact_injuries", "entier", "nb", "Blessures sans contact passees (questionnaire)", "variable ML"),
              ("sensor_missing", "booleen", "", "Aucune mesure capteur sur la seance", "qualite")]
    rep.var("sessions", "acwr_extreme", "booleen", "", "ACWR > 2 (signalement, valeur conservee)", "qualite")
    for spec in [pid, si, ("label", "entier", "0/1", "Label source : 1 = participation impossible/incomplete", "cible source"),
                 ("injury_onset", "booleen", "", "Premiere seance d'un episode", "cible"),
                 ("episode_id", "reel", "", "Episode (vide si label 0)", "cle"),
                 ("in_ongoing_episode", "booleen", "", "Seance d'un episode deja commence", "qualite"),
                 *[(n, t, u, d, "variable ML") for n, t, u, d in sens], *common]:
        rep.var("sessions", *spec)
    for spec in [("episode_id", "entier", "", "Episode", "cle"), pid,
                 ("first_session", "entier", "rang", "Premiere seance", "cible"),
                 ("last_session", "entier", "rang", "Derniere seance", "cible"),
                 ("n_sessions", "entier", "nb", "Seances labellisees 1 dans l'episode", "cible")]:
        rep.var("injury_episodes", *spec)
    for spec in [pid, ("height_cm", "reel", "cm", "Taille", "contexte"),
                 ("weight_mean_kg", "reel", "kg", "Poids moyen (en-tete source errone '[cm]')", "contexte"),
                 ("weight_weeks_available", "entier", "nb", "Semaines de pesee disponibles", "qualite"),
                 ("left_footed", "booleen", "", "Gaucher", "contexte"), ("age_years", "entier", "ans", "Age", "contexte")]:
        rep.var("players", *spec)
    for spec in [pid, si, ("target_onset", "entier", "0/1", "Cible : debut d'episode sur cette seance", "cible"),
                 *[(n, t, u, d, "variable ML") for n, t, u, d in sens], *common,
                 ("sessions_since_start", "entier", "nb", "Seances precedentes du joueur", "variable ML"),
                 *[(f"{c}_prev", "reel", "", f"{c} a la seance precedente du joueur", "variable ML") for c in lag_cols],
                 ("height_cm", "reel", "cm", "Taille", "variable ML"), ("weight_mean_kg", "reel", "kg", "Poids moyen", "variable ML"),
                 ("left_footed", "booleen", "", "Gaucher", "variable ML"), ("age_years", "entier", "ans", "Age", "variable ML")]:
        rep.var("risk_model_base", *spec)
    rep.write()


if __name__ == "__main__":
    main()
