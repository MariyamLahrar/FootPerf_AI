"""Couche de services IA centralisee (phase 12), reutilisable par l'API et le futur Coach Assistant.

Quatre modules, chacun soumis a des capacites (matrice ``MODULE_CAPABILITIES``) :

| module       | fonction ML reutilisee                       | capacites STAFF / ADMIN requises |
|--------------|----------------------------------------------|----------------------------------|
| performance  | ml.performance.predict.predict_next_match    | view_performance                 |
| profile      | ml.profiling.assign.assign_profile           | view_performance                 |
| vigilance    | ml.injury.vigilance.assess_load_vigilance    | view_load + view_wellness        |
| fatigue      | ml.fatigue.detect.detect_fatigue_anomaly     | view_load + view_wellness        |

Le joueur accede a ses propres resultats (tous les modules). Un module non autorise n'est **ni calcule
ni renvoye** : son absence ne revele rien. Aucune donnee medicale (blessures, decisions de retour) ni
commentaire de questionnaire n'est lu par ces modules.

Chaque module renvoie une enveloppe ``{module, status, available, message, computed_at, data, limits,
model}``. En cas d'erreur ou de modele indisponible, ``data`` est vide : aucun resultat de repli.
"""
from __future__ import annotations

import json
import logging
import math
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from typing import Any

from sqlalchemy.orm import Session

from app.ai import data, runtime
from app.ai.runtime import ModelUnavailable
from app.models.sport import Player
from app.permissions.scopes import Capability

logger = logging.getLogger("footperf.ai")

MODULES = ("performance", "profile", "vigilance", "fatigue")
MODULE_CAPABILITIES: dict[str, frozenset[Capability]] = {
    "performance": frozenset({Capability.VIEW_PERFORMANCE}),
    "profile": frozenset({Capability.VIEW_PERFORMANCE}),
    "vigilance": frozenset({Capability.VIEW_LOAD, Capability.VIEW_WELLNESS}),
    "fatigue": frozenset({Capability.VIEW_LOAD, Capability.VIEW_WELLNESS}),
}
# Sources de donnees de chaque module (reprises par les recommandations).
MODULE_SOURCES = {"performance": ("match_stats",), "profile": ("match_stats",),
                  "vigilance": ("load", "wellness"), "fatigue": ("load", "wellness")}

PERFORMANCE_LIMITS = [
    "Estimation expérimentale sur l'échelle PlayeRank (note sans unité, centrée près de 0) : ce n'est ni l'IPG ni une note sur 100.",
    "Modèle appris sur des matchs professionnels masculins Wyscout 2017/18 : pouvoir explicatif faible (R² test 0,023).",
    "L'écart entre deux joueurs est souvent inférieur à l'erreur du modèle : ne pas classer les joueurs sur cette estimation.",
]
PROFILE_LIMITS = [
    "Style statistique sur les 12 derniers mois (minimum 900 minutes et 10 matchs), pas une évaluation du talent.",
    "Profils appris sur Wyscout 2017/18 (élite masculine) ; frontières peu marquées (silhouette 0,18 à 0,23) : un joueur proche d'une frontière peut changer de profil.",
    "Variables offensives et de possession uniquement : la dimension défensive n'est pas mesurée.",
]
VIGILANCE_LIMITS = [
    "Indicateurs descriptifs (mêmes règles que les pages charge et récupération), sans valeur médicale.",
    "Aucune probabilité de blessure : le modèle prédictif de blessure n'est pas validé (phase 9).",
]
FATIGUE_LIMITS = [
    "Écart statistique aux habitudes du joueur sur les 28 jours précédents, pas un état de fatigue physiologique.",
    "Questionnaire du jour, ou le plus récent s'il date de 2 jours au plus (date indiquée).",
    "Seuils expérimentaux (p95 = 5,07 ; p99 = 6,66) issus de SoccerMon 2020, non validés cliniquement.",
    "Aucun diagnostic, aucune probabilité de blessure, aucune décision de retour au jeu.",
]

FATIGUE_MAX_AGE_DAYS = 2  # questionnaire evalue au plus 2 jours apres sa saisie
PROFILE_VARIABLE_LABELS = {"passes_p90": "volume de passes", "shots_p90": "tirs", "goals_p90": "buts",
                           "assists_p90": "passes décisives", "take_ons_p90": "dribbles tentés",
                           "fouls_p90": "fautes commises", "pass_accuracy": "précision de passe"}


def now() -> datetime:
    return datetime.now(UTC)


