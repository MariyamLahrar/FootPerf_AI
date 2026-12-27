"""Entrainement reproductible du modele de prediction de performance (phase 8, ML 1).

Usage (racine du projet) : ml/.venv/Scripts/python.exe -m ml.performance.train
Prerequis : scripts/datasets/prepare_all.py deja execute (phase 6) ; evenements bruts Wyscout dans
data/raw/wyscout/events.zip (aucun telechargement ici).

Protocole :
1. Variables decalees d'un match (features.py), separation temporelle de la phase 6 (01/04/2018).
2. Selection (modele + hyperparametres) par validation temporelle interne a l'apprentissage
   (3 plis a fenetre croissante, decoupes par date). Critere : MAE moyenne de validation.
3. Le choix est fige et ecrit AVANT toute evaluation sur le test final.
4. Re-apprentissage du modele retenu sur tout l'apprentissage, evaluation unique sur le test.
Toutes les transformations (imputation, normalisation, encodage) sont dans un Pipeline ajuste sur
les seules donnees d'apprentissage de chaque pli.
"""
from __future__ import annotations

import os

# Contrainte materielle : deux coeurs au plus, y compris pour OpenMP (HistGradientBoosting).
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("SKLEARN_OMP_WAIT_POLICY", "passive")

import json  # noqa: E402
import platform  # noqa: E402
import time  # noqa: E402
from datetime import datetime  # noqa: E402

import joblib  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import OneHotEncoder, StandardScaler  # noqa: E402

from ml.performance import features as F  # noqa: E402

ROOT = F.ROOT
MODELS_DIR = ROOT / "ml" / "models"
REPORTS = ROOT / "ml" / "reports" / "performance"
FIGURES = ROOT / "docs" / "ml" / "figures"
PREDICTIONS = F.PROCESSED / "performance_test_predictions.csv"  # non versionne (donnees joueur)
SEED = 42
N_JOBS = 2  # contrainte materielle : deux coeurs au plus
MODEL_VERSION = "performance-1.0.0"

BASELINES = {
    "baseline_moyenne_poste": None,  # seule baseline calculable dans FootPerf (pas d'historique PlayeRank)
    "baseline_derniere_note": "score_last",
    "baseline_moyenne_5": "score_mean_prev5",
    "baseline_moyenne_historique": "score_mean_all",
}


# --------------------------------------------------------------------------- pipelines
def preprocessor(feature_set: str, scale: bool, impute: bool) -> ColumnTransformer:
    spec = F.FEATURE_SETS[feature_set]
    numeric_steps = []
    if impute:
        numeric_steps.append(("impute", SimpleImputer(strategy="median", add_indicator=True)))
    if scale:
        numeric_steps.append(("scale", StandardScaler()))
    numeric = Pipeline(numeric_steps) if numeric_steps else "passthrough"
    categorical = Pipeline([("impute", SimpleImputer(strategy="constant", fill_value="inconnu")),
                            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False, min_frequency=20))])
    return ColumnTransformer([("num", numeric, spec["numeric"] + spec["boolean"]),
                              ("cat", categorical, spec["categorical"])], verbose_feature_names_out=False)


def candidates(feature_set: str) -> dict[str, Pipeline]:
    c: dict[str, Pipeline] = {}
    for alpha in (1.0, 10.0, 100.0, 1000.0):
        c[f"ridge_alpha{alpha:g}"] = Pipeline([("prep", preprocessor(feature_set, scale=True, impute=True)),
                                               ("model", Ridge(alpha=alpha))])
    for depth, leaf in ((10, 50), (16, 20)):
        c[f"rf_depth{depth}_leaf{leaf}"] = Pipeline([
            ("prep", preprocessor(feature_set, scale=False, impute=True)),
            ("model", RandomForestRegressor(n_estimators=150, max_depth=depth, min_samples_leaf=leaf, max_features=0.5,
                                            n_jobs=N_JOBS, random_state=SEED))])
    for name, params in {"hgb_lr0.05_leaf15": dict(learning_rate=0.05, max_leaf_nodes=15),
                         "hgb_lr0.05_leaf31": dict(learning_rate=0.05, max_leaf_nodes=31),
                         "hgb_lr0.05_leaf15_absolue": dict(learning_rate=0.05, max_leaf_nodes=15, loss="absolute_error")}.items():
        c[name] = Pipeline([("prep", preprocessor(feature_set, scale=False, impute=False)),
                            ("model", HistGradientBoostingRegressor(max_iter=300, min_samples_leaf=50, l2_regularization=1.0,
                                                                    early_stopping=False, random_state=SEED, **params))])
    return c


