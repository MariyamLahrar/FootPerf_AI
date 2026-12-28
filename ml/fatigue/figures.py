"""Figures de la phase 11 (a partir des rapports de ml.fatigue.evaluate).

Usage : python -m ml.fatigue.figures
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.fatigue import detect
from ml.fatigue.evaluate import LABEL, MODELS, REPORTS
from ml.fatigue.features import LABELS, ROOT, Z_FEATURES, build_features

FIGURES = ROOT / "docs" / "ml" / "figures"
INK, GRID = "#334155", "#E2E8F0"
PALETTE = ["#2563EB", "#93C5FD", "#EA580C", "#059669", "#A855F7"]
FACTOR_COLORS = ["#1E3A8A", "#2563EB", "#60A5FA", "#0F766E", "#5EEAD4", "#F59E0B", "#94A3B8"]


def _style():
    plt.rcParams.update({"axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                         "axes.titlecolor": INK, "axes.titlesize": 10, "font.size": 8.5, "axes.spines.top": False,
                         "axes.spines.right": False})


def comparison(res: dict):
    det = pd.DataFrame(res["detecteurs"]).set_index("modele").loc[list(MODELS)]
    names = [LABEL[m] for m in MODELS]
    y = np.arange(len(MODELS))
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    ax = axes[0]
    ax.barh(y - 0.18, det.taux_joueuses_vues * 100, 0.34, color=PALETTE[0], label="joueuses vues en 2020")
    ax.barh(y + 0.18, det.taux_joueuses_jamais_vues * 100, 0.34, color=PALETTE[1], label="joueuses jamais vues")
    ax.axvline(5, color=INK, lw=0.8, ls="--")
    ax.set_title("Taux d'alertes en test 2021 (%)\nseuil = 5 % des scores 2020")
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="upper center", bbox_to_anchor=(0.45, -0.1))
    ax = axes[1]
    ax.barh(y, det.stabilite_jaccard, 0.55, color=PALETTE[0])
    ax.errorbar(det.stabilite_jaccard_min, y, fmt="|", color=INK, ms=10, label="minimum")
    for i, v in enumerate(det.stabilite_jaccard):
        ax.text(v + 0.01, i, f"{v:.2f}", va="center", color=INK)
    ax.set_xlim(0, 1.1); ax.set_title("Stabilite des alertes (Jaccard)\n80 % des joueuses, 5 reapprentissages")
    ax = axes[2]
    ax.barh(y, det.part_readiness_basse_alerte * 100, 0.55, color=PALETTE[3])
    ax.axvline(det.part_readiness_basse_sans_alerte.mean() * 100, color=INK, lw=0.8, ls="--")
    ax.text(det.part_readiness_basse_sans_alerte.mean() * 100 + 0.5, len(MODELS) - 0.45, "jours sans alerte", color=INK, fontsize=7)
    ax.set_title("Readiness tres basse (z <= -2) les jours d'alerte (%)\nvariable NON utilisee en entree")
    axes[0].set_yticks(y, names); axes[0].invert_yaxis()
    for ax in axes:
        ax.grid(axis="x", color=GRID, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "fatigue_comparaison.png", dpi=130); plt.close(fig)


def agreement(res: dict):
    names = list(MODELS)
    M = np.eye(len(names))
    for a in res["accord"]:
        i, j = names.index(a["a"]), names.index(a["b"])
        M[i, j] = M[j, i] = a["jaccard"]
    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    im = ax.imshow(M, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(names)):
        for j in range(len(names)):
            ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", color="white" if M[i, j] > 0.6 else INK, fontsize=8)
    labels = [LABEL[n] for n in names]
    ax.set_xticks(range(len(names)), labels, rotation=30, ha="right"); ax.set_yticks(range(len(names)), labels)
    ax.set_title("Accord des alertes entre detecteurs (Jaccard, test 2021)")
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout(); fig.savefig(FIGURES / "fatigue_accord.png", dpi=130); plt.close(fig)


def factors(res: dict):
    keys = list(Z_FEATURES)
    fig, ax = plt.subplots(figsize=(9, 3.4))
    for i, m in enumerate(MODELS):
        share = next(d for d in res["detecteurs"] if d["modele"] == m)["facteur_dominant"]
        left = 0
        for j, k in enumerate(keys):
            v = share.get(k, 0) * 100
            ax.barh(i, v, left=left, color=FACTOR_COLORS[j], edgecolor="white", lw=1, height=0.6,
                    label=LABELS[k.replace("_z", "")] if i == 0 else None)
            if v >= 8:
                ax.text(left + v / 2, i, f"{v:.0f}", ha="center", va="center", color="white", fontsize=7)
            left += v
    ax.set_yticks(range(len(MODELS)), [LABEL[m] for m in MODELS]); ax.invert_yaxis()
    ax.set_xlabel("% des alertes dont c'est le plus grand ecart |z|"); ax.set_xlim(0, 100)
    ax.set_title("Facteur dominant des alertes (test 2021)")
    ax.legend(frameon=False, ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    fig.tight_layout(); fig.savefig(FIGURES / "fatigue_facteurs.png", dpi=130); plt.close(fig)


def sensitivity():
    s = pd.read_csv(REPORTS / "sensitivity.csv")
    # un changement de taux cible donne des alertes emboitees (Jaccard borne par le rapport des taux) : tableau seulement
    s = s[s.parametre != "taux_cible"]
    s["cas"] = s.apply(lambda r: f"{LABEL[r.modele]} : {r.parametre} = {r.valeur}", axis=1)
    s = s.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    colors = [PALETTE[0] if m == "robust_z" else "#94A3B8" for m in s.modele]
    ax.barh(s.cas, s.jaccard_vs_defaut, color=colors, height=0.6)
    for i, (j, r) in enumerate(zip(s.jaccard_vs_defaut, s.taux_test)):
        ax.text(j + 0.01, i, f"{j:.2f}  (taux {r * 100:.1f} %)", va="center", color=INK, fontsize=7)
    ax.set_xlim(0, 1.25); ax.set_xlabel("Jaccard des alertes avec le reglage par defaut (test 2021)")
    ax.set_title("Sensibilite aux hyperparametres et a la fenetre (bleu : detecteur retenu)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    fig.tight_layout(); fig.savefig(FIGURES / "fatigue_sensibilite.png", dpi=130); plt.close(fig)


def example(data: pd.DataFrame) -> str:
    """Score d'une joueuse jamais vue en 2020 (anonymisee), test 2021 uniquement."""
    test = data[(data.split == "test") & data.complete]
    unseen = test[~test.player_id.isin(set(data[data.split == "train"].player_id))]
    pid = unseen.player_id.value_counts().index[0]
    p = test[test.player_id == pid].sort_values("date")
    score = np.sqrt((p[list(Z_FEATURES)] ** 2).sum(axis=1))
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.plot(p.date, score, color="#94A3B8", lw=1)
    for thr, name, c in ((detect.THRESHOLD_UNUSUAL, "ecart inhabituel (p95 2020)", PALETTE[2]),
                         (detect.THRESHOLD_MARKED, "ecart marque (p99 2020)", "#B91C1C")):
        ax.axhline(thr, color=c, lw=0.9, ls="--", label=name)
    hit = score >= detect.THRESHOLD_UNUSUAL
    ax.scatter(p.date[hit], score[hit], color=PALETTE[2], s=22, zorder=3)
    ax.set_ylabel("norme des ecarts individuels"); ax.grid(color=GRID, lw=0.6)
    ax.set_title(f"Exemple : joueuse anonymisee jamais vue a l'apprentissage, 2021 ({hit.sum()} jours au-dessus du seuil sur {len(p)})")
    ax.legend(frameon=False, fontsize=7, loc="upper right")
    fig.tight_layout(); fig.savefig(FIGURES / "fatigue_exemple.png", dpi=130); plt.close(fig)
    return pid


def main():
    _style()
    FIGURES.mkdir(parents=True, exist_ok=True)
    res = json.loads((REPORTS / "fatigue_results.json").read_text(encoding="utf-8"))
    comparison(res); agreement(res); factors(res); sensitivity()
    example(build_features())


if __name__ == "__main__":
    main()