def allowed_modules(capabilities: frozenset[Capability] | None) -> tuple[str, ...]:
    """``None`` = le joueur lui-meme (tous ses modules) ; sinon modules couverts par les capacites."""
    if capabilities is None:
        return MODULES
    return tuple(m for m in MODULES if MODULE_CAPABILITIES[m] <= capabilities)


def _envelope(module: str, status: str, message: str, computed_at: datetime, data_: dict | None = None,
              limits: list[str] | None = None, model: dict | None = None) -> dict:
    return {"module": module, "status": status, "available": status in ("ok", "atypical"), "message": message,
            "computed_at": computed_at.isoformat(timespec="seconds"), "data": data_ or {}, "limits": limits or [],
            "model": model or {}}


def _unavailable(module: str, error: Exception, computed_at: datetime, limits: list[str]) -> dict:
    return _envelope(module, "model_unavailable", f"Module IA indisponible : {error}", computed_at, limits=limits)


def _clean(value: Any) -> Any:
    """Valeurs JSON propres (NaN -> None, dates en ISO)."""
    if isinstance(value, float):
        return None if math.isnan(value) or math.isinf(value) else value
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


# ------------------------------------------------------------------ performance
def performance(db: Session, player: Player, computed_at: datetime) -> dict:
    try:
        model = runtime.get("performance")
        runtime.ensure_ml_path()
        from ml.performance.predict import predict_next_match
    except ModelUnavailable as error:
        return _unavailable("performance", error, computed_at, PERFORMANCE_LIMITS)
    card = model["card"]
    info = {"model_version": card["model_version"], "variant": card["variant"], "scale": "PlayeRank",
            "test_mae": round(card["metrics_test"]["mae"], 5), "test_r2": round(card["metrics_test"]["r2"], 3)}
    upcoming = data.next_match(db, player, computed_at)
    if upcoming is None:
        return _envelope("performance", "no_upcoming_match",
                         "Aucun match programmé pour l'équipe du joueur : aucune estimation n'est calculée.",
                         computed_at, limits=PERFORMANCE_LIMITS, model=info)
    history = data.match_history(db, player, before=upcoming.kickoff_at)
    form, form_matches = data.team_form(db, upcoming.team_id, upcoming.kickoff_at)
    result = predict_next_match(model, data.player_info(player), history,
                                {"date": data.naive_utc(upcoming.kickoff_at), "is_home": upcoming.is_home, "team_form_prev5": form})
    match = {"id": str(upcoming.id), "opponent": upcoming.opponent, "kickoff_at": upcoming.kickoff_at.isoformat(),
             "is_home": upcoming.is_home, "competition": upcoming.competition}
    payload = {"match": match, "history": {"previous_matches": len(history), "window": 5,
                                           "team_form_prev5": form, "team_form_matches": form_matches},
               "warnings": result.get("warnings", []), "imputed_inputs": result.get("imputed_inputs", [])}
    if result["status"] != "ok":
        return _envelope("performance", result["status"], _fr(result.get("message", "")), computed_at, payload,
                         PERFORMANCE_LIMITS, info)
    mean, sd = 0.0067, 0.0181  # distribution d'apprentissage (fiche modele)
    value = result["prediction"]
    band = "supérieure" if value > mean + sd / 2 else "inférieure" if value < mean - sd / 2 else "proche"
    payload.update(prediction=value, reference={"train_mean": mean, "train_sd": sd, "test_mae": info["test_mae"]},
                   band=band, band_label=f"Estimation {band} de la moyenne d'apprentissage (erreur absolue moyenne sur le test : {info['test_mae']}, pas un intervalle de confiance)",
                   inputs={k: v for k, v in (result.get("features") or {}).items() if k != "role"})
    return _envelope("performance", "ok", "Estimation expérimentale de la note PlayeRank du prochain match.",
                     computed_at, _clean(payload), PERFORMANCE_LIMITS, info)


# ------------------------------------------------------------------ profil
@lru_cache(maxsize=1)
def _profile_descriptions() -> dict:
    path = runtime.REPO_ROOT / "ml" / "reports" / "profiling" / "profiles.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["roles"]
    except (OSError, KeyError, ValueError):
        return {}


def _profile_traits(role: str, index: int) -> list[dict]:
    try:
        profile = _profile_descriptions()[role]["profils"][index]
    except (KeyError, IndexError):
        return []
    traits = []
    for key, z in sorted(profile.get("z_centroide", {}).items(), key=lambda kv: -abs(kv[1])):
        if abs(z) >= 0.5:
            traits.append({"variable": key, "label": PROFILE_VARIABLE_LABELS.get(key, key), "z": z,
                           "text": f"{PROFILE_VARIABLE_LABELS.get(key, key).capitalize()} "
                                   f"{'au-dessus' if z > 0 else 'en dessous'} de la moyenne du poste",
                           "profile_mean": profile.get("moyennes", {}).get(key)})
    return traits


