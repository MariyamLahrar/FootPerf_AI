"""Construit puis execute ml/notebooks/03_risque_blessure_exploratoire.ipynb (nbformat + nbclient).

Usage (racine) : ml/.venv/Scripts/python.exe ml/notebooks/build_03_injury_risk.py
Prerequis : ml.injury.tackle et ml.injury.soccermon_pain deja executes (resultats dans ml/reports/injury).
Le notebook recalcule la validation leave-one-player-out (sans les permutations, deja dans le JSON) et la
compare aux resultats sauvegardes. Il n'affiche que des agregats, aucune donnee medicale individuelle.
"""
from __future__ import annotations

import os
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
OUT = HERE / "03_risque_blessure_exploratoire.ipynb"
cells: list = []


def md(text: str) -> None:
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text: str) -> None:
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# FootPerf AI : ML 2, estimation exploratoire du risque de blessure (phase 9)

> **Sans valeur médicale.** Aucun diagnostic, aucune probabilité clinique, aucune recommandation de retour au jeu.

- **TACKLE** (11 joueurs professionnels, 23 séances, CC BY 4.0) : cible = début d'un épisode (joueur incapable de
  participer pleinement), horizon = séance suivante. Entrées connues après la séance t−1 seulement.
- **SoccerMon** (joueuses, douleurs auto-déclarées) : analyse descriptive séparée. Une douleur n'est pas une blessure
  diagnostiquée et les individus des deux datasets ne sont jamais fusionnés.
""")
code("""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from IPython.display import Image, display
ROOT = Path.cwd().resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.injury import tackle as T, vigilance as V
REPORTS = ROOT / "ml/reports/injury"; FIG = ROOT / "docs/ml/figures"
saved = json.loads((REPORTS / "tackle_results.json").read_text(encoding="utf-8"))
pd.set_option("display.float_format", lambda v: f"{v:.3f}")
""")
md("## 1. Base à risque et variables (TACKLE)")
code("""
df = T.build_dataset()
print(f"{len(df)} séances à risque, {int(df.target.sum())} débuts d'épisode, {df.player_id.nunique()} joueurs")
print("Variables :", T.FEATURES)
print(df[T.FEATURES].describe().T[["count", "mean", "50%", "min", "max"]])
print("\\nRépartition des positifs par pli (agrégée) :")
print(saved["lopo_plis"])
""")
md("""
Les mesures de la séance t (distance, ACWR fourni, capteur manquant) ne sont **pas** des entrées : selon le README, le label
peut traduire une participation incomplète à cette séance. Les séances d'un épisode déjà en cours sont retirées.
""")
md("## 2. L'ACWR : causalité inverse")
code("""
print(json.dumps(saved["acwr_autour_episodes"], indent=1))
display(Image(filename=str(FIG / "injury_tackle_acwr_episodes.png")))
""")
md("Avant un début d'épisode, l'ACWR reste entre 0,78 et 1,28 : les valeurs supérieures à 2 sont observées **pendant ou après** l'épisode (reprise).")
md("## 3. Validation leave-one-player-out (recalculée) et contrôle chronologique")
code("""
y = df.target.to_numpy()
rows = []
for name in T.models():
    score = T.lopo_scores(df, name)
    m = {**T.ranking_metrics(y, score), **T.threshold_metrics(y, score, 0.5)}
    rows.append({"modele": name, "pr_auc": m["pr_auc"], "roc_auc": m["roc_auc"], "precision": m["precision"],
                 "recall": m["recall"], "f1": m["f1"], "balanced_accuracy": m["balanced_accuracy"], **m["confusion"],
                 "pr_auc_sauvegardee": saved["lopo"][name]["pr_auc"]})
rule = saved["lopo"]["regle_acwr_prev>1.3"]
rows.append({"modele": "regle_acwr_prev>1.3", **{k: rule[k] for k in ("pr_auc", "roc_auc", "precision", "recall", "f1", "balanced_accuracy")},
             **rule["confusion"], "pr_auc_sauvegardee": rule["pr_auc"]})
table = pd.DataFrame(rows)
print(table.to_string(index=False))
assert np.allclose(table.pr_auc, table.pr_auc_sauvegardee), "recalcul different des resultats sauvegardes"
print(f"\\nPrévalence (PR-AUC du hasard) : {y.mean():.3f}")
print("\\nContrôle chronologique :", json.dumps(saved["chrono"]["effectifs"]))
print(pd.DataFrame({k: v for k, v in saved["chrono"].items() if k != "effectifs"}).T[["pr_auc", "roc_auc", "precision", "recall", "balanced_accuracy"]])
""")
code("""
print("Test de permutation des étiquettes (PR-AUC leave-one-player-out) :")
print(pd.DataFrame(saved["permutation"]).T)
print("\\nSensibilité sans les 3 séances de reprise :", saved["sensibilite_sans_reprise"])
display(Image(filename=str(FIG / "injury_tackle_pr_lopo.png")))
""")
md("""
**Conclusion TACKLE** : aucun modèle ne se distingue du hasard (p = 0,71 pour la régression logistique, p = 0,17 pour la
forêt). Avec 9 épisodes, aucune validation indépendante défendable n'est possible : aucun modèle prédictif n'est sauvegardé.
""")
md("## 4. SoccerMon : douleurs déclarées (descriptif)")
code("""
sm = json.loads((REPORTS / "soccermon_pain.json").read_text(encoding="utf-8"))
print({k: sm[k] for k in ("debuts_de_douleur", "joueuses", "jours_reference", "exclusion_jours")})
print(pd.DataFrame(sm["resultats"]).to_string(index=False))
display(Image(filename=str(FIG / "injury_soccermon_douleur.png")))
""")
md("Aucun intervalle de confiance n'exclut 0 : aucune association établie entre la charge ou la récupération de la veille et une douleur déclarée.")
md("## 5. Fonction FootPerf : indicateurs de vigilance (pas de prédiction)")
code("""
from datetime import date, timedelta
today = date(2026, 12, 20)
sessions = [{"date": today - timedelta(days=2 * i), "rpe": 4, "minutes": 80} for i in range(14)]
sessions += [{"date": today - timedelta(days=i), "rpe": 9, "minutes": 100} for i in range(4)]
wellness = [{"entry_date": today - timedelta(days=i), "sleep_hours": 8, "sleep_quality": 4, "fatigue": 2 + i % 2, "stress": 2,
             "mood": 4, "soreness": 2} for i in range(1, 12)]
wellness.append({"entry_date": today, "sleep_hours": 5.5, "sleep_quality": 2, "fatigue": 4, "stress": 3, "mood": 3, "soreness": 4})
print(json.dumps(V.assess_load_vigilance(sessions, wellness, today), indent=1, ensure_ascii=False))
print(V.assess_load_vigilance([], [], today)["status"])
""")
md("Les données ci-dessus sont un **exemple d'appel** construit à la main, pas des données FootPerf. Intégration FastAPI / React en phase 12.")

nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
os.environ.setdefault("OMP_NUM_THREADS", "2")
NotebookClient(nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
nbformat.write(nb, OUT)
errors = sum(1 for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error")
print(f"{OUT.name} execute : {len(nb.cells)} cellules, {errors} erreur(s)")
