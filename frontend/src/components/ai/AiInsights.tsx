import { useQuery } from "@tanstack/react-query";
import type { EChartsOption } from "echarts";
import { Activity, BrainCircuit, Compass, Gauge, Info, Lightbulb, ShieldAlert, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import type { ReactNode } from "react";
import { aiApi, type AiInsights, type AiModule, type AiRecommendation, type FatigueData, type PerformanceData, type ProfileData, type VigilanceData } from "../../lib/aiApi";
import { SectionCard } from "../player/PlayerUI";
import { Badge, type BadgeTone } from "../ui/Badge";
import { Chart } from "../ui/Chart";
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
  return (
    <ModuleCard title="Estimation expérimentale" icon={<Gauge size={15} />} module={module} badge={<Badge tone="violet">Expérimental</Badge>}>
      <div className="ai-perf">
        <div className="ai-perf-value">
          <strong>{d.prediction?.toFixed(4)}</strong>
          <span>note PlayeRank estimée (échelle propre, ni IPG ni note sur 100) · erreur absolue moyenne du test {d.reference?.test_mae.toFixed(4)}, pas un intervalle de confiance</span>
        </div>
        <p className="ai-perf-band">{d.band_label}</p>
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

function ProfileCard({ module }: { module: AiModule<ProfileData> }) {
  const d = module.data;
  return (
    <ModuleCard
      title="Profil de jeu"
      icon={<Compass size={15} />}
      module={module}
      badge={module.status === "atypical" ? <Badge tone="amber">Atypique</Badge> : undefined}
    >
      <div className="ai-profile">
        <strong className="ai-profile-name">{d.profile}</strong>
        <ul className="ai-traits">
          {d.traits?.map((t) => (
            <li key={t.variable} className={t.z > 0 ? "up" : "down"}>{t.text}</li>
          ))}
        </ul>
        <p className="ai-meta">
          {d.matches} matchs · {Math.round(d.minutes ?? 0)} min sur {Math.round((d.period_days ?? 365) / 30)} mois · distance au profil type au {Math.round(d.distance_percentile ?? 0)}ᵉ rang centile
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
                  {query.data.modules.includes("profile") && <th>Profil de jeu</th>}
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
      </QueryState>
    </SectionCard>
  );
}

function Counts({ title, values, labels }: { title: string; values: Record<string, number>; labels?: Record<string, { label: string }> }) {
  const entries = Object.entries(values);
  return (
    <div className="ai-counts">
      <span>{title}</span>
      {entries.length ? (
        <ul>{entries.map(([k, v]) => <li key={k}><b>{v}</b> {labels?.[k]?.label ?? STATUS_LABELS[k] ?? k}</li>)}</ul>
      ) : <small className="ai-muted">Aucun résultat disponible</small>}
    </div>
  );
}

/** Etat des modules et agregats operationnels (tableau de bord ADMIN). */
export function AiAdminOverviewCard() {
  const query = useQuery({ queryKey: ["ai", "admin-overview"], queryFn: aiApi.adminOverview, staleTime: 60_000 });
  return (
    <SectionCard title="Modules IA" icon={<BrainCircuit size={15} />} subtitle="État des modèles et agrégats (sans liste nominative)" className="ai-card">
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des agrégats IA">
        {query.data && (
          <>
            <ul className="ai-modules">
              {Object.entries(query.data.status.modules).map(([name, m]) => (
                <li key={name}>
                  <strong>{name}</strong>
                  <Badge tone={m.error ? "red" : m.present ? "green" : "amber"}>{m.error ? "Erreur" : m.present ? (m.loaded ? "Chargé" : "Disponible") : "Absent"}</Badge>
                  <small>{m.artifact}</small>
                </li>
              ))}
            </ul>
            <div className="ai-counts-grid">
              <Counts title={`Profils de jeu (${query.data.players_analysed} joueurs actifs)`} values={query.data.profiles} />
              <Counts title="Statuts du profilage" values={query.data.statuses.profile ?? {}} labels={{ ok: { label: "attribués" }, atypical: { label: "atypiques" } }} />
              <Counts title="Écarts de fatigue" values={query.data.fatigue_levels} labels={FATIGUE_LEVELS} />
              <Counts title="Vigilance" values={query.data.vigilance_levels} labels={VIGILANCE_LEVELS} />
            </div>
            <p className="ai-disclaimer">scikit-learn {query.data.status.versions["scikit-learn"]} · {query.data.status.notes.join(" ")}</p>
          </>
        )}
      </QueryState>
    </SectionCard>
  );
}
