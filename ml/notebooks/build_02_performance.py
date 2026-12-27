"""Construit puis execute ml/notebooks/02_prediction_performance.ipynb (nbformat + nbclient).

Usage (racine) : ml/.venv/Scripts/python.exe ml/notebooks/build_02_performance.py
Prerequis : ml/.venv/Scripts/python.exe -m ml.performance.train deja execute.
Le notebook recharge les modeles sauvegardes, recalcule les metriques du test et les compare a
ml/reports/performance/metrics.json. Il n'affiche que des agregats et une observation d'exemple.
"""
from __future__ import annotations

import os
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "02_prediction_performance.ipynb"
cells: list = []


def md(text: str) -> None:
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text: str) -> None:
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# FootPerf AI : ML 1, prédiction de la note de performance du prochain match (phase 8)

Cible : note **PlayeRank** du match (Pappalardo et al., 2019), qui n'est pas l'IPG FootPerf.
Données : Wyscout, 5 championnats 2017/18 (CC BY 4.0). Le modèle est entraîné par
`ml/performance/train.py` ; ce notebook recharge les modèles sauvegardés et vérifie les résultats.

Deux variantes :
- **complète** : toutes les variables historiques, dont l'historique de notes PlayeRank ;
- **compatible FootPerf** : uniquement les variables qui existent dans FootPerf (statistiques de match saisies,
  joueur, calendrier). C'est la seule variante utilisable en production, car FootPerf ne calcule pas de note PlayeRank.
""")
code("""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from IPython.display import Image, display
ROOT = Path.cwd().resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.performance import features as F, predict as P
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
REPORTS = ROOT / "ml/reports/performance"; FIG = ROOT / "docs/ml/figures"
metrics = json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))
selection = json.loads((REPORTS / "selection.json").read_text(encoding="utf-8"))
pd.set_option("display.float_format", lambda v: f"{v:.5f}")
""")
md("## 1. Données et séparation temporelle")
code("""
df = F.build_dataset()
df["split"] = F.temporal_split(df)
print(df.groupby("split").agg(lignes=("match_id", "size"), joueurs=("player_id", "nunique"), debut=("date", "min"), fin=("date", "max")))
print("\\nCible (apprentissage) :")
print(df.loc[df.split == "train", F.TARGET].describe())
print("\\nValeurs manquantes des entrées (part) :")
print(df[F.feature_columns("full")].isna().mean().loc[lambda s: s > 0].round(3))
""")
md("""
Toutes les entrées sont décalées d'un match : elles ne dépendent que des matchs **antérieurs** du joueur
ou d'informations connues avant le coup d'envoi. Les statistiques du match cible ne sont jamais utilisées
(test `test_target_match_statistics_never_enter_its_features`).
""")
md("## 2. Sélection sur validation temporelle interne (apprentissage seulement)")
code("""
print(pd.DataFrame(selection["plis"]))
cv = pd.read_csv(REPORTS / "cv_summary.csv")
for fs in ("full", "footperf"):
    print(f"\\n--- variante {fs}")
    print(cv[cv.feature_set == fs].sort_values("mae")[["model", "mae", "mae_sd", "rmse", "r2", "fit_s"]].to_string(index=False))
print("\\nChoix figés avant le test :", json.dumps(selection["choix"], indent=1, ensure_ascii=False))
""")
display_figure = 'display(Image(filename=str(FIG / "{name}")))'
code(display_figure.format(name="perf_comparaison_modeles.png"))
md("## 3. Test final (évalué une seule fois, après sélection)")
code("""
test = df[df.split == "test"].reset_index(drop=True)
rows = []
for variant in ("full", "footperf"):
    model = P.load_model(variant)
    pred = P.predict_frame(model, test)
    test[f"pred_{variant}"] = pred
    y = test[F.TARGET]
    rows.append({"variante": variant, "modele": model["card"]["estimator"], "MAE": mean_absolute_error(y, pred),
                 "RMSE": float(np.sqrt(mean_squared_error(y, pred))), "R2": r2_score(y, pred),
                 "MAE rapportee": model["card"]["metrics_test"]["mae"]})
check = pd.DataFrame(rows)
print(check.to_string(index=False))
assert np.allclose(check["MAE"], check["MAE rapportee"]), "les metriques recalculees doivent egaler metrics.json"
print("\\nTous les modèles évalués sur le test (les non retenus pour information) :")
print(pd.read_csv(REPORTS / "test_results.csv").to_string(index=False))
""")
code(display_figure.format(name="perf_reel_vs_predit.png"))
code(display_figure.format(name="perf_distribution_erreurs.png"))
md("## 4. Erreurs par poste, par historique et pour les joueurs inconnus")
code("""
print(pd.read_csv(REPORTS / "test_by_role.csv").pivot(index="role", columns="variant", values="mae"))
print("\\nMAE selon le nombre de matchs antérieurs :")
print(pd.read_csv(REPORTS / "test_by_history.csv").pivot(index="prev_matches", columns="variant", values="mae"))
print("\\nJoueurs absents de l'apprentissage :", json.dumps(metrics["test_joueurs_inconnus"], indent=1))
""")
code(display_figure.format(name="perf_erreur_par_poste.png"))
md("## 5. Importance des variables (permutation, sur le test)")
code("""
for fs in ("full", "footperf"):
    print(f"--- {fs}"); print(pd.read_csv(REPORTS / f"importance_{fs}.csv").head(10).to_string(index=False))
""")
code(display_figure.format(name="perf_importance_variables.png"))
md("## 6. Exemple de prédiction sur une observation de test")
code("""
row = test[(test.prev_matches >= 10) & (test.role == "MD")].sort_values(["date", "match_id", "player_id"]).iloc[0]
cols = F.feature_columns("footperf")
print("Match", int(row.match_id), "du", row.date.date(), "- joueur", int(row.player_id), "- poste", row.role)
print(row[cols].to_string())
print(f"\\nNote réelle {row[F.TARGET]:.4f} | variante complète {row.pred_full:.4f} | variante FootPerf {row.pred_footperf:.4f}")
""")
md("## 7. Fonction opérationnelle FootPerf (`predict_next_match`)")
code("""
from datetime import datetime, timedelta
model = P.load_model("footperf")
history = [{"date": datetime(2026, 11, 1) + timedelta(days=7 * i), "minutes": 90, "is_starter": True, "goals": 0, "assists": 1 if i == 3 else 0,
            "yellow_cards": 0, "red_cards": 0, "passes_attempted": 48, "passes_completed": 41, "shots": 1, "dribbles_attempted": 2, "fouls": 1}
           for i in range(5)]
player = {"position": "CM", "birth_date": "1998-05-10", "height_cm": 178, "weight_kg": 72}
upcoming = {"date": datetime(2026, 12, 8), "is_home": True, "team_form_prev5": 1.8}
print(json.dumps(P.predict_next_match(model, player, history, upcoming), indent=1, ensure_ascii=False, default=str))
print(P.predict_next_match(model, {"position": "GK"}, history, upcoming)["status"])
print(P.predict_next_match(model, player, [], upcoming)["status"])
""")
md("""
L'historique ci-dessus est un **exemple d'appel** construit à la main pour illustrer l'interface : ce n'est pas une
donnée FootPerf. L'intégration à FastAPI et React est prévue en phase 12.
""")

nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
os.environ.setdefault("OMP_NUM_THREADS", "2")
NotebookClient(nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
nbformat.write(nb, OUT)
errors = sum(1 for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error")
print(f"{OUT.name} execute : {len(nb.cells)} cellules, {errors} erreur(s)")
