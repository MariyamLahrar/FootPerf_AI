"""Comparaison des methodes de clustering (phase 10). Usage : ml/.venv/Scripts/python.exe -m ml.profiling.evaluate

Grille : variante (full, footperf) x perimetre (global, DF, MD, FW) x algorithme (KMeans, Agglomerative
Ward, GaussianMixture) x k = 2..8. Metriques : silhouette, Davies-Bouldin, Calinski-Harabasz, taille du plus
petit cluster, stabilite (ARI moyen entre la partition de reference et des re-apprentissages sur 15
sous-echantillons de 80 %), et ARI avec le poste (perimetre global : les clusters ne font-ils que
retrouver le poste ?).

Regle de selection, fixee avant de lire les resultats : parmi les configurations admissibles (plus petit
cluster >= 5 % des joueurs, stabilite >= 0,60, k >= 3 pour qu'un profil apporte plus qu'une opposition
binaire), on retient le meilleur rang moyen sur silhouette, Davies-Bouldin, Calinski-Harabasz et
stabilite ; a egalite, le plus petit k. Le choix est ensuite verifie par l'interpretation footballistique.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json  # noqa: E402
import time  # noqa: E402
from datetime import datetime  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.cluster import AgglomerativeClustering, KMeans  # noqa: E402
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score,  # noqa: E402
                             silhouette_score)
from sklearn.mixture import GaussianMixture  # noqa: E402

from ml.profiling import features as F  # noqa: E402

REPORTS = F.ROOT / "ml" / "reports" / "profiling"
SEED = 42
K_RANGE = range(2, 9)
N_BOOT = 15
SUBSAMPLE = 0.8
MIN_SHARE = 0.05
MIN_STABILITY = 0.60
MIN_K = 3
SCOPES = ("global", *F.ROLES)
ALGORITHMS = ("kmeans", "agglomerative", "gmm")


def make_model(algorithm: str, k: int, seed: int = SEED):
    if algorithm == "kmeans":
        return KMeans(n_clusters=k, n_init=10, random_state=seed)
    if algorithm == "agglomerative":
        return AgglomerativeClustering(n_clusters=k, linkage="ward")
    return GaussianMixture(n_components=k, covariance_type="diag", n_init=3, random_state=seed)


def fit_labels(algorithm: str, k: int, X: np.ndarray, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """Etiquettes et centroides (moyenne des points du cluster, dans l'espace normalise)."""
    model = make_model(algorithm, k, seed)
    labels = model.fit_predict(X)
    centroids = np.vstack([X[labels == c].mean(axis=0) for c in range(k)])
    return labels, centroids


def nearest_centroid(X: np.ndarray, centroids: np.ndarray) -> np.ndarray:
    """Methode d'affectation explicite d'une nouvelle observation : centroide le plus proche (euclidien)."""
    d = ((X[:, None, :] - centroids[None, :, :]) ** 2).sum(axis=2)
    return d.argmin(axis=1)


def stability(algorithm: str, k: int, X: np.ndarray, reference: np.ndarray) -> float:
    rng = np.random.default_rng(SEED)
    scores = []
    for b in range(N_BOOT):
        idx = rng.choice(len(X), size=int(SUBSAMPLE * len(X)), replace=False)
        _, centroids = fit_labels(algorithm, k, X[idx], seed=SEED + b + 1)
        scores.append(adjusted_rand_score(reference, nearest_centroid(X, centroids)))
    return float(np.mean(scores))


def scope_frame(df: pd.DataFrame, scope: str) -> pd.DataFrame:
    return df if scope == "global" else df[df.role == scope].reset_index(drop=True)


def evaluate_grid(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant in F.FEATURE_SETS:
        for scope in SCOPES:
            part = scope_frame(df, scope)
            X = F.preprocessor(variant).fit_transform(part[F.feature_columns(variant)])
            for algorithm in ALGORITHMS:
                for k in K_RANGE:
                    t0 = time.perf_counter()
                    labels, _ = fit_labels(algorithm, k, X)
                    sizes = np.bincount(labels, minlength=k)
                    row = {"variant": variant, "scope": scope, "algorithm": algorithm, "k": k, "n": len(part),
                           "silhouette": silhouette_score(X, labels), "davies_bouldin": davies_bouldin_score(X, labels),
                           "calinski_harabasz": calinski_harabasz_score(X, labels),
                           "min_share": sizes.min() / len(part), "max_share": sizes.max() / len(part),
                           "stability_ari": stability(algorithm, k, X, labels),
                           "ari_role": adjusted_rand_score(part.role, labels) if scope == "global" else np.nan}
                    row["fit_s"] = round(time.perf_counter() - t0, 2)
                    rows.append(row)
                print(f"  {variant:8s} {scope:6s} {algorithm:13s} termine", flush=True)
    return pd.DataFrame(rows)


def select(grid: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (variant, scope), part in grid.groupby(["variant", "scope"]):
        ok = part[(part.min_share >= MIN_SHARE) & (part.stability_ari >= MIN_STABILITY) & (part.k >= MIN_K)].copy()
        if ok.empty:
            out.append({"variant": variant, "scope": scope, "admissible": 0})
            continue
        ranks = pd.concat([ok.silhouette.rank(ascending=False), ok.davies_bouldin.rank(), ok.calinski_harabasz.rank(ascending=False),
                           ok.stability_ari.rank(ascending=False)], axis=1).mean(axis=1)
        ok["rank_mean"] = ranks
        best = ok.sort_values(["rank_mean", "k"]).iloc[0]
        out.append({"variant": variant, "scope": scope, "admissible": len(ok), **best.drop(["variant", "scope"]).to_dict()})
    return pd.DataFrame(out)


def main() -> None:
    t0 = time.perf_counter()
    REPORTS.mkdir(parents=True, exist_ok=True)
    df = F.load_profiles()
    print(f"{len(df)} profils ; postes {df.role.value_counts().to_dict()}", flush=True)
    grid = evaluate_grid(df)
    grid.to_csv(REPORTS / "clustering_grid.csv", index=False)
    best = select(grid)
    best.to_csv(REPORTS / "clustering_best_by_scope.csv", index=False)
    meta = {"genere_le": datetime.now().isoformat(timespec="seconds"), "profils": len(df),
            "postes": df.role.value_counts().to_dict(), "regle": {"min_share": MIN_SHARE, "min_stability": MIN_STABILITY,
            "min_k": MIN_K, "classement": "rang moyen silhouette, Davies-Bouldin, Calinski-Harabasz, stabilite"},
            "bootstrap": {"n": N_BOOT, "sous_echantillon": SUBSAMPLE}, "duree_s": round(time.perf_counter() - t0, 1)}
    (REPORTS / "clustering_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    pd.set_option("display.width", 220)
    print(best.round(3).to_string(index=False))
    print(f"Termine en {meta['duree_s']} s")


if __name__ == "__main__":
    main()
