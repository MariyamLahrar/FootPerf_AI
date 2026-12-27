"""Telechargement reproductible des jeux de donnees publics retenus pour le bloc IA.

Usage (depuis la racine) :
    .venv\\Scripts\\python.exe scripts\\datasets\\download_open_datasets.py [--only statsbomb,wyscout,...]

- Ecrit uniquement dans data/raw/<source>/ (dossier ignore par Git : les licences de
  StatsBomb et Metrica interdisent ou n'autorisent pas explicitement la redistribution).
- Ne touche a aucune base de donnees.
- Verifie la taille et, quand la source la publie, l'empreinte MD5 de chaque fichier.
- Ne telecharge que des fichiers legers (< 80 Mo) : les archives GPS de SoccerMon
  (16 a 31 Go chacune) et le depot StatsBomb complet (~7,3 Go) sont volontairement exclus.

Sources et licences : docs/datasets/recherche-datasets.md.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

SB = "https://raw.githubusercontent.com/hudl/open-data/master"  # ex-statsbomb/open-data (redirige)
MT = "https://raw.githubusercontent.com/metrica-sports/sample-data/master/data/Sample_Game_1"
SC = "https://raw.githubusercontent.com/SkillCorner/opendata/master"
FS = "https://ndownloader.figshare.com/files"
ZN = "https://zenodo.org/api/records"

# (source, nom local, url, taille attendue en octets ou None, md5 publie ou None)
FILES: list[tuple[str, str, str, int | None, str | None]] = [
    # StatsBomb Open Data : index, Premier League 2015/2016 (saison complete), Coupe du monde 2022, 1 match temoin.
    ("statsbomb", "LICENSE.pdf", f"{SB}/LICENSE.pdf", 165130, None),
    ("statsbomb", "competitions.json", f"{SB}/data/competitions.json", None, None),
    ("statsbomb", "matches/2_27.json", f"{SB}/data/matches/2/27.json", None, None),
    ("statsbomb", "matches/43_106.json", f"{SB}/data/matches/43/106.json", None, None),
    ("statsbomb", "events/3754097.json", f"{SB}/data/events/3754097.json", None, None),
    ("statsbomb", "lineups/3754097.json", f"{SB}/data/lineups/3754097.json", None, None),
    # Wyscout / Pappalardo et al. (figshare, CC BY 4.0) : tailles et MD5 publies par l'API figshare.
    ("wyscout", "players.json", f"{FS}/15073721", 1737347, "f28ddf6326281efeda6488b2169f5609"),
    ("wyscout", "playerank.json", f"{FS}/16972010", 6241757, "dbb3671e04eb37f30ef4006986748812"),
    ("wyscout", "matches.zip", f"{FS}/14464622", 645097, "51d80beb17480919f69a53a0152c2d71"),
    ("wyscout", "teams.json", f"{FS}/15073697", 27404, "1381ff9449f21105090729cf0e086b5b"),
    ("wyscout", "competitions.json", f"{FS}/15073685", 1209, "3dc210a4805dda5337b0ff9f7eaa407a"),
    ("wyscout", "eventid2name.csv", f"{FS}/21385245", 1001, "46daf16100ece0c743eedc9adcfea162"),
    ("wyscout", "tags2name.csv", f"{FS}/21385239", 1754, "e7acb14918d00e40c80a898b1da8fc39"),
    ("wyscout", "events.zip", f"{FS}/14464685", 77323413, "7c20e8647e7eda58d7838a0c7b1ec6ab"),
    # Metrica Sports sample data (match anonymise 1, tracking 25 Hz + evenements).
    ("metrica", "Sample_Game_1_RawEventsData.csv", f"{MT}/Sample_Game_1_RawEventsData.csv", 139446, None),
    ("metrica", "Sample_Game_1_RawTrackingData_Home_Team.csv", f"{MT}/Sample_Game_1_RawTrackingData_Home_Team.csv", 32782961, None),
    ("metrica", "Sample_Game_1_RawTrackingData_Away_Team.csv", f"{MT}/Sample_Game_1_RawTrackingData_Away_Team.csv", 32782073, None),
    # SkillCorner Open Data (MIT) : agregats saison A-League 2024/2025.
    ("skillcorner", "LICENSE", f"{SC}/LICENSE", 1097, None),
    ("skillcorner", "matches.json", f"{SC}/data/matches.json", None, None),
    ("skillcorner", "aus1league_physicalaggregates_20242025.csv", f"{SC}/data/aggregates/aus1league_physicalaggregates_20242025.csv", 167312, None),
    ("skillcorner", "aus1league_passingaggregates_20242025.csv", f"{SC}/data/aggregates/aus1league_passingaggregates_20242025.csv", 124039, None),
    # SoccerMon (Zenodo 10033832, CC BY 4.0) : partie subjective uniquement (0,7 Mo).
    ("soccermon", "subjective.zip", f"{ZN}/10033832/files/subjective.zip/content", 705770, "a3e86aeca611f77c9331a535eae00bf7"),
    # TACKLE (Zenodo 16962280, CC BY 4.0).
    ("tackle", "Dataset.xlsx", f"{ZN}/16962280/files/Dataset.xlsx/content", 29246, None),
    ("tackle", "Screening.xlsx", f"{ZN}/16962280/files/Screening.xlsx/content", 12173, None),
    ("tackle", "README_TACKLE_v1.1.md", f"{ZN}/16962280/files/README_TACKLE_v1.1.md/content", 3701, None),
]


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    # Pas d'en-tete navigateur : figshare repond 403 aux User-Agent de type navigateur.
    with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    tmp.replace(dest)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="sources separees par des virgules")
    parser.add_argument("--force", action="store_true", help="retelecharger meme si le fichier est valide")
    parser.add_argument("--with-statsbomb-wc2022", action="store_true",
                        help="ajoute evenements + compositions des 64 matchs de la Coupe du monde 2022 (~250 Mo) : "
                             "seul tournoi complet avec xG par tir utilise pour les KPI de match")
    args = parser.parse_args()
    only = set(args.only.split(",")) if args.only else None
    files = list(FILES)
    if args.with_statsbomb_wc2022:
        index = RAW / "statsbomb" / "matches" / "43_106.json"
        if not index.exists():
            fetch(f"{SB}/data/matches/43/106.json", index)
        import json
        for match in json.loads(index.read_text(encoding="utf-8")):
            mid = match["match_id"]
            files.append(("statsbomb", f"events/{mid}.json", f"{SB}/data/events/{mid}.json", None, None))
            files.append(("statsbomb", f"lineups/{mid}.json", f"{SB}/data/lineups/{mid}.json", None, None))
    failures = 0
    for source, name, url, size, digest in files:
        if only and source not in only:
            continue
        dest = RAW / source / name
        valid = dest.exists() and (size is None or dest.stat().st_size == size) and (digest is None or md5(dest) == digest)
        if valid and not args.force:
            print(f"OK (deja present)  {source}/{name}")
            continue
        try:
            fetch(url, dest)
        except Exception as exc:  # reseau, 403, 404...
            print(f"ECHEC              {source}/{name} : {exc}")
            failures += 1
            continue
        got_size, got_md5 = dest.stat().st_size, md5(dest)
        problems = []
        if size is not None and got_size != size:
            problems.append(f"taille {got_size} != {size}")
        if digest is not None and got_md5 != digest:
            problems.append("MD5 different")
        status = "OK" if not problems else "INVALIDE (" + ", ".join(problems) + ")"
        failures += bool(problems)
        print(f"{status:18s} {source}/{name}  {got_size} octets  md5={got_md5}")
    print(f"\n{failures} echec(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
