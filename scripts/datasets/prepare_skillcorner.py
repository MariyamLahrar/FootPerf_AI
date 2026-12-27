"""SkillCorner Open Data (MIT) -> agregats physiques nettoyes + references par poste.

Entree : data/raw/skillcorner/aus1league_physicalaggregates_20242025.csv (A-League 2024/2025,
moyennes par match, matchs de plus de 60 minutes selon le README).
Sorties : player_physical.csv (une ligne par joueur x club x groupe de postes, valeurs ramenees a 90 minutes),
          physical_reference_percentiles.csv (centiles par poste, conversion vers les postes FootPerf).

Corrections : aucune valeur n'est modifiee ; les valeurs hors bornes physiologiques ou hors bornes
de Tukey larges (k = 3, par poste) sont SIGNALEES (colonne outlier_flags) et conservees, car une
valeur extreme n'est pas une erreur prouvee. La source contient une ligne par (joueur, club, groupe de
postes) : un joueur ayant joue a plusieurs postes ou dans deux clubs a plusieurs lignes legitimes.
Les doublons sont donc recherches sur cette cle naturelle, pas sur player_id seul.
"""
from __future__ import annotations

import pandas as pd

from prep_common import RAW, Report, iqr_bounds, require

POSITION_MAP = {"Center Forward": "ST", "Wide Attacker": "LW/RW", "Midfield": "DM/CM/AM",
                "Full Back": "LB/RB", "Central Defender": "CB"}
# (colonne source, nom produit, unite, description)
METRICS = [
    ("total_distance_full_all", "total_distance_p90", "m", "Distance totale"),
    ("total_metersperminute_full_all", "meters_per_minute", "m/min", "Distance par minute (deja normalisee)"),
    ("running_distance_full_all", "running_distance_p90", "m", "Distance de course"),
    ("hsr_distance_full_all", "hsr_distance_p90", "m", "Distance a haute vitesse (HSR)"),
    ("hsr_count_full_all", "hsr_count_p90", "nb", "Actions HSR"),
    ("sprint_distance_full_all", "sprint_distance_p90", "m", "Distance en sprint"),
    ("sprint_count_full_all", "sprint_count_p90", "nb", "Sprints"),
    ("hi_distance_full_all", "hi_distance_p90", "m", "Distance haute intensite (HSR + sprint)"),
    ("highaccel_count_full_all", "high_accel_count_p90", "nb", "Accelerations fortes"),
    ("highdecel_count_full_all", "high_decel_count_p90", "nb", "Decelerations fortes"),
    ("psv99", "psv99_kmh", "km/h", "Vitesse de pointe PSV-99 (deja une vitesse, non normalisee)"),
]
# Bornes physiologiques larges pour un match de 90 min (au-dela : erreur de mesure probable).
MIN_MATCHES_REF = 3
PLAUSIBLE = {"total_distance_p90": (3000, 16000), "psv99_kmh": (15, 38), "meters_per_minute": (40, 180)}


