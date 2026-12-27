"""SoccerMon (CC BY 4.0, Zenodo 10.5281/zenodo.10033832) - partie subjective uniquement.

Entree : data/raw/soccermon/subjective.zip (lu sans extraction sur disque).
Sorties (data/processed/soccermon/) :
  wellness_daily.csv     une ligne par joueuse x jour ayant au moins une reponse ou une seance
  sessions.csv           une ligne par seance declaree (RPE, duree, sRPE) avec controles
  injury_reports.csv     une ligne par zone douloureuse declaree (format long)
  injury_episodes.csv    regroupement des declarations en episodes (regle explicite ci-dessous)
  fatigue_features.csv   variables pour la detection d'anomalies (references individuelles passees)
  scale_direction_hint.csv  correlations de Spearman avec readiness (indice empirique, pas une preuve)

Principes :
- Les echelles 1-5 du questionnaire PmSys ne sont pas documentees quant a leur SENS (seul
  "3 = normal" l'est). Aucune inversion ni conversion vers le score FootPerf n'est faite ; les
  valeurs sont conservees brutes. Readiness est documentee (0 = pas pret, 10 = au mieux).
- Les blessures sont des douleurs auto-declarees, sans diagnostic : ce ne sont pas des blessures
  medicales confirmees.
- Les references individuelles n'utilisent que les jours precedents (shift) : pas de fuite.
- Decoupage temporel : 2020 = apprentissage, 2021 = test.
"""
from __future__ import annotations

import io
import json
import zipfile

import numpy as np
import pandas as pd

from prep_common import RAW, Report, require

WELLNESS = {  # fichier -> (colonne, plage documentee, unite, description)
    "fatigue": ("fatigue", (1, 5), "echelle 1-5", "Fatigue declaree (sens de l'echelle non documente, 3 = normal)"),
    "mood": ("mood", (1, 5), "echelle 1-5", "Humeur declaree (sens non documente, 3 = normal)"),
    "readiness": ("readiness", (0, 10), "echelle 0-10", "Disponibilite a s'entrainer (0 = pas prete, 10 = au mieux)"),
    "sleep_duration": ("sleep_duration_h", (0, 24), "h", "Duree de sommeil declaree"),
    "sleep_quality": ("sleep_quality", (1, 5), "echelle 1-5", "Qualite de sommeil declaree (sens non documente, 3 = normal)"),
    "soreness": ("soreness", (1, 5), "echelle 1-5", "Courbatures declarees (sens non documente, 3 = normal)"),
    "stress": ("stress", (1, 5), "echelle 1-5", "Stress declare (sens non documente, 3 = normal)"),
}
BASELINE_DAYS = 28
BASELINE_MIN_OBS = 7
EPISODE_GAP_DAYS = 7


def read_wide(z: zipfile.ZipFile, name: str, value: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(z.read(f"subjective/wellness/{name}.csv")))
    df = df.rename(columns={df.columns[0]: "date"})
    long = df.melt(id_vars="date", var_name="player_id", value_name=value).dropna(subset=[value])
    long["date"] = pd.to_datetime(long.date, format="%d.%m.%Y")
    return long


def team_of(pid: pd.Series) -> pd.Series:
    return pid.str.split("-").str[0]


