"""Construit puis execute ml/notebooks/01_exploration_datasets.ipynb (nbformat + nbclient).

Usage (racine du projet) : ml/.venv/Scripts/python.exe ml/notebooks/build_01_exploration.py
Prerequis : scripts/datasets/prepare_all.py deja execute (donnees dans data/processed/).
Les figures sont aussi enregistrees dans docs/datasets/figures/. Le notebook n'affiche que des
agregats et des statistiques : aucune donnee brute soumise a restriction n'y est recopiee.
"""
from __future__ import annotations

from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
OUT = HERE / "01_exploration_datasets.ipynb"

cells: list = []


def md(text: str) -> None:
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text: str) -> None:
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# FootPerf AI : exploration des datasets publics (phase 6)

Ce notebook explore les données **préparées** par `scripts/datasets/prepare_*.py` (dossier `data/processed/`,
non versionné). Il couvre, pour chaque source : dimensions, statistiques descriptives, valeurs manquantes,
distributions, corrélations utiles, équilibre des classes, comparaison avant/après nettoyage et limites.

| Source | Licence | Usage FootPerf |
|---|---|---|
| StatsBomb Open Data (Coupe du monde 2022) | non redistribuable, crédit StatsBomb | statistiques de match, KPI |
| Wyscout / PlayeRank (Pappalardo et al.) | CC BY 4.0 | prédiction de performance, profils, références IPG |
| SkillCorner Open Data (A-League 2024/25) | MIT | références physiques par poste |
| Metrica Sports Sample Game 1 | sans licence formelle | validation des calculs physiques |
| SoccerMon (partie subjective) | CC BY 4.0 | bien-être, charge, détection d'anomalies |
| TACKLE | CC BY 4.0 | prototype exploratoire de risque de blessure |

Règles : aucun individu n'est fusionné entre datasets indépendants ; aucune donnée ni aucun label n'est fabriqué ;
aucun modèle n'est entraîné ici. Les figures montrent des agrégats uniquement.
""")

code(r'''
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from IPython.display import display

ROOT = Path.cwd().resolve().parents[1]
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
FIG = ROOT / "docs/datasets/figures"
FIG.mkdir(parents=True, exist_ok=True)

# Palette categorielle validee (ordre fixe), encres et grille recessives
S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
DIVERGING = LinearSegmentedColormap.from_list("div", ["#1757ac", "#84b9f3", "#efefef", "#f5a77d", "#c2501a"])
plt.rcParams.update({
    "figure.dpi": 110, "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titleweight": "bold", "axes.titlesize": 11, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2,
})
pd.set_option("display.width", 180)
pd.set_option("display.max_columns", 30)
pd.set_option("display.precision", 3)


def load(src, name, **kw):
    return pd.read_csv(PROC / src / f"{name}.csv", **kw)


def report(src):
    return json.loads((PROC / src / "preparation_report.json").read_text(encoding="utf-8"))


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.show()
    plt.close(fig)


def missing(df):
    m = (df.isna().mean() * 100).round(2)
    return m[m > 0].sort_values(ascending=False).rename("manquants_%").to_frame()
''')

md("## 1. Vue d'ensemble des tables préparées")
code(r'''
rows = []
for src in ["statsbomb", "wyscout", "skillcorner", "metrica", "soccermon", "tackle"]:
    r = report(src)
    for name, o in r["sorties"].items():
        rows.append({"source": src, "table": name, "lignes": o["lignes"], "colonnes": o["colonnes"],
                     "colonnes_avec_manquants": len(o["manquants_pct"]), "licence": r["licence"][:45]})
overview = pd.DataFrame(rows)
display(overview)
print("Total :", overview.lignes.sum(), "lignes dans", len(overview), "tables")
''')

md("### Avant / après : effet de chaque étape de préparation")
code(r'''
steps = []
for src in ["statsbomb", "wyscout", "skillcorner", "metrica", "soccermon", "tackle"]:
    for s in report(src)["etapes"]:
        steps.append({"source": src, "etape": s["etape"], "avant": s["lignes_avant"], "apres": s["lignes_apres"],
                      "justification": s["justification"][:110]})
steps = pd.DataFrame(steps)
with pd.option_context("display.max_colwidth", 110, "display.max_rows", 80):
    display(steps)
''')

# ---------------------------------------------------------------- StatsBomb
md("""
## 2. StatsBomb : Coupe du monde 2022 (64 matchs)

