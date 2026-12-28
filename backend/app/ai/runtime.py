"""Chargement des modules et artefacts IA (phase 12).

- Les modules ``ml.*`` (phases 8 a 11) sont importes depuis la racine du depot, sans copie.
- Seuls les artefacts locaux generes par nos scripts sont charges, a des chemins fixes du depot
  (``ml/models/*.joblib`` et ``ml/reports/fatigue/detector_config.json``) : aucun chemin n'est fourni
  par un client. La variante ``full`` de la prediction de performance n'est jamais chargee.
- Chargement a la demande (premier appel), puis reutilisation en memoire : un verrou garantit qu'un
  modele n'est charge qu'une fois. Un echec est memorise pour ne pas relire le fichier a chaque requete.
- Les versions des dependances sont comparees aux fiches modeles : une version differente rend le
  modele indisponible plutot que de produire un resultat d'origine douteuse.
- Parallelisme limite a 2 coeurs (OMP_NUM_THREADS), comme a l'entrainement.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from importlib import metadata
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "2")

logger = logging.getLogger("footperf.ai")

REPO_ROOT = Path(__file__).resolve().parents[3]
MODELS_DIR = REPO_ROOT / "ml" / "models"
ARTIFACTS = {
    "performance": MODELS_DIR / "performance_footperf.joblib",
    "profiling": MODELS_DIR / "profiling_footperf.joblib",
    "fatigue": REPO_ROOT / "ml" / "reports" / "fatigue" / "detector_config.json",
}
CHECKED_PACKAGES = ("scikit-learn", "numpy", "pandas", "joblib")


class ModelUnavailable(Exception):
    """Artefact absent, illisible ou incompatible : aucun resultat n'est produit."""


def ensure_ml_path() -> None:
    root = str(REPO_ROOT)
    if root not in sys.path:
        sys.path.append(root)


_lock = threading.Lock()
_cache: dict[str, Any] = {}
_errors: dict[str, str] = {}
_load_seconds: dict[str, float] = {}


def _installed(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def _check_versions(card: dict) -> None:
    expected = card.get("versions") or {}
    wrong = {p: (expected[p], _installed(p)) for p in CHECKED_PACKAGES if p in expected and expected[p] != _installed(p)}
    if wrong:
        detail = ", ".join(f"{p} attendu {a}, installé {b}" for p, (a, b) in wrong.items())
        raise ModelUnavailable(f"Dépendances incompatibles avec la fiche du modèle : {detail}")


def _load_performance() -> dict:
    ensure_ml_path()
    from ml.performance.predict import load_model

    model = load_model("footperf", ARTIFACTS["performance"])
    if model["card"]["variant"] != "footperf":
        raise ModelUnavailable("Variante de performance inattendue (seule 'footperf' est autorisée)")
    _check_versions(model["card"])
    return model


def _load_profiling() -> dict:
    ensure_ml_path()
    from ml.profiling.assign import load_model

    model = load_model(ARTIFACTS["profiling"])
    _check_versions(model["card"])
    return model


def _load_fatigue() -> dict:
    ensure_ml_path()
    from ml.fatigue import detect

    config = json.loads(ARTIFACTS["fatigue"].read_text(encoding="utf-8"))
    if (config.get("seuil_ecart_inhabituel_p95"), config.get("seuil_ecart_marque_p99")) != (detect.THRESHOLD_UNUSUAL, detect.THRESHOLD_MARKED):
        raise ModelUnavailable("Seuils de detect.py différents de detector_config.json")
    return {"config": config, "method_version": detect.METHOD_VERSION}


_LOADERS = {"performance": _load_performance, "profiling": _load_profiling, "fatigue": _load_fatigue}


def _trusted(path: Path) -> bool:
    return path.resolve().is_relative_to(REPO_ROOT.resolve())


def _display(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix() if _trusted(path) else path.name


def get(name: str) -> Any:
    """Artefact charge (une seule fois) ; ``ModelUnavailable`` si absent ou incompatible."""
    if name in _cache:
        return _cache[name]
    with _lock:
        if name in _cache:
            return _cache[name]
        if name in _errors:
            raise ModelUnavailable(_errors[name])
        path = ARTIFACTS[name]
        if not _trusted(path):
            _errors[name] = "Artefact refusé : seuls les fichiers du dépôt générés par nos scripts sont chargés"
            raise ModelUnavailable(_errors[name])
        if not path.is_file():
            _errors[name] = f"Artefact absent : {_display(path)} (régénérer avec les scripts ml/)"
            raise ModelUnavailable(_errors[name])
        start = time.perf_counter()
        try:
            _cache[name] = _LOADERS[name]()
        except ModelUnavailable as error:
            _errors[name] = str(error)
            raise
        except Exception as error:  # fichier corrompu, module manquant... jamais de resultat de repli
            logger.exception("Chargement du modele IA %s impossible", name)
            _errors[name] = f"Chargement impossible ({type(error).__name__})"
            raise ModelUnavailable(_errors[name]) from error
        _load_seconds[name] = round(time.perf_counter() - start, 2)
        logger.info("Modele IA %s charge en %.2f s", name, _load_seconds[name])
        return _cache[name]


def status() -> dict:
    """Etat des artefacts sans les charger (pour l'administration)."""
    items = {}
    for name, path in ARTIFACTS.items():
        items[name] = {
            "artifact": _display(path),
            "present": path.is_file(),
            "loaded": name in _cache,
            "error": _errors.get(name),
            "load_seconds": _load_seconds.get(name),
        }
    return {"modules": items, "versions": {p: _installed(p) for p in CHECKED_PACKAGES}}


def reset_cache() -> None:
    """Reserve aux tests."""
    with _lock:
        _cache.clear()
        _errors.clear()
        _load_seconds.clear()
