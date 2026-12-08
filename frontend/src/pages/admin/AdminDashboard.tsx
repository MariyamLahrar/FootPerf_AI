import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  Activity,
  CalendarClock,
  CalendarDays,
  Dumbbell,
  FileBarChart,
  HeartPulse,
  Shield,
  ShieldCheck,
  Swords,
  UserCheck,
  UserPlus,
  UsersRound,
  UserX,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { ResultPill } from "../../components/ui/Badge";
import { Chart, axisStyle, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { adminApi } from "../../lib/adminApi";
import {
  formatDateTime,
  formatNumber,
  formatPercent,
  formatShortDate,
  relativeTime,
  trainingTypeLabels,
} from "../../lib/format";

const QUICK_LINKS = [
  { to: "/admin/joueurs", label: "Joueurs", icon: UserPlus },
  { to: "/admin/matchs", label: "Matchs", icon: Swords },
  { to: "/admin/entrainements", label: "Entraînements", icon: Dumbbell },
  { to: "/admin/disponibilite", label: "Disponibilité", icon: HeartPulse },
  { to: "/admin/rapports", label: "Rapports", icon: FileBarChart },
];

const RESULT_COLORS = { W: "#10B981", D: "#F59E0B", L: "#EF4444" } as const;

export function AdminDashboard() {
  const [teamId, setTeamId] = useState("");
  const [season, setSeason] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const query = useQuery({
    queryKey: ["dashboard", "admin", teamId, season, dateFrom, dateTo],
    queryFn: () => adminApi.dashboard({ team_id: teamId, season, date_from: dateFrom, date_to: dateTo }),
    placeholderData: keepPreviousData,
  });
  const data = query.data;
  const filtered = Boolean(teamId || season || dateFrom || dateTo);

  const pie = (items: { label: string; value: number }[], colors?: string[]) => ({
    tooltip: { ...tooltipStyle, trigger: "item" as const },
    legend: { bottom: 0, type: "scroll" as const, textStyle: { color: "#64748B" } },
    series: [{
      type: "pie" as const,
      radius: ["50%", "72%"],
      center: ["50%", "43%"],
      label: { show: false },
      itemStyle: { borderColor: "#FFFFFF", borderWidth: 2 },
      data: items.map((item, i) => ({ name: item.label, value: item.value, ...(colors ? { itemStyle: { color: colors[i] } } : {}) })),
    }],
  });

  return (
    <div className="dashboard-page">
      <PageHeader
        eyebrow="ESPACE ADMIN"
        title="Vue d’ensemble"
        description="Indicateurs calculés en temps réel à partir de la base PostgreSQL."
        actions={<span className="live-tag"><i /> DONNÉES RÉELLES</span>}
      />

      <section className="panel-card filter-bar filter-bar-standalone">
        <SelectInput
          aria-label="Équipe"
          value={teamId}
          placeholder="Toutes les équipes"
          options={(data?.filters.teams ?? []).map((t) => ({ value: t.id, label: `${t.name} · ${t.season}` }))}
          onChange={(e) => setTeamId(e.target.value)}
        />
        <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={(data?.filters.seasons ?? []).map((s) => ({ value: s, label: s }))} onChange={(e) => setSeason(e.target.value)} />
        <label className="inline-field">Du <TextInput type="date" value={dateFrom} max={dateTo || undefined} onChange={(e) => setDateFrom(e.target.value)} /></label>
        <label className="inline-field">au <TextInput type="date" value={dateTo} min={dateFrom || undefined} onChange={(e) => setDateTo(e.target.value)} /></label>
        {filtered && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setTeamId(""); setSeason(""); setDateFrom(""); setDateTo(""); }}>
            <X size={14} /> Réinitialiser
          </button>
        )}
        {query.isFetching && !query.isLoading && <span className="inline-loader">Actualisation…</span>}
      </section>

      <nav className="quick-links" aria-label="Accès rapides">
        {QUICK_LINKS.map(({ to, label, icon: Icon }) => (
          <Link key={to} to={to} className="quick-link"><Icon size={16} /> {label}</Link>
        ))}
      </nav>

      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Chargement du tableau de bord">
        {data && (
          <>
            <div className="kpi-grid kpi-grid-4">
              <KpiCard label="Joueurs" value={data.kpis.players} icon={UsersRound} footnote="Profils sportifs actifs" />
              <KpiCard label="Équipes" value={data.kpis.teams} icon={Shield} tone="blue" footnote="Équipes actives" />
              <KpiCard label="Staff" value={data.kpis.staff} icon={UserCheck} tone="violet" footnote="Membres actifs" />
              <KpiCard label="Comptes actifs" value={data.kpis.active_accounts} icon={Activity} tone="slate" footnote="Accès à la plateforme" />
              <KpiCard label="Matchs" value={data.kpis.matches} icon={Swords} tone="amber" footnote={`${data.kpis.matches_played} joué(s)`} />
              <KpiCard label="Entraînements" value={data.kpis.trainings} icon={Dumbbell} tone="green" footnote="Séances non annulées" />
              <KpiCard label="Disponibilité" value={formatPercent(data.kpis.availability_rate)} icon={ShieldCheck} tone="green" footnote="Effectif disponible aujourd’hui" />
              <KpiCard label="Indisponibles" value={data.kpis.unavailable_players} icon={UserX} tone="red" footnote="Absences en cours" />
            </div>

            <div className="chart-grid chart-grid-3">
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Joueurs par poste</h3><p>Lignes de jeu</p></div></div>
                {data.charts.positions.some((p) => p.value) ? <Chart option={pie(data.charts.positions)} height={260} /> : <EmptyState compact title="Aucun joueur" description="Ajoutez des joueurs pour voir la répartition." />}
              </section>
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Joueurs par équipe</h3><p>Effectifs actifs</p></div></div>
                {data.charts.teams.length ? (
                  <Chart
                    height={260}
                    option={{
                      tooltip: { ...tooltipStyle, trigger: "axis" },
                      grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
                      xAxis: { type: "category", data: data.charts.teams.map((t) => t.label), ...axisStyle, axisLabel: { ...axisStyle.axisLabel, interval: 0, width: 90, overflow: "truncate" } },
                      yAxis: { type: "value", minInterval: 1, ...axisStyle },
                      series: [{ type: "bar", name: "Joueurs", barMaxWidth: 36, itemStyle: { borderRadius: [6, 6, 0, 0] }, data: data.charts.teams.map((t) => t.value) }],
                    }}
                  />
                ) : <EmptyState compact title="Aucune équipe" description="Créez une équipe pour voir ses effectifs." />}
              </section>
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Disponibilité</h3><p>État de l’effectif aujourd’hui</p></div></div>
                {data.charts.availability.some((a) => a.value) ? (
                  <Chart option={pie(data.charts.availability, ["#10B981", "#EF4444", "#F59E0B", "#3B82F6", "#8B5CF6", "#64748B"])} height={260} />
                ) : <EmptyState compact title="Aucune donnée" description="Aucun joueur actif." />}
              </section>
            </div>

            <div className="chart-grid">
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Résultats des matchs</h3><p>Buts marqués et encaissés, match par match</p></div></div>
                {data.charts.results.length ? (
                  <Chart
                    height={290}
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
                      legend: { bottom: 0, textStyle: { color: "#64748B" } },
                      grid: { left: 8, right: 16, top: 16, bottom: 36, containLabel: true },
                      xAxis: { type: "category", data: data.charts.results.map((r) => formatShortDate(r.date)), ...axisStyle },
                      yAxis: { type: "value", minInterval: 1, ...axisStyle },
                      series: [
                        {
                          type: "bar",
                          name: "Buts marqués",
                          barMaxWidth: 18,
                          itemStyle: { borderRadius: [5, 5, 0, 0] },
                          data: data.charts.results.map((r) => ({ value: r.goals_for, itemStyle: { color: RESULT_COLORS[r.result] } })),
                        },
                        { type: "line", name: "Buts encaissés", smooth: true, symbolSize: 7, itemStyle: { color: "#0F172A" }, data: data.charts.results.map((r) => r.goals_against) },
                      ],
                    }}
                  />
                ) : <EmptyState compact title="Aucun match joué" description="Les résultats apparaîtront après la saisie des scores." />}
              </section>
              <section className="panel-card chart-card">
                <div className="chart-card-head"><div><h3>Charge d’entraînement</h3><p>Charge sRPE moyenne par joueur et par semaine (UA)</p></div></div>
                {data.charts.training_load.length ? (
                  <Chart
                    height={290}
                    option={{
                      tooltip: { ...tooltipStyle, trigger: "axis" },
                      legend: { bottom: 0, textStyle: { color: "#64748B" } },
                      grid: { left: 8, right: 16, top: 16, bottom: 36, containLabel: true },
                      xAxis: { type: "category", data: data.charts.training_load.map((w) => formatShortDate(w.week)), ...axisStyle },
                      yAxis: [{ type: "value", ...axisStyle }, { type: "value", minInterval: 1, ...axisStyle, splitLine: { show: false } }],
                      series: [
                        { type: "line", name: "Charge moyenne / joueur", smooth: true, areaStyle: { opacity: 0.12 }, symbolSize: 7, data: data.charts.training_load.map((w) => w.avg_player_load) },
                        { type: "bar", name: "Séances", yAxisIndex: 1, barMaxWidth: 14, itemStyle: { color: "#CBD5E1", borderRadius: [4, 4, 0, 0] }, data: data.charts.training_load.map((w) => w.sessions) },
                      ],
                    }}
                  />
                ) : <EmptyState compact title="Aucune charge" description="Saisissez les RPE des séances réalisées." />}
              </section>
            </div>

            <div className="dashboard-columns">
              <section className="panel-card list-card">
                <div className="panel-heading"><div><h3><CalendarClock size={16} /> Prochains matchs</h3></div><Link to="/admin/matchs" className="panel-link">Tout voir</Link></div>
                {data.upcoming_matches.length ? (
                  <ul className="event-list">
                    {data.upcoming_matches.map((m) => (
                      <li key={m.id}>
                        <Link to={`/admin/matchs/${m.id}`}>
                          <span className="event-date">{formatDateTime(m.kickoff_at)}</span>
                          <strong>{m.team_name} {m.is_home ? "vs" : "@"} {m.opponent}</strong>
                          <small>{m.competition ?? "Match"}{m.venue ? ` · ${m.venue}` : ""}</small>
                        </Link>
                      </li>
                    ))}
                  </ul>
                ) : <EmptyState compact title="Aucun match planifié" description="Planifiez un match depuis le module Matchs." />}
              </section>
              <section className="panel-card list-card">
                <div className="panel-heading"><div><h3><CalendarDays size={16} /> Prochains entraînements</h3></div><Link to="/admin/entrainements" className="panel-link">Tout voir</Link></div>
                {data.upcoming_trainings.length ? (
                  <ul className="event-list">
                    {data.upcoming_trainings.map((t) => (
                      <li key={t.id}>
                        <Link to={`/admin/entrainements/${t.id}`}>
                          <span className="event-date">{formatDateTime(t.starts_at)}</span>
                          <strong>{trainingTypeLabels[t.type]} · {t.team_name}</strong>
                          <small>{t.duration_min} min{t.objective ? ` · ${t.objective}` : ""}</small>
                        </Link>
                      </li>
                    ))}
                  </ul>
                ) : <EmptyState compact title="Aucune séance planifiée" description="Planifiez une séance depuis le module Entraînements." />}
              </section>
              <section className="panel-card list-card">
                <div className="panel-heading"><div><h3><Activity size={16} /> Activité récente</h3></div></div>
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
                ) : <EmptyState compact title="Aucune activité" description="Les actions des administrateurs apparaîtront ici." />}
              </section>
            </div>

            {data.charts.results.length > 0 && (
              <section className="panel-card">
                <div className="panel-heading"><div><h3>Forme récente</h3><p>Cinq derniers résultats</p></div></div>
                <div className="form-strip">
                  {data.charts.results.slice(-5).reverse().map((r, i) => (
                    <div key={i} className="form-item">
                      <ResultPill result={r.result} />
                      <span>{r.goals_for}-{r.goals_against} vs {r.opponent}</span>
                      <small>{formatShortDate(r.date)} · {r.team}</small>
                    </div>
                  ))}
                </div>
                <p className="table-footnote">Bilan affiché : {formatNumber(data.charts.results.filter((r) => r.result === "W").length)} victoire(s) sur {data.charts.results.length} match(s) du filtre.</p>
              </section>
            )}
          </>
        )}
      </QueryState>
    </div>
  );
}
