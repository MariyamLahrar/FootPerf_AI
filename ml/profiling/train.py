"""Modele final de profilage (phase 10). Usage : ml/.venv/Scripts/python.exe -m ml.profiling.train

Modele retenu pour FootPerf : variante ``footperf`` (7 variables existant dans FootPerf), un KMeans k = 3 par
poste (DF, MD, FW), choisi par la regle de ml/profiling/evaluate.py. Les clusters sont ordonnes par volume
de passes moyen croissant (numerotation deterministe), puis nommes APRES analyse (PROFILE_NAMES) ; chaque nom
est protege par un controle de ses traits distinctifs (NAME_CHECKS) qui echoue si les clusters changent.
Affectation d'une nouvelle observation : centroide le plus proche dans l'espace normalise (KMeans.predict).
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json  # noqa: E402
import platform  # noqa: E402
from datetime import datetime  # noqa: E402

import joblib  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402

from ml.profiling import evaluate as E  # noqa: E402
from ml.profiling import features as F  # noqa: E402

MODELS_DIR = F.ROOT / "ml" / "models"
REPORTS = F.ROOT / "ml" / "reports" / "profiling"
FIGURES = F.ROOT / "docs" / "ml" / "figures"
SCORES = F.ROOT / "data" / "processed" / "wyscout" / "player_match_scores.csv"
SEED = 42
K = 3
VARIANT = "footperf"
MODEL_VERSION = "profiling-1.0.0"
ROLE_LABELS = {"DF": "Défenseurs", "MD": "Milieux", "FW": "Attaquants"}

# Noms attribues apres lecture des profils moyens (ml/reports/profiling/profiles.json) ; indices ordonnes
# par volume de passes croissant.
PROFILE_NAMES = {
    "DF": ["Défenseur sobre", "Latéral offensif", "Défenseur relanceur"],
    "MD": ["Milieu excentré percuteur", "Milieu de construction", "Milieu offensif décisif"],
    "FW": ["Avant-centre finisseur", "Attaquant de soutien", "Attaquant créateur"],
}
# Trait distinctif de chaque nom (variable, "max" ou "min" parmi les 3 clusters du poste).
NAME_CHECKS = {
    "DF": [("passes_p90", "min"), ("assists_p90", "max"), ("pass_accuracy", "max")],
    "MD": [("pass_accuracy", "min"), ("shots_p90", "min"), ("goals_p90", "max")],
    "FW": [("passes_p90", "min"), ("shots_p90", "min"), ("assists_p90", "max")],
}


def modal_positions(df: pd.DataFrame) -> pd.Series:
    """Role PlayeRank le plus frequent du joueur dans le championnat (postes representes, descriptif)."""
    s = pd.read_csv(SCORES, usecols=["player_id", "competition_id", "role_cluster"])
    return s.groupby(["player_id", "competition_id"]).role_cluster.agg(lambda x: x.mode().iloc[0]).rename("poste_modal")


def fit_role(part: pd.DataFrame, variant: str = VARIANT) -> dict:
    cols = F.feature_columns(variant)
    prep = F.preprocessor(variant).fit(part[cols])
    X = prep.transform(part[cols])
    km = KMeans(n_clusters=K, n_init=10, random_state=SEED).fit(X)
    order = np.argsort(km.cluster_centers_[:, cols.index("passes_p90")])  # numerotation deterministe
    km.cluster_centers_ = km.cluster_centers_[order]
    labels = km.predict(X)
    dist = np.linalg.norm(X - km.cluster_centers_[labels], axis=1)
    return {"preprocessor": prep, "kmeans": km, "labels": labels, "X": X, "distances": dist}


def check_names(role: str, means: pd.DataFrame) -> None:
    for idx, (var, how) in enumerate(NAME_CHECKS[role]):
        target = means[var].idxmax() if how == "max" else means[var].idxmin()
        if target != idx:
            raise AssertionError(f"{role} : le profil '{PROFILE_NAMES[role][idx]}' n'a plus le {how} de {var}")


def figures(df: pd.DataFrame, fits: dict, grid: pd.DataFrame, summary: dict) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    ink, grid_c = "#334155", "#E2E8F0"
    palette = ["#2563EB", "#EA580C", "#059669"]
    plt.rcParams.update({"axes.edgecolor": grid_c, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
                         "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
    cols = F.feature_columns(VARIANT)

    # 1. Metriques de clustering (variante FootPerf, par poste) selon k
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
    sub = grid[(grid.variant == VARIANT) & (grid.scope.isin(F.ROLES))]
    for ax, metric, title in [(axes[0], "silhouette", "Silhouette (↑)"), (axes[1], "davies_bouldin", "Davies-Bouldin (↓)"),
                              (axes[2], "stability_ari", "Stabilité : ARI bootstrap (↑)")]:
        for algo, color, ls in [("kmeans", palette[0], "-"), ("agglomerative", palette[1], "--"), ("gmm", palette[2], ":")]:
            m = sub[sub.algorithm == algo].groupby("k")[metric].mean()
            ax.plot(m.index, m.values, color=color, ls=ls, marker="o", ms=3.5, lw=1.6, label=algo)
        ax.axvline(K, color=ink, lw=0.8, alpha=0.5)
        ax.set(title=title, xlabel="k (moyenne des 3 postes)")
        ax.grid(color=grid_c, lw=0.6)
    axes[2].axhline(E.MIN_STABILITY, color=ink, lw=0.8, ls="--")
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Variante FootPerf : comparaison des méthodes (ligne verticale : k retenu)", fontsize=10)
    fig.tight_layout(); fig.savefig(FIGURES / "profiling_metriques.png", dpi=130); plt.close(fig)

    # 2. Projection PCA 2D par poste
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, role in zip(axes, F.ROLES):
        f = fits[role]
        pca = PCA(n_components=2, random_state=SEED).fit(f["X"])
        P, C = pca.transform(f["X"]), pca.transform(f["kmeans"].cluster_centers_)
        for c in range(K):
            m = f["labels"] == c
            ax.scatter(P[m, 0], P[m, 1], s=9, color=palette[c], alpha=0.55, lw=0, label=PROFILE_NAMES[role][c])
            ax.scatter(C[c, 0], C[c, 1], s=110, color=palette[c], edgecolor="white", lw=2, zorder=3)
        ev = pca.explained_variance_ratio_
        ax.set(title=f"{ROLE_LABELS[role]} (n = {len(f['labels'])})", xlabel=f"PC1 ({ev[0]:.0%})", ylabel=f"PC2 ({ev[1]:.0%})")
        ax.legend(frameon=False, fontsize=7, loc="best"); ax.grid(color=grid_c, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "profiling_pca.png", dpi=130); plt.close(fig)

    # 3. Radar des profils moyens (z-scores des variables du modele)
    angles = np.linspace(0, 2 * np.pi, len(cols), endpoint=False).tolist()
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), subplot_kw={"polar": True})
    for ax, role in zip(axes, F.ROLES):
        centers = fits[role]["kmeans"].cluster_centers_
        for c in range(K):
            vals = np.clip(centers[c], -2, 2).tolist()
            ax.plot(angles + angles[:1], vals + vals[:1], color=palette[c], lw=1.8, label=PROFILE_NAMES[role][c])
            ax.fill(angles + angles[:1], vals + vals[:1], color=palette[c], alpha=0.08)
        ax.set_xticks(angles, [F.LABELS[c] for c in cols], fontsize=7)
        ax.set_ylim(-2, 2); ax.set_yticks([-1, 0, 1], ["−1", "0", "+1"], fontsize=6)
        ax.set_title(ROLE_LABELS[role], pad=16)
        ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=1)
    fig.suptitle("Profils moyens (écart à la moyenne du poste, en écarts-types)", fontsize=10, y=0.99)
    fig.subplots_adjust(top=0.80, bottom=0.24, wspace=0.45)
    fig.savefig(FIGURES / "profiling_radar.png", dpi=130); plt.close(fig)

    # 4. Distribution des joueurs par profil et postes PlayeRank representes
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    for ax, role in zip(axes, F.ROLES):
        part = df[df.role == role]
        tab = pd.crosstab(part.profile, part.poste_modal)
        top = tab.sum().sort_values(ascending=False).index[:4]
        tab = pd.concat([tab[top], tab.drop(columns=top).sum(axis=1).rename("autres")], axis=1)
        left = np.zeros(K)
        names = PROFILE_NAMES[role]
        for j, col in enumerate(tab.columns):
            vals = np.array([tab.loc[c, col] if c in tab.index else 0 for c in range(K)])
            ax.barh(names, vals, left=left, color=["#1E3A8A", "#60A5FA", "#F59E0B", "#A855F7", "#94A3B8"][j], height=0.55,
                    label=col, edgecolor="white", lw=1)
            left += vals
        for y, total in enumerate(left):
            ax.text(total, y, f" {int(total)}", va="center", color=ink, fontsize=8)
        ax.set(title=ROLE_LABELS[role], xlabel="Joueurs (rôle PlayeRank le plus fréquent)", xlim=(0, left.max() * 1.15))
        ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3)
        ax.grid(axis="x", color=grid_c, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "profiling_distribution.png", dpi=130); plt.close(fig)

    # 5. Heatmap des moyennes normalisees (toutes variables, y compris descriptives hors modele)
    full = F.feature_columns("full")
    rows, labels = [], []
    for role in F.ROLES:
        part = df[df.role == role]
        z = (part[full] - part[full].mean()) / part[full].std()
        for c in range(K):
            rows.append(z[part.profile == c].mean().values)
            labels.append(f"{role} · {PROFILE_NAMES[role][c]} ({int((part.profile == c).sum())})")
    M = np.array(rows)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    im = ax.imshow(M, cmap="RdBu_r", vmin=-1.5, vmax=1.5, aspect="auto")
    ax.set_xticks(range(len(full)), [F.LABELS[c] + ("" if c in cols else " *") for c in full], rotation=40, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{M[i, j]:+.1f}", ha="center", va="center", fontsize=7, color="white" if abs(M[i, j]) > 0.9 else ink)
    for y in (2.5, 5.5):
        ax.axhline(y, color="white", lw=3)
    fig.colorbar(im, ax=ax, fraction=0.025, label="z-score dans le poste")
    ax.set_title("Moyennes normalisées par profil (* : variable descriptive, non utilisée par le modèle FootPerf)")
    fig.tight_layout(); fig.savefig(FIGURES / "profiling_heatmap.png", dpi=130); plt.close(fig)


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    df = F.load_profiles().join(modal_positions(F.load_profiles()), on=["player_id", "competition_id"])
    grid = pd.read_csv(REPORTS / "clustering_grid.csv")
    fits, models, summary, agreement = {}, {}, {"model_version": MODEL_VERSION, "variant": VARIANT, "k": K, "roles": {}}, {}
    df["profile"] = -1
    for role in F.ROLES:
        mask = (df.role == role).to_numpy()
        part = df[mask].reset_index(drop=True)
        f = fit_role(part)
        fits[role] = f
        df.loc[mask, "profile"] = f["labels"]
        means = part.groupby(f["labels"])[F.feature_columns("full")].mean()
        check_names(role, means)
        thresholds = {"p95": float(np.quantile(f["distances"], 0.95)), "p99": float(np.quantile(f["distances"], 0.99))}
        models[role] = {"preprocessor": f["preprocessor"], "kmeans": f["kmeans"], "names": PROFILE_NAMES[role],
                        "distance_thresholds": thresholds, "train_distances": np.sort(f["distances"])}
        # Accord avec la variante complete (memes joueurs, 13 variables) : ce que perd la variante FootPerf
        full_fit = fit_role(part, "full")
        agreement[role] = float(adjusted_rand_score(f["labels"], full_fit["labels"]))
        row = grid[(grid.variant == VARIANT) & (grid.scope == role) & (grid.algorithm == "kmeans") & (grid.k == K)].iloc[0]
        summary["roles"][role] = {
            "n": int(len(part)), "silhouette": float(row.silhouette), "davies_bouldin": float(row.davies_bouldin),
            "calinski_harabasz": float(row.calinski_harabasz), "stability_ari": float(row.stability_ari),
            "ari_avec_variante_complete": agreement[role], "distance_thresholds": thresholds,
            "profils": [{"index": c, "nom": PROFILE_NAMES[role][c], "effectif": int((f["labels"] == c).sum()),
                         "moyennes": {k: round(float(v), 3) for k, v in means.loc[c].items()},
                         "z_centroide": {k: round(float(v), 2) for k, v in zip(F.feature_columns(VARIANT), f["kmeans"].cluster_centers_[c])},
                         "postes_playerank": {k: int(v) for k, v in part[f["labels"] == c].poste_modal.value_counts().head(4).items()}}
                        for c in range(K)]}
    versions = {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "numpy": np.__version__,
                "pandas": pd.__version__, "joblib": joblib.__version__}
    card = {"model_version": MODEL_VERSION, "variant": VARIANT, "features_order": F.feature_columns(VARIANT),
            "rates": F.FEATURE_SETS[VARIANT][0], "percents": F.FEATURE_SETS[VARIANT][1], "roles": list(F.ROLES), "k": K,
            "assignment": "centroide le plus proche (euclidien) dans l'espace normalise du poste (KMeans.predict)",
            "atypical_rule": "distance > p99 des distances d'apprentissage du poste : profil atypique ; > p95 : avertissement",
            "min_minutes": F.MIN_MINUTES, "min_matches": F.MIN_MATCHES, "names": PROFILE_NAMES, "versions": versions,
            "data": "Wyscout / PlayeRank 2017/18, CC BY 4.0 (Pappalardo et al., 2019)", "genere_le": datetime.now().isoformat(timespec="seconds")}
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"models": models, "card": card}, MODELS_DIR / "profiling_footperf.joblib", compress=3)
    summary["card"] = card
    (REPORTS / "profiles.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    (REPORTS / "model_card_profiling.json").write_text(json.dumps(card, indent=1, ensure_ascii=False), encoding="utf-8")
    figures(df, fits, grid, summary)
    for role in F.ROLES:
        r = summary["roles"][role]
        print(role, {p["nom"]: p["effectif"] for p in r["profils"]}, "ARI complet/FootPerf", round(r["ari_avec_variante_complete"], 3))


if __name__ == "__main__":
    main()
