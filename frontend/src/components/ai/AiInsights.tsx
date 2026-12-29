import { useQuery } from "@tanstack/react-query";
import type { EChartsOption } from "echarts";
import { Activity, BrainCircuit, Compass, Gauge, Info, Lightbulb, ShieldAlert, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import type { ReactNode } from "react";
import { aiApi, type AiAdminOverview, type AiInsights, type AiModule, type AiRecommendation, type FatigueData, type PerformanceData, type ProfileData, type VigilanceData } from "../../lib/aiApi";
import { SectionCard } from "../player/PlayerUI";
import { Badge, type BadgeTone } from "../ui/Badge";
import { Chart } from "../ui/Chart";
import { positionLabels } from "../../lib/format";
import type { Position } from "../../types";
import { EmptyState } from "../ui/EmptyState";
import { QueryState } from "../ui/QueryState";
import "./ai.css";

type Audience = "player" | "staff";

const STATUS_LABELS: Record<string, string> = {
  insufficient_history: "Historique insuffisant",
  no_upcoming_match: "Aucun match programmé",
  position_not_covered: "Poste non couvert",
  position_unknown: "Poste inconnu",
  no_wellness_today: "Questionnaire récent absent",
  no_data: "Aucune donnée",
  incompatible_scale: "Données incompatibles",
  incompatible_data: "Données incompatibles",
  missing_values: "Données manquantes",
  model_unavailable: "Module indisponible",
  error: "Erreur de calcul",
  partial: "Indicateurs partiels",
};

const FATIGUE_LEVELS: Record<string, { label: string; tone: BadgeTone }> = {
  habituel: { label: "Habituel", tone: "green" },
  ecart_inhabituel: { label: "Écart inhabituel", tone: "amber" },
  ecart_marque: { label: "Écart marqué", tone: "red" },
  ecart_favorable: { label: "Écart favorable", tone: "blue" },
};
const VIGILANCE_LEVELS: Record<string, { label: string; tone: BadgeTone }> = {
  normal: { label: "Normal", tone: "green" },
  vigilance: { label: "Vigilance", tone: "amber" },
  attention: { label: "Attention", tone: "red" },
};
const PRIORITY: Record<AiRecommendation["priority"], { label: string; tone: BadgeTone; css: string }> = {
  haute: { label: "Priorité haute", tone: "red", css: "attention" },
  moyenne: { label: "Priorité moyenne", tone: "amber", css: "action" },
  info: { label: "Information", tone: "blue", css: "info" },
};
const CATEGORY: Record<AiRecommendation["category"], string> = {
  charge: "Charge", sommeil: "Sommeil", recuperation: "Récupération", performance: "Performance", profil: "Profil de jeu",
};

export function FatigueLevelBadge({ level }: { level: string | null | undefined }) {
  if (!level) return <span className="ai-muted">—</span>;
  const meta = FATIGUE_LEVELS[level] ?? { label: level, tone: "slate" as BadgeTone };
  return <Badge tone={meta.tone} dot>{meta.label}</Badge>;
}

export function VigilanceLevelBadge({ level }: { level: string | null | undefined }) {
  if (!level) return <span className="ai-muted">—</span>;
  const meta = VIGILANCE_LEVELS[level] ?? { label: level, tone: "slate" as BadgeTone };
  return <Badge tone={meta.tone} dot>{meta.label}</Badge>;
}

function Limits({ items }: { items: string[] }) {
  if (!items.length) return null;
  return (
    <details className="ai-limits">
      <summary><Info size={13} /> Limites du résultat</summary>
      <ul>{items.map((item) => <li key={item}>{item}</li>)}</ul>
    </details>
  );
}

/** Module sans resultat exploitable : message explicite, jamais un score a zero. */
function Unavailable({ module }: { module: AiModule<object> }) {
  return (
    <div className="ai-unavailable">
      <Badge tone={module.status === "error" || module.status === "model_unavailable" ? "red" : "slate"}>{STATUS_LABELS[module.status] ?? module.status}</Badge>
      <p>{module.message}</p>
    </div>
  );
}

function ModuleCard({ title, icon, module, badge, children }: { title: string; icon: ReactNode; module: AiModule<object>; badge?: ReactNode; children: ReactNode }) {
  return (
    <SectionCard title={title} icon={icon} className="ai-card" actions={badge}>
      {module.available ? children : <Unavailable module={module} />}
      <Limits items={module.limits} />
    </SectionCard>
  );
}

function PerformanceCard({ module }: { module: AiModule<PerformanceData> }) {
  const d = module.data;
  const band = d.band === "proche" ? "proche de la moyenne d'apprentissage" : d.band ? `${d.band} à la moyenne d'apprentissage` : null;
  return (
    <ModuleCard title="Estimation expérimentale de performance" icon={<Gauge size={15} />} module={module} badge={<Badge tone="violet">Expérimental</Badge>}>
      <div className="ai-perf">
        <div className="ai-perf-value">
          <strong>{d.prediction?.toLocaleString("fr-FR", { minimumFractionDigits: 4, maximumFractionDigits: 4 })}</strong>
          <span>note PlayeRank estimée pour le prochain match{band ? ` · ${band}` : ""}</span>
        </div>
        <dl className="ai-readings">
          <div><dt>Échelle</dt><dd>PlayeRank, sans unité et centrée près de 0 : ce n'est ni l'IPG ni une note sur 100.</dd></div>
          <div><dt>Erreur du modèle</dt><dd>Erreur absolue moyenne de {d.reference?.test_mae.toLocaleString("fr-FR", { maximumFractionDigits: 4 })} sur le jeu de test : une moyenne des erreurs passées, pas un intervalle de confiance pour ce joueur.</dd></div>
        </dl>
        {d.match && (
          <p className="ai-meta">
            Prochain match : {d.match.is_home ? "domicile" : "extérieur"} contre {d.match.opponent},{" "}
            {new Date(d.match.kickoff_at).toLocaleDateString("fr-FR", { day: "2-digit", month: "short" })}
          </p>
        )}
        {d.history && (
          <p className="ai-meta">
            Historique utilisé : {d.history.previous_matches} match(s) antérieur(s), fenêtre de {d.history.window} ; forme de l'équipe{" "}
            {d.history.team_form_prev5 === null ? "non calculable" : `${d.history.team_form_prev5} pt/match (${d.history.team_form_matches} matchs)`}
          </p>
        )}
        {d.warnings?.map((w) => <p key={w} className="ai-warning">{w}</p>)}
      </div>
    </ModuleCard>
  );
}

const MODEL_GROUPS: Record<string, string> = { DF: "défenseurs", MD: "milieux", FW: "attaquants" };

function ProfileCard({ module }: { module: AiModule<ProfileData> }) {
  const d = module.data;
  const position = d.position ? positionLabels[d.position as Position] ?? d.position : null;
  const group = d.role ? MODEL_GROUPS[d.role] ?? d.role : null;
  return (
    <ModuleCard
      title="Profil de jeu"
      icon={<Compass size={15} />}
      module={module}
      badge={<>{module.status === "atypical" && <Badge tone="amber">Atypique</Badge>}<Badge tone="slate">Exploratoire</Badge></>}
    >
      <div className="ai-profile">
        <dl className="ai-readings compact">
          {position && <div><dt>Poste enregistré</dt><dd>{position}</dd></div>}
          <div><dt>Profil statistique le plus proche</dt><dd><strong className="ai-profile-name">{d.profile}</strong>{group ? <small> parmi les 3 profils appris chez les {group}</small> : null}</dd></div>
        </dl>
        <p className="ai-note">
          Le nom du profil résume le style statistique moyen d'un groupe de joueurs d'apprentissage ; il ne remplace pas le poste
          enregistré et n'est pas une consigne tactique.
        </p>
        {d.traits?.length ? (
          <>
            <h5 className="ai-subhead">Tendances du profil type (pas les statistiques du joueur)</h5>
            <ul className="ai-traits">
              {d.traits.map((t) => (
                <li key={t.variable} className={t.z > 0 ? "up" : "down"}>{t.text}</li>
              ))}
            </ul>
          </>
        ) : null}
        <p className="ai-meta">
          {d.matches} matchs · {Math.round(d.minutes ?? 0)} min sur {Math.round((d.period_days ?? 365) / 30)} mois · distance au profil type
          au {Math.round(d.distance_percentile ?? 0)}ᵉ rang centile des joueurs d'apprentissage (un rang, pas une probabilité)
        </p>
        {d.warnings?.map((w) => <p key={w} className="ai-warning">{w}</p>)}
      </div>
    </ModuleCard>
  );
}

function VigilanceCard({ module }: { module: AiModule<VigilanceData> }) {
  const d = module.data;
  return (
    <ModuleCard title="Vigilance charge et récupération" icon={<ShieldAlert size={15} />} module={module} badge={<VigilanceLevelBadge level={d.level} />}>
      <ul className="ai-indicators">
        {d.indicators?.map((i) => (
          <li key={i.key}>
            <span>{i.label}</span>
            <strong>{i.value}{i.z !== undefined && i.z !== null ? ` (z ${i.z})` : ""}</strong>
            <small>{i.zone_label ?? i.rule}</small>
          </li>
        ))}
      </ul>
      {d.flags?.length ? (
        <ul className="ai-flags">{d.flags.map((f) => <li key={f.key}>{f.message}</li>)}</ul>
      ) : <p className="ai-meta">Aucun signal de vigilance.</p>}
      {d.warnings?.map((w) => <p key={w} className="ai-warning">{w}</p>)}
    </ModuleCard>
  );
}

function factorsOption(d: FatigueData): EChartsOption {
  const factors = [...(d.factors ?? [])].reverse();
  return {
    grid: { left: 150, right: 40, top: 10, bottom: 30 },
    xAxis: { type: "value", min: -6, max: 6, name: "écart z", nameLocation: "middle", nameGap: 22, splitLine: { lineStyle: { opacity: 0.4 } } },
    yAxis: { type: "category", data: factors.map((f) => f.label), axisTick: { show: false } },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const f = factors[(p as { dataIndex: number }).dataIndex];
        return `${f.explanation}<br/>Valeur ${f.value} · référence ${f.reference_median}`;
      },
    },
    series: [{
      type: "bar",
      barWidth: 12,
      data: factors.map((f) => ({
        value: f.z,
        itemStyle: {
          borderRadius: 4,
          color: !f.contributing ? "#94A3B8" : f.direction === "defavorable" ? "#EF4444" : f.direction === "favorable" ? "#10B981" : "#3B82F6",
        },
      })),
      markLine: { symbol: "none", silent: true, lineStyle: { type: "dashed", color: "#64748B" }, label: { show: false }, data: [{ xAxis: -2 }, { xAxis: 2 }] },
    }],
  };
}

