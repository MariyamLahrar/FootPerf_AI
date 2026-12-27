"""Profilage des jeux de donnees publics telecharges dans data/raw (bibliotheque standard uniquement).

Usage (depuis la racine, apres download_open_datasets.py) :
    .venv\\Scripts\\python.exe scripts\\datasets\\profile_datasets.py

Mesure reellement, fichier par fichier : lignes, colonnes, periode, valeurs manquantes,
plages de valeurs. Resultat imprime et ecrit dans data/processed/dataset_profiles.json
(ignore par Git). Aucune base de donnees n'est lue ni modifiee.

Economie de memoire : seuls les evenements Wyscout de l'Euro 2016 (23 Mo) sont charges ;
les fichiers nationaux (150 a 190 Mo chacun) sont seulement inventories.
"""
from __future__ import annotations

import collections
import csv
import io
import json
import math
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "dataset_profiles.json"
EMPTY = {"", "NaN", "nan", None}


def missing_rate(values) -> float:
    values = list(values)
    return round(100 * sum(v in EMPTY for v in values) / max(1, len(values)), 1)


# ----------------------------------------------------------------------------- utilitaires xlsx
def read_xlsx(path: Path, sheet: int = 1) -> list[list[str | None]]:
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{ns}si"):
            shared.append("".join(t.text or "" for t in si.iter(f"{ns}t")))
    rows = []
    for r in ET.fromstring(z.read(f"xl/worksheets/sheet{sheet}.xml")).iter(f"{ns}row"):
        row = {}
        for c in r.iter(f"{ns}c"):
            col = re.match(r"[A-Z]+", c.get("r")).group()
            v = c.find(f"{ns}v")
            row[col] = None if v is None else (shared[int(v.text)] if c.get("t") == "s" else v.text)
        rows.append(row)
    cols = sorted({k for r in rows for k in r}, key=lambda s: (len(s), s))
    return [[r.get(c) for c in cols] for r in rows]


# ----------------------------------------------------------------------------- StatsBomb
def profile_statsbomb() -> dict:
    d = RAW / "statsbomb"
    comps = json.loads((d / "competitions.json").read_text(encoding="utf-8"))
    pl = json.loads((d / "matches/2_27.json").read_text(encoding="utf-8"))
    wc = json.loads((d / "matches/43_106.json").read_text(encoding="utf-8"))
    events = json.loads((d / "events/3754097.json").read_text(encoding="utf-8"))
    lineups = json.loads((d / "lineups/3754097.json").read_text(encoding="utf-8"))
    types = collections.Counter(e["type"]["name"] for e in events)
    shots = [e for e in events if e["type"]["name"] == "Shot"]
    return {
        "competitions_saisons": len(comps),
        "competitions_feminines": sum(c["competition_gender"] == "female" for c in comps),
        "saisons_avec_360": sum(bool(c.get("match_available_360")) for c in comps),
        "premier_league_2015_16_matchs": len(pl),
        "coupe_du_monde_2022_matchs": len(wc),
        "match_temoin": {
            "match_id": 3754097,
            "evenements": len(events),
            "attributs_distincts": len({k for e in events for k in e}),
            "types_principaux": dict(types.most_common(12)),
            "tirs_avec_xg": sum("statsbomb_xg" in s.get("shot", {}) for s in shots),
            "joueurs_feuille_de_match": sum(len(t["lineup"]) for t in lineups),
        },
    }


# ----------------------------------------------------------------------------- Wyscout
def profile_wyscout() -> dict:
    d = RAW / "wyscout"
    players = json.loads((d / "players.json").read_text(encoding="utf-8"))
    rank = json.loads((d / "playerank.json").read_text(encoding="utf-8"))
    ev_zip = zipfile.ZipFile(d / "events.zip")
    m_zip = zipfile.ZipFile(d / "matches.zip")
    matches = {i.filename: len(json.loads(m_zip.read(i.filename))) for i in m_zip.infolist()}
    euro = json.loads(ev_zip.read("events_European_Championship.json"))
    dates = [p["birthDate"] for p in players if p.get("birthDate")]
    return {
        "fichiers_evenements_mo": {i.filename: round(i.file_size / 1e6, 1) for i in ev_zip.infolist()},
        "matchs_par_competition": matches,
        "matchs_total": sum(matches.values()),
        "joueurs": len(players),
        "joueurs_manquants": {k: sum(p.get(k) in (None, "", 0) for p in players) for k in ("height", "weight", "foot", "birthDate")},
        "naissance_min_max": [min(dates), max(dates)] if dates else None,
        "playerank_lignes": len(rank),
        "playerank_colonnes": sorted(rank[0].keys()),
        "playerank_matchs": len({r["matchId"] for r in rank}),
        "playerank_joueurs": len({r["playerId"] for r in rank}),
        "playerank_score_min_max": [min(r["playerankScore"] for r in rank), max(r["playerankScore"] for r in rank)],
        "euro_2016_evenements": len(euro),
        "euro_2016_types": dict(collections.Counter(e["eventName"] for e in euro).most_common()),
        "euro_2016_attributs": sorted(euro[0].keys()),
    }