def main() -> None:
    rep = Report("skillcorner", "MIT (LICENSE du depot) - crediter SkillCorner")
    src = pd.read_csv(require(RAW / "skillcorner/aus1league_physicalaggregates_20242025.csv"))
    rep.step("lecture", None, len(src), "Agregats saison par joueur (moyenne par match).", colonnes=src.shape[1])
    key = ["player_id", "team_name", "position_group"]
    exact = int(src.duplicated().sum())
    dups = int(src.duplicated(key).sum())
    multi_pos = int(src.groupby("player_id").position_group.nunique().gt(1).sum())
    multi_club = int(src.groupby("player_id").team_name.nunique().gt(1).sum())
    rep.step("doublons (cle joueur x club x poste)", len(src), len(src) - dups,
             "Une ligne par (joueur, club, groupe de postes) : plusieurs lignes par player_id sont legitimes "
             "(changement de poste ou de club) et sont conservees.",
             doublons_lignes_identiques=exact, doublons_cle=dups, lignes_meme_player_id=int(src.duplicated("player_id").sum()),
             joueurs_multi_postes=multi_pos, joueurs_multi_clubs=multi_club)
    src = src.drop_duplicates(key)
    non_num = [c for c, _, _, _ in METRICS + [("minutes_full_all", "", "", "")] if not pd.api.types.is_numeric_dtype(src[c])]
    rep.step("types numeriques", len(src), len(src), "Les colonnes de mesure doivent etre numeriques.", non_numeriques=non_num)

    out = src[["player_id", "player_birthdate", "team_name", "position_group", "count_match", "minutes_full_all"]].copy()
    out = out.rename(columns={"minutes_full_all": "minutes_per_match", "count_match": "matches"})
    out["footperf_positions"] = out.position_group.map(POSITION_MAP)
    out["is_main_position"] = out.matches.eq(out.groupby("player_id").matches.transform("max"))
    for col, name, _, _ in METRICS:
        if name in ("meters_per_minute", "psv99_kmh"):
            out[name] = src[col].round(2)
        else:  # moyenne par match ramenee a 90 minutes jouees
            out[name] = (src[col] * 90 / src.minutes_full_all).round(2)
    rep.step("normalisation a 90 minutes", len(out), len(out),
             "Les moyennes par match dependent du temps de jeu moyen (60 a 100 min) : valeur x 90 / minutes moyennes.",
             minutes_par_match_min=float(src.minutes_full_all.min()), minutes_par_match_max=float(src.minutes_full_all.max()))

    flags = pd.Series([[] for _ in range(len(out))], index=out.index)
    counts = {}
    for name, (lo, hi) in PLAUSIBLE.items():
        bad = ~out[name].between(lo, hi)
        counts[f"{name}_hors_bornes_physiologiques"] = int(bad.sum())
        for i in out.index[bad]:
            flags[i].append(f"{name}:physiologique")
    for _, name, _, _ in METRICS:
        for pos, grp in out.groupby("position_group"):
            lo, hi = iqr_bounds(grp[name])
            bad = grp.index[~grp[name].between(lo, hi)]
            counts[f"{name}_tukey3"] = counts.get(f"{name}_tukey3", 0) + len(bad)
            for i in bad:
                flags[i].append(f"{name}:tukey")
    out["outlier_flags"] = flags.map(lambda f: ";".join(f) if f else None)
    rep.step("valeurs aberrantes (signalement)", len(out), len(out),
             "Bornes physiologiques larges et bornes de Tukey (k = 3) par poste ; valeurs conservees et signalees.",
             **{k: v for k, v in counts.items() if v})
    rep.save_table(out, "player_physical")

    names = [n for _, n, _, _ in METRICS]
    ref_rows = out[out.matches >= MIN_MATCHES_REF]
    q = ref_rows.groupby("position_group")[names].quantile([0.1, 0.25, 0.5, 0.75, 0.9]).round(2)
    q.index.names = ["position_group", "percentile"]
    ref = q.reset_index()
    ref["footperf_positions"] = ref.position_group.map(POSITION_MAP)
    ref["n_rows"] = ref.position_group.map(ref_rows.groupby("position_group").size())
    rep.step("references physiques par poste", len(out), len(ref),
             f"Centiles 10/25/50/75/90 par groupe de postes, sur les lignes d'au moins {MIN_MATCHES_REF} matchs "
             "(une moyenne sur 1-2 matchs est trop bruitee pour servir de reference).",
             lignes_utilisees=len(ref_rows), lignes_exclues=len(out) - len(ref_rows))
    rep.save_table(ref, "physical_reference_percentiles")
    rep.notes.append("Pas de gardiens dans le fichier physique ; tracking issu de la video televisee (precision inferieure au GPS) ; "
                     "une seule ligue et une saison : references indicatives, a recalibrer sur les donnees du club.")

    base = [("player_id", "int", "", "Identifiant SkillCorner", "cle"),
            ("player_birthdate", "date", "", "Date de naissance", "contexte"),
            ("team_name", "texte", "", "Club", "groupe"),
            ("position_group", "categorie", "", "Groupe de postes SkillCorner", "groupe"),
            ("matches", "entier", "nb", "Matchs agreges (> 60 min)", "exposition"),
            ("minutes_per_match", "reel", "min", "Minutes moyennes par match", "exposition"),
            ("footperf_positions", "texte", "", "Postes FootPerf correspondants", "correspondance"),
            ("is_main_position", "booleen", "", "Ligne du poste le plus joue par ce joueur (pour un usage une-ligne-par-joueur)", "filtre")]
    for name, dtype, unit, desc, role in base:
        rep.var("player_physical", name, dtype, unit, desc, role)
    for _, name, unit, desc in METRICS:
        per = "" if name in ("meters_per_minute", "psv99_kmh") else " par 90 min"
        rep.var("player_physical", name, "reel", unit, desc + per, "dimension physique / reference IPG")
        rep.var("physical_reference_percentiles", name, "reel", unit, f"{desc} au centile", "reference")
    rep.var("player_physical", "outlier_flags", "texte", "", "Signalements (physiologique / tukey) ; vide = aucun", "qualite")
    for name, dtype, unit, desc in [("position_group", "categorie", "", "Groupe de postes"), ("percentile", "reel", "quantile", "Centile"),
                                    ("footperf_positions", "texte", "", "Postes FootPerf"), ("n_rows", "entier", "nb", "Lignes joueur x club x poste utilisees")]:
        rep.var("physical_reference_percentiles", name, dtype, unit, desc, "reference")
    rep.write()


if __name__ == "__main__":
    main()
