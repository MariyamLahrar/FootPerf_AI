"""Metrica Sports Sample Game 1 -> metriques physiques de match par joueur, avant / apres filtrage.

Role dans FootPerf : valider les formules de calcul physique (distance, haute intensite, sprints,
vitesse maximale, accelerations) sur des positions reelles. Ce n'est PAS un jeu d'entrainement
(un seul match, joueurs anonymes).

Methode de filtrage (justification) :
1. positions normalisees (0-1) converties en metres sur le terrain declare de 105 x 68 m ;
2. vitesse brute = deplacement entre deux images / 0,04 s, calculee par periode (pas a travers la mi-temps) ;
3. vitesses brutes > 12 m/s (43,2 km/h) supprimees : au-dela du record humain (~12,4 m/s en pointe
   sur 100 m) et du seuil retenu par le code de reference Friends of Tracking (L. Shaw, LaurieOnTracking)
   ecrit pour ces memes donnees ;
4. lissage de Savitzky-Golay des composantes de vitesse (fenetre 7 images = 0,28 s, polynome d'ordre 1,
   memes parametres que le code de reference), applique segment par segment (sans franchir les trous) ;
5. vitesses filtrees > 10 m/s (36 km/h) encore presentes : comptees et signalees (valeurs tres rares
   meme chez les sprinteurs professionnels), non supprimees une seconde fois.

Seuils d'intensite : haute intensite >= 19,8 km/h, sprint >= 25,2 km/h pendant >= 1 s,
acceleration forte >= 3 m/s^2 pendant >= 0,5 s (seuils usuels, documentes, pas des normes).
Licence : aucune licence formelle (README : citer Metrica Sports) -> donnees jamais versionnees.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from prep_common import HSR_KMH, RAW, SPRINT_KMH, Report, require

DT, LENGTH, WIDTH = 0.04, 105.0, 68.0
RAW_MAX_MS, FLAG_MS, ACC_MS2 = 12.0, 10.0, 3.0
WINDOW, POLY = 7, 1


def load_tracking(team: str) -> pd.DataFrame:
    """La 3e ligne d'en-tete nomme la colonne x de chaque joueur ; la colonne y suivante est vide."""
    path = require(RAW / f"metrica/Sample_Game_1_RawTrackingData_{team}_Team.csv")
    with path.open(encoding="utf-8") as f:
        header = [f.readline() for _ in range(3)][2].rstrip("\r\n").split(",")
    labels = header[:3]
    for i in range(3, len(header)):
        labels.append(f"{header[i]}_x" if header[i] else f"{labels[-1][:-2]}_y")
    return pd.read_csv(path, skiprows=3, header=None, names=labels)


def segments(valid: np.ndarray):
    """Indices de debut / fin des suites contigues de valeurs valides."""
    idx = np.flatnonzero(np.diff(np.concatenate(([0], valid.astype(int), [0]))))
    return list(zip(idx[::2], idx[1::2]))


def runs(mask: np.ndarray, min_len: int) -> tuple[int, np.ndarray]:
    count, flags = 0, np.zeros_like(mask)
    for a, b in segments(mask):
        if b - a >= min_len:
            count += 1
            flags[a:b] = True
    return count, flags


