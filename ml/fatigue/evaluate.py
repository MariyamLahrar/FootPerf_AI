"""Comparaison des detecteurs d'anomalies (SoccerMon, phase 11).

Aucun label de fatigue anormale n'existe : pas d'accuracy. On compare les detecteurs sur
- le taux d'alertes en test (2021), chez les joueuses vues en 2020 et chez les 12 jamais vues ;
- la stabilite (reapprentissage sur 80 % des joueuses, graines differentes : Jaccard des alertes) ;
- l'accord entre detecteurs (Jaccard, Spearman des scores) ;
- la coherence avec des variations observees NON utilisees en entree : readiness (seule echelle
  SoccerMon au sens documente, 0 = pas prete) et declaration de douleur le meme jour ;
- la persistance (alerte au questionnaire suivant) et l'explicabilite (facteur |z| >= 2) ;
- la sensibilite aux parametres (taux cible, fenetre, hyperparametres).

Seuil de chaque detecteur = quantile de ses scores sur l'apprentissage (2020) donnant 5 % d'alertes.
Usage : python -m ml.fatigue.evaluate
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import json
import time

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from ml.fatigue.features import (FLOORS, MIN_HISTORY, MIN_LOAD_HISTORY, MODEL_FEATURES, ROOT, WINDOW_DAYS, Z_FEATURES,
                                 build_features)

REPORTS = ROOT / "ml" / "reports" / "fatigue"
RATE = 0.05
N_BOOT = 5
MODELS = ("robust_z", "robust_z_max", "isolation_forest", "lof", "ocsvm")
LABEL = {"robust_z": "Z robuste (norme)", "robust_z_max": "Z robuste (max |z|)", "isolation_forest": "Isolation Forest", "lof": "LOF (novelty)",
         "ocsvm": "One-Class SVM"}
DEFAULTS = {"isolation_forest": {"max_samples": 256}, "lof": {"n_neighbors": 35}, "ocsvm": {"nu": 0.05}}


class RobustZ:
    """Base de reference personnalisee : seul le seuil s'apprend.

    ``norm`` (retenu) : norme euclidienne des ecarts individuels, qui additionne les ecarts simultanes
    comme le score de bien-etre additionne les items ; ``max`` (variante) : plus grand |z|.
    """

    def __init__(self, how: str = "norm"):
        self.how = how

    def fit(self, X):
        return self

    def score(self, X):
        z = X[:, : len(Z_FEATURES)]
        return np.sqrt((z ** 2).sum(axis=1)) if self.how == "norm" else np.abs(z).max(axis=1)


def make(name: str, seed: int = 0, **params):
    if name == "robust_z":
        return RobustZ("norm")
    if name == "robust_z_max":
        return RobustZ("max")
    if name == "isolation_forest":
        return IsolationForest(n_estimators=200, max_samples=params.get("max_samples", 256), random_state=seed, n_jobs=1)
    if name == "lof":
        return make_pipeline(StandardScaler(), LocalOutlierFactor(n_neighbors=params.get("n_neighbors", 35), novelty=True))
    if name == "ocsvm":
        return make_pipeline(StandardScaler(), OneClassSVM(kernel="rbf", gamma="scale", nu=params.get("nu", 0.05)))
    raise ValueError(name)


def scores(model, name: str, X: np.ndarray) -> np.ndarray:
    """Plus haut = plus inhabituel, pour tous les detecteurs."""
    if name.startswith("robust_z"):
        return model.score(X)
    if name == "ocsvm":
        return -model.decision_function(X)
    return -model.score_samples(X)


def fit_detector(name: str, X_train: np.ndarray, rate: float = RATE, seed: int = 0, **params):
    model = make(name, seed, **params).fit(X_train)
    threshold = float(np.quantile(scores(model, name, X_train), 1 - rate))
    return model, threshold


def jaccard(a: np.ndarray, b: np.ndarray) -> float:
    union = np.sum(a | b)
    return float(np.sum(a & b) / union) if union else 1.0


def persistence(frame: pd.DataFrame, alert: np.ndarray) -> float:
    f = frame.assign(alert=alert).sort_values(["player_id", "date"])
    nxt = f.groupby("player_id").alert.shift(-1)
    mask = f.alert & nxt.notna()
    return float(nxt[mask].astype(bool).mean()) if mask.any() else float("nan")


def dominant_factor(X: np.ndarray) -> np.ndarray:
    z = np.abs(X[:, : len(Z_FEATURES)])
    return np.array(Z_FEATURES)[z.argmax(axis=1)]


def describe(frame: pd.DataFrame, X: np.ndarray, alert: np.ndarray) -> dict:
    seen = frame.seen.to_numpy()
    per_player = frame.assign(alert=alert).groupby("player_id").alert.mean()
    ready = frame.readiness_z.to_numpy()
    pain = frame.pain_report.to_numpy()
    maxz = np.abs(X[:, : len(Z_FEATURES)]).max(axis=1)
    rd = ~np.isnan(ready)
    return {
        "taux_alertes": float(alert.mean()),
        "taux_joueuses_vues": float(alert[seen].mean()),
        "taux_joueuses_jamais_vues": float(alert[~seen].mean()),
        "taux_par_joueuse_mediane": float(per_player.median()),
        "taux_par_joueuse_max": float(per_player.max()),
        "joueuses_sans_alerte": int((per_player == 0).sum()),
        "persistance_alerte_suivante": persistence(frame, alert),
        "readiness_z_moyen_alerte": float(np.nanmean(ready[alert])),
        "readiness_z_moyen_sans_alerte": float(np.nanmean(ready[~alert])),
        "part_readiness_basse_alerte": float(np.mean(ready[alert & rd] <= -2)),
        "part_readiness_basse_sans_alerte": float(np.mean(ready[~alert & rd] <= -2)),
        "taux_douleur_alerte": float(pain[alert].mean()),
        "taux_douleur_sans_alerte": float(pain[~alert].mean()),
        "part_alertes_explicables_z2": float(np.mean(maxz[alert] >= 2)),
        "facteur_dominant": pd.Series(dominant_factor(X[alert])).value_counts(normalize=True).round(3).to_dict(),
    }


def main() -> dict:
    t0 = time.time()
    REPORTS.mkdir(parents=True, exist_ok=True)
    data = build_features()
    data = data[data.complete].reset_index(drop=True)
    train, test = data[data.split == "train"], data[data.split == "test"].copy()
    test["seen"] = test.player_id.isin(set(train.player_id))
    Xtr, Xte = train[list(MODEL_FEATURES)].to_numpy(), test[list(MODEL_FEATURES)].to_numpy()
    meta = {"lignes_apprentissage": len(train), "lignes_test": len(test), "joueuses_apprentissage": train.player_id.nunique(),
            "joueuses_test": test.player_id.nunique(), "joueuses_test_jamais_vues": int(test.loc[~test.seen].player_id.nunique()),
            "lignes_test_jamais_vues": int((~test.seen).sum()), "variables": list(MODEL_FEATURES), "taux_cible": RATE}

    # configuration du detecteur retenu (norme des z robustes) : seuils = quantiles 2020 uniquement
    train_norm = RobustZ("norm").score(Xtr)
    config = {"detecteur": "robust_z_norm", "variables_z": list(Z_FEATURES), "fenetre_jours": WINDOW_DAYS,
              "historique_min": MIN_HISTORY, "historique_charge_min": MIN_LOAD_HISTORY, "planchers": FLOORS,
              "seuil_ecart_inhabituel_p95": round(float(np.quantile(train_norm, 0.95)), 2),
              "seuil_ecart_marque_p99": round(float(np.quantile(train_norm, 0.99)), 2),
              "facteur_contributif_z": 2.0, "source": "SoccerMon 2020 (apprentissage), lignes completes"}
    (REPORTS / "detector_config.json").write_text(json.dumps(config, indent=1, ensure_ascii=False), encoding="utf-8")
    meta["configuration"] = config
    rows, alerts, score_te, timing = [], {}, {}, {}
    for name in MODELS:
        t = time.time()
        model, thr = fit_detector(name, Xtr, **DEFAULTS.get(name, {}))
        s = scores(model, name, Xte)
        timing[name] = round(time.time() - t, 2)
        alerts[name], score_te[name] = s > thr, s
        # stabilite : 80 % des joueuses d'apprentissage, graines differentes
        players = train.player_id.unique()
        jac = []
        for b in range(N_BOOT):
            rng = np.random.default_rng(100 + b)
            keep = train.player_id.isin(rng.choice(players, int(0.8 * len(players)), replace=False)).to_numpy()
            m_b, thr_b = fit_detector(name, Xtr[keep], seed=b + 1, **DEFAULTS.get(name, {}))
            jac.append(jaccard(alerts[name], scores(m_b, name, Xte) > thr_b))
        full = np.concatenate([scores(model, name, Xtr), s]) > thr
        pain_all = np.concatenate([train.pain_report.to_numpy(), test.pain_report.to_numpy()])
        row = {"modele": name, "douleur_2020_2021_jours": int(pain_all.sum()),
               "douleur_2020_2021_taux_alerte": float(full[pain_all].mean()),
               "douleur_2020_2021_alertes": int(full[pain_all].sum()), "seuil": thr, "temps_s": timing[name], "stabilite_jaccard": float(np.mean(jac)),
               "stabilite_jaccard_min": float(np.min(jac)), **describe(test, Xte, alerts[name])}
        rows.append(row)
        print(name, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items() if k != "facteur_dominant"}, flush=True)

    agreement = []
    for i, a in enumerate(MODELS):
        for b in MODELS[i + 1:]:
            agreement.append({"a": a, "b": b, "jaccard": jaccard(alerts[a], alerts[b]),
                              "spearman_scores": float(spearmanr(score_te[a], score_te[b]).statistic)})

    # ---- sensibilite
    sens = []
    for rate in (0.025, 0.10):
        for name in MODELS:
            m, thr = fit_detector(name, Xtr, rate=rate, **DEFAULTS.get(name, {}))
            al = scores(m, name, Xte) > thr
            sens.append({"parametre": "taux_cible", "valeur": rate, "modele": name, "taux_test": float(al.mean()),
                         "jaccard_vs_defaut": jaccard(al, alerts[name])})
    for name, key, values in (("isolation_forest", "max_samples", (128, 512)), ("lof", "n_neighbors", (20, 60)),
                              ("ocsvm", "nu", (0.02, 0.10))):
        for v in values:
            m, thr = fit_detector(name, Xtr, **{key: v})
            al = scores(m, name, Xte) > thr
            sens.append({"parametre": key, "valeur": v, "modele": name, "taux_test": float(al.mean()),
                         "jaccard_vs_defaut": jaccard(al, alerts[name])})
    ref_keys = test.set_index(["player_id", "date"]).index
    for window, min_hist in ((14, 5), (42, 7), (28, 14)):
        d2 = build_features(window, min_hist)
        d2 = d2[d2.complete]
        tr2, te2 = d2[d2.split == "train"], d2[d2.split == "test"]
        m, thr = fit_detector("robust_z", tr2[list(MODEL_FEATURES)].to_numpy())
        al = pd.Series(scores(m, "robust_z", te2[list(MODEL_FEATURES)].to_numpy()) > thr,
                       index=te2.set_index(["player_id", "date"]).index)
        common = ref_keys.intersection(al.index)
        ref = pd.Series(alerts["robust_z"], index=ref_keys).loc[common].to_numpy()
        sens.append({"parametre": "fenetre_jours/historique_min", "valeur": f"{window}/{min_hist}", "modele": "robust_z",
                     "taux_test": float(al.mean()), "jaccard_vs_defaut": jaccard(al.loc[common].to_numpy(), ref),
                     "seuil": thr})
        print("fenetre", window, min_hist, round(thr, 2), round(float(al.mean()), 4), flush=True)

    pd.DataFrame([{k: v for k, v in r.items() if k != "facteur_dominant"} for r in rows]).to_csv(REPORTS / "detectors_comparison.csv", index=False)
    pd.DataFrame(agreement).to_csv(REPORTS / "detectors_agreement.csv", index=False)
    pd.DataFrame(sens).to_csv(REPORTS / "sensitivity.csv", index=False)
    # agregats mensuels uniquement (aucune serie individuelle publiee)
    monthly = test.assign(**{m: alerts[m] for m in MODELS}).groupby(test.date.dt.to_period("M").astype(str))[list(MODELS)].mean()
    monthly.to_csv(REPORTS / "monthly_alert_rate.csv")
    result = {"meta": meta, "detecteurs": rows, "accord": agreement, "duree_s": round(time.time() - t0, 1)}
    (REPORTS / "fatigue_results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print("duree", result["duree_s"])
    return result


if __name__ == "__main__":
    main()