Une ligne par joueur et par match, au format de `match_player_stats`. Les indicateurs dérivés reprennent les
formules de FootPerf (`services/sport.py`). Les valeurs par 90 minutes sont laissées vides sous 30 minutes de jeu
(dénominateur instable) : ce sont des manquants **voulus**.
""")
code(r'''
sb = load("statsbomb", "player_match_stats")
print(sb.shape, "-", sb.player_id.nunique(), "joueurs,", sb.match_id.nunique(), "matchs")
display(sb[["minutes", "goals", "shots", "passes_attempted", "duels", "xg", "xa", "pass_accuracy", "duel_success"]].describe().T)
display(missing(sb))
''')

md("""
### Avant / après : calcul des minutes jouées

La source contient des intervalles de poste qui se chevauchent ou sont inversés (par ex. `115:32 → 28:11`).
La somme naïve des intervalles double-compte du temps ; la préparation fait l'**union** des intervalles et
ignore les intervalles inversés. Le calcul naïf ci-dessous est refait depuis les compositions brutes, pour la
comparaison seulement (fin de match approximée par le maximum des minutes nettoyées du match).
""")
code(r'''
def clock(v):
    m, s = v.split(":")
    return int(m) + int(s) / 60

end = sb.groupby("match_id").minutes.max()
naive = []
for mid in sb.match_id.unique():
    for team in json.loads((RAW / f"statsbomb/lineups/{mid}.json").read_text(encoding="utf-8")):
        for p in team["lineup"]:
            if p["positions"]:
                t = sum((clock(x["to"]) if x.get("to") else end[mid]) - clock(x["from"]) for x in p["positions"])
                naive.append({"match_id": mid, "player_id": p["player_id"], "minutes_naives": t})
cmp_min = sb[["match_id", "player_id", "minutes"]].merge(pd.DataFrame(naive), on=["match_id", "player_id"])
print("Minutes naives : max %.1f, lignes > 130 min : %d, lignes negatives : %d" % (
    cmp_min.minutes_naives.max(), (cmp_min.minutes_naives > 130).sum(), (cmp_min.minutes_naives < 0).sum()))
print("Minutes nettoyees : max %.1f, lignes > 130 min : %d" % (cmp_min.minutes.max(), (cmp_min.minutes > 130).sum()))
print("Lignes modifiees par le nettoyage :", int((cmp_min.minutes_naives - cmp_min.minutes).abs().gt(0.5).sum()))

fig, ax = plt.subplots(figsize=(8, 3.4))
bins = np.arange(0, 221, 5)
ax.hist(cmp_min.minutes_naives, bins=bins, color=S[1], alpha=0.55, label="somme naive des intervalles")
ax.hist(cmp_min.minutes, bins=bins, histtype="step", color=S[0], linewidth=2, label="union des intervalles (retenue)")
ax.set_yscale("log"); ax.set_xlabel("minutes jouees par joueur et par match"); ax.set_ylabel("lignes (echelle log)")
ax.set_title("StatsBomb : minutes avant / apres correction des intervalles")
ax.legend(loc="upper left")
save(fig, "statsbomb_minutes_avant_apres")
''')

md("### Corrélations entre indicateurs (joueurs ayant joué au moins 60 minutes)")
code(r'''
kpi = ["pass_accuracy", "shot_accuracy", "dribble_success", "duel_success", "xg_per90", "xa_per90", "defensive_actions_per90"]
c = sb[sb.minutes >= 60][kpi].corr(method="spearman")
fig, ax = plt.subplots(figsize=(6.4, 5.2))
im = ax.imshow(c, cmap=DIVERGING, vmin=-1, vmax=1)
ax.set_xticks(range(len(kpi)), kpi, rotation=45, ha="right"); ax.set_yticks(range(len(kpi)), kpi); ax.grid(False)
for i in range(len(kpi)):
    for j in range(len(kpi)):
        ax.text(j, i, f"{c.iloc[i, j]:.2f}", ha="center", va="center", fontsize=8, color=INK)
fig.colorbar(im, ax=ax, shrink=0.8, label="rho de Spearman")
ax.set_title("StatsBomb : correlations de rang des KPI FootPerf")
save(fig, "statsbomb_correlations_kpi")
print("n =", int((sb.minutes >= 60).sum()), "lignes ; correlations calculees sur les paires non manquantes")
''')

code(r'''
team = sb.groupby("team")[["goals", "xg"]].sum()
fig, ax = plt.subplots(figsize=(6, 4.6))
ax.scatter(team.xg, team.goals, s=40, color=S[0], edgecolor="white", linewidth=1.5)
lim = max(team.xg.max(), team.goals.max()) + 1
ax.plot([0, lim], [0, lim], color=INK2, linewidth=1, linestyle="--")
ax.text(lim * 0.97, lim * 0.9, "buts = xG", color=INK2, ha="right", fontsize=9)
for name, r in team.sort_values("goals", ascending=False).head(4).iterrows():
    ax.annotate(name, (r.xg, r.goals), xytext=(5, 3), textcoords="offset points", fontsize=8, color=INK)
ax.set_xlabel("xG cumules"); ax.set_ylabel("buts (hors tirs au but)")
ax.set_title("StatsBomb : buts et xG par equipe")
save(fig, "statsbomb_buts_xg")
print("Total : %d buts pour %.1f xG" % (team.goals.sum(), team.xg.sum()))
''')

# ---------------------------------------------------------------- Wyscout
md("""
## 3. Wyscout / PlayeRank : base de prédiction de performance

