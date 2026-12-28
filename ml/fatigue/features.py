"""Variables d'ecart individuel pour la detection d'anomalies (SoccerMon, phase 11).

Principe : chaque jour t, chaque variable est comparee a la reference **de la joueuse elle-meme**
calculee uniquement sur le passe (fenetre [t - W, t - 1], comme le z-score de bien-etre FootPerf).
Le sens des echelles SoccerMon n'etant pas documente, les ecarts sont **signes mais non interpretes** :
les detecteurs regardent les deux queues.

Ecart robuste :  z = (x - mediane_passee) / max(1,4826 x MAD_passee, plancher)
Le plancher est necessaire : sur les echelles 1-5, la MAD des 28 derniers jours est nulle dans 74 a
83 % des fenetres (reponses tres repetitives). Plancher = 0,5 unite (un demi-cran d'echelle, une
demi-heure de sommeil, 0,1 en log de charge) : un ecart d'un cran chez une joueuse aux reponses
constantes vaut |z| = 2.

Charge : sRPE quotidienne (somme RPE x minutes) ; jours sans seance = charge 0 (comme FootPerf).
Le questionnaire SoccerMon est rempli le matin : la charge prise en compte va **jusqu'a la veille**
(ACWR et monotonie avec les regles de ml/injury/vigilance.load_indicators, identiques au backend).
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SOCCERMON = ROOT / "data" / "processed" / "soccermon"

WINDOW_DAYS = 28        # fenetre de reference (comme wellness.z_score et la charge chronique)
MIN_HISTORY = 7         # reponses anterieures minimales (comme FootPerf)
MIN_LOAD_HISTORY = 5    # jours d'entrainement anterieurs minimaux pour l'ecart de charge
Z_CLIP = 6.0
MAD_SCALE = 1.4826

# Variables presentes dans SoccerMon ET dans WellnessEntry (FootPerf).
RECOVERY_VARS = ("fatigue", "mood", "sleep_duration_h", "sleep_quality", "soreness", "stress")
FOOTPERF_NAME = {"fatigue": "fatigue", "mood": "mood", "sleep_duration_h": "sleep_hours",
                 "sleep_quality": "sleep_quality", "soreness": "soreness", "stress": "stress"}
FLOORS = {"fatigue": 0.5, "mood": 0.5, "sleep_duration_h": 0.5, "sleep_quality": 0.5, "soreness": 0.5,
          "stress": 0.5, "readiness": 0.5, "load": 0.1}
LABELS = {"fatigue": "Fatigue", "mood": "Humeur", "sleep_duration_h": "Duree de sommeil",
          "sleep_quality": "Qualite de sommeil", "soreness": "Douleurs musculaires", "stress": "Stress",
          "load": "Charge de la veille (sRPE)", "acwr": "ACWR (jusqu'a la veille)", "monotony": "Monotonie 7 j"}

Z_FEATURES = tuple(f"{v}_z" for v in RECOVERY_VARS) + ("load_z",)
MODEL_FEATURES = Z_FEATURES + ("log_acwr", "monotony")


def robust_z(value: float, past: np.ndarray | list, floor: float, min_history: int = MIN_HISTORY) -> tuple[float, float, float] | None:
    """(z, mediane, echelle) d'une valeur face a son passe ; None si historique insuffisant.

    Fonction unique utilisee par le pipeline d'evaluation ET par la fonction FootPerf.
    """
    past = np.asarray([p for p in past if p is not None and np.isfinite(p)], dtype=float)
    if value is None or not np.isfinite(value) or len(past) < min_history:
        return None
    median = float(np.median(past))
    scale = max(MAD_SCALE * float(np.median(np.abs(past - median))), floor)
    z = float(np.clip((value - median) / scale, -Z_CLIP, Z_CLIP))
    return z, median, scale


def load_soccermon() -> tuple[pd.DataFrame, pd.DataFrame]:
    wellness = pd.read_csv(SOCCERMON / "wellness_daily.csv", parse_dates=["date"])
    sessions = pd.read_csv(SOCCERMON / "sessions.csv", parse_dates=["date"])
    sessions = sessions[sessions.use_for_load]
    return wellness, sessions


def _player_features(w: pd.DataFrame, s: pd.DataFrame, window: int, min_history: int) -> pd.DataFrame:
    w = w.sort_values("date").reset_index(drop=True)
    dates = w.date.values.astype("datetime64[D]")
    out = {"date": w.date.values}
    # ---- ecarts de recuperation (references strictement passees)
    for var in RECOVERY_VARS + ("readiness",):
        values = w[var].to_numpy(float)
        ok = np.isfinite(values)
        d_ok, v_ok = dates[ok], values[ok]
        z = np.full(len(w), np.nan)
        for i in np.flatnonzero(ok):
            lo = np.searchsorted(d_ok, dates[i] - np.timedelta64(window, "D"), "left")
            hi = np.searchsorted(d_ok, dates[i], "left")
            r = robust_z(values[i], v_ok[lo:hi], FLOORS[var], min_history)
            if r is not None:
                z[i] = r[0]
        out[f"{var}_z"] = z
    # ---- charge jusqu'a la veille (calendrier complet, jour sans seance = 0)
    daily = s.groupby("date").srpe.sum() if len(s) else pd.Series(dtype=float)
    n_sess = s.groupby("date").size() if len(s) else pd.Series(dtype=float)
    start = min(w.date.min(), daily.index.min()) if len(daily) else w.date.min()
    cal = pd.date_range(start - pd.Timedelta(days=28), w.date.max(), freq="D")
    load = daily.reindex(cal, fill_value=0.0).astype(float)
    count = n_sess.reindex(cal, fill_value=0).astype(float)
    acute = load.rolling(7, min_periods=1).sum()                 # [t-6, t] ; decale d'un jour plus bas
    chronic_sum = load.rolling(28, min_periods=1).sum()
    chronic_n = count.rolling(28, min_periods=1).sum()
    mean7 = load.rolling(7, min_periods=7).mean()
    std7 = load.rolling(7, min_periods=7).std(ddof=0)
    chronic = chronic_sum / 4
    acwr = (acute / chronic).where((chronic > 0) & (chronic_n >= 3)).round(2)
    monotony = (mean7 / std7).where((acute > 0) & (std7 > 0)).round(2)
    prev = lambda series: series.shift(1).reindex(w.date).to_numpy(float)  # valeur arretee a la veille
    out["acwr"] = prev(acwr)
    out["monotony"] = prev(monotony)
    out["acute_load"] = prev(acute)
    out["trained_yesterday"] = prev(load) > 0
    # ecart de la charge de la veille face aux jours d'entrainement precedents
    train_days = load[load > 0]
    td = train_days.index.values.astype("datetime64[D]")
    log_td = np.log1p(train_days.to_numpy(float))
    lz = np.full(len(w), np.nan)
    last = np.full(len(w), np.nan)
    for i, day in enumerate(dates):
        y = day - np.timedelta64(1, "D")
        k = np.searchsorted(td, day, "left")  # seances < t
        if k:
            last[i] = (day - td[k - 1]).astype(int)
        if k and td[k - 1] == y:
            lo = np.searchsorted(td, y - np.timedelta64(window, "D"), "left")
            r = robust_z(log_td[k - 1], log_td[lo:k - 1], FLOORS["load"], MIN_LOAD_HISTORY)
            lz[i] = r[0] if r is not None else np.nan
    out["load_z"] = lz
    out["days_since_session"] = last
    frame = pd.DataFrame(out)
    # pas de seance la veille : aucun ecart de charge (absence d'entrainement != anomalie)
    frame.loc[~frame.trained_yesterday & frame.load_z.isna(), "load_z"] = 0.0
    frame["log_acwr"] = np.log(np.clip(frame.acwr, 0.1, None))
    return frame


def build_features(window: int = WINDOW_DAYS, min_history: int = MIN_HISTORY) -> pd.DataFrame:
    """Une ligne par joueuse x jour de questionnaire ; ``complete`` = toutes les variables du modele."""
    wellness, sessions = load_soccermon()
    wellness = wellness[wellness[list(RECOVERY_VARS)].notna().any(axis=1)]
    pain = pd.read_csv(SOCCERMON / "injury_reports.csv", parse_dates=["date"])[["player_id", "date"]].drop_duplicates()
    pain["pain_report"] = True
    frames = []
    for pid, w in wellness.groupby("player_id"):
        f = _player_features(w, sessions[sessions.player_id == pid], window, min_history)
        f.insert(0, "player_id", pid)
        raw = w.sort_values("date")[list(RECOVERY_VARS) + ["readiness"]].reset_index(drop=True)
        frames.append(pd.concat([f, raw], axis=1))
    data = pd.concat(frames, ignore_index=True)
    data = data.merge(pain, on=["player_id", "date"], how="left")
    data["pain_report"] = data.pain_report.fillna(False).astype(bool)
    data["split"] = np.where(data.date.dt.year == 2020, "train", "test")
    data["complete"] = data[list(MODEL_FEATURES)].notna().all(axis=1)
    return data