function FatigueCard({ module }: { module: AiModule<FatigueData> }) {
  const d = module.data;
  return (
    <ModuleCard title="Écarts de fatigue et récupération" icon={<Activity size={15} />} module={module} badge={<FatigueLevelBadge level={d.level} />}>
      <p className="ai-meta">
        Questionnaire du {d.evaluated_date ? new Date(d.evaluated_date).toLocaleDateString("fr-FR") : "—"} comparé aux {d.window_days} jours précédents ·
        score {d.score} (seuils expérimentaux {d.thresholds?.unusual} / {d.thresholds?.marked})
      </p>
      <Chart option={factorsOption(d)} height={210} empty={!d.factors?.length} emptyLabel="Aucun facteur calculable" />
      <ul className="ai-legend">
        <li><i className="def" /> défavorable</li>
        <li><i className="fav" /> favorable</li>
        <li><i className="neu" /> |z| &lt; 2 : proche de l'habitude</li>
      </ul>
      {d.factors?.filter((f) => f.contributing).map((f) => <p key={f.variable} className="ai-factor">{f.explanation}</p>)}
      {d.warnings?.map((w) => <p key={w} className="ai-warning">{w}</p>)}
    </ModuleCard>
  );
}

export function AiRecommendationList({ data }: { data: AiInsights["recommendations"] }) {
  return (
    <SectionCard title="Recommandations personnalisées" icon={<Lightbulb size={15} />} subtitle={data.engine} className="ai-card ai-recos">
      {data.items.length ? (
        <ul className="reco-list">
          {data.items.map((r) => {
            const meta = PRIORITY[r.priority];
            return (
              <li key={r.id} className={`reco-card reco-${meta.css}`}>
                <span className="reco-icon"><Sparkles size={18} /></span>
                <div>
                  <div className="reco-head">
                    <strong>{r.title}</strong>
                    <Badge tone={meta.tone}>{meta.label}</Badge>
                    <Badge tone="slate">{CATEGORY[r.category]}</Badge>
                  </div>
                  <p>{r.description}</p>
                  <ul className="ai-triggers">{r.triggers.map((t) => <li key={t}>{t}</li>)}</ul>
                  <small>
                    Priorité : {r.priority_reason} · Sources : {r.source_labels.join(", ")} · Calcul du{" "}
                    {new Date(r.computed_at).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}
                  </small>
                </div>
              </li>
            );
          })}
        </ul>
      ) : <EmptyState compact title="Aucune recommandation" description="Aucun signal ne justifie une recommandation pour le moment." />}
      <p className="ai-disclaimer">{data.disclaimer}</p>
    </SectionCard>
  );
}

