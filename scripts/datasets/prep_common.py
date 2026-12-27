"""Outils communs aux scripts de preparation des datasets publics (phase 6).

Principes appliques par tous les scripts prepare_*.py :
- les fichiers de data/raw/ sont lus en lecture seule, jamais modifies ;
- les sorties vont dans data/processed/<source>/ (ignore par Git) ;
- chaque correction est consignee dans preparation_report.json avec sa justification
  et le nombre de lignes concernees ;
- chaque variable produite est decrite (type, unite, description) dans dictionary.csv ;
- aucune donnee ni aucun label n'est invente ; aucune base PostgreSQL n'est utilisee ;
- les individus de datasets differents ne sont jamais fusionnes.

Executer avec l'environnement d'analyse : ml\\.venv\\Scripts\\python.exe
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

# Seuils de vitesse communs (km/h). Valeurs usuelles de la litterature et des fournisseurs GPS
# (bandes « high-speed running » 19,8 km/h et « sprint » 25,2 km/h) ; documentes, pas des normes.
HSR_KMH = 19.8
SPRINT_KMH = 25.2


@dataclass
class Report:
    """Journal de preparation d'une source : etapes, volumes avant / apres, justifications."""

    source: str
    licence: str
    steps: list[dict] = field(default_factory=list)
    outputs: dict[str, dict] = field(default_factory=dict)
    variables: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def step(self, name: str, rows_before: int | None, rows_after: int | None, justification: str, **details) -> None:
        self.steps.append({"etape": name, "lignes_avant": rows_before, "lignes_apres": rows_after,
                           "justification": justification, **{k: _jsonable(v) for k, v in details.items()}})

    def var(self, table: str, name: str, dtype: str, unit: str, description: str, role: str = "") -> None:
        self.variables.append({"table": table, "variable": name, "type": dtype, "unite": unit,
                               "description": description, "role_ml": role})

    def save_table(self, df: pd.DataFrame, name: str) -> Path:
        out_dir = PROCESSED / self.source
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{name}.csv"
        df.to_csv(path, index=False, encoding="utf-8")
        missing = {c: round(float(df[c].isna().mean() * 100), 2) for c in df.columns if df[c].isna().any()}
        self.outputs[name] = {"fichier": str(path.relative_to(ROOT)).replace("\\", "/"), "lignes": int(len(df)),
                              "colonnes": int(df.shape[1]), "manquants_pct": missing}
        return path

    def write(self) -> None:
        out_dir = PROCESSED / self.source
        out_dir.mkdir(parents=True, exist_ok=True)
        declared = {(v["table"], v["variable"]) for v in self.variables}
        for table, meta in self.outputs.items():  # chaque colonne produite doit etre decrite
            cols = pd.read_csv(ROOT / meta["fichier"], nrows=0).columns
            undocumented = [c for c in cols if (table, c) not in declared]
            if undocumented:
                raise SystemExit(f"{self.source}/{table} : variables non decrites dans le dictionnaire : {undocumented}")
        pd.DataFrame(self.variables).to_csv(out_dir / "dictionary.csv", index=False, encoding="utf-8")
        payload = {"source": self.source, "licence": self.licence, "genere_le": datetime.now().isoformat(timespec="seconds"),
                   "etapes": self.steps, "sorties": self.outputs, "notes": self.notes}
        (out_dir / "preparation_report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{self.source}] {len(self.steps)} etapes, sorties : " +
              ", ".join(f"{k} ({v['lignes']} x {v['colonnes']})" for k, v in self.outputs.items()))


def _jsonable(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def require(path: Path) -> Path:
    if not path.exists():
        sys.exit(f"Fichier brut absent : {path.relative_to(ROOT)} -> lancer scripts/datasets/download_open_datasets.py")
    return path


def iqr_bounds(series: pd.Series, k: float = 3.0) -> tuple[float, float]:
    """Bornes de Tukey larges (k = 3) : reperent les valeurs extremes sans exclure la variabilite normale."""
    q1, q3 = series.quantile([0.25, 0.75])
    return float(q1 - k * (q3 - q1)), float(q3 + k * (q3 - q1))
