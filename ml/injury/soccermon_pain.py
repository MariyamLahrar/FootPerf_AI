"""Analyse complementaire EXPLORATOIRE (phase 9) : charge et recuperation avant une douleur declaree (SoccerMon).

Usage (racine) : ml/.venv/Scripts/python.exe -m ml.injury.soccermon_pain

Une douleur auto-declaree n'est PAS une blessure diagnostiquee ; aucun modele n'est entraine ici et les
individus SoccerMon ne sont jamais fusionnes avec ceux de TACKLE (populations, capteurs et definitions differents).

Plan : pour chaque debut d'episode de douleur (jour D), on compare les valeurs connues AVANT D
(ACWR et monotonie jusqu'a la veille, questionnaires de la veille en z-score individuel) a celles des
jours de reference du meme joueur (hors fenetre de +-14 jours autour de tout episode). La difference
intra-joueur est resumee par sa moyenne et un intervalle bootstrap par joueur (episodes regroupes).
Attention : le sens des echelles SoccerMon n'est pas documente (phase 6) ; les signes sont decrits, pas
interpretes cliniquement.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed" / "soccermon"
REPORTS = ROOT / "ml" / "reports" / "injury"
FIGURES = ROOT / "docs" / "ml" / "figures"
SEED = 42
EXCLUSION_DAYS = 14
N_BOOT = 2000
LOAD_VARS = ["acwr_prev", "monotony_prev7"]  # calcules jusqu'a la veille (phase 6)
WELLNESS_VARS = ["fatigue_z", "soreness_z", "sleep_quality_z", "stress_z", "readiness_z"]  # decales a la veille ici


def build(features: pd.DataFrame | None = None, episodes: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    f = pd.read_csv(DATA / "fatigue_features.csv") if features is None else features.copy()
    e = pd.read_csv(DATA / "injury_episodes.csv") if episodes is None else episodes.copy()
    f["date"] = pd.to_datetime(f["date"])
    e["start_date"], e["end_date"] = pd.to_datetime(e.start_date), pd.to_datetime(e.end_date)
    f = f.sort_values(["player_id", "date"]).reset_index(drop=True)
    g = f.groupby("player_id", sort=False)
    for v in WELLNESS_VARS:
        # valeur de la veille calendaire seulement (pas de report d'un jour plus ancien)
        prev = g[v].shift(1)
        gap = g["date"].diff().dt.days
        f[f"{v}_veille"] = prev.where(gap == 1)
    onset = f.merge(e[["player_id", "start_date", "episode_id"]], left_on=["player_id", "date"],
                    right_on=["player_id", "start_date"], how="inner")
    excluded = np.zeros(len(f), dtype=bool)
    for ep in e.itertuples():
        excluded |= ((f.player_id == ep.player_id) & (f.date >= ep.start_date - pd.Timedelta(days=EXCLUSION_DAYS))
                     & (f.date <= ep.end_date + pd.Timedelta(days=EXCLUSION_DAYS))).to_numpy()
    reference = f[~excluded & f.player_id.isin(e.player_id)]
    return onset, reference


def compare(onset: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    cols = LOAD_VARS + [f"{v}_veille" for v in WELLNESS_VARS]
    ref_cols = LOAD_VARS + [f"{v}_veille" for v in WELLNESS_VARS]
    ref_mean = reference.groupby("player_id")[ref_cols].mean()
    rows = []
    for c in cols:
        d = onset[["player_id", c]].dropna().join(ref_mean[c].rename("ref"), on="player_id").dropna()
        d["diff"] = d[c] - d["ref"]
        players = d.player_id.unique()
        boot = []
        for _ in range(N_BOOT):
            pick = rng.choice(players, size=len(players), replace=True)
            boot.append(pd.concat([d[d.player_id == p] for p in pick])["diff"].mean())
        lo, hi = np.quantile(boot, [0.025, 0.975]) if len(d) else (np.nan, np.nan)
        rows.append({"variable": c, "episodes": len(d), "joueuses": len(players),
                     "mediane_avant_douleur": float(d[c].median()) if len(d) else None,
                     "mediane_reference": float(reference[c].median()),
                     "difference_moyenne_intra": float(d["diff"].mean()) if len(d) else None,
                     "ic95_bas": float(lo), "ic95_haut": float(hi),
                     "ic_exclut_0": bool(len(d) and (lo > 0 or hi < 0))})
    return pd.DataFrame(rows)


def figure(table: pd.DataFrame) -> None:
    ink, grid, blue, gray = "#334155", "#E2E8F0", "#2563EB", "#94A3B8"
    plt.rcParams.update({"axes.edgecolor": grid, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
    t = table.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 4))
    y = np.arange(len(t))
    colors = [blue if x else gray for x in t.ic_exclut_0]
    ax.errorbar(t.difference_moyenne_intra, y, xerr=[t.difference_moyenne_intra - t.ic95_bas, t.ic95_haut - t.difference_moyenne_intra],
                fmt="none", ecolor=colors, lw=1.4)
    ax.scatter(t.difference_moyenne_intra, y, color=colors, s=36, zorder=3)
    ax.axvline(0, color=ink, lw=0.8)
    ax.set_yticks(y, [f"{v} (n={n})" for v, n in zip(t.variable, t.episodes)])
    ax.set(xlabel="Différence intra-joueuse : avant douleur − jours de référence (IC 95 % bootstrap)",
           title="SoccerMon : la veille d'une douleur déclarée (exploratoire)")
    ax.grid(axis="x", color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "injury_soccermon_douleur.png", dpi=130); plt.close(fig)


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    onset, reference = build()
    table = compare(onset, reference)
    table.to_csv(REPORTS / "soccermon_pain_association.csv", index=False)
    figure(table)
    out = {"genere_le": datetime.now().isoformat(timespec="seconds"), "debuts_de_douleur": int(len(onset)),
           "joueuses": int(onset.player_id.nunique()), "jours_reference": int(len(reference)),
           "exclusion_jours": EXCLUSION_DAYS, "resultats": table.to_dict("records"),
           "avertissement": "Douleurs auto-declarees, sans diagnostic ; association descriptive, pas de prediction."}
    (REPORTS / "soccermon_pain.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(table.round(3).to_string(index=False))
    print({k: out[k] for k in ("debuts_de_douleur", "joueuses", "jours_reference")})


if __name__ == "__main__":
    main()