export function AiInsightsView({ data }: { data: AiInsights; audience?: Audience }) {
  const m = data.modules;
  return (
    <div className="ai-view">
      <div className="ai-banner">
        <BrainCircuit size={18} />
        <p>
          Résultats calculés le {new Date(data.computed_at).toLocaleString("fr-FR")} à partir des données autorisées. Modèles expérimentaux :
          ils aident l'échange avec le staff et ne remplacent ni son jugement ni un avis médical.
        </p>
      </div>
      <AiRecommendationList data={data.recommendations} />
      <div className="ai-grid">
        {m.fatigue && <FatigueCard module={m.fatigue} />}
        {m.vigilance && <VigilanceCard module={m.vigilance} />}
        {m.profile && <ProfileCard module={m.profile} />}
        {m.performance && <PerformanceCard module={m.performance} />}
      </div>
    </div>
  );
}

/** Onglet / section « Analyse IA » d'une fiche joueur (STAFF ou ADMIN). */
export function AiPlayerPanel({ playerId, scope }: { playerId: string; scope: "staff" | "admin" }) {
  const query = useQuery({
    queryKey: ["ai", scope, playerId],
    queryFn: () => (scope === "staff" ? aiApi.staffPlayer(playerId) : aiApi.adminPlayer(playerId)),
    staleTime: 60_000,
  });
  return (
    <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des résultats IA">
      {query.data && <AiInsightsView data={query.data} audience="staff" />}
    </QueryState>
  );
}

