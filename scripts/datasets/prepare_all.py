"""Execute sequentiellement toutes les preparations (une a la fois, adapte a 16 Go de RAM).

Usage (depuis la racine du projet) : ml/.venv/Scripts/python.exe scripts/datasets/prepare_all.py
Prerequis : donnees brutes telechargees par download_open_datasets.py (--with-statsbomb-wc2022).
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = ["prepare_statsbomb.py", "prepare_wyscout.py", "prepare_skillcorner.py", "prepare_metrica.py",
           "prepare_soccermon.py", "prepare_tackle.py"]


def main() -> int:
    for name in SCRIPTS:
        t0 = time.time()
        res = subprocess.run([sys.executable, name], cwd=HERE)
        print(f"  -> {name} : code {res.returncode} en {time.time() - t0:.1f} s")
        if res.returncode:
            print("Arret a la premiere erreur.")
            return res.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