# ----------------------------------------------------------------------------- Metrica
def profile_metrica(max_speed_ms: float = 12.0, sprint_ms: float = 7.0, hsr_ms: float = 5.5) -> dict:
    """Metriques physiques derivees du tracking (exploration, seuils documentes ci-dessus)."""
    path = RAW / "metrica" / "Sample_Game_1_RawTrackingData_Home_Team.csv"
    length, width, dt, win = 105.0, 68.0, 0.04, 7
    with path.open(newline="") as f:
        reader = csv.reader(f)
        next(reader), next(reader)
        head = next(reader)
        cols = [(i, head[i]) for i in range(3, len(head) - 2, 2) if head[i].startswith("Player")]
        track = {name: [] for _, name in cols}
        frames = 0
        for row in reader:
            frames += 1
            for i, name in cols:
                x, y = row[i], row[i + 1]
                track[name].append(None if x in EMPTY else (float(x) * length, float(y) * width))
    players = {}
    for name, pts in track.items():
        present = sum(p is not None for p in pts)
        speeds = []
        for k in range(win, len(pts)):
            a, b = pts[k - win], pts[k]
            s = None if a is None or b is None else math.dist(a, b) / (win * dt)
            speeds.append(s if s is not None and s <= max_speed_ms else None)
        valid = [s for s in speeds if s is not None]
        if not valid:
            continue
        sprints, run = 0, 0
        for s in speeds:
            if s is not None and s >= sprint_ms:
                run += 1
            else:
                sprints += run * dt >= 1.0
                run = 0
        players[name] = {
            "minutes_suivies": round(present * dt / 60, 1),
            "distance_km": round(sum(valid) * dt / 1000, 2),
            "distance_haute_intensite_m": round(sum(s for s in valid if s >= hsr_ms) * dt),
            "sprints_1s": sprints,
            "vitesse_max_kmh": round(max(valid) * 3.6, 1),
        }
    return {"frames": frames, "duree_min": round(frames * dt / 60, 1), "frequence_hz": 25, "joueurs_domicile": players}


# ----------------------------------------------------------------------------- SkillCorner
def profile_skillcorner() -> dict:
    out = {}
    for name in ("aus1league_physicalaggregates_20242025.csv", "aus1league_passingaggregates_20242025.csv"):
        rows = list(csv.DictReader((RAW / "skillcorner" / name).open(encoding="utf-8")))
        cols = list(rows[0].keys())
        out[name] = {
            "lignes": len(rows),
            "colonnes": len(cols),
            "equipes": len({r["team_name"] for r in rows}),
            "postes": dict(collections.Counter(r["position_group"] for r in rows)),
            "colonnes_avec_manquants": {c: m for c in cols if (m := sum(r[c] in EMPTY for r in rows))},
        }
        if "physical" in name:
            out[name]["apercu_colonnes"] = cols
            for c in ("total_distance_full_all", "sprint_count_full_all", "psv99"):
                vals = [float(r[c]) for r in rows if r[c] not in EMPTY]
                out[name][f"{c}_min_moy_max"] = [round(min(vals), 2), round(sum(vals) / len(vals), 2), round(max(vals), 2)]
    return out