/** Synthese IA de l'effectif (tableau de bord STAFF). */
export function AiTeamOverviewCard({ teamId }: { teamId?: string }) {
  const query = useQuery({ queryKey: ["ai", "staff-overview", teamId ?? "all"], queryFn: () => aiApi.staffOverview(teamId), staleTime: 60_000, retry: false });
  const forbidden = (query.error as { response?: { status?: number } } | null)?.response?.status === 403;
  if (forbidden) return null;
  return (
    <SectionCard title="Analyse IA de l'effectif" icon={<BrainCircuit size={15} />} subtitle="Profil de jeu, écarts aux habitudes et vigilance selon votre profil" className="ai-card">
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des résultats IA">
        {query.data && (query.data.players.length ? (
          <div className="table-scroll">
            <table className="data-table ai-table">
              <thead>
                <tr>
                  <th>Joueur</th>
                  {query.data.modules.includes("profile") && <th>Profil statistique (K-Means)</th>}
                  {query.data.modules.includes("fatigue") && <th>Écarts de fatigue</th>}
                  {query.data.modules.includes("vigilance") && <th>Vigilance</th>}
                </tr>
              </thead>
              <tbody>
                {query.data.players.map((row) => (
                  <tr key={row.player.id}>
                    <td><Link to={`/staff/joueurs/${row.player.id}`}>{row.player.name}</Link> <small className="ai-muted">{row.player.position}</small></td>
                    {query.data.modules.includes("profile") && <td>{row.profile ?? <span className="ai-muted">{STATUS_LABELS[row.profile_status ?? ""] ?? "—"}</span>}</td>}
                    {query.data.modules.includes("fatigue") && <td>{row.fatigue_level ? <FatigueLevelBadge level={row.fatigue_level} /> : <span className="ai-muted">{STATUS_LABELS[row.fatigue_status ?? ""] ?? "—"}</span>}</td>}
                    {query.data.modules.includes("vigilance") && <td><VigilanceLevelBadge level={row.vigilance_level} /></td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <EmptyState compact title="Aucun joueur" description="Aucun joueur actif dans vos équipes affectées." />)}
        {query.data?.modules.includes("profile") && (
          <p className="ai-disclaimer">Profil statistique : style le plus proche parmi 3 profils appris dans le groupe de postes du joueur (exploratoire). Le poste enregistré figure à côté du nom ; le nom du profil ne le remplace pas.</p>
        )}
      </QueryState>
    </SectionCard>
  );
}


/* ------------------------------------------------------------------ presentation des quatre modules (ADMIN) */

type ModuleKey = "performance" | "vigilance" | "profile" | "fatigue";

/** Textes alignes sur les conclusions des phases ML (docs/ml/) et sur le Coach Assistant (chatbot/analyses.py, AI_MODULES). */
const MODULES: { key: ModuleKey; artifact?: string; name: string; maturity: string; icon: ReactNode; objective: string; how: string; data: string; limit: string }[] = [
  {
    key: "performance", artifact: "performance", name: "Estimation de performance", maturity: "Expérimental", icon: <Gauge size={16} />,
    objective: "Estimer la note PlayeRank du prochain match d'un joueur à partir de ses matchs précédents.",
    how: "Modèle d'apprentissage (gradient boosting) entraîné sur des données publiques de matchs professionnels.",
    data: "Statistiques des matchs précédents du joueur et forme récente de l'équipe (gardiens non couverts).",
    limit: "Capacité prédictive limitée (R² 0,023 sur le test). L'échelle PlayeRank n'est ni l'IPG ni une note sur 100 ; l'erreur absolue moyenne (0,0117) n'est pas un intervalle de confiance individuel.",
  },
  {
    key: "vigilance", name: "Vigilance charge et récupération", maturity: "Règles, sans modèle prédictif", icon: <ShieldAlert size={16} />,
    objective: "Signaler au staff les situations de charge ou de récupération à examiner.",
    how: "Règles déterministes documentées : ACWR (Acute:Chronic Workload Ratio), monotonie, questionnaires de bien-être.",
    data: "Charge d'entraînement (sRPE) et questionnaires quotidiens.",
    limit: "Aucun modèle de blessure n'a été validé (aucun ne se distingue du hasard sur le jeu TACKLE) : aucune probabilité de blessure n'est calculée.",
  },
  {
    key: "profile", artifact: "profiling", name: "Profil de jeu", maturity: "Exploratoire", icon: <Compass size={16} />,
    objective: "Situer le style statistique d'un joueur parmi 3 profils appris dans son groupe de postes.",
    how: "Regroupement non supervisé K-Means (k = 3) par groupe de postes : défenseurs, milieux, attaquants.",
    data: "Moyennes par 90 minutes sur 12 mois, au moins 10 matchs et 900 minutes (gardiens non couverts).",
    limit: "Profils peu séparés (silhouettes 0,18 à 0,23). Le nom d'un profil décrit un style statistique, pas le poste réel du joueur ni une consigne tactique.",
  },
  {
    key: "fatigue", artifact: "fatigue", name: "Écarts de fatigue", maturity: "Expérimental", icon: <Activity size={16} />,
    objective: "Repérer un questionnaire inhabituel par rapport aux habitudes du joueur.",
    how: "Écarts statistiques robustes (z) et score combiné, seuils issus du jeu public SoccerMon (5,07 et 6,66).",
    data: "Questionnaire du jour et 28 jours d'historique de questionnaires du joueur.",
    limit: "Seuils non validés cliniquement. Un écart n'est ni un diagnostic ni une mesure physiologique de la fatigue.",
  },
];

const GROUPS: Record<string, { label: string; color: string }> = {
  DF: { label: "défenseurs", color: "#3B82F6" },
  MD: { label: "milieux", color: "#10B981" },
  FW: { label: "attaquants", color: "#8B5CF6" },
};
const LEVEL_COLORS: Record<string, string> = {
  normal: "#10B981", vigilance: "#F59E0B", attention: "#EF4444",
  habituel: "#10B981", ecart_favorable: "#3B82F6", ecart_inhabituel: "#F59E0B", ecart_marque: "#EF4444",
  ok: "#10B981", atypical: "#F59E0B",
};
const PROFILE_STATUS: Record<string, string> = { ok: "Profil attribué", atypical: "Profil atypique (indicatif)" };

function sum(values: Record<string, number> | undefined): number {
  return Object.values(values ?? {}).reduce((a, b) => a + b, 0);
}

/** Barres horizontales de comptages : libelle sur l'axe et valeur au bout de la barre (l'identite ne repose jamais sur la couleur seule). */
function countsOption(rows: { label: string; value: number; color: string }[]): EChartsOption {
  const data = [...rows].reverse();
  return {
    grid: { left: 8, right: 36, top: 6, bottom: 6, containLabel: true },
    xAxis: { type: "value", minInterval: 1, splitLine: { lineStyle: { color: "#F1F5F9" } }, axisLabel: { color: "#64748B", fontSize: 11 } },
    yAxis: { type: "category", data: data.map((r) => r.label), axisTick: { show: false }, axisLine: { lineStyle: { color: "#E2E8F0" } }, axisLabel: { color: "#334155", fontSize: 11.5 } },
    tooltip: { trigger: "item", formatter: (p: unknown) => { const r = data[(p as { dataIndex: number }).dataIndex]; return `${r.label} : ${r.value} joueur${r.value > 1 ? "s" : ""}`; } },
    series: [{
      type: "bar", barMaxWidth: 16,
      label: { show: true, position: "right", color: "#334155", fontSize: 11.5, fontWeight: 600 },
      data: data.map((r) => ({ value: r.value, itemStyle: { color: r.color, borderRadius: [0, 4, 4, 0] } })),
    }],
  };
}

function rowsFrom(values: Record<string, number> | undefined, labels: Record<string, string>, order: string[]) {
  return Object.entries(values ?? {})
    .sort(([a], [b]) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99))
    .map(([k, v]) => ({ label: labels[k] ?? STATUS_LABELS[k] ?? k, value: v, color: LEVEL_COLORS[k] ?? "#64748B" }));
}

function ChartBlock({ title, note, rows }: { title: string; note: string; rows: { label: string; value: number; color: string }[] }) {
  return (
    <div className="ai-chart-block">
      <h4>{title}</h4>
      <Chart option={countsOption(rows)} height={Math.max(130, rows.length * 34 + 24)} empty={!rows.length} emptyLabel="Aucun joueur évalué" />
      <p>{note}</p>
    </div>
  );
}

function moduleState(key: ModuleKey, data: AiAdminOverview): { tone: BadgeTone; label: string } {
  const spec = MODULES.find((m) => m.key === key)!;
  if (!spec.artifact) return { tone: "green", label: "Opérationnel" };
  const art = data.status.modules[spec.artifact];
  if (!art) return { tone: "slate", label: "Non installé" };
  if (art.error) return { tone: "red", label: "Erreur de chargement" };
  return art.present ? { tone: "green", label: "Opérationnel" } : { tone: "amber", label: "Modèle absent" };
}

function moduleResult(key: ModuleKey, data: AiAdminOverview): string {
  const n = data.players_analysed;
  const st = data.statuses;
  if (key === "performance") return "Calcul à la demande dans la fiche IA d'un joueur ; aucun agrégat affiché, car l'écart entre deux joueurs est souvent inférieur à l'erreur du modèle.";
  if (key === "profile") {
    const ok = (st.profile?.ok ?? 0) + (st.profile?.atypical ?? 0);
    const other = n - ok;
    return `${ok} joueur${ok > 1 ? "s" : ""} actif${ok > 1 ? "s" : ""} sur ${n} avec un profil attribué${other ? ` ; ${other} non évalué${other > 1 ? "s" : ""} (gardiens ou historique insuffisant)` : ""}.`;
  }
  if (key === "vigilance") {
    const total = sum(data.vigilance_levels);
    const flagged = (data.vigilance_levels.vigilance ?? 0) + (data.vigilance_levels.attention ?? 0);
    return `${total} joueur${total > 1 ? "s" : ""} évalué${total > 1 ? "s" : ""} sur ${n} ; ${flagged} au niveau vigilance ou attention.`;
  }
  const total = sum(data.fatigue_levels);
  const unusual = (data.fatigue_levels.ecart_inhabituel ?? 0) + (data.fatigue_levels.ecart_marque ?? 0);
  return `${total} questionnaire${total > 1 ? "s" : ""} récent${total > 1 ? "s" : ""} évalué${total > 1 ? "s" : ""} sur ${n} joueurs actifs ; ${unusual} écart${unusual > 1 ? "s" : ""} inhabituel${unusual > 1 ? "s" : ""} ou marqué${unusual > 1 ? "s" : ""}.`;
}

function ModuleCards({ data }: { data: AiAdminOverview }) {
  return (
    <div className="ai-module-cards">
      {MODULES.map((m) => {
        const state = moduleState(m.key, data);
        return (
          <article key={m.key} className="ai-module-card">
            <header>
              <span className="ai-module-icon">{m.icon}</span>
              <div>
                <h4>{m.name}</h4>
                <div className="ai-module-badges">
                  <Badge tone={state.tone} dot>{state.label}</Badge>
                  <Badge tone="slate">{m.maturity}</Badge>
                </div>
              </div>
            </header>
            <dl>
              <div><dt>Objectif</dt><dd>{m.objective}</dd></div>
              <div><dt>Fonctionnement</dt><dd>{m.how}</dd></div>
              <div><dt>Données</dt><dd>{m.data}</dd></div>
              <div><dt>Résultats actuels</dt><dd>{moduleResult(m.key, data)}</dd></div>
              <div className="limit"><dt>Limites</dt><dd>{m.limit}</dd></div>
            </dl>
          </article>
        );
      })}
    </div>
  );
}

function TechnicalDetails({ data }: { data: AiAdminOverview }) {
  return (
    <details className="ai-limits ai-technical">
      <summary><Info size={13} /> Détails techniques</summary>
      <ul>
        {Object.entries(data.status.modules).map(([name, m]) => (
          <li key={name}>
            <strong>{name}</strong> : {m.error ? "erreur de chargement" : m.present ? (m.loaded ? "chargé en mémoire" : "présent, chargé à la première demande") : "absent"}
            {" · "}<code>{m.artifact}</code>
          </li>
        ))}
        <li>Vigilance : règles déterministes, sans artefact appris.</li>
        <li>Versions : {Object.entries(data.status.versions).map(([k, v]) => `${k} ${v ?? "—"}`).join(" · ")}</li>
        {data.status.notes.map((n) => <li key={n}>{n}</li>)}
      </ul>
    </details>
  );
}

function OverviewCharts({ data }: { data: AiAdminOverview }) {
  const groups = data.profile_groups ?? {};
  const profileRows = Object.keys(groups).length
    ? ["DF", "MD", "FW", ...Object.keys(groups).filter((g) => !GROUPS[g])].flatMap((g) =>
        Object.entries(groups[g] ?? {}).sort((a, b) => b[1] - a[1])
          .map(([name, v]) => ({ label: `${name} (${GROUPS[g]?.label ?? g})`, value: v, color: GROUPS[g]?.color ?? "#64748B" })))
    : Object.entries(data.profiles).map(([name, v]) => ({ label: name, value: v, color: "#3B82F6" }));
  return (
    <div className="ai-chart-grid">
      <ChartBlock title="Répartition des profils de jeu" rows={profileRows}
                  note="Entre parenthèses : groupe de postes du modèle. Un profil nommé « Latéral offensif » chez les défenseurs décrit un style statistique (volume de passes, centres…), pas le poste réel du joueur." />
      <ChartBlock title="Statuts du profilage" rows={rowsFrom(data.statuses.profile, PROFILE_STATUS, ["ok", "atypical", "insufficient_history", "position_not_covered", "position_unknown"])}
                  note={`${data.players_analysed} joueurs actifs. Les gardiens ne sont pas couverts par le modèle.`} />
      <ChartBlock title="Écarts de fatigue" rows={rowsFrom(data.fatigue_levels, Object.fromEntries(Object.entries(FATIGUE_LEVELS).map(([k, v]) => [k, v.label])), ["habituel", "ecart_favorable", "ecart_inhabituel", "ecart_marque"])}
                  note="Questionnaires récents uniquement (au plus 2 jours). Indicateur statistique, pas un diagnostic." />
      <ChartBlock title="Niveaux de vigilance" rows={rowsFrom(data.vigilance_levels, Object.fromEntries(Object.entries(VIGILANCE_LEVELS).map(([k, v]) => [k, v.label])), ["normal", "vigilance", "attention"])}
                  note="Règles de charge et de récupération, sans probabilité de blessure." />
    </div>
  );
}

/** Etat des quatre modules IA et agregats anonymes (ADMIN). `compact` : version courte du tableau de bord. */
export function AiAdminOverviewCard({ variant = "full" }: { variant?: "full" | "compact" }) {
  const query = useQuery({ queryKey: ["ai", "admin-overview"], queryFn: aiApi.adminOverview, staleTime: 60_000 });
  const data = query.data;
  const computed = data ? new Date(data.computed_at).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
  if (variant === "compact") {
    return (
      <SectionCard title="Intelligence artificielle" icon={<BrainCircuit size={15} />} subtitle="État des quatre modules et agrégats anonymes" className="ai-card"
                   actions={<Link className="panel-link" to="/admin/predictions">Voir le détail</Link>}>
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des agrégats IA">
          {data && (
            <ul className="ai-modules">
              {MODULES.map((m) => {
                const state = moduleState(m.key, data);
                return (
                  <li key={m.key}>
                    <span className="ai-module-icon small">{m.icon}</span>
                    <strong>{m.name}</strong>
                    <Badge tone={state.tone} dot>{state.label}</Badge>
                    <small>{moduleResult(m.key, data)}</small>
                  </li>
                );
              })}
            </ul>
          )}
        </QueryState>
      </SectionCard>
    );
  }
  return (
    <>
      <SectionCard title="Les quatre modules" icon={<BrainCircuit size={15} />} className="ai-card"
                   subtitle={data ? `État réel calculé le ${computed} sur ${data.players_analysed} joueurs actifs, sans liste nominative` : "État réel des modules"}>
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des agrégats IA">
          {data && (
            <>
              <ModuleCards data={data} />
              <TechnicalDetails data={data} />
            </>
          )}
        </QueryState>
      </SectionCard>
      <SectionCard title="Résultats agrégés" icon={<Sparkles size={15} />} className="ai-card"
                   subtitle="Nombre de joueurs actifs par résultat, sans nom ni équipe (données de l'API IA)">
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des agrégats IA">
          {data && <OverviewCharts data={data} />}
        </QueryState>
      </SectionCard>
    </>
  );
}