def main() -> None:
    rep = Report("soccermon", "CC BY 4.0 - citer Midoglu et al., SoccerMon (Zenodo 10.5281/zenodo.10033832)")
    z = zipfile.ZipFile(require(RAW / "soccermon/subjective.zip"))

    # ---------- bien-etre ----------
    wellness = None
    out_of_range = {}
    for fname, (col, (lo, hi), _, _) in WELLNESS.items():
        long = read_wide(z, fname, col)
        bad = ~long[col].between(lo, hi)
        out_of_range[col] = int(bad.sum())
        long.loc[bad, col] = np.nan
        dup = int(long.duplicated(["player_id", "date"]).sum())
        if dup:
            raise SystemExit(f"{fname}: {dup} doublons joueur x date inattendus")
        wellness = long if wellness is None else wellness.merge(long, on=["player_id", "date"], how="outer")
    rep.step("bien-etre : format large -> long", None, len(wellness),
             "Une colonne par joueuse et une ligne par jour dans la source ; les cellules vides (jour sans reponse) "
             "ne sont pas des valeurs : elles sont retirees au passage en format long.",
             joueuses=int(wellness.player_id.nunique()))
    rep.step("bien-etre : plages documentees", len(wellness), len(wellness),
             "Valeur hors de la plage de l'echelle = erreur de saisie : remplacee par NaN (jamais corrigee).",
             **{f"{k}_hors_plage": v for k, v in out_of_range.items()})
    sleep_extreme = int((~wellness.sleep_duration_h.between(3, 14) & wellness.sleep_duration_h.notna()).sum())
    rep.step("bien-etre : sommeil extreme (signalement)", len(wellness), len(wellness),
             "Durees < 3 h ou > 14 h possibles mais rares : signalees (sleep_flag), conservees.",
             signalees=sleep_extreme)
    wellness["sleep_flag"] = ~wellness.sleep_duration_h.between(3, 14) & wellness.sleep_duration_h.notna()

    # ---------- seances ----------
    raw_sessions = json.loads(z.read("subjective/training-load/session.json"))
    sessions = pd.DataFrame([dict(s, player_id=p) for p, lst in raw_sessions.items() for s in lst])
    sessions["date"] = pd.to_datetime(sessions.date, format="%d.%m.%Y")
    n0 = len(sessions)
    srpe_mismatch = int((sessions.srpe != sessions.rpe * sessions.duration).sum())
    exact_dup = int(sessions.duplicated(["player_id", "date", "rpe", "duration", "srpe"]).sum())
    sessions["zero_duration"] = sessions.duration.eq(0)
    sessions["zero_rpe"] = sessions.rpe.eq(0)
    sessions["rpe_out_of_range"] = ~sessions.rpe.between(0, 10)
    sessions["long_session"] = sessions.duration.gt(180)
    # La charge quotidienne fournie par les auteurs inclut-elle les seances identiques du meme jour ?
    dl = pd.read_csv(io.BytesIO(z.read("subjective/training-load/daily_load.csv")))
    dl = dl.rename(columns={dl.columns[0]: "date"}).melt(id_vars="date", var_name="player_id", value_name="daily_load_src")
    dl["date"] = pd.to_datetime(dl.date, format="%d.%m.%Y")
    sums = sessions.groupby(["player_id", "date"]).srpe.sum().rename("srpe_sum").reset_index()
    chk = sums.merge(dl, on=["player_id", "date"], how="left")
    agree = float((chk.srpe_sum == chk.daily_load_src).mean())
    rep.step("seances : controles", n0, n0,
             "sRPE doit valoir RPE x duree ; les seances identiques le meme jour sont conservees si la charge "
             "quotidienne publiee par les auteurs les additionne (sinon elles seraient des doublons).",
             srpe_incoherents=srpe_mismatch, seances_identiques_meme_jour=exact_dup,
             part_jours_charge_egale_somme_srpe=round(agree, 4), duree_nulle=int(sessions.zero_duration.sum()),
             rpe_nul=int(sessions.zero_rpe.sum()), rpe_hors_0_10=int(sessions.rpe_out_of_range.sum()),
             duree_sup_180=int(sessions.long_session.sum()))
    sessions["srpe_consistent"] = sessions.srpe == sessions.rpe * sessions.duration
    # Une seance de duree nulle n'apporte pas de charge mesurable : exclue du calcul de charge, gardee dans le fichier.
    sessions["use_for_load"] = ~sessions.zero_duration & ~sessions.rpe_out_of_range & sessions.srpe_consistent
    sessions["team"] = team_of(sessions.player_id)
    sessions = sessions[["player_id", "team", "date", "rpe", "duration", "srpe", "srpe_consistent", "zero_duration",
                         "zero_rpe", "rpe_out_of_range", "long_session", "use_for_load"]].sort_values(["player_id", "date"])

    daily = (sessions[sessions.use_for_load].groupby(["player_id", "date"])
             .agg(daily_load=("srpe", "sum"), n_sessions=("srpe", "size"), max_rpe=("rpe", "max")).reset_index())
    wellness = wellness.merge(daily, on=["player_id", "date"], how="outer")
    wellness["team"] = team_of(wellness.player_id)
    wellness = wellness.sort_values(["player_id", "date"]).reset_index(drop=True)
    cols = ["player_id", "team", "date"] + [v[0] for v in WELLNESS.values()] + ["sleep_flag", "daily_load", "n_sessions", "max_rpe"]
    wellness = wellness[cols]
    rep.step("jointure bien-etre + charge", None, len(wellness),
             "Charge du jour = somme des sRPE retenues ; jointure externe (jour avec seance sans reponse, et inversement).")
    rep.save_table(wellness, "wellness_daily")
    rep.save_table(sessions, "sessions")

    # ---------- blessures (douleurs auto-declarees) ----------
    inj = pd.read_csv(io.BytesIO(z.read("subjective/injury/injury.csv")))
    n_reports = len(inj)
    rows = []
    for r in inj.itertuples():
        for area, sev in json.loads(r.type).items():
            rows.append({"player_id": r.player_name, "date": pd.to_datetime(r.timestamp, format="%d.%m.%Y"),
                         "body_area": area, "severity": sev})
    reports = pd.DataFrame(rows).sort_values(["player_id", "body_area", "date"])
    dup_rep = int(reports.duplicated(["player_id", "date", "body_area"]).sum())
    reports = reports.drop_duplicates(["player_id", "date", "body_area"])
    reports["team"] = team_of(reports.player_id)
    rep.step("blessures : declarations -> zones", n_reports, len(reports),
             "Une declaration peut citer plusieurs zones (JSON) : une ligne par zone ; zone citee deux fois le meme jour "
             "= doublon retire.", declarations=n_reports, doublons_zone_jour=dup_rep,
             joueuses=int(reports.player_id.nunique()), severites=reports.severity.value_counts().to_dict())
    gap = reports.groupby(["player_id", "body_area"]).date.diff().dt.days
    reports["episode_id"] = (gap.isna() | (gap > EPISODE_GAP_DAYS)).cumsum()
    episodes = (reports.groupby("episode_id")
                .agg(player_id=("player_id", "first"), team=("team", "first"), body_area=("body_area", "first"),
                     start_date=("date", "min"), end_date=("date", "max"), n_reports=("date", "size"),
                     any_major=("severity", lambda s: bool((s == "major").any())))
                .reset_index())
    rep.step("blessures : episodes", len(reports), len(episodes),
             f"Choix methodologique (non fourni par la source, qui ne relie pas les jours) : declarations d'une meme "
             f"joueuse pour une meme zone espacees de {EPISODE_GAP_DAYS} jours au plus = un episode.",
             episodes=len(episodes), episodes_avec_major=int(episodes.any_major.sum()),
             joueuses_concernees=int(episodes.player_id.nunique()))
    rep.save_table(reports[["player_id", "team", "date", "body_area", "severity", "episode_id"]], "injury_reports")
    rep.save_table(episodes, "injury_episodes")

    # ---------- variables pour la detection d'anomalies ----------
    feats = []
    metrics = [v[0] for v in WELLNESS.values()]
    for pid, g in wellness.groupby("player_id"):
        g = g.set_index("date").sort_index()
        full = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="D"))
        full["player_id"], full["team"] = pid, g.team.iloc[0]
        load = full.daily_load.fillna(0.0)  # jour sans seance declaree = charge nulle (hypothese standard, documentee)
        prev = load.shift(1)
        full["acute_load_7d"] = prev.rolling(7, min_periods=7).sum()
        full["chronic_load_28d"] = prev.rolling(28, min_periods=28).sum() / 4
        full["acwr_prev"] = full.acute_load_7d / full.chronic_load_28d.replace(0, np.nan)
        wk = prev.rolling(7, min_periods=7)
        full["monotony_prev7"] = wk.mean() / wk.std().replace(0, np.nan)
        for m in metrics:
            past = full[m].shift(1).rolling(BASELINE_DAYS, min_periods=BASELINE_MIN_OBS)
            mean, std = past.mean(), past.std()
            full[f"{m}_base_mean"] = mean
            full[f"{m}_z"] = (full[m] - mean) / std.replace(0, np.nan)
        feats.append(full.rename_axis("date").reset_index())
    feats = pd.concat(feats, ignore_index=True)
    feats = feats[feats[metrics].notna().any(axis=1)]  # jour avec au moins une reponse
    inj_days = set(zip(reports.player_id, reports.date))
    feats["injury_report_same_day"] = [(p, d) in inj_days for p, d in zip(feats.player_id, feats.date)]
    feats["split"] = np.where(feats.date.dt.year == 2020, "train", "test")
    keep = (["player_id", "team", "date", "split"] + metrics + ["daily_load", "acute_load_7d", "chronic_load_28d",
            "acwr_prev", "monotony_prev7"] + [f"{m}_base_mean" for m in metrics] + [f"{m}_z" for m in metrics]
            + ["injury_report_same_day"])
    feats = feats[keep]
    rep.step("variables d'anomalie", None, len(feats),
             f"Reference individuelle = moyenne/ecart-type des {BASELINE_DAYS} jours PRECEDENTS (au moins "
             f"{BASELINE_MIN_OBS} reponses), comme le service wellness de FootPerf ; charges calculees jusqu'a la veille.",
             train=int((feats.split == "train").sum()), test=int((feats.split == "test").sum()),
             jours_avec_z_fatigue=int(feats.fatigue_z.notna().sum()))
    rep.save_table(feats, "fatigue_features")

    # ---------- indice sur le sens des echelles ----------
    hint = []
    for m in metrics:
        if m == "readiness":
            continue
        pair = wellness[[m, "readiness"]].dropna()
        hint.append({"variable": m, "n": len(pair), "spearman_with_readiness": round(pair[m].corr(pair.readiness, method="spearman"), 3)})
    hint = pd.DataFrame(hint)
    rep.step("indice de sens des echelles", None, len(hint),
             "Correlation de Spearman avec readiness (seule echelle au sens documente). Indice empirique, PAS une "
             "documentation : les echelles restent brutes et ne sont pas converties au score FootPerf.")
    rep.save_table(hint, "scale_direction_hint")

    rep.notes += [
        "Equipes feminines norvegiennes (TeamA, TeamB) : references non transposables telles quelles a une equipe masculine.",
        "Partie objective (GPS, ~99 Go) non telechargee : trop volumineuse pour le poste (16 Go RAM) et non indispensable.",
        "Blessures = douleurs auto-declarees, sans diagnostic ; un episode est une construction methodologique.",
        "Le sens des echelles 1-5 n'est pas documente : aucune inversion n'est appliquee.",
        "Decoupage 2020 / 2021 : une meme joueuse peut etre dans les deux periodes (prevision temporelle, pas generalisation a de nouvelles joueuses).",
    ]

    # ---------- dictionnaire ----------
    pid = ("player_id", "texte", "", "Identifiant anonymise (prefixe = equipe)", "cle")
    team = ("team", "categorie", "", "Equipe (TeamA / TeamB)", "groupe")
    date = ("date", "date", "", "Jour", "cle")
    wv = [(c, "reel", u, d, "bien-etre brut") for c, _, u, d in WELLNESS.values()]
    for t, specs in {
        "wellness_daily": [pid, team, date, *wv,
                           ("sleep_flag", "booleen", "", "Sommeil < 3 h ou > 14 h (signalement)", "qualite"),
                           ("daily_load", "reel", "UA", "Charge du jour = somme sRPE (RPE x minutes)", "charge"),
                           ("n_sessions", "entier", "nb", "Seances retenues dans la journee", "charge"),
                           ("max_rpe", "reel", "0-10", "RPE maximal de la journee", "charge")],
        "sessions": [pid, team, date, ("rpe", "entier", "0-10", "Effort percu (CR-10)", "charge"),
                     ("duration", "entier", "min", "Duree de la seance", "charge"),
                     ("srpe", "entier", "UA", "Charge de seance RPE x duree", "charge"),
                     ("srpe_consistent", "booleen", "", "srpe == rpe x duree", "qualite"),
                     ("zero_duration", "booleen", "", "Duree nulle", "qualite"),
                     ("zero_rpe", "booleen", "", "RPE nul", "qualite"),
                     ("rpe_out_of_range", "booleen", "", "RPE hors 0-10", "qualite"),
                     ("long_session", "booleen", "", "Duree > 180 min (signalement)", "qualite"),
                     ("use_for_load", "booleen", "", "Seance retenue dans la charge", "qualite")],
        "injury_reports": [pid, team, date, ("body_area", "categorie", "", "Zone douloureuse declaree", "cible"),
                           ("severity", "categorie", "", "minor / major (auto-declare)", "cible"),
                           ("episode_id", "entier", "", "Episode de rattachement", "cle")],
        "injury_episodes": [("episode_id", "entier", "", "Identifiant d'episode", "cle"), pid, team,
                            ("body_area", "categorie", "", "Zone", "cible"),
                            ("start_date", "date", "", "Premiere declaration", "cible"),
                            ("end_date", "date", "", "Derniere declaration", "cible"),
                            ("n_reports", "entier", "nb", "Declarations dans l'episode", "cible"),
                            ("any_major", "booleen", "", "Au moins une declaration major", "cible")],
        "fatigue_features": [pid, team, date, ("split", "categorie", "", "train (2020) / test (2021)", "decoupage"), *wv,
                             ("daily_load", "reel", "UA", "Charge du jour", "charge"),
                             ("acute_load_7d", "reel", "UA", "Somme des charges des 7 jours precedents", "variable ML"),
                             ("chronic_load_28d", "reel", "UA", "Charge hebdomadaire moyenne des 28 jours precedents", "variable ML"),
                             ("acwr_prev", "reel", "ratio", "Charge aigue / chronique (jusqu'a la veille)", "variable ML"),
                             ("monotony_prev7", "reel", "ratio", "Monotonie de Foster sur les 7 jours precedents", "variable ML"),
                             *[(f"{m}_base_mean", "reel", "", f"Moyenne individuelle de {m} sur les {BASELINE_DAYS} jours precedents", "variable ML") for m in metrics],
                             *[(f"{m}_z", "reel", "ecart-type", f"Ecart de {m} a la reference individuelle passee", "variable ML") for m in metrics],
                             ("injury_report_same_day", "booleen", "", "Douleur declaree le meme jour (evaluation uniquement, pas une entree)", "evaluation")],
        "scale_direction_hint": [("variable", "texte", "", "Variable de bien-etre", "cle"),
                                 ("n", "entier", "nb", "Paires utilisees", "qualite"),
                                 ("spearman_with_readiness", "reel", "rho", "Correlation de rang avec readiness", "indice")],
    }.items():
        for spec in specs:
            rep.var(t, *spec)
    rep.write()


if __name__ == "__main__":
    main()
