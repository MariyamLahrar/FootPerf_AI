"""Construit puis execute ml/notebooks/05_detection_fatigue.ipynb (nbformat + nbclient).

Usage (racine) : ml/.venv/Scripts/python.exe ml/notebooks/build_05_fatigue.py
Prerequis : ml.fatigue.evaluate puis ml.fatigue.figures deja executes.
"""
from __future__ import annotations

import os
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
OUT = HERE / "05_detection_fatigue.ipynb"
cells: list = []


def md(text: str) -> None:
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text: str) -> None:
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# FootPerf AI : ML 4, détection d'écarts inhabituels de fatigue et de récupération (phase 11)

Données : SoccerMon (CC BY 4.0, Midoglu et al. 2024), 50 joueuses, questionnaires quotidiens et sRPE 2020-2021,
préparés en phase 6. **Aucun label de fatigue anormale** : on compare des détecteurs d'anomalies sans vérité terrain.
Une anomalie statistique est un écart aux habitudes de la joueuse, **pas** un état de fatigue physiologique.
""")
code("""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from IPython.display import Image, display
ROOT = Path.cwd().resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.fatigue import features as F, detect as D
from ml.fatigue.evaluate import LABEL
REP = ROOT / "ml" / "reports" / "fatigue"
res = json.loads((REP / "fatigue_results.json").read_text(encoding="utf-8"))
pd.Series({k: v for k, v in res["meta"].items() if k not in ("variables", "configuration")})
""")
md("""
## 1. Variables

Écart robuste de chaque variable à la référence **individuelle passée** (médiane et MAD des 28 jours précédents,
au moins 7 réponses, plancher de 0,5 unité car la MAD est nulle dans 74 à 83 % des fenêtres 1-5).
Charge : sRPE de la veille face aux jours d'entraînement précédents (log), ACWR et monotonie jusqu'à la veille
(règles du backend). `readiness` et les déclarations de douleur ne sont **pas** des entrées : elles servent au contrôle.
""")
code("""
pd.DataFrame({"variable": res["meta"]["variables"],
              "description": [F.LABELS.get(v.replace("_z", "").replace("log_", ""), v) for v in res["meta"]["variables"]]})
""")
md("## 2. Comparaison des détecteurs (seuil = 5 % des scores 2020, test sur 2021)")
code("""
cols = ["seuil", "taux_alertes", "taux_joueuses_vues", "taux_joueuses_jamais_vues", "taux_par_joueuse_max",
        "stabilite_jaccard", "persistance_alerte_suivante", "readiness_z_moyen_alerte", "readiness_z_moyen_sans_alerte",
        "part_readiness_basse_alerte", "part_readiness_basse_sans_alerte", "douleur_2020_2021_alertes",
        "douleur_2020_2021_jours", "part_alertes_explicables_z2", "temps_s"]
pd.DataFrame(res["detecteurs"]).set_index("modele")[cols].T.round(3)
""")
code("display(Image(str(ROOT / 'docs/ml/figures/fatigue_comparaison.png')))")
code("display(Image(str(ROOT / 'docs/ml/figures/fatigue_accord.png')))\npd.DataFrame(res['accord']).round(3)")
code("display(Image(str(ROOT / 'docs/ml/figures/fatigue_facteurs.png')))")
md("## 3. Sensibilité aux paramètres")
code("""
display(Image(str(ROOT / 'docs/ml/figures/fatigue_sensibilite.png')))
pd.read_csv(REP / "sensitivity.csv").round(3)
""")
md("""
## 4. Détecteur retenu : norme des écarts individuels robustes

Stable (Jaccard 0,98), taux d'alertes comparable chez les joueuses jamais vues, alertes toujours explicables
par au moins un facteur |z| >= 2, contributions réparties entre récupération et charge, et aucun modèle appris sur les
échelles SoccerMon à transférer : seuls les seuils (sans unité) sont repris.
""")
code("""
display(Image(str(ROOT / 'docs/ml/figures/fatigue_exemple.png')))
json.loads((REP / "detector_config.json").read_text(encoding="utf-8"))
""")
md("""
## 5. Exemple de détection sur une journée réelle SoccerMon (joueuse anonymisée, jamais vue à l'apprentissage)

