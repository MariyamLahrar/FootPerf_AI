"""ML 2 (phase 9) : estimation EXPLORATOIRE du risque de blessure sur TACKLE.

Usage (racine) : ml/.venv/Scripts/python.exe -m ml.injury.tackle

Cible : debut d'un episode (label TACKLE = joueur incapable de participer pleinement a la seance ou au
lendemain) a la seance t. Horizon : la seance suivante (TACKLE ne fournit qu'un numero de seance 1-23,
pas de date). Entrees : uniquement des informations connues apres la seance t-1. Les mesures de la seance
t (distance, ACWR fourni, capteur manquant) sont exclues : elles peuvent etre une consequence de la
blessure (le joueur ne participe pas pleinement).

Evaluation : leave-one-player-out (un joueur entier, donc ses episodes, en test) et controle
chronologique (apprentissage seances <= 12, test seances >= 13). Test de permutation des etiquettes pour
situer la PR-AUC par rapport au hasard. Aucun reechantillonnage synthetique (pas de SMOTE).
Resultat SANS VALEUR MEDICALE.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json  # noqa: E402
import time  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.dummy import DummyClassifier  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (average_precision_score, balanced_accuracy_score, confusion_matrix, f1_score,  # noqa: E402
                             precision_recall_curve, precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed" / "tackle"
REPORTS = ROOT / "ml" / "reports" / "injury"
FIGURES = ROOT / "docs" / "ml" / "figures"
SEED = 42
WINDOW = 3  # seances precedentes pour les moyennes de charge
CHRONO_CUTOFF = 12  # apprentissage : seances <= 12 ; test : seances >= 13
N_PERMUTATIONS = 200
ACWR_RULE = 1.3  # borne haute de la zone habituelle (Gabbett 2016), regle de reference

FEATURES = [
    "acwr_prev",              # ACWR fourni par TACKLE a la seance t-1 (ratio, charge non precisee)
    "distance_prev3",         # distance totale moyenne des 3 seances precedentes (m)
    "high_speed_prev3",       # distance 13-18 km/h moyenne des 3 seances precedentes (m)
    "sprints_prev3",          # sprints > 21 km/h, moyenne des 3 seances precedentes (nb)
    "past_noncontact_injuries",  # antecedents declares au questionnaire initial (nb)
    "past_contact_injuries",
]


def build_dataset(sessions: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ligne par (joueur, seance t) a risque ; variables calculees sur les seances < t."""
    s = (pd.read_csv(DATA / "sessions.csv") if sessions is None else sessions.copy())
    s = s.sort_values(["player_id", "session_index"]).reset_index(drop=True)
    g = s.groupby("player_id", sort=False)
    out = s[["player_id", "session_index", "label", "injury_onset", "in_ongoing_episode",
             "past_noncontact_injuries", "past_contact_injuries"]].copy()
    out["acwr_prev"] = g.acwr.shift(1)
    for col, name in [("total_distance_m", "distance_prev3"), ("dist_running_high_m", "high_speed_prev3"), ("sprints", "sprints_prev3")]:
        out[name] = g[col].transform(lambda x: x.shift(1).rolling(WINDOW, min_periods=1).mean())
    out["n_prev_sessions"] = g.cumcount()
    out["target"] = out.injury_onset.astype(int)
    # A risque : pas deja dans un episode en cours, et au moins une seance anterieure observee.
    at_risk = ~out.in_ongoing_episode & (out.n_prev_sessions >= 1)
    return out[at_risk].reset_index(drop=True)