def profile(db: Session, player: Player, computed_at: datetime) -> dict:
    try:
        model = runtime.get("profiling")
        runtime.ensure_ml_path()
        from ml.profiling.assign import assign_profile
    except ModelUnavailable as error:
        return _unavailable("profile", error, computed_at, PROFILE_LIMITS)
    since = computed_at - timedelta(days=data.PROFILE_PERIOD_DAYS)
    history = data.match_history(db, player, before=computed_at, since=since)
    result = assign_profile(model, data.player_info(player)["position"], history)
    info = {"model_version": result["model_version"], "profiles": 9, "method": "K-Means k = 3 par poste"}
    payload = {"role": result.get("role"), "position": data.player_info(player)["position"],
               "matches": result.get("matches", 0), "minutes": result.get("minutes", 0),
               "period_days": data.PROFILE_PERIOD_DAYS, "requirements": {"minutes": 900, "matches": 10},
               "warnings": result.get("warnings", [])}
    if result["status"] not in ("ok", "atypical"):
        payload["missing_fields"] = result.get("missing_fields", [])
        return _envelope("profile", result["status"], _fr(result["message"]), computed_at, _clean(payload), PROFILE_LIMITS, info)
    payload.update(profile=result["profile"], profile_index=result["profile_index"], distance=result["distance"],
                   distance_percentile=result["distance_percentile"], features=result.get("features", {}),
                   traits=_profile_traits(result["role"], result["profile_index"]),
                   distance_note="Distance au profil type (rang parmi les joueurs d'apprentissage), pas une probabilité.")
    message = ("Profil le plus proche indiqué à titre indicatif : joueur éloigné des profils appris." if result["status"] == "atypical"
               else "Profil de jeu attribué par le centroïde le plus proche.")
    return _envelope("profile", result["status"], message, computed_at, _clean(payload), PROFILE_LIMITS, info)


# ------------------------------------------------------------------ vigilance et fatigue
def vigilance(db: Session, player: Player, computed_at: datetime, sessions: list[dict], wellness: list[dict]) -> dict:
    runtime.ensure_ml_path()
    try:
        from ml.injury.vigilance import assess_load_vigilance
    except ImportError as error:  # pragma: no cover - module du depot
        return _unavailable("vigilance", error, computed_at, VIGILANCE_LIMITS)
    result = assess_load_vigilance(sessions, wellness, computed_at.date())
    payload = {k: result.get(k) for k in ("level", "indicators", "flags", "missing", "warnings", "invalid_inputs")}
    payload["probability"] = None
    payload["model"] = result.get("model")
    status = result["status"]
    message = {"ok": "Indicateurs de vigilance calculés.", "no_data": "Aucune séance chargée ni questionnaire : aucun indicateur.",
               "insufficient_history": "Historique de charge insuffisant (au moins 3 séances chargées sur 28 jours) : indicateurs partiels."}.get(status, "")
    if status == "insufficient_history" and payload["indicators"]:
        status = "partial"
    env = _envelope("vigilance", status, message, computed_at, _clean(payload), VIGILANCE_LIMITS,
                    {"rules": "training_load / wellness (backend)", "injury_model": "not_validated"})
    env["available"] = status in ("ok", "partial")
    return env


def fatigue(db: Session, player: Player, computed_at: datetime, sessions: list[dict], wellness: list[dict]) -> dict:
    try:
        cfg = runtime.get("fatigue")
        from ml.fatigue.detect import detect_fatigue_anomaly
    except ModelUnavailable as error:
        return _unavailable("fatigue", error, computed_at, FATIGUE_LIMITS)
    # questionnaire evalue : celui du jour, sinon le plus recent s'il date de 2 jours au plus (libelle avec sa date)
    today = computed_at.date()
    recent = [w["entry_date"] for w in wellness if today - timedelta(days=FATIGUE_MAX_AGE_DAYS) <= w["entry_date"] <= today]
    as_of = max(recent) if recent else today
    result = detect_fatigue_anomaly(sessions, wellness, as_of, scale="footperf")
    # l'ACWR est presente par le module vigilance (calcule jusqu'au jour meme) : on ne publie pas un
    # second ACWR arrete a la veille, qui contredirait l'affichage.
    load_context = result.get("load_context") or {}
    payload = {k: result.get(k) for k in ("level", "score", "thresholds", "factors", "missing", "warnings", "invalid_inputs", "wellness_score")}
    payload["days_since_last_session"] = load_context.get("days_since_last_session")
    payload["probability"] = None
    payload["window_days"] = cfg["config"]["fenetre_jours"]
    payload["evaluated_date"] = as_of.isoformat()
    payload["evaluated_today"] = as_of == today
    payload["factors"] = [{**f, "label": _factor_label(f["variable"])} for f in payload.get("factors") or []]
    messages = {"ok": _fatigue_message(result.get("level")),
                "no_wellness_today": f"Aucun questionnaire depuis {FATIGUE_MAX_AGE_DAYS} jours : écarts de récupération non calculés.",
                "insufficient_history": "Historique insuffisant : au moins 7 questionnaires sur les 28 derniers jours sont nécessaires.",
                "incompatible_scale": "Questionnaires hors des échelles FootPerf : aucun écart calculé.",
                "no_data": "Aucune donnée."}
    env = _envelope("fatigue", result["status"], messages.get(result["status"], ""), computed_at, _clean(payload), FATIGUE_LIMITS,
                    {"method_version": cfg["method_version"], "experimental_thresholds": True})
    return env


