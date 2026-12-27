"""Exporte les referentiels de percentiles utilises par l'IPG vers le backend (fichier versionne).

Entrees : data/processed/wyscout/ipg_reference_percentiles.csv (CC BY 4.0),
          data/processed/skillcorner/physical_reference_percentiles.csv (MIT).
Sortie  : backend/app/services/references/ipg_references.json

Seuls des centiles agreges (10/25/50/75/90) sont exportes, uniquement pour les indicateurs dont la
definition et l'unite sont identiques a celles de FootPerf (voir docs/kpi-ipg.md). Aucune donnee
StatsBomb ni Metrica (redistribution non autorisee) n'est exportee.
Usage : ml/.venv/Scripts/python.exe scripts/datasets/export_ipg_references.py
"""
from __future__ import annotations

import json

import pandas as pd

from prep_common import PROCESSED, ROOT

# indicateur FootPerf -> colonne Wyscout (meme definition, meme unite)
# Exclus volontairement : duel_success (Wyscout compte les duels neutres : mediane 36-41 %),
# duels_p90 et interceptions_p90 (balises Wyscout plus larges : mediane DF 5,6 interceptions / 90).
WYSCOUT = {"pass_accuracy": "pass_accuracy", "passes_p90": "passes_p90", "dribbles_p90": "take_ons_p90",
           "shots_p90": "shots_p90"}
SKILLCORNER_GROUPS = {"Central Defender": ["CB"], "Full Back": ["LB", "RB"], "Midfield": ["DM", "CM", "AM"],
                      "Wide Attacker": ["LW", "RW"], "Center Forward": ["ST"]}


def quantiles(frame: pd.DataFrame, column: str) -> dict[str, float]:
    return {f"p{int(round(q * 100))}": round(float(v), 3) for q, v in zip(frame.percentile, frame[column])}


def main() -> None:
    wy = pd.read_csv(PROCESSED / "wyscout/ipg_reference_percentiles.csv")
    sk = pd.read_csv(PROCESSED / "skillcorner/physical_reference_percentiles.csv")
    out = {
        "generated_by": "scripts/datasets/export_ipg_references.py",
        "sources": {
            "wyscout": {"name": "Wyscout soccer match event dataset / PlayeRank (Pappalardo et al., 2019)",
                        "licence": "CC BY 4.0", "population": "Hommes, 5 championnats europeens 2017/18, joueurs >= 900 min",
                        "credit": "Pappalardo et al., Scientific Data 6:236 (2019)"},
            "skillcorner": {"name": "SkillCorner Open Data, A-League 2024/25 (agregats physiques)", "licence": "MIT",
                            "population": "Hommes, A-League 2024/25, lignes joueur x poste >= 3 matchs",
                            "credit": "SkillCorner Open Data"},
        },
        "wyscout_roles": {},
        "skillcorner_psv99": {},
    }
    for role, g in wy.groupby("role"):
        g = g.sort_values("percentile")
        out["wyscout_roles"][role] = {"n_players": int(g.n_players.iloc[0]),
                                      "kpis": {k: quantiles(g, c) for k, c in WYSCOUT.items()}}
    for group, g in sk.groupby("position_group"):
        g = g.sort_values("percentile")
        for pos in SKILLCORNER_GROUPS[group]:
            out["skillcorner_psv99"][pos] = {"group": group, "n_rows": int(g.n_rows.iloc[0]), **quantiles(g, "psv99_kmh")}
    target = ROOT / "backend/app/services/references/ipg_references.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{target.relative_to(ROOT)} : roles {list(out['wyscout_roles'])}, postes vitesse {len(out['skillcorner_psv99'])}")


if __name__ == "__main__":
    main()
