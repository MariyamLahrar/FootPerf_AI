import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  Activity,
  BellRing,
  CalendarClock,
  ChartNoAxesCombined,
  Dumbbell,
  FileBarChart,
  HeartPulse,
  KeyRound,
  LogIn,
  PieChart,
  Shield,
  ShieldCheck,
  Swords,
  Trophy,
  UserCheck,
  UserCog,
  UserPlus,
  UsersRound,
  UserX,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { AiAdminOverviewCard } from "../../components/ai/AiInsights";
import { BarChart, DonutChart } from "../../components/charts";
import { DashHero, DashSkeleton, FormStrip, Panel, PanelLink, QuickActions, Segmented, type QuickAction } from "../../components/dashboard/Dash";
import { Chart, axisStyle, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { QueryState } from "../../components/ui/QueryState";
import { adminApi } from "../../lib/adminApi";
import { formatDateTime, formatShortDate, relativeTime, roleLabels, trainingTypeLabels } from "../../lib/format";

const QUICK_ACTIONS: QuickAction[] = [
  { to: "/admin/joueurs", label: "Joueurs", description: "Créer et gérer les profils", icon: UserPlus },
  { to: "/admin/equipes", label: "Équipes", description: "Effectifs et affectations", icon: Shield },
  { to: "/admin/staff", label: "Staff", description: "Membres et profils", icon: UserCog },
  { to: "/admin/utilisateurs", label: "Comptes", description: "Accès à la plateforme", icon: KeyRound },
  { to: "/admin/matchs", label: "Matchs", description: "Calendrier et résultats", icon: Swords },
  { to: "/admin/entrainements", label: "Entraînements", description: "Séances planifiées", icon: Dumbbell },
  { to: "/admin/disponibilite", label: "Disponibilité", description: "Absences en cours", icon: HeartPulse },
  { to: "/admin/rapports", label: "Rapports", description: "Exports PDF / CSV", icon: FileBarChart },
];

const RESULT_COLORS = { W: "#10B981", D: "#F59E0B", L: "#EF4444" } as const;
const ROLE_COLORS = ["#0F172A", "#3B82F6", "#10B981"];
const MONTHS = new Intl.DateTimeFormat("fr-FR", { month: "short", year: "2-digit" });
const monthKey = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
const monthLabel = (key: string) => MONTHS.format(new Date(`${key}-01T00:00:00`));

export function AdminDashboard() {
  const [teamId, setTeamId] = useState("");
  const [season, setSeason] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [activityView, setActivityView] = useState<"both" | "matches" | "trainings">("both");
  const query = useQuery({
    queryKey: ["dashboard", "admin", teamId, season, dateFrom, dateTo],
    queryFn: () => adminApi.dashboard({ team_id: teamId, season, date_from: dateFrom, date_to: dateTo }),
    placeholderData: keepPreviousData,
  });
  const data = query.data;
  const filtered = Boolean(teamId || season || dateFrom || dateTo);

  // Mois courant / precedent : variations calculees sur les comptages reels (sans filtre de dates).
  const monthly = useMemo(() => {
    const rows = data?.charts.monthly ?? [];
    const map = new Map(rows.map((r) => [r.month, r]));
    const now = new Date();
    const current = monthKey(now);
    const previous = monthKey(new Date(now.getFullYear(), now.getMonth() - 1, 1));
    const canCompare = !dateFrom && !dateTo && rows.length > 0;
    return {
      rows,
      current: map.get(current),
      previous: map.get(previous),
      canCompare,
      trendMatches: rows.slice(-8).map((r) => r.matches),
      trendTrainings: rows.slice(-8).map((r) => r.trainings),
    };
  }, [data, dateFrom, dateTo]);

  const events = useMemo(() => {
    if (!data) return [];
    const list = [
      ...data.upcoming_matches.map((m) => ({ kind: "match" as const, id: m.id, at: m.kickoff_at, title: `${m.team_name} ${m.is_home ? "vs" : "@"} ${m.opponent}`, sub: m.competition ?? "Match", to: `/admin/matchs/${m.id}` })),
      ...data.upcoming_trainings.map((t) => ({ kind: "training" as const, id: t.id, at: t.starts_at, title: `${trainingTypeLabels[t.type]} · ${t.team_name}`, sub: `${t.duration_min} min${t.objective ? ` · ${t.objective}` : ""}`, to: `/admin/entrainements/${t.id}` })),
    ];
    return list.sort((a, b) => a.at.localeCompare(b.at)).slice(0, 6);
  }, [data]);

  const delta = (key: "matches" | "trainings") =>
    monthly.canCompare && monthly.previous ? { value: (monthly.current?.[key] ?? 0) - monthly.previous[key], label: "vs mois précédent", digits: 0 } : undefined;
  const record = data ? { W: 0, D: 0, L: 0, ...Object.fromEntries((["W", "D", "L"] as const).map((r) => [r, data.charts.results.filter((x) => x.result === r).length])) } : null;

  return (
    <div className="dash dashboard-page">
      <DashHero
        className="admin-hero"
        eyebrow={<><ChartNoAxesCombined size={13} /> Centre de pilotage · ADMIN</>}
        title="Vue d’ensemble de la plateforme"
        subtitle="Effectifs, activité sportive, comptes et disponibilité, calculés en temps réel depuis PostgreSQL. Les motifs médicaux ne sont jamais détaillés."
        chips={
          <>
            <span className="hero-chip is-green"><i className="live-dot" /> {query.data?.scope?.data_label ?? "Données de la plateforme"}</span>
            {data && <span className="hero-chip"><Shield size={12} /> {data.kpis.teams} équipe(s) active(s)</span>}
            {record && data && data.charts.results.length > 0 && <span className="hero-chip"><Trophy size={12} /> {record.W} V · {record.D} N · {record.L} D</span>}
          </>
        }
        side={
          <div className="filter-bar" aria-label="Filtres du tableau de bord">
            <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={(data?.filters.teams ?? []).map((t) => ({ value: t.id, label: `${t.name} · ${t.season}` }))} onChange={(e) => setTeamId(e.target.value)} />
            <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={(data?.filters.seasons ?? []).map((s) => ({ value: s, label: s }))} onChange={(e) => setSeason(e.target.value)} />
            <TextInput type="date" aria-label="Date de début" value={dateFrom} max={dateTo || undefined} onChange={(e) => setDateFrom(e.target.value)} />
            <TextInput type="date" aria-label="Date de fin" value={dateTo} min={dateFrom || undefined} onChange={(e) => setDateTo(e.target.value)} />
            {filtered && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setTeamId(""); setSeason(""); setDateFrom(""); setDateTo(""); }}>
                <X size={14} /> Réinitialiser
              </button>
            )}
          </div>
        }
      />

      <QuickActions items={QUICK_ACTIONS} label="Actions administratives" />

      {query.isLoading ? (
        <DashSkeleton />
      ) : (
        <QueryState isLoading={false} error={query.error} onRetry={() => void query.refetch()}>
          {data && (
            <>
              <div className={`kpi-grid kpi-grid-4${query.isFetching ? " is-refreshing" : ""}`}>
                <KpiCard label="Joueurs" value={data.kpis.players} icon={UsersRound} footnote="Profils sportifs actifs" to="/admin/joueurs" hint="Joueurs au statut actif (y compris non affectés lorsque aucun filtre d’équipe n’est appliqué)." />
                <KpiCard label="Équipes" value={data.kpis.teams} icon={Shield} tone="blue" footnote="Équipes actives" to="/admin/equipes" />
                <KpiCard label="Membres STAFF" value={data.kpis.staff} icon={UserCheck} tone="violet" footnote={data.scope?.filtered ? "Affectés aux équipes filtrées" : "Membres actifs"} to="/admin/staff" hint="Avec un filtre d’équipe ou de saison : membres du staff affectés à ces équipes. Un membre affecté à plusieurs équipes est compté une fois." />
                <KpiCard label="Comptes actifs" value={data.kpis.active_accounts} icon={KeyRound} tone="slate" footnote="Indicateur global de la plateforme" to="/admin/utilisateurs" hint="Comptes utilisateurs actifs, tous rôles : indicateur global, non filtré par équipe ni par période. Un compte n’est pas un joueur de l’effectif." />
                <KpiCard label="Matchs" value={data.kpis.matches} icon={Swords} tone="amber" footnote={`${data.kpis.matches_played} joué(s)`} trend={monthly.trendMatches} delta={delta("matches")} to="/admin/matchs" hint="Matchs non archivés du périmètre filtré. La variation compare le nombre de matchs du mois en cours à celui du mois précédent." />
                <KpiCard label="Entraînements" value={data.kpis.trainings} icon={Dumbbell} tone="green" footnote={data.kpis.trainings_completed !== undefined ? `${data.kpis.trainings_completed} réalisée(s) · ${data.kpis.trainings_planned ?? 0} planifiée(s)${data.kpis.trainings_cancelled ? ` · ${data.kpis.trainings_cancelled} annulée(s)` : ""}` : "Séances enregistrées"} trend={monthly.trendTrainings} delta={delta("trainings")} to="/admin/entrainements" hint="Séances non archivées. Variation : mois en cours vs mois précédent." />
                <KpiCard label="Disponibilité actuelle" value={data.kpis.availability_rate === null ? null : Math.round(data.kpis.availability_rate)} unit=" %" icon={ShieldCheck} tone="green" footnote="Effectif disponible aujourd’hui" to="/admin/disponibilite" hint="Part des joueurs actifs sans absence en cours (tous motifs confondus)." />
                <KpiCard label="Indisponibles" value={data.kpis.unavailable_players} icon={UserX} tone="red" footnote="Absences en cours" to="/admin/disponibilite" />
              </div>

              <div className="dash-grid">
                <Panel
                  span={8}
                  icon={Activity}
                  title="Évolution des activités sportives"
                  subtitle="Matchs et entraînements par mois (zoom à la molette ou avec le curseur)"
                  className="chart-card"
                  actions={
                    <Segmented
                      label="Séries affichées"
                      value={activityView}
                      onChange={setActivityView}
                      options={[{ value: "both", label: "Tout" }, { value: "matches", label: "Matchs" }, { value: "trainings", label: "Séances" }]}
                    />
                  }
                >
                  <BarChart
                    height={250}
                    exportName="footperf-activite-mensuelle"
                    integer
                    zoom={monthly.rows.length > 8}
                    categories={monthly.rows.map((r) => monthLabel(r.month))}
                    series={[
                      ...(activityView !== "trainings" ? [{ name: "Matchs", data: monthly.rows.map((r) => r.matches), color: "#F59E0B" }] : []),
                      ...(activityView !== "matches" ? [{ name: "Entraînements", data: monthly.rows.map((r) => r.trainings), color: "#10B981" }] : []),
                    ]}
                    emptyLabel="Aucun match ni entraînement sur ce périmètre."
                  />
                </Panel>
                <Panel span={4} icon={UserCog} title="Comptes par rôle" subtitle="Comptes actifs" className="chart-card" actions={<PanelLink to="/admin/utilisateurs">Gérer</PanelLink>}>
                  <DonutChart height={250} centerLabel="comptes" colors={ROLE_COLORS} items={data.charts.accounts.map((a) => ({ label: roleLabels[a.role], value: a.value }))} />
                </Panel>

                <Panel span={4} icon={PieChart} title="Joueurs par poste" subtitle="Lignes de jeu" className="chart-card">
                  <DonutChart height={240} centerLabel="joueurs" colors={["#10B981", "#0F172A", "#3B82F6", "#F59E0B"]} items={data.charts.positions} emptyLabel="Ajoutez des joueurs pour voir la répartition." />
                </Panel>
                <Panel span={4} icon={UsersRound} title="Joueurs par équipe" subtitle="Effectifs actifs" className="chart-card">
                  <BarChart height={240} horizontal integer categories={data.charts.teams.map((t) => t.label)} series={[{ name: "Joueurs", data: data.charts.teams.map((t) => t.value) }]} emptyLabel="Créez une équipe pour voir ses effectifs." />
                </Panel>
                <Panel span={4} icon={ShieldCheck} title="Disponibilité sportive" subtitle="État de l’effectif aujourd’hui (motif médical non détaillé)" className="chart-card">
                  <DonutChart height={240} centerLabel="joueurs" colors={["#10B981", "#EF4444", "#F59E0B", "#3B82F6", "#8B5CF6", "#64748B"]} items={data.charts.availability} emptyLabel="Aucun joueur actif." />
                </Panel>

                <Panel
                  span={7}
                  icon={Trophy}
                  title="Résultats des matchs"
                  subtitle="Buts marqués (couleur = résultat) et encaissés, match par match"
                  className="chart-card"
                  actions={<FormStrip results={data.charts.results.slice(-5).map((r) => ({ result: r.result, title: `${r.goals_for}-${r.goals_against} vs ${r.opponent}` }))} />}
                >
                  <Chart
                    height={250}
                    exportName="footperf-resultats"
                    empty={!data.charts.results.length}
                    emptyLabel="Les résultats apparaîtront après la saisie des scores."
                    option={{
                      tooltip: {
                        ...tooltipStyle,
                        trigger: "axis",
                        formatter: (params: unknown) => {
                          const items = params as { dataIndex: number }[];
                          const r = data.charts.results[items[0]?.dataIndex ?? 0];
                          return r ? `${formatShortDate(r.date)} · ${r.team}<br/>vs ${r.opponent} : <b>${r.goals_for} - ${r.goals_against}</b>` : "";
                        },
                      },
                      legend: { bottom: 0, icon: "roundRect", itemWidth: 10, itemHeight: 6, textStyle: { color: "#64748B", fontSize: 11 } },
                      grid: { left: 6, right: 14, top: 16, bottom: 32, containLabel: true },
                      xAxis: { type: "category", data: data.charts.results.map((r) => formatShortDate(r.date)), ...axisStyle },
                      yAxis: { type: "value", minInterval: 1, ...axisStyle },
                      series: [
                        { type: "bar", name: "Buts marqués", barMaxWidth: 18, itemStyle: { borderRadius: [5, 5, 0, 0] }, data: data.charts.results.map((r) => ({ value: r.goals_for, itemStyle: { color: RESULT_COLORS[r.result] } })) },
                        { type: "line", name: "Buts encaissés", smooth: 0.3, symbolSize: 6, itemStyle: { color: "#0F172A" }, lineStyle: { width: 2 }, data: data.charts.results.map((r) => r.goals_against) },
                      ],
                    }}
                  />
                </Panel>
                <Panel span={5} icon={Dumbbell} title="Charge d’entraînement" subtitle="Charge sRPE moyenne par joueur et par semaine (UA)" className="chart-card">
                  <Chart
                    height={250}
                    exportName="footperf-charge"
                    empty={!data.charts.training_load.length}
                    emptyLabel="Saisissez les RPE des séances réalisées."
                    option={{
                      tooltip: { ...tooltipStyle, trigger: "axis" },
                      legend: { bottom: 0, icon: "roundRect", itemWidth: 10, itemHeight: 6, textStyle: { color: "#64748B", fontSize: 11 } },
                      grid: { left: 6, right: 6, top: 16, bottom: 32, containLabel: true },
                      xAxis: { type: "category", data: data.charts.training_load.map((w) => formatShortDate(w.week)), ...axisStyle },
                      yAxis: [{ type: "value", ...axisStyle }, { type: "value", minInterval: 1, ...axisStyle, splitLine: { show: false } }],
                      series: [
                        { type: "line", name: "Charge moyenne / joueur", smooth: 0.3, areaStyle: { opacity: 0.14 }, symbolSize: 6, data: data.charts.training_load.map((w) => w.avg_player_load) },
                        { type: "bar", name: "Séances", yAxisIndex: 1, barMaxWidth: 12, itemStyle: { color: "#CBD5E1", borderRadius: [4, 4, 0, 0] }, data: data.charts.training_load.map((w) => w.sessions) },
                      ],
                    }}
                  />
                </Panel>

                <Panel span={4} icon={CalendarClock} title="Prochains événements" subtitle="Matchs et séances planifiés" actions={<PanelLink to="/admin/matchs">Calendrier</PanelLink>}>
                  {events.length ? (
                    <ul className="dash-list">
                      {events.map((e) => {
                        const d = new Date(e.at);
                        return (
                          <li key={`${e.kind}-${e.id}`}>
                            <Link to={e.to} className="dash-row">
                              <span className={`date-tile${e.kind === "training" ? " is-training" : ""}`}>
                                <strong>{d.getDate()}</strong>
                                <small>{d.toLocaleDateString("fr-FR", { month: "short" })}</small>
                              </span>
                              <span className="dash-row-copy">
                                <strong>{e.title}</strong>
                                <small>{formatDateTime(e.at)} · {e.sub}</small>
                              </span>
                            </Link>
                          </li>
                        );
                      })}
                    </ul>
                  ) : (
                    <EmptyState compact title="Aucun événement planifié" description="Planifiez un match ou une séance." />
                  )}
                </Panel>
                <Panel span={4} icon={BellRing} title="Points d’attention" subtitle="Calculés sur les données de la plateforme">
                  {data.attention.length ? (
                    <ul className="dash-list">
                      {data.attention.map((item, index) => (
                        <li key={index}>
                          <span className={`alert-dot ${item.level}`} />
                          {item.link ? (
                            <Link to={item.link} className="dash-row">
                              <span className="dash-row-copy"><strong>{item.title}</strong>{item.detail && <small>{item.detail}</small>}</span>
                            </Link>
                          ) : (
                            <span className="dash-row-copy"><strong>{item.title}</strong>{item.detail && <small>{item.detail}</small>}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <EmptyState compact title="Rien à signaler" description="Aucun point d’attention détecté." />
                  )}
                  <h4 className="dash-subtitle"><LogIn size={13} /> Dernières connexions</h4>
                  {data.recent_logins.length ? (
                    <ul className="dash-list">
                      {data.recent_logins.map((login) => (
                        <li key={login.id}>
                          <span className="mini-avatar">{login.name.split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase()}</span>
                          <span className="dash-row-copy">
                            <strong>{login.name}</strong>
                            <small>{login.staff_profile_label ? `Staff — ${login.staff_profile_label}` : roleLabels[login.role]} · {relativeTime(login.last_login_at)}</small>
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="dash-note">Aucune connexion enregistrée.</p>
                  )}
                </Panel>
                <Panel span={4} icon={Activity} title="Activité récente" subtitle="Journal global des actions (non filtré)">
                  {data.recent_activity.length ? (
                    <ul className="activity-list">
                      {data.recent_activity.map((a) => (
                        <li key={a.id}>
                          <span className={`activity-dot ${a.action}`} />
                          <div>
                            <strong>{a.summary}</strong>
                            <small>{a.actor ?? "Système"} · {relativeTime(a.created_at)}</small>
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <EmptyState compact title="Aucune activité" description="Les actions des administrateurs apparaîtront ici." />
                  )}
                </Panel>
              </div>
              <div className="ai-dashboard-slot">
                <AiAdminOverviewCard variant="compact" />
              </div>
            </>
          )}
        </QueryState>
      )}
    </div>
  );
}
