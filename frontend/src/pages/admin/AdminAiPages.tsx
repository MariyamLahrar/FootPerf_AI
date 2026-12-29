import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { EChartsOption } from "echarts";
import { AlertTriangle, BellRing, BrainCircuit, Info, RefreshCw, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { AiAdminOverviewCard, AiPlayerPanel } from "../../components/ai/AiInsights";
import { SectionCard } from "../../components/player/PlayerUI";
import { Badge } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, SelectInput } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { adminApi } from "../../lib/adminApi";
import { aiApi } from "../../lib/aiApi";

/** ADMIN : les quatre modules IA (etat reel, resultats agreges anonymes) et fiche IA d'un joueur (sans bien-etre ni donnee medicale). */
export function AdminPredictionsPage() {
  const [playerId, setPlayerId] = useState("");
  const players = useQuery({ queryKey: ["admin", "players", "ai-select"], queryFn: () => adminApi.players({ page_size: "200", status: "active" }) });
  const options = (players.data?.items ?? []).map((p) => ({ value: p.id, label: `${p.first_name} ${p.last_name}` }));
  return (
    <div className="module-page">
      <PageHeader eyebrow="Analyse" title="Intelligence artificielle et aide à la décision"
                  description="Quatre modules expérimentaux d'aide à l'analyse : ce qu'ils font, leur état réel, leurs résultats agrégés et leurs limites. Ils éclairent le jugement du staff sans le remplacer." />
      <AiAdminOverviewCard />
      <SectionCard title="Fiche IA d'un joueur" icon={<BrainCircuit size={15} />}
                   subtitle="Estimation de performance et profil de jeu ; la vigilance, les écarts de fatigue et le bien-être individuels sont réservés au staff habilité">
        <Field label="Joueur">
          <SelectInput value={playerId} onChange={(e) => setPlayerId(e.target.value)} options={options} placeholder="Choisir un joueur actif" />
        </Field>
        <div className="ai-player-slot">
          {playerId ? <AiPlayerPanel playerId={playerId} scope="admin" /> : (
            <EmptyState compact title="Aucun joueur sélectionné" description="Le calcul est fait à la demande, pour le joueur choisi uniquement." />
          )}
        </div>
      </SectionCard>
    </div>
  );
}

const VIGILANCE: Record<string, { label: string; color: string }> = {
  normal: { label: "Normal", color: "#10B981" }, vigilance: { label: "Vigilance", color: "#F59E0B" }, attention: { label: "Attention", color: "#EF4444" },
};
const FATIGUE: Record<string, { label: string; color: string }> = {
  habituel: { label: "Habituel", color: "#10B981" }, ecart_favorable: { label: "Écart favorable", color: "#3B82F6" },
  ecart_inhabituel: { label: "Écart inhabituel", color: "#F59E0B" }, ecart_marque: { label: "Écart marqué", color: "#EF4444" },
};