# ----------------------------------------------------------------------------- SoccerMon
def profile_soccermon() -> dict:
    z = zipfile.ZipFile(RAW / "soccermon" / "subjective.zip")

    def rows(name):
        return list(csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")))

    out = {"fichiers": {i.filename: i.file_size for i in z.infolist()}, "bien_etre": {}}
    for metric in ("fatigue", "mood", "readiness", "sleep_duration", "sleep_quality", "soreness", "stress"):
        r = rows(f"subjective/wellness/{metric}.csv")
        cells = [c for line in r[1:] for c in line[1:]]
        vals = [float(c) for c in cells if c not in EMPTY]
        out["bien_etre"][metric] = {
            "jours": len(r) - 1, "joueuses": len(r[0]) - 1, "reponses": len(vals),
            "cellules_vides_pct": missing_rate(cells), "min": min(vals), "max": max(vals),
            "moyenne": round(sum(vals) / len(vals), 2),
        }
    first = rows("subjective/wellness/fatigue.csv")
    out["periode"] = [first[1][0], first[-1][0]]
    sessions = json.load(z.open("subjective/training-load/session.json"))
    flat = [s for v in sessions.values() for s in v]
    out["seances_rpe"] = {"rapports": len(flat), "joueuses": len(sessions), "attributs": sorted({k for s in flat for k in s}),
                          "rpe_min_max": [min(s["rpe"] for s in flat), max(s["rpe"] for s in flat)],
                          "duree_min_max": [min(s["duration"] for s in flat), max(s["duration"] for s in flat)]}
    inj = rows("subjective/injury/injury.csv")[1:]
    severity, areas, episodes = collections.Counter(), collections.Counter(), 0
    last: dict[tuple[str, str], datetime] = {}
    for player, payload, stamp in sorted(inj, key=lambda x: (x[0], datetime.strptime(x[2], "%d.%m.%Y"))):
        day = datetime.strptime(stamp, "%d.%m.%Y")
        for area, sev in json.loads(payload).items():
            severity[sev] += 1
            areas[area] += 1
            prev = last.get((player, area))
            episodes += prev is None or (day - prev).days > 7  # regroupement indicatif : meme zone a <= 7 j
            last[(player, area)] = day
    out["blessures"] = {"rapports": len(inj), "joueuses_concernees": len({x[0] for x in inj}),
                        "zones_declarees": sum(severity.values()), "gravite": dict(severity),
                        "zones_principales": dict(areas.most_common(6)),
                        "episodes_estimes_meme_zone_7j": episodes}
    gp = rows("subjective/game-performance/game-performance.csv")
    out["performance_match_autoevaluee"] = {"rapports": len(gp) - 1, "colonnes": gp[0]}
    out["maladies"] = {"rapports": len(rows("subjective/illness/illness.csv")) - 1}
    return out


# ----------------------------------------------------------------------------- TACKLE
def profile_tackle() -> dict:
    data = read_xlsx(RAW / "tackle" / "Dataset.xlsx")
    head, body = data[0], data[1:]
    label = head.index("Label")
    positives = [(r[0], int(r[1])) for r in body if r[label] == "1"]
    episodes = 0
    for i, (p, day) in enumerate(sorted(positives)):
        episodes += i == 0 or sorted(positives)[i - 1] != (p, day - 1)
    screening = read_xlsx(RAW / "tackle" / "Screening.xlsx")
    return {
        "lignes": len(body), "colonnes": len(head), "colonnes_noms": head,
        "joueurs": len({r[0] for r in body}), "seances": len({r[1] for r in body}),
        "manquants_par_colonne": {h: m for j, h in enumerate(head) if (m := sum(r[j] in EMPTY for r in body))},
        "labels": dict(collections.Counter(r[label] for r in body)),
        "episodes_blessure_consecutifs": episodes,
        "screening_lignes_colonnes": [len(screening) - 2, len(screening[1])],
        "screening_entete": screening[1],
    }


PROFILERS = {
    "statsbomb": profile_statsbomb, "wyscout": profile_wyscout, "metrica": profile_metrica,
    "skillcorner": profile_skillcorner, "soccermon": profile_soccermon, "tackle": profile_tackle,
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    result, errors = {"genere_le": datetime.now().isoformat(timespec="seconds")}, 0
    for name, fn in PROFILERS.items():
        try:
            result[name] = fn()
            print(f"== {name}\n{json.dumps(result[name], ensure_ascii=False, indent=1)[:4000]}\n")
        except FileNotFoundError as exc:
            errors += 1
            print(f"== {name} : fichier absent ({exc.filename}) -> lancer download_open_datasets.py")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Profil ecrit dans {OUT.relative_to(ROOT)} ; {errors} source(s) absente(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