def family(name: str) -> str:
    return name.split("_")[0] if not name.startswith("baseline") else "baseline"


def to_json(obj: object) -> str:
    """JSON lisible ; les scalaires numpy sont convertis en types Python."""
    return json.dumps(obj, indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))


def metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    return {"mae": float(mean_absolute_error(y, p)), "rmse": float(np.sqrt(mean_squared_error(y, p))),
            "r2": float(r2_score(y, p)), "n": int(len(y))}


def baseline_predict(rule: str | None, frame: pd.DataFrame, train: pd.DataFrame) -> np.ndarray:
    """Regle naive ; moyenne d'apprentissage du poste si ``rule`` est None ou si l'historique manque."""
    fallback = frame["role"].map(train.groupby("role")[F.TARGET].mean()).fillna(train[F.TARGET].mean())
    if rule is None:
        return fallback.to_numpy()
    return frame[rule].fillna(fallback).to_numpy()


# --------------------------------------------------------------------------- etapes
def load() -> pd.DataFrame:
    df = F.build_dataset()
    df["split"] = F.temporal_split(df)
    base = pd.read_csv(F.PROCESSED / "performance_prediction_base.csv", usecols=["match_id", "player_id", "score_mean_prev5", "split"])
    check = df.merge(base, on=["match_id", "player_id"], suffixes=("", "_base"))
    assert len(df) == len(base) == len(check) == 41820, "la base doit compter 41 820 lignes (phase 6)"
    assert np.allclose(check.score_mean_prev5, check.score_mean_prev5_base, equal_nan=True), "decalage incoherent avec la phase 6"
    return df


def cross_validate(train: pd.DataFrame) -> pd.DataFrame:
    folds = F.internal_folds(train["date"])
    rows = []
    for k, (tr, va) in enumerate(folds):
        t_fit, t_val = train.iloc[tr], train.iloc[va]
        y = t_val[F.TARGET].to_numpy()
        info = dict(fold=k + 1, train_rows=len(tr), val_rows=len(va),
                    val_start=str(t_val.date.min().date()), val_end=str(t_val.date.max().date()))
        for name, col in BASELINES.items():
            for fs in F.FEATURE_SETS:
                rows.append({**info, "feature_set": fs, "model": name, **metrics(y, baseline_predict(col, t_val, t_fit)), "fit_s": 0.0})
        for fs in F.FEATURE_SETS:
            cols = F.feature_columns(fs)
            for name, pipe in candidates(fs).items():
                start = time.perf_counter()
                pipe.fit(t_fit[cols], t_fit[F.TARGET])
                fit_s = time.perf_counter() - start
                rows.append({**info, "feature_set": fs, "model": name, **metrics(y, pipe.predict(t_val[cols])), "fit_s": fit_s})
                print(f"  pli {k + 1} {fs:8s} {name:28s} MAE={rows[-1]['mae']:.5f} ({fit_s:.1f} s)", flush=True)
    return pd.DataFrame(rows)


def select(cv: pd.DataFrame) -> dict[str, dict]:
    summary = cv.groupby(["feature_set", "model"]).agg(mae=("mae", "mean"), mae_sd=("mae", "std"), rmse=("rmse", "mean"),
                                                         r2=("r2", "mean"), fit_s=("fit_s", "mean")).reset_index()
    chosen = {}
    for fs, part in summary.groupby("feature_set"):
        learned = part[~part.model.str.startswith("baseline")].sort_values("mae")
        base = part[part.model.str.startswith("baseline")].sort_values("mae").iloc[0]
        best = learned.iloc[0]
        chosen[fs] = {"model": best.model, "val_mae": float(best.mae), "val_rmse": float(best.rmse), "val_r2": float(best.r2),
                      "best_baseline": base.model, "baseline_val_mae": float(base.mae),
                      "beats_baseline_on_validation": bool(best.mae < base.mae)}
    return {"summary": summary, "chosen": chosen}


def feature_importance(pipe: Pipeline, frame: pd.DataFrame, y: np.ndarray, cols: list[str], n: int = 4000) -> pd.DataFrame:
    """Importance par permutation (variables d'origine) sur un echantillon du TEST, apres selection."""
    from sklearn.inspection import permutation_importance

    sample = frame.sample(min(n, len(frame)), random_state=SEED)
    res = permutation_importance(pipe, sample[cols], sample[F.TARGET], scoring="neg_mean_absolute_error",
                                 n_repeats=3, random_state=SEED, n_jobs=1)
    return pd.DataFrame({"variable": cols, "importance_mae": res.importances_mean, "sd": res.importances_std}).sort_values(
        "importance_mae", ascending=False)