def models() -> dict[str, object]:
    prep = [("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]
    return {
        "dummy_prior": DummyClassifier(strategy="prior"),
        "logistic_alpha10": Pipeline(prep + [("model", LogisticRegression(alpha=10.0, class_weight="balanced", max_iter=2000))]),
        "random_forest_d3": Pipeline([("impute", SimpleImputer(strategy="median")),
                                      ("model", RandomForestClassifier(n_estimators=100, max_depth=3, min_samples_leaf=5,
                                                                       class_weight="balanced_subsample", n_jobs=1,
                                                                       random_state=SEED))]),
    }


def threshold_metrics(y: np.ndarray, score: np.ndarray, threshold: float) -> dict:
    pred = (score >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"threshold": threshold, "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)), "f1": float(f1_score(y, pred, zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
            "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}}


def ranking_metrics(y: np.ndarray, score: np.ndarray) -> dict:
    if y.sum() == 0 or y.sum() == len(y):
        return {"pr_auc": None, "roc_auc": None}
    return {"pr_auc": float(average_precision_score(y, score)), "roc_auc": float(roc_auc_score(y, score))}


def fold_summary(df: pd.DataFrame) -> dict:
    """Repartition agregee des positifs par pli (aucun compte d'episodes par joueur n'est publie)."""
    per_fold = df.groupby("player_id").target.sum()
    return {"plis": int(len(per_fold)), "lignes_par_pli_min": int(df.groupby("player_id").size().min()),
            "lignes_par_pli_max": int(df.groupby("player_id").size().max()),
            "plis_selon_nombre_de_positifs": {str(k): int(v) for k, v in per_fold.value_counts().sort_index().items()}}


def lopo_scores(df: pd.DataFrame, name: str, y: np.ndarray | None = None) -> np.ndarray:
    """Scores hors echantillon, un joueur entier par pli (les episodes ne sont jamais partages)."""
    y = df.target.to_numpy() if y is None else y
    scores = np.full(len(df), np.nan)
    for player in df.player_id.unique():
        test = (df.player_id == player).to_numpy()
        if y[~test].sum() == 0:
            scores[test] = 0.0
            continue
        model = models()[name]
        model.fit(df.loc[~test, FEATURES], y[~test])
        scores[test] = model.predict_proba(df.loc[test, FEATURES])[:, 1]
    return scores


def evaluate(df: pd.DataFrame) -> dict:
    y = df.target.to_numpy()
    res: dict = {"lopo": {}, "chrono": {}, "permutation": {}}
    oof = {}
    t0 = time.perf_counter()
    for name in models():
        oof[name] = lopo_scores(df, name)
        res["lopo"][name] = {**ranking_metrics(y, oof[name]), **threshold_metrics(y, oof[name], 0.5)}
    rule = df.acwr_prev.fillna(df.acwr_prev.median()).to_numpy()  # regle sans apprentissage
    oof["regle_acwr_prev>1.3"] = rule
    res["lopo"]["regle_acwr_prev>1.3"] = {**ranking_metrics(y, rule), **threshold_metrics(y, rule, ACWR_RULE)}
    res["lopo_duree_s"] = round(time.perf_counter() - t0, 2)
    res["lopo_plis"] = fold_summary(df)

    train, test = df[df.session_index <= CHRONO_CUTOFF], df[df.session_index > CHRONO_CUTOFF]
    res["chrono"]["effectifs"] = {"train_lignes": len(train), "train_positifs": int(train.target.sum()),
                                  "test_lignes": len(test), "test_positifs": int(test.target.sum())}
    for name, model in models().items():
        model.fit(train[FEATURES], train.target)
        score = model.predict_proba(test[FEATURES])[:, 1]
        res["chrono"][name] = {**ranking_metrics(test.target.to_numpy(), score), **threshold_metrics(test.target.to_numpy(), score, 0.5)}
    rule_t = test.acwr_prev.fillna(train.acwr_prev.median()).to_numpy()
    res["chrono"]["regle_acwr_prev>1.3"] = {**ranking_metrics(test.target.to_numpy(), rule_t),
                                            **threshold_metrics(test.target.to_numpy(), rule_t, ACWR_RULE)}

    rng = np.random.default_rng(SEED)
    for name in ("logistic_alpha10", "random_forest_d3"):
        observed = res["lopo"][name]["pr_auc"]
        null = []
        for _ in range(N_PERMUTATIONS if name.startswith("logistic") else N_PERMUTATIONS // 2):
            perm = rng.permutation(y)
            null.append(average_precision_score(perm, lopo_scores(df, name, perm)))
        null = np.array(null)
        res["permutation"][name] = {"n": len(null), "pr_auc_observee": observed, "pr_auc_nulle_mediane": float(np.median(null)),
                                    "pr_auc_nulle_p95": float(np.quantile(null, 0.95)),
                                    "p_value": float((1 + (null >= observed).sum()) / (1 + len(null)))}
    return res, oof


def sensitivity_without_return_phase(df: pd.DataFrame, episodes: pd.DataFrame, k: int = 3) -> dict:
    """Variante : retirer les k seances suivant la fin d'un episode (reprise, ACWR extremes)."""
    drop = np.zeros(len(df), dtype=bool)
    for ep in episodes.itertuples():
        drop |= ((df.player_id == ep.player_id) & (df.session_index > ep.last_session)
                 & (df.session_index <= ep.last_session + k)).to_numpy()
    sub = df[~drop].reset_index(drop=True)
    score = lopo_scores(sub, "logistic_alpha10")
    return {"seances_retirees": int(drop.sum()), "lignes": len(sub), "positifs": int(sub.target.sum()),
            "logistic_alpha10": ranking_metrics(sub.target.to_numpy(), score)}


def acwr_timeline(sessions: pd.DataFrame, episodes: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for ep in episodes.itertuples():
        p = sessions[sessions.player_id == ep.player_id].set_index("session_index")
        for rel in range(-4, 8):
            idx = ep.first_session + rel
            if idx in p.index:
                rows.append({"episode": ep.episode_id, "rel": rel, "acwr": float(p.loc[idx, "acwr"])})
    return pd.DataFrame(rows)


def figures(df: pd.DataFrame, oof: dict, timeline: pd.DataFrame, res: dict) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    ink, grid, blue, orange, gray = "#334155", "#E2E8F0", "#2563EB", "#EA580C", "#94A3B8"
    plt.rcParams.update({"axes.edgecolor": grid, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})

    agg = timeline.groupby("rel").acwr.agg(["median", "min", "max", "count"]).reset_index()
    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.axvspan(-0.5, 7.5, color="#FEF3C7", alpha=0.6, lw=0, label="pendant / après le début d'épisode")
    ax.fill_between(agg.rel, agg["min"], agg["max"], color=blue, alpha=0.15, lw=0, label="min – max (9 épisodes)")
    ax.plot(agg.rel, agg["median"], color=blue, lw=2, marker="o", ms=4, label="médiane")
    ax.axhline(1.3, color=orange, lw=1, ls="--", label="ACWR 1,3")
    ax.set(xlabel="Séance relative au début de l'épisode (0 = début)", ylabel="ACWR fourni par TACKLE",
           title="TACKLE : ACWR autour des épisodes (les valeurs > 2 surviennent après le début)")
    ax.legend(frameon=False, fontsize=8, loc="upper left"); ax.grid(color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "injury_tackle_acwr_episodes.png", dpi=130); plt.close(fig)

    y = df.target.to_numpy()
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    for name, color, label in [("logistic_alpha10", blue, "Régression logistique"), ("random_forest_d3", orange, "Random Forest (prof. 3)"),
                               ("regle_acwr_prev>1.3", gray, "Règle ACWR (t−1)")]:
        p, r, _ = precision_recall_curve(y, oof[name])
        ax.step(r, p, where="post", color=color, lw=1.8, label=f"{label} — PR-AUC {res['lopo'][name]['pr_auc']:.2f}")
    ax.axhline(y.mean(), color=ink, lw=1, ls=":", label=f"hasard (prévalence {y.mean():.3f})")
    ax.set(xlabel="Rappel", ylabel="Précision", xlim=(0, 1.02), ylim=(0, 1.02),
           title=f"Leave-one-player-out : {int(y.sum())} débuts d'épisode sur {len(y)} séances")
    ax.legend(frameon=False, fontsize=8); ax.grid(color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "injury_tackle_pr_lopo.png", dpi=130); plt.close(fig)


def main() -> None:
    t0 = time.perf_counter()
    REPORTS.mkdir(parents=True, exist_ok=True)
    sessions = pd.read_csv(DATA / "sessions.csv")
    episodes = pd.read_csv(DATA / "injury_episodes.csv")
    df = build_dataset(sessions)
    res, oof = evaluate(df)
    res["sensibilite_sans_reprise"] = sensitivity_without_return_phase(df, episodes)
    timeline = acwr_timeline(sessions, episodes)
    before = timeline[timeline.rel < 0].acwr
    after = timeline[timeline.rel >= 0].acwr
    res["acwr_autour_episodes"] = {"avant_debut_min": float(before.min()), "avant_debut_max": float(before.max()),
                                   "pendant_apres_max": float(after.max()), "valeurs_sup_2_avant_debut": int((before > 2).sum()),
                                   "valeurs_sup_2_pendant_apres": int((after > 2).sum())}
    res["donnees"] = {"lignes_a_risque": len(df), "positifs": int(df.target.sum()), "joueurs": int(df.player_id.nunique()),
                      "joueurs_avec_episode": int(df.loc[df.target == 1, "player_id"].nunique()), "variables": FEATURES,
                      "manquants": {c: round(float(df[c].isna().mean()), 3) for c in FEATURES}}
    figures(df, oof, timeline, res)
    res["genere_le"] = datetime.now().isoformat(timespec="seconds")
    res["duree_totale_s"] = round(time.perf_counter() - t0, 1)
    (REPORTS / "tackle_results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("donnees", "lopo", "chrono", "permutation", "sensibilite_sans_reprise", "acwr_autour_episodes")},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