Cible : `playerank_score` du match. Variables : uniquement des informations **connues avant le match**
(matchs précédents décalés d'un cran, forme des équipes sur les 5 matchs précédents, profil du joueur).
Découpage temporel : matchs avant le 2018-04-01 = apprentissage, après = test.
""")
code(r'''
wb = load("wyscout", "performance_prediction_base", parse_dates=["date"])
print(wb.shape, "-", wb.player_id.nunique(), "joueurs,", wb.match_id.nunique(), "matchs,", wb.competition.nunique(), "championnats")
display(wb.groupby("split").agg(lignes=("match_id", "size"), debut=("date", "min"), fin=("date", "max"),
                                score_moyen=("playerank_score", "mean"), score_ecart_type=("playerank_score", "std")))
display(missing(wb))
display(wb.role.value_counts().rename("lignes").to_frame())
''')
code(r'''
fig, ax = plt.subplots(figsize=(8, 3.4))
bins = np.linspace(wb.playerank_score.quantile(0.001), wb.playerank_score.quantile(0.999), 60)
for k, (split, g) in enumerate(wb.groupby("split")):
    ax.hist(g.playerank_score, bins=bins, density=True, histtype="step", linewidth=2, color=S[k], label=f"{split} (n={len(g)})")
ax.set_xlabel("score PlayeRank du match"); ax.set_ylabel("densite")
ax.set_title("Wyscout : distribution de la cible, apprentissage et test")
ax.legend()
save(fig, "wyscout_cible_train_test")
''')
code(r'''
train = wb[wb.split == "train"]
feats = ["score_mean_prev3", "score_mean_prev5", "minutes_mean_prev3", "minutes_mean_prev5", "goals_prev5",
         "starter_rate_prev5", "days_since_prev", "form_prev5", "opponent_form_prev5", "age", "height", "weight", "is_home"]
corr = train[feats + ["playerank_score"]].corr(method="spearman")["playerank_score"].drop("playerank_score").sort_values()
fig, ax = plt.subplots(figsize=(7, 4.4))
ax.barh(corr.index, corr.values, color=[S[0] if v >= 0 else S[1] for v in corr.values], height=0.6)
ax.axvline(0, color=INK2, linewidth=1)
ax.set_xlim(corr.min() - 0.06, corr.max() + 0.04)
for i, v in enumerate(corr.values):
    ax.text(v + (0.01 if v >= 0 else -0.01), i, f"{v:.2f}", va="center", ha="left" if v >= 0 else "right", fontsize=8, color=INK)
ax.set_xlabel("rho de Spearman avec le score PlayeRank (apprentissage uniquement)")
ax.set_title("Wyscout : signal des variables pre-match")
save(fig, "wyscout_correlations_variables")
''')
md("""
Le passé récent du joueur (score et minutes des matchs précédents) porte l'essentiel du signal ; la forme des
équipes et le domicile en portent peu. Les corrélations sont calculées sur l'apprentissage seul pour ne pas
regarder le test.
""")
code(r'''
prof = load("wyscout", "player_season_profiles")
print(prof.shape, "profils joueur x championnat (>= 900 minutes)")
display(prof.groupby("role")[["passes_p90", "key_passes_p90", "shots_p90", "duels_p90", "interceptions_p90", "pass_accuracy", "duel_success"]].median())
''')

# ---------------------------------------------------------------- SkillCorner
md("""
## 4. SkillCorner : références physiques par poste (A-League 2024/25)

La source contient **une ligne par (joueur, club, groupe de postes)** : 138 lignes partagent un `player_id`
avec une autre (102 joueurs ayant joué à plusieurs postes, 3 ayant changé de club). Ce ne sont pas des doublons :
aucune ligne n'est identique, et la clé naturelle est unique. Toutes les lignes sont donc conservées.
Valeurs ramenées à 90 minutes.
""")
code(r'''
skc = load("skillcorner", "player_physical")
print(skc.shape, "-", skc.player_id.nunique(), "joueurs distincts")
display(skc[["matches", "minutes_per_match", "total_distance_p90", "hsr_distance_p90", "sprint_count_p90", "psv99_kmh"]].describe().T)
display(missing(skc))
print("Lignes signalees (outlier_flags) :", int(skc.outlier_flags.notna().sum()), "- conservees")
ref = skc[skc.matches >= 3]
order = ref.groupby("position_group").total_distance_p90.median().sort_values().index
fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for ax, col, lab in [(axes[0], "total_distance_p90", "distance totale (m / 90 min)"), (axes[1], "psv99_kmh", "PSV-99 (km/h)")]:
    data = [ref.loc[ref.position_group == p, col] for p in order]
    bp = ax.boxplot(data, orientation="horizontal", patch_artist=True, widths=0.55, medianprops={"color": INK, "linewidth": 2},
                    flierprops={"marker": "o", "markersize": 4, "markerfacecolor": S[1], "markeredgecolor": "white"})
    for b in bp["boxes"]:
        b.set(facecolor="#b6d5f8", edgecolor=S[0])
    labels = [f"{p} (n={len(d)})" for p, d in zip(order, data)] if ax is axes[0] else []
    ax.set_yticks(range(1, len(order) + 1), labels)
    ax.set_xlabel(lab)
axes[0].set_title("SkillCorner : profils physiques par poste (lignes >= 3 matchs)", loc="left")
save(fig, "skillcorner_physique_par_poste")
''')

# ---------------------------------------------------------------- Metrica
md("""
## 5. Metrica : validation du calcul des vitesses (avant / après filtrage)

Vitesse brute = différence de positions entre deux images (25 Hz). Le bruit de suivi produit des vitesses
impossibles (jusqu'à plus de 2 000 km/h). Méthode retenue, justifiée par la littérature sur le tracking :
1. échantillons > 12 m/s (43,2 km/h, au-dessus du record humain) remplacés par une valeur manquante ;
2. filtre de Savitzky-Golay (fenêtre 7 images, ordre 1) par segment continu ;
3. vitesse maximale **soutenue sur 1 s** (moyenne glissante de 25 images) pour le pic de vitesse.
""")
code(r'''
trace = load("metrica", "speed_trace_sample")
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.plot(trace.time_s, trace.raw_kmh.clip(upper=60), color=S[1], linewidth=1, alpha=0.8, label="vitesse brute (ecretee a 60 pour l'affichage)")
ax.plot(trace.time_s, trace.filtered_kmh, color=S[0], linewidth=2, label="vitesse filtree")
ax.axhline(25.2, color=INK2, linewidth=1, linestyle="--")
ax.text(trace.time_s.min(), 26, "seuil sprint 25,2 km/h", color=INK2, fontsize=8)
ax.set_xlabel("temps (s)"); ax.set_ylabel("km/h"); ax.set_ylim(0, 62)
ax.set_title(f"Metrica : {trace.player.iloc[0]} ({trace.team.iloc[0]}), 30 s autour du pic brut")
ax.legend(loc="upper right")
save(fig, "metrica_vitesse_avant_apres")
print("Pic brut de l'extrait : %.1f km/h ; pic filtre : %.1f km/h" % (trace.raw_kmh.max(), trace.filtered_kmh.max()))
''')
code(r'''
mp = load("metrica", "player_match_physical")
display(mp[["distance_km_raw", "distance_km", "vmax_kmh_raw", "vmax_kmh", "vmax_1s_kmh", "hsr_distance_m", "sprints"]].describe().T)
skc_psv = skc[skc.matches >= 3].psv99_kmh
fig, ax = plt.subplots(figsize=(8, 2.8))
bp = ax.boxplot([mp.vmax_kmh_raw.clip(upper=80), mp.vmax_kmh, mp.vmax_1s_kmh, skc_psv], orientation="horizontal", patch_artist=True, widths=0.55,
                medianprops={"color": INK, "linewidth": 2})
for b, col in zip(bp["boxes"], ["#f5a77d", "#b6d5f8", "#84b9f3", "#9ee6d5"]):
    b.set(facecolor=col, edgecolor=INK2)
ax.set_yticks([1, 2, 3, 4], ["Metrica brute (ecretee a 80)", "Metrica filtree instantanee", "Metrica filtree soutenue 1 s", "SkillCorner PSV-99"])
ax.set_xlabel("vitesse maximale (km/h)")
ax.set_title("Metrica : vitesse maximale par joueur comparee a la reference SkillCorner")
save(fig, "metrica_vmax_validation")
''')
md("""
Après filtrage, la vitesse soutenue sur 1 s (21,8 à 33,1 km/h) tombe dans la plage de la vitesse de pointe
PSV-99 de SkillCorner, mesurée indépendamment : c'est la validation recherchée. La vitesse instantanée filtrée
garde quelques pics invraisemblables, d'où le choix de la valeur soutenue pour FootPerf (`max_speed_kmh`).
""")

# ---------------------------------------------------------------- SoccerMon
md("""
## 6. SoccerMon : bien-être, charge et douleurs déclarées (2 équipes féminines, 2020-2021)

Les échelles 1-5 (fatigue, humeur, sommeil, courbatures, stress) ne sont documentées que par « 3 = normal ».
Leur **sens** n'est pas documenté : elles restent brutes, sans conversion vers le score FootPerf.
""")
code(r'''
wd = load("soccermon", "wellness_daily", parse_dates=["date"])
print(wd.shape, "-", wd.player_id.nunique(), "joueuses,", wd.date.min().date(), "->", wd.date.max().date())
scales = ["fatigue", "mood", "readiness", "sleep_duration_h", "sleep_quality", "soreness", "stress"]
display(wd[scales + ["daily_load", "n_sessions"]].describe().T)
display(missing(wd))
resp = wd.groupby("player_id").readiness.count()
print("Reponses de readiness par joueuse : mediane %d, min %d, max %d" % (resp.median(), resp.min(), resp.max()))
''')
code(r'''
likert = ["fatigue", "mood", "sleep_quality", "soreness", "stress"]
fig, axes = plt.subplots(1, 5, figsize=(12, 2.8), sharey=True)
for ax, col in zip(axes, likert):
    vc = wd[col].value_counts(normalize=True).reindex([1, 2, 3, 4, 5], fill_value=0) * 100
    ax.bar(vc.index, vc.values, color=S[0], width=0.7)
    ax.set_title(col); ax.set_xticks([1, 2, 3, 4, 5])
axes[0].set_ylabel("% des reponses")
fig.suptitle("SoccerMon : distribution des echelles 1-5 (sens non documente, 3 = normal)", x=0.01, ha="left", fontweight="bold", color=INK)
fig.tight_layout()
save(fig, "soccermon_echelles")
''')
code(r'''
hint = load("soccermon", "scale_direction_hint").set_index("variable").spearman_with_readiness.sort_values()
fig, ax = plt.subplots(figsize=(6.5, 2.8))
ax.barh(hint.index, hint.values, color=S[2], height=0.6)
for i, v in enumerate(hint.values):
    ax.text(v + 0.01, i, f"{v:.2f}", va="center", fontsize=8, color=INK)
ax.axvline(0, color=INK2, linewidth=1); ax.set_xlim(-0.1, 0.6)
ax.set_xlabel("rho de Spearman avec readiness (0 = pas prete, 10 = au mieux)")
ax.set_title("SoccerMon : indice empirique du sens des echelles")
save(fig, "soccermon_sens_echelles")
''')
md("""
Toutes les échelles, **y compris fatigue, stress et courbatures**, sont corrélées positivement à readiness.
Cela suggère que, dans PmSys, une valeur haute signifie « mieux » (moins fatiguée), soit l'inverse de la
convention FootPerf (fatigue 5 = très élevée). C'est un **indice**, pas une documentation : aucune inversion
n'est appliquée. Pour un modèle, on travaille donc en écarts individuels (`*_z`), indépendants du sens.
""")
code(r'''
ff = load("soccermon", "fatigue_features", parse_dates=["date"])
bal = ff.groupby("split").agg(jours=("date", "size"), jours_avec_douleur=("injury_report_same_day", "sum"))
bal["taux_%"] = (bal.jours_avec_douleur / bal.jours * 100).round(2)
display(bal)
ep = load("soccermon", "injury_episodes", parse_dates=["start_date"])
print("Declarations de douleur (zones) :", len(load("soccermon", "injury_reports")), "- episodes :", len(ep),
      "- dont avec 'major' :", int(ep.any_major.sum()), "- joueuses concernees :", ep.player_id.nunique())
print("z-score fatigue disponible :", int(ff.fatigue_z.notna().sum()), "jours ;", "|z| >= 2 :", int((ff.fatigue_z.abs() >= 2).sum()))

weekly = wd.set_index("date").groupby("team").resample("W").daily_load.mean().reset_index()
fig, ax = plt.subplots(figsize=(10, 3.4))
for k, (t, g) in enumerate(weekly.groupby("team")):
    ax.plot(g.date, g.daily_load, color=S[k], label=t)
ax.set_ylabel("charge moyenne par jour\nd'entrainement declare (UA)")
ax.set_title("SoccerMon : charge sRPE moyenne par semaine et par equipe")
ax.legend(loc="upper left")
save(fig, "soccermon_charge_hebdo")
''')

# ---------------------------------------------------------------- TACKLE
md("""
## 7. TACKLE : observations individuelles et épisodes de blessure

Une ligne = un joueur sur une séance. Des séances consécutives labellisées 1 pour un même joueur forment
**un seul épisode** : compter les lignes surestimerait le nombre de blessures.
""")
code(r'''
ts = load("tackle", "sessions")
eps = load("tackle", "injury_episodes")
print(ts.shape, "-", ts.player_id.nunique(), "joueurs,", ts.session_index.nunique(), "seances")
display(missing(ts))
display(pd.crosstab(ts.label, ts.sensor_missing, margins=True).rename_axis(index="label", columns="capteur manquant"))
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
vals = [int(ts.label.eq(0).sum()), int(ts.label.eq(1).sum()), len(eps)]
axes[0].bar(["lignes label 0", "lignes label 1", "episodes"], vals, color=[S[0], S[1], S[1]], width=0.6)
axes[0].set_yscale("log")
for i, v in enumerate(vals):
    axes[0].text(i, v * 1.1, str(v), ha="center", fontsize=9, color=INK)
axes[0].set_title("TACKLE : desequilibre des classes")
per = ts[ts.label.eq(1)].player_id.value_counts().sort_index()
axes[1].bar(per.index, per.values, color=S[1], width=0.6)
axes[1].set_title("Lignes label 1 par joueur"); axes[1].tick_params(axis="x", rotation=45)
fig.tight_layout()
save(fig, "tackle_classes")
''')
code(r'''
fig, ax = plt.subplots(figsize=(9, 3.4))
for k, p in enumerate(["Player05", "Player08"]):
    g = ts[ts.player_id == p]
    ax.plot(g.session_index, g.acwr, color=S[k], marker="o", markersize=5, label=p)
    for _, e in eps[eps.player_id == p].iterrows():
        ax.axvspan(e.first_session - 0.5, e.last_session + 0.5, color=S[k], alpha=0.12)
ax.axhline(2, color=INK2, linewidth=1, linestyle="--")
ax.set_xlabel("seance"); ax.set_ylabel("ACWR fourni"); ax.legend()
ax.set_title("TACKLE : ACWR et episodes (zones colorees) - pics pendant et apres les episodes")
save(fig, "tackle_acwr_episodes")
''')
md("""
Les ACWR extrêmes (> 2) apparaissent pendant ou **après** les épisodes (reprise après absence) : un modèle
naïf apprendrait une causalité inverse. Avec 9 épisodes (8 joueurs), aucune validation clinique n'est
possible ; seule une démonstration de chaîne (validation croisée groupée par joueur) est envisageable.
""")

md("""
## 8. Limites scientifiques

- **Populations différentes** : Coupe du monde masculine (StatsBomb), championnats européens 2017/18 (Wyscout),
  A-League (SkillCorner), match anonyme (Metrica), équipes féminines norvégiennes (SoccerMon), club italien
  de Serie C (TACKLE). Les références ne sont pas transposables telles quelles à un club FootPerf ; elles
  servent de valeurs de départ, à recalibrer sur les données du club.
- **Aucune fusion d'individus** entre sources : chaque modèle est entraîné sur une seule source.
- **Performance** : PlayeRank est un score de chercheurs (pas une vérité terrain) ; pas de gardiens ; un même
  joueur peut être en apprentissage et en test (prévision temporelle), la généralisation à de nouveaux joueurs
  doit être mesurée à part (GroupKFold).
- **Physique** : tracking vidéo (SkillCorner, Metrica), moins précis que le GPS ; un seul match Metrica.
- **Bien-être** : sens des échelles non documenté ; douleurs auto-déclarées sans diagnostic ; épisodes
  construits par une règle méthodologique (7 jours, même zone).
- **Blessure** : 9 épisodes TACKLE, 101 épisodes de douleur SoccerMon sans diagnostic : données
  **insuffisantes** pour un modèle médical. Le risque de blessure reste un prototype expérimental sans
  prétention clinique.
- **Dimensions FootPerf sans données publiques** : discipline (présence, ponctualité), dimension médicale
  (disponibilité), variabilité cardiaque, bien-être masculin.
""")

nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3 (ml/.venv)", "language": "python"}})
NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
nbformat.write(nb, OUT)
errors = [o for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error"]
images = sum(1 for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if "image/png" in o.get("data", {}))
print(f"{OUT.name} : {len(nb.cells)} cellules, {images} figures, {len(errors)} erreurs")