def figures(test: pd.DataFrame, cv_summary: pd.DataFrame, test_table: pd.DataFrame, importances: dict[str, pd.DataFrame]) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    ink, grid = "#334155", "#E2E8F0"
    blue, orange, gray = "#2563EB", "#EA580C", "#94A3B8"
    plt.rcParams.update({"axes.edgecolor": grid, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    lim = (-0.06, 0.12)
    for ax, (fs, title) in zip(axes, [("full", "Variante complète"), ("footperf", "Variante compatible FootPerf")]):
        ax.hexbin(test[f"pred_{fs}"], test[F.TARGET], gridsize=45, cmap="Blues", mincnt=1, extent=(*lim, *lim), linewidths=0)
        ax.plot(lim, lim, color=orange, lw=1.5, label="prédiction parfaite")
        ax.set(xlim=lim, ylim=lim, xlabel="Note PlayeRank prédite", title=title)
        ax.grid(color=grid, lw=0.6)
    axes[0].set_ylabel("Note PlayeRank réelle (test)")
    axes[0].legend(frameon=False, loc="upper left")
    fig.tight_layout(); fig.savefig(FIGURES / "perf_reel_vs_predit.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4))
    bins = np.linspace(-0.08, 0.12, 81)
    ax.hist(test[F.TARGET] - test["pred_full"], bins=bins, color=blue, alpha=0.75, label="variante complète")
    ax.hist(test[F.TARGET] - test["pred_footperf"], bins=bins, histtype="step", color=orange, lw=1.6, label="variante FootPerf")
    ax.axvline(0, color=ink, lw=0.8)
    ax.set(xlabel="Erreur (réel − prédit)", ylabel="Observations du test", title="Distribution des erreurs (test)")
    ax.legend(frameon=False); ax.grid(axis="y", color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "perf_distribution_erreurs.png", dpi=130); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for ax, fs, title in [(axes[0], "full", "Variante complète"), (axes[1], "footperf", "Variante compatible FootPerf")]:
        part = cv_summary[cv_summary.feature_set == fs].copy()
        part["fam"] = part.model.map(family)
        learned = part[part.fam != "baseline"].sort_values("mae").groupby("fam").head(1)
        shown = part[part.model.isin(["baseline_moyenne_historique", "baseline_moyenne_poste"])]
        part = pd.concat([learned, shown]).sort_values("mae", ascending=False)
        colors = [gray if f == "baseline" else blue for f in part.fam]
        ax.barh(part.model, part.mae, xerr=part.mae_sd, color=colors, height=0.55, error_kw={"ecolor": ink, "lw": 0.8})
        for y, (v, sd) in enumerate(zip(part.mae, part.mae_sd)):
            ax.text(v + sd, y, f"  {v:.5f}", va="center", color=ink, fontsize=8)
        ax.set(xlabel="MAE moyenne de validation interne (3 plis temporels)", title=title,
               xlim=(0, part.mae.max() * 1.25))
        ax.grid(axis="x", color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "perf_comparaison_modeles.png", dpi=130); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, fs, title in [(axes[0], "full", "Variante complète"), (axes[1], "footperf", "Variante compatible FootPerf")]:
        imp = importances[fs].head(12).iloc[::-1]
        ax.barh(imp.variable, imp.importance_mae * 1e4, xerr=imp.sd * 1e4, color=blue, height=0.55, error_kw={"ecolor": ink, "lw": 0.8})
        ax.set(xlabel="Hausse de MAE si la variable est permutée (×10⁻⁴, test)", title=title)
        ax.grid(axis="x", color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "perf_importance_variables.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.8))
    roles = ["DF", "MD", "FW"]
    x = np.arange(len(roles))
    by_role = test_table.set_index(["variant", "role"])
    for i, (key, label, color) in enumerate([("baseline", "meilleure baseline", gray), ("footperf", "variante FootPerf", orange),
                                             ("full", "variante complète", blue)]):
        vals = [by_role.loc[(key, r), "mae"] for r in roles]
        ax.bar(x + (i - 1) * 0.26, vals, width=0.24, color=color, label=label)
    ax.set_xticks(x, ["Défenseurs", "Milieux", "Attaquants"])
    ax.set(ylabel="MAE (test)", title="Erreur absolue moyenne par poste (test)")
    ax.legend(frameon=False, fontsize=8); ax.grid(axis="y", color=grid, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "perf_erreur_par_poste.png", dpi=130); plt.close(fig)


def main() -> None:
    t0 = time.perf_counter()
    REPORTS.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    print("Construction des variables...", flush=True)
    df = load()
    train, test = df[df.split == "train"].reset_index(drop=True), df[df.split == "test"].reset_index(drop=True)
    print(f"  apprentissage {len(train)} / test {len(test)}", flush=True)

    print("Validation temporelle interne...", flush=True)
    cv = cross_validate(train)
    cv.to_csv(REPORTS / "cv_results.csv", index=False)
    sel = select(cv)
    sel["summary"].to_csv(REPORTS / "cv_summary.csv", index=False)
    folds = cv.drop_duplicates("fold")[["fold", "train_rows", "val_rows", "val_start", "val_end"]].to_dict("records")
    selection = {"fige_le": datetime.now().isoformat(timespec="seconds"), "critere": "MAE moyenne sur 3 plis temporels internes",
                 "plis": folds, "choix": sel["chosen"]}
    (REPORTS / "selection.json").write_text(to_json(selection), encoding="utf-8")
    print("Selection figee :", {k: v["model"] for k, v in sel["chosen"].items()}, flush=True)

    # ---- test final : modeles retenus (puis, pour information, les autres familles re-apprises)
    results, artifacts, importances = [], {}, {}
    test_role_rows = []
    y_test = test[F.TARGET].to_numpy()
    for name, col in BASELINES.items():
        results.append({"feature_set": "-", "model": name, "selected": False, **metrics(y_test, baseline_predict(col, test, train)),
                        "fit_s": 0.0, "predict_ms_per_1000": 0.0})
    best_baseline = sel["chosen"]["full"]["best_baseline"]
    test["pred_baseline"] = baseline_predict(BASELINES[best_baseline], test, train)
    for fs in F.FEATURE_SETS:
        cols = F.feature_columns(fs)
        summary = sel["summary"][(sel["summary"].feature_set == fs) & ~sel["summary"].model.str.startswith("baseline")].copy()
        summary["fam"] = summary.model.map(family)
        best_per_family = summary.sort_values("mae").groupby("fam").head(1).model.tolist()
        chosen = sel["chosen"][fs]["model"]
        for name in best_per_family:
            pipe = candidates(fs)[name]
            start = time.perf_counter(); pipe.fit(train[cols], train[F.TARGET]); fit_s = time.perf_counter() - start
            start = time.perf_counter(); pred = pipe.predict(test[cols]); pred_s = time.perf_counter() - start
            results.append({"feature_set": fs, "model": name, "selected": name == chosen, **metrics(y_test, pred),
                            "fit_s": round(fit_s, 2), "predict_ms_per_1000": round(1000 * pred_s * 1000 / len(test), 2)})
            print(f"  test {fs:8s} {name:28s} MAE={results[-1]['mae']:.5f} R2={results[-1]['r2']:.3f}", flush=True)
            if name == chosen:
                test[f"pred_{fs}"] = pred
                artifacts[fs] = (pipe, fit_s, pred_s)
    res = pd.DataFrame(results)
    res.to_csv(REPORTS / "test_results.csv", index=False)

    # ---- analyses d'erreur (test)
    test["abs_err_full"] = (test[F.TARGET] - test.pred_full).abs()
    for key, col in [("baseline", "pred_baseline"), ("full", "pred_full"), ("footperf", "pred_footperf")]:
        for role, part in test.groupby("role"):
            test_role_rows.append({"variant": key, "role": role, **metrics(part[F.TARGET].to_numpy(), part[col].to_numpy())})
    role_table = pd.DataFrame(test_role_rows)
    role_table.to_csv(REPORTS / "test_by_role.csv", index=False)
    seen = test.player_id.isin(train.player_id)
    history_bins = pd.cut(test.prev_matches, [0, 2, 4, 9, 19, 100], labels=["1-2", "3-4", "5-9", "10-19", "20+"])
    by_history = []
    for label, part in test.groupby(history_bins, observed=True):
        for key in ("baseline", "full", "footperf"):
            by_history.append({"prev_matches": str(label), "variant": key, **metrics(part[F.TARGET].to_numpy(), part[f"pred_{key}"].to_numpy())})
    pd.DataFrame(by_history).to_csv(REPORTS / "test_by_history.csv", index=False)
    unseen = {key: metrics(test.loc[~seen, F.TARGET].to_numpy(), test.loc[~seen, f"pred_{key}"].to_numpy())
              for key in ("baseline", "full", "footperf")}

    for fs, (pipe, _, _) in artifacts.items():
        importances[fs] = feature_importance(pipe, test, y_test, F.feature_columns(fs))
        importances[fs].to_csv(REPORTS / f"importance_{fs}.csv", index=False)
    figures(test, sel["summary"], role_table, importances)
    test[["match_id", "player_id", "date", "role", "prev_matches", F.TARGET, "pred_baseline", "pred_full", "pred_footperf"]].to_csv(
        PREDICTIONS, index=False)

    # ---- sauvegarde des modeles retenus + fiches
    versions = {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "numpy": np.__version__,
                "pandas": pd.__version__, "joblib": joblib.__version__}
    metrics_out = {"model_version": MODEL_VERSION, "genere_le": datetime.now().isoformat(timespec="seconds"),
                   "separation": {"coupure": "2018-04-01", "train": len(train), "test": len(test),
                                  "train_dates": [str(train.date.min()), str(train.date.max())],
                                  "test_dates": [str(test.date.min()), str(test.date.max())]},
                   "selection": sel["chosen"], "test": res.to_dict("records"),
                   "test_joueurs_inconnus": {"n": int((~seen).sum()), **unseen}, "versions": versions,
                   "duree_totale_s": round(time.perf_counter() - t0, 1)}
    for fs, (pipe, fit_s, pred_s) in artifacts.items():
        row = res[(res.feature_set == fs) & res.selected].iloc[0]
        spec = F.FEATURE_SETS[fs]
        card = {
            "model_version": MODEL_VERSION, "variant": fs, "estimator": sel["chosen"][fs]["model"],
            "target": {"name": F.TARGET, "description": "Note PlayeRank du match (Pappalardo et al., 2019). Ce n'est PAS l'IPG FootPerf.",
                       "scale": "score continu sans unite ; apprentissage : moyenne %.4f, ecart-type %.4f, min %.4f, max %.4f"
                                % (train[F.TARGET].mean(), train[F.TARGET].std(), train[F.TARGET].min(), train[F.TARGET].max())},
            "features_order": F.feature_columns(fs), "numeric": spec["numeric"], "boolean": spec["boolean"],
            "categorical": spec["categorical"], "roles_couverts": list(F.ROLES),
            "conditions_minimales": {"matchs_anterieurs": 1, "matchs_anterieurs_recommandes": 3,
                                     "postes": "DF, MD, FW (gardiens non couverts)"},
            "metrics_validation": {k: sel["chosen"][fs][k] for k in ("val_mae", "val_rmse", "val_r2")},
            "metrics_test": {k: row[k] for k in ("mae", "rmse", "r2", "n")},
            "best_baseline": best_baseline,
            "baseline_test_mae": float(res[res.model == best_baseline].mae.iloc[0]),
            "fit_seconds": round(fit_s, 2), "predict_ms_per_1000": round(1000 * pred_s * 1000 / len(test), 2),
            "train_medians": {c: float(train[c].median()) for c in spec["numeric"]},
            "versions": versions, "data": "Wyscout / PlayeRank, CC BY 4.0, citer Pappalardo et al., Scientific Data 6:236 (2019)",
        }
        joblib.dump({"pipeline": pipe, "card": card}, MODELS_DIR / f"performance_{fs}.joblib", compress=3)
        (REPORTS / f"model_card_{fs}.json").write_text(to_json(card), encoding="utf-8")
        metrics_out[f"fichier_modele_{fs}"] = f"ml/models/performance_{fs}.joblib"
    (REPORTS / "metrics.json").write_text(to_json(metrics_out), encoding="utf-8")
    print(f"Termine en {time.perf_counter() - t0:.0f} s", flush=True)


def redraw_figures() -> None:
    """Regenere les figures a partir des resultats sauvegardes (sans re-entrainement)."""
    test = pd.read_csv(PREDICTIONS)
    importances = {fs: pd.read_csv(REPORTS / f"importance_{fs}.csv") for fs in F.FEATURE_SETS}
    figures(test, pd.read_csv(REPORTS / "cv_summary.csv"), pd.read_csv(REPORTS / "test_by_role.csv"), importances)


if __name__ == "__main__":
    import sys

    redraw_figures() if "--figures-only" in sys.argv else main()