def _factor_label(variable: str) -> str:
    return {"fatigue": "Fatigue", "mood": "Humeur", "sleep_hours": "Durée du sommeil", "sleep_quality": "Qualité du sommeil",
            "soreness": "Douleurs musculaires", "stress": "Stress", "load": "Charge de la veille (sRPE)"}.get(variable, variable)


def _fatigue_message(level: str | None) -> str:
    return {"habituel": "Valeurs proches des habitudes du joueur.",
            "ecart_inhabituel": "Écart inhabituel aux habitudes du joueur : à vérifier avec lui.",
            "ecart_marque": "Écart marqué aux habitudes du joueur : à vérifier avec lui et le staff.",
            "ecart_favorable": "Écart inhabituel dans un sens favorable (récupération meilleure que d'habitude)."}.get(level or "", "")


_FR = {"Gardiens non couverts : aucun gardien dans les donnees d'apprentissage.": "Gardiens non couverts : aucun gardien dans les données d'apprentissage.",
       "Poste inconnu ou non renseigne.": "Poste inconnu ou non renseigné.",
       "Poste inconnu ou non renseigne : aucun profil attribue.": "Poste inconnu ou non renseigné : aucun profil attribué.",
       "Aucun match anterieur : historique insuffisant pour predire.": "Aucun match antérieur : historique insuffisant pour estimer.",
       "Precision de passe incalculable (aucune passe tentee).": "Précision de passe incalculable (aucune passe tentée).",
       "Champs requis absents ou non numeriques : aucune valeur n'est inventee.": "Champs requis absents : aucune valeur n'est inventée."}


def _fr(message: str) -> str:
    if message.startswith("Historique insuffisant"):
        return message.replace("matchs joues", "matchs joués")
    return _FR.get(message, message)


# ------------------------------------------------------------------ point d'entree
def player_insights(db: Session, player: Player, capabilities: frozenset[Capability] | None,
                    computed_at: datetime | None = None, only: tuple[str, ...] | None = None) -> dict:
    """Resultats IA autorises d'un joueur. ``capabilities=None`` : le joueur consulte ses propres donnees.

    ``only`` restreint encore les modules calcules (syntheses d'effectif) ; il ne peut jamais en ajouter.
    L'appelant a deja verifie que le joueur est dans son perimetre (jeton du joueur, equipe affectee, ADMIN).
    """
    computed_at = computed_at or now()
    modules = tuple(m for m in allowed_modules(capabilities) if only is None or m in only)
    out: dict[str, Any] = {"player": {"id": str(player.id), "name": f"{player.first_name} {player.last_name}",
                                      "position": player.primary_position.value if player.primary_position else None},
                           "computed_at": computed_at.isoformat(timespec="seconds"), "modules": {}}
    sessions = wellness = None
    if {"vigilance", "fatigue"} & set(modules):
        sessions = data.session_records(db, player, computed_at.date())
        wellness = data.wellness_records(db, player, computed_at.date())
    for module in modules:
        try:
            if module == "performance":
                out["modules"][module] = performance(db, player, computed_at)
            elif module == "profile":
                out["modules"][module] = profile(db, player, computed_at)
            elif module == "vigilance":
                out["modules"][module] = vigilance(db, player, computed_at, sessions, wellness)
            else:
                out["modules"][module] = fatigue(db, player, computed_at, sessions, wellness)
        except Exception:  # erreur inattendue : jamais de resultat fictif
            logger.exception("Module IA %s en erreur", module)
            out["modules"][module] = _envelope(module, "error", "Calcul impossible pour le moment (erreur enregistrée).", computed_at)
    return out