function stamp(value: number | string | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** Barres horizontales anonymes : libelle sur l'axe, valeur au bout de la barre (jamais la couleur seule). */
function levelsOption(values: Record<string, number>, meta: Record<string, { label: string; color: string }>): EChartsOption {
  const rows = Object.keys(meta).filter((k) => values[k] !== undefined).map((k) => ({ ...meta[k], value: values[k] }))
    .concat(Object.keys(values).filter((k) => !meta[k]).map((k) => ({ label: k, color: "#64748B", value: values[k] }))).reverse();
  return {
    grid: { left: 8, right: 36, top: 6, bottom: 6, containLabel: true },
    xAxis: { type: "value", minInterval: 1, splitLine: { lineStyle: { color: "#F1F5F9" } }, axisLabel: { color: "#64748B", fontSize: 11 } },
    yAxis: { type: "category", data: rows.map((r) => r.label), axisTick: { show: false }, axisLine: { lineStyle: { color: "#E2E8F0" } }, axisLabel: { color: "#334155", fontSize: 11.5 } },
    tooltip: { trigger: "item", formatter: (p: unknown) => { const r = rows[(p as { dataIndex: number }).dataIndex]; return `${r.label} : ${r.value} joueur${r.value > 1 ? "s" : ""}`; } },
    series: [{
      type: "bar", barMaxWidth: 16,
      label: { show: true, position: "right", color: "#334155", fontSize: 11.5, fontWeight: 600 },
      data: rows.map((r) => ({ value: r.value, itemStyle: { color: r.color, borderRadius: [0, 4, 4, 0] } })),
    }],
  };
}

/** ADMIN : points d'attention operationnels et comptages anonymes (aucune alerte individuelle de bien-etre). */
export function AdminAlertsPage() {
  const dashboard = useQuery({ queryKey: ["admin", "dashboard", "alerts"], queryFn: () => adminApi.dashboard() });
  const overview = useQuery({ queryKey: ["ai", "admin-overview"], queryFn: aiApi.adminOverview, staleTime: 60_000 });
  const items = dashboard.data?.attention ?? [];
  const urgent = items.filter((i) => i.level === "attention");
  const infos = items.filter((i) => i.level !== "attention");
  const refreshing = dashboard.isFetching || overview.isFetching;
  const refresh = () => { void dashboard.refetch(); void overview.refetch(); };
  return (
    <div className="module-page">
      <PageHeader eyebrow="Analyse" title="Alertes"
                  description="Points d'attention de la plateforme et agrégats anonymes des modules IA. Les alertes individuelles relèvent du staff des équipes concernées."
                  actions={<button type="button" className="btn btn-ghost" onClick={refresh} disabled={refreshing}><RefreshCw size={14} className={refreshing ? "alerts-spin" : ""} /> Actualiser</button>} />
      <p className="alerts-refresh">
        Dernière actualisation : points d'attention {stamp(dashboard.dataUpdatedAt)} · agrégats IA {stamp(overview.data?.computed_at)}
      </p>
      <div className="alerts-summary">
        <div className="alerts-kpi attention"><AlertTriangle size={16} /><strong>{dashboard.data ? urgent.length : "—"}</strong><span>point{urgent.length > 1 ? "s" : ""} à traiter</span></div>
        <div className="alerts-kpi info"><Info size={16} /><strong>{dashboard.data ? infos.length : "—"}</strong><span>pour information</span></div>
        <div className="alerts-kpi neutral"><ShieldCheck size={16} /><strong>{overview.data ? overview.data.players_analysed : "—"}</strong><span>joueurs actifs dans les agrégats IA</span></div>
      </div>
      <SectionCard title="Points d'attention opérationnels" icon={<BellRing size={15} />} subtitle="Comptes, affectations, calendrier et disponibilité (motifs médicaux non détaillés)">
        <QueryState isLoading={dashboard.isLoading} error={dashboard.error} onRetry={() => void dashboard.refetch()} label="Chargement des points d'attention">
          {dashboard.data && (items.length ? (
            <div className="alerts-groups">
              {[{ key: "attention", title: "À traiter", list: urgent }, { key: "info", title: "Pour information", list: infos }].filter((g) => g.list.length).map((g) => (
                <div key={g.key} className={`alerts-group ${g.key}`}>
                  <h4>{g.title} <span>({g.list.length})</span></h4>
                  <ul className="alerts-list">
                    {g.list.map((item, i) => (
                      <li key={i} className={item.level}>
                        <span className={`alert-dot ${item.level}`} />
                        <span className="dash-row-copy">
                          <strong>{item.link ? <Link to={item.link}>{item.title}</Link> : item.title}</strong>
                          {item.detail && <small>{item.detail}</small>}
                        </span>
                        <Badge tone={item.level === "attention" ? "amber" : "blue"}>{item.level === "attention" ? "Attention" : "Information"}</Badge>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : <EmptyState compact title="Rien à signaler" description="Aucun point d'attention détecté sur la plateforme." />)}
        </QueryState>
      </SectionCard>
      <SectionCard title="Modules IA : comptages anonymes" icon={<ShieldCheck size={15} />} subtitle="Nombre de joueurs actifs par niveau, sans nom ni équipe">
        <QueryState isLoading={overview.isLoading} error={overview.error} onRetry={() => void overview.refetch()} label="Calcul des agrégats IA">
          {overview.data && (
            <div className="ai-chart-grid two">
              <div className="ai-chart-block">
                <h4>Vigilance charge et récupération</h4>
                <Chart option={levelsOption(overview.data.vigilance_levels, VIGILANCE)} height={140} empty={!Object.keys(overview.data.vigilance_levels).length} emptyLabel="Aucun joueur évalué" />
                <p>Règles documentées (ACWR, monotonie, questionnaires) ; aucune probabilité de blessure.</p>
              </div>
              <div className="ai-chart-block">
                <h4>Écarts de fatigue</h4>
                <Chart option={levelsOption(overview.data.fatigue_levels, FATIGUE)} height={160} empty={!Object.keys(overview.data.fatigue_levels).length} emptyLabel="Aucun questionnaire récent évalué" />
                <p>Écart aux habitudes de chaque joueur sur un questionnaire récent ; pas un diagnostic.</p>
              </div>
            </div>
          )}
          <p className="ai-disclaimer">Indicateurs expérimentaux sans valeur médicale ; aucune donnée de bien-être individuelle n'est transmise à l'administrateur.</p>
        </QueryState>
      </SectionCard>
    </div>
  );
}