Échelles SoccerMon au sens non documenté : `scale="unknown"`, les écarts sont signalés sans interprétation de leur sens.
""")
code("""
data = F.build_features()
wellness, sessions = F.load_soccermon()
test = data[(data.split == "test") & data.complete]
unseen = test[~test.player_id.isin(set(data[data.split == "train"].player_id))]
pid = unseen.player_id.value_counts().index[0]
row = test[test.player_id == pid].assign(score=lambda d: np.sqrt((d[list(F.Z_FEATURES)] ** 2).sum(axis=1))).nlargest(1, "score").iloc[0]
w, s = wellness[wellness.player_id == pid], sessions[sessions.player_id == pid]
out = D.detect_fatigue_anomaly(
    [{"date": x.date, "rpe": x.rpe, "minutes": x.duration} for x in s.itertuples()],
    [{"entry_date": x.date, "sleep_hours": x.sleep_duration_h, "sleep_quality": x.sleep_quality, "fatigue": x.fatigue,
      "stress": x.stress, "mood": x.mood, "soreness": x.soreness} for x in w.itertuples()],
    row.date, scale="unknown")
print(out["status"], out["level"], "score", out["score"], "| readiness du jour (controle, non utilisee) z =", round(row.readiness_z, 2))
pd.DataFrame(out["factors"])[["variable", "value", "reference_median", "z", "contribution", "contributing", "explanation"]]
""")
md("## 6. Appel FootPerf (échelles documentées) et cas hors domaine")
code("""
from datetime import date, timedelta
today = date(2026, 12, 1)
hist_w, hist_s = [], []
for i in range(28, 0, -1):
    d = today - timedelta(days=i)
    hist_w.append({"entry_date": d, "sleep_hours": 8 + (0.5 if i % 3 == 0 else 0), "sleep_quality": 4,
                   "fatigue": 2 if i % 2 else 3, "stress": 2, "mood": 4, "soreness": 2, "motivation": 4})
    hist_s.append({"date": d, "rpe": 5 + i % 2, "minutes": 75})
jour = {"entry_date": today, "sleep_hours": 5.0, "sleep_quality": 2, "fatigue": 5, "stress": 2, "mood": 4, "soreness": 4}
out = D.detect_fatigue_anomaly(hist_s, hist_w + [jour], today)
print(out["status"], out["level"], "score", out["score"], "| score de bien-etre", out.get("wellness_score"))
for f in out["factors"]:
    if f["contributing"]:
        print(" -", f["explanation"])
print(out["disclaimer"])
""")
code("""
cas = {
    "pas de questionnaire ce jour": (hist_s, hist_w),
    "historique de 5 jours": (hist_s, hist_w[-5:] + [jour]),
    "echelle 0-10 (type SoccerMon)": (hist_s, [dict(w, fatigue=8, sleep_quality=7) for w in hist_w] + [dict(jour, fatigue=9)]),
    "aucune seance": ([], hist_w + [jour]),
}
for nom, (s_, w_) in cas.items():
    o = D.detect_fatigue_anomaly(s_, w_, today)
    print(f"{nom:32s} -> {o['status']:20s} {o['level']}  manquants={o['missing']}")
""")
md("Les historiques ci-dessus sont des **exemples d'appel** construits à la main, pas des données FootPerf. Intégration FastAPI / React en phase 12.")

nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
os.environ.setdefault("OMP_NUM_THREADS", "2")
NotebookClient(nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
nbformat.write(nb, OUT)
errors = sum(1 for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error")
print(f"{OUT.name} execute : {len(nb.cells)} cellules, {errors} erreur(s)")
