"""Genere docs/datasets/dictionnaire-variables.md a partir des dictionary.csv et preparation_report.json.

Usage (racine du projet) : ml/.venv/Scripts/python.exe scripts/datasets/build_dictionary_doc.py
Les fichiers de data/processed/ ne sont pas versionnes : ce document en est la trace versionnee.
"""
from __future__ import annotations

import json

import pandas as pd

from prep_common import PROCESSED, ROOT

SOURCES = ["statsbomb", "wyscout", "skillcorner", "metrica", "soccermon", "tackle"]


def cell(v) -> str:
    return "" if pd.isna(v) else str(v).replace("|", "/")


def main() -> None:
    lines = ["# Dictionnaire des variables préparées", "",
             "Document **généré** par `scripts/datasets/build_dictionary_doc.py` à partir des fichiers",
             "`data/processed/<source>/dictionary.csv` (non versionnés). Ne pas modifier à la main : relancer le script.",
             "", "Rôles : `cle` identifiant ; `cible` variable à prédire ; `variable ML` entrée candidate (connue avant",
             "l'événement prédit) ; `fuite` information du match cible, interdite en entrée ; `qualite` indicateur de",
             "contrôle ; `reference` table de normes ; `contexte`, `groupe`, `exposition` descriptifs.", ""]
    total = 0
    for src in SOURCES:
        d = pd.read_csv(PROCESSED / src / "dictionary.csv")
        rep = json.loads((PROCESSED / src / "preparation_report.json").read_text(encoding="utf-8"))
        lines += [f"## {src}", "", f"Licence : {rep['licence']}", ""]
        for table, g in d.groupby("table", sort=False):
            out = rep["sorties"].get(table, {})
            miss = out.get("manquants_pct", {})
            lines += [f"### `{table}` — {out.get('lignes', '?')} lignes × {out.get('colonnes', '?')} colonnes", "",
                      "| Variable | Type | Unité | Description | Rôle | Manquants % |", "|---|---|---|---|---|---|"]
            for r in g.itertuples():
                lines.append(f"| `{r.variable}` | {cell(r.type)} | {cell(r.unite)} | {cell(r.description)} | "
                             f"{cell(r.role_ml)} | {miss.get(r.variable, 0)} |")
                total += 1
            lines.append("")
        if rep.get("notes"):
            lines += ["**Notes de préparation**", ""] + [f"- {n}" for n in rep["notes"]] + [""]
    lines[2:2] = [f"{total} variables documentées sur {len(SOURCES)} sources.", ""]
    target = ROOT / "docs/datasets/dictionnaire-variables.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{target.relative_to(ROOT)} : {total} variables")


if __name__ == "__main__":
    main()