def player_metrics(df: pd.DataFrame, player: str) -> tuple[dict, pd.DataFrame]:
    out = {"raw_dist": 0.0, "filt_dist": 0.0, "hsr_m": 0.0, "sprint_m": 0.0, "sprints": 0, "accels": 0,
           "raw_vmax": 0.0, "filt_vmax": 0.0, "frames": 0, "removed": 0, "flag_gt10": 0}
    traces = []
    for _, part in df.groupby("Period"):
        x = part[f"{player}_x"].to_numpy() * LENGTH
        y = part[f"{player}_y"].to_numpy() * WIDTH
        vx, vy = np.diff(x) / DT, np.diff(y) / DT
        raw = np.hypot(vx, vy)
        ok_raw = ~np.isnan(raw)
        out["frames"] += int((~np.isnan(x)).sum())
        if not ok_raw.any():
            continue
        out["raw_dist"] += float(np.nansum(raw) * DT)
        out["raw_vmax"] = max(out["raw_vmax"], float(np.nanmax(raw)))
        bad = ok_raw & (raw > RAW_MAX_MS)
        out["removed"] += int(bad.sum())
        vx[bad], vy[bad] = np.nan, np.nan
        valid = ~np.isnan(vx)
        fvx, fvy = np.full_like(vx, np.nan), np.full_like(vy, np.nan)
        for a, b in segments(valid):
            if b - a >= WINDOW:
                fvx[a:b] = savgol_filter(vx[a:b], WINDOW, POLY, mode="nearest")
                fvy[a:b] = savgol_filter(vy[a:b], WINDOW, POLY, mode="nearest")
            else:  # segment trop court pour le filtre : vitesses conservees telles quelles
                fvx[a:b], fvy[a:b] = vx[a:b], vy[a:b]
        speed = np.hypot(fvx, fvy)
        sp = np.nan_to_num(speed, nan=0.0)
        out["filt_dist"] += float(np.nansum(speed) * DT)
        out["filt_vmax"] = max(out["filt_vmax"], float(np.nanmax(speed)) if np.isfinite(speed).any() else 0.0)
        sustained = pd.Series(speed).rolling(int(round(1.0 / DT)), min_periods=int(round(1.0 / DT))).mean()
        if sustained.notna().any():
            out["vmax_1s"] = max(out.get("vmax_1s", 0.0), float(sustained.max()))
        out["flag_gt10"] += int((sp > FLAG_MS).sum())
        out["hsr_m"] += float(sp[sp >= HSR_KMH / 3.6].sum() * DT)
        n_spr, spr_flags = runs(sp >= SPRINT_KMH / 3.6, int(round(1.0 / DT)))
        out["sprints"] += n_spr
        out["sprint_m"] += float(sp[spr_flags].sum() * DT)
        acc = np.gradient(sp, DT)
        n_acc, _ = runs(acc >= ACC_MS2, int(round(0.5 / DT)))
        out["accels"] += n_acc
        traces.append(pd.DataFrame({"time_s": part["Time [s]"].to_numpy()[1:], "raw_kmh": raw * 3.6, "filtered_kmh": speed * 3.6}))
    return out, (pd.concat(traces, ignore_index=True) if traces else pd.DataFrame())


