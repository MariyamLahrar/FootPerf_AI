"""Construit puis execute ml/notebooks/04_profilage_joueurs.ipynb (nbformat + nbclient).

Usage (racine) : ml/.venv/Scripts/python.exe ml/notebooks/build_04_profiling.py
Prerequis : ml.profiling.evaluate puis ml.profiling.train deja executes.
"""
from __future__ import annotations

import os
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
OUT = HERE / "04_profilage_joueurs.ipynb"
cells: list = []


def md(text: str) -> None:
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text: str) -> None:
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# FootPerf AI : ML 3, profilage non supervisé des joueurs (phase 10)

Données : 1 487 profils Wyscout 2017/18 (joueur × championnat, au moins 900 minutes et 10 matchs, CC BY 4.0), préparés
en phase 6. Taux par 90 minutes, sans gardiens. Un profil décrit un **style statistique**, pas un niveau de talent.
""")
code("""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from IPython.display import Image, display
ROOT = Path.cwd().resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.profiling import features as F, assign as A, train as T
REPORTS = ROOT / "ml/reports/profiling"; FIG = ROOT / "docs/ml/figures"
pd.set_option("display.float_format", lambda v: f"{v:.3f}"); pd.set_option("display.width", 200)
df = F.load_profiles()
print(len(df), "profils ;", df.role.value_counts().to_dict())
print("Variante complète :", F.feature_columns("full"))
print("Variante FootPerf :", F.feature_columns("footperf"))
""")
md("## 1. Comparaison des méthodes (k = 2 à 8, global et par poste)")
code("""
grid = pd.read_csv(REPORTS / "clustering_grid.csv")
best = pd.read_csv(REPORTS / "clustering_best_by_scope.csv")
print(best[["variant", "scope", "admissible", "algorithm", "k", "silhouette", "davies_bouldin", "calinski_harabasz",
            "min_share", "stability_ari", "ari_role"]].to_string(index=False))
print("\\nStabilité moyenne par algorithme (toutes configurations) :")
print(grid.groupby("algorithm")[["silhouette", "stability_ari"]].mean())
""")
code('display(Image(filename=str(FIG / "profiling_metriques.png")))')
md("""
- Silhouettes faibles (0,15 à 0,29) : les styles forment un continuum, les clusters sont des régions d'un nuage, pas des
  groupes séparés.
- KMeans est nettement plus stable que l'agglomératif (Ward) et que le mélange gaussien.
- Le clustering global retrouve en partie le poste (ARI ≈ 0,30) : le clustering **par poste** est retenu pour FootPerf,
  qui connaît le poste du joueur.
""")
md("## 2. Profils retenus (variante FootPerf, KMeans k = 3 par poste)")
code("""
prof = json.loads((REPORTS / "profiles.json").read_text(encoding="utf-8"))
for role, r in prof["roles"].items():
    print(f"=== {role} : silhouette {r['silhouette']:.3f}, DB {r['davies_bouldin']:.2f}, CH {r['calinski_harabasz']:.0f}, "
          f"stabilité {r['stability_ari']:.3f}, ARI avec variante complète {r['ari_avec_variante_complete']:.2f}")
    table = pd.DataFrame({p["nom"]: {**p["moyennes"], "effectif": p["effectif"]} for p in r["profils"]})
    print(table.round(2).to_string())
    print({p["nom"]: p["postes_playerank"] for p in r["profils"]})
""")
code('display(Image(filename=str(FIG / "profiling_heatmap.png")))')
code('display(Image(filename=str(FIG / "profiling_radar.png")))')
code('display(Image(filename=str(FIG / "profiling_pca.png")))')
code('display(Image(filename=str(FIG / "profiling_distribution.png")))')
md("## 3. Attribution d'un profil (fonction FootPerf `assign_profile`)")
code("""
model = A.load_model()
row = df[df.role == "MD"].sort_values(["competition_id", "player_id"]).iloc[10]
n = int(row.matches)
record = {"minutes": row.minutes / n, "goals": row.goals / n, "assists": row.assists / n, "shots": row.shots / n,
          "passes_attempted": row.passes / n, "passes_completed": row.passes_accurate / n,
          "dribbles_attempted": row.take_ons / n, "fouls": row.fouls / n}
print(f"Profil Wyscout de test : milieu, {int(row.minutes)} min, {n} matchs")
print(json.dumps(A.assign_profile(model, "CM", [record] * n), indent=1, ensure_ascii=False))
""")
code("""
history = [{"minutes": 90, "goals": 1 if i % 4 == 0 else 0, "assists": 0, "shots": 3, "passes_attempted": 18,
            "passes_completed": 13, "dribbles_attempted": 1, "fouls": 2} for i in range(12)]
for position, h in [("ST", history), ("GK", history), ("CM", history[:5]), ("", history)]:
    out = A.assign_profile(model, position, h)
    print(f"{position or '(vide)':6s} -> {out['status']:22s} {out['profile']}")
""")
md("L'historique ci-dessus est un **exemple d'appel** construit à la main, pas une donnée FootPerf. Intégration FastAPI / React en phase 12.")

nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
os.environ.setdefault("OMP_NUM_THREADS", "2")
NotebookClient(nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
nbformat.write(nb, OUT)
errors = sum(1 for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error")
print(f"{OUT.name} execute : {len(nb.cells)} cellules, {errors} erreur(s)")