def main() -> None:
    rep = Report("metrica", "Aucune licence formelle (README : citer Metrica Sports) - aucune redistribution")
    rows, trace_sample = [], None
    for team in ("Home", "Away"):
        df = load_tracking(team)
        players = sorted({c[:-2] for c in df.columns if c.startswith("Player") and c.endswith("_x")}, key=lambda s: int(s[6:]))
        dup = int(df.duplicated(["Period", "Frame"]).sum())
        rep.step(f"tracking {team} : lecture", None, len(df), "Une ligne par image (25 Hz) ; doublons (periode, image) recherches.",
                 joueurs=len(players), doublons=dup, periodes=sorted(df.Period.unique().tolist()))
        for p in players:
            m, trace = player_metrics(df, p)
            minutes = m["frames"] * DT / 60
            if minutes < 1:
                continue
            rows.append({"team": team, "player": p, "minutes": round(minutes, 1),
                         "distance_km_raw": round(m["raw_dist"] / 1000, 3), "distance_km": round(m["filt_dist"] / 1000, 3),
                         "vmax_kmh_raw": round(m["raw_vmax"] * 3.6, 1), "vmax_kmh": round(m["filt_vmax"] * 3.6, 1),
                         "vmax_1s_kmh": round(m.get("vmax_1s", 0.0) * 3.6, 1),
                         "hsr_distance_m": round(m["hsr_m"]), "sprint_distance_m": round(m["sprint_m"]),
                         "sprints": m["sprints"], "high_accelerations": m["accels"],
                         "raw_speed_samples_removed": m["removed"], "filtered_samples_over_36kmh": m["flag_gt10"]})
            if trace_sample is None and team == "Home" and minutes > 90 and not trace.empty:
                peak = trace.raw_kmh.idxmax() if trace.raw_kmh.notna().any() else 0
                trace_sample = trace.iloc[max(0, peak - 375): peak + 375].assign(team=team, player=p)
    out = pd.DataFrame(rows)
    rep.step("filtrage des vitesses", len(out), len(out),
             "Vitesses brutes > 12 m/s supprimees puis lissage Savitzky-Golay (7 images, ordre 1) par segment continu.",
             echantillons_supprimes=int(out.raw_speed_samples_removed.sum()),
             echantillons_filtres_sup_36kmh=int(out.filtered_samples_over_36kmh.sum()),
             vmax_brute_max=float(out.vmax_kmh_raw.max()), vmax_filtree_max=float(out.vmax_kmh.max()))
    rep.step("vitesse maximale soutenue sur 1 s", len(out), len(out),
             "Le bruit de position residuel produit encore des pointes instantanees peu plausibles (> 36 km/h) ; "
             "la vitesse de pointe retenue est le maximum de la moyenne glissante sur 1 s, comme les fournisseurs "
             "qui mesurent la pointe sur un effort soutenu plutot que sur un echantillon isole.",
             vmax_1s_max=float(out.vmax_1s_kmh.max()), joueurs_vmax_1s_sup_36=int((out.vmax_1s_kmh > 36).sum()))
    full = out[out.minutes >= 90]
    rep.notes.append(f"Joueurs ayant joue tout le match (>= 90 min, gardiens compris) : distance filtree "
                     f"{full.distance_km.min():.2f} a {full.distance_km.max():.2f} km ; Vmax filtree {full.vmax_kmh.min():.1f} "
                     f"a {full.vmax_kmh.max():.1f} km/h (brute : jusqu'a {full.vmax_kmh_raw.max():.1f} km/h).")
    rep.save_table(out, "player_match_physical")
    if trace_sample is not None:
        rep.save_table(trace_sample.round(2), "speed_trace_sample")

    for name, dtype, unit, desc, role in [
        ("team", "categorie", "Home/Away", "Equipe (anonyme)", "groupe"), ("player", "texte", "", "Joueur anonyme Metrica", "cle"),
        ("minutes", "reel", "min", "Temps suivi sur le terrain", "exposition"),
        ("distance_km_raw", "reel", "km", "Distance sans filtrage (comparaison)", "validation"),
        ("distance_km", "reel", "km", "Distance apres filtrage", "metrique physique"),
        ("vmax_kmh_raw", "reel", "km/h", "Vitesse maximale sans filtrage (comparaison)", "validation"),
        ("vmax_kmh", "reel", "km/h", "Vitesse instantanee maximale apres filtrage (sensible au bruit residuel)", "validation"),
        ("vmax_1s_kmh", "reel", "km/h", "Vitesse maximale soutenue : maximum de la vitesse filtree moyennee sur 1 s (25 images)",
         "metrique physique (max_speed_kmh)"),
        ("hsr_distance_m", "reel", "m", f"Distance a >= {HSR_KMH} km/h", "metrique physique"),
        ("sprint_distance_m", "reel", "m", f"Distance en sprint (>= {SPRINT_KMH} km/h pendant >= 1 s)", "metrique physique"),
        ("sprints", "entier", "nb", f"Sprints (>= {SPRINT_KMH} km/h pendant >= 1 s)", "metrique physique"),
        ("high_accelerations", "entier", "nb", "Accelerations >= 3 m/s2 pendant >= 0,5 s", "metrique physique"),
        ("raw_speed_samples_removed", "entier", "images", "Vitesses brutes > 12 m/s supprimees", "qualite"),
        ("filtered_samples_over_36kmh", "entier", "images", "Vitesses filtrees encore > 36 km/h (signalees)", "qualite"),
    ]:
        rep.var("player_match_physical", name, dtype, unit, desc, role)
    for name, dtype, unit, desc in [("time_s", "reel", "s", "Temps de match"), ("raw_kmh", "reel", "km/h", "Vitesse brute"),
                                    ("filtered_kmh", "reel", "km/h", "Vitesse filtree"), ("team", "categorie", "", "Equipe"),
                                    ("player", "texte", "", "Joueur")]:
        rep.var("speed_trace_sample", name, dtype, unit, desc, "illustration du filtrage")
    rep.write()


if __name__ == "__main__":
    main()
