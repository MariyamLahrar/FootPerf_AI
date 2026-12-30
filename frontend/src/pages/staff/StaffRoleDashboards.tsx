/**
 * Tableaux de bord STAFF specialises par profil (entraineur, preparateur physique,
 * analyste de performance, staff medical). Chaque bloc n'interroge que les API
 * autorisees par les capacites du profil (le serveur reste seul juge) et n'affiche
 * que des donnees reelles : aucune valeur absente n'est remplacee par zero.
 */
import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  BatteryLow,
  CalendarClock,
  CalendarDays,
  ClipboardCheck,
  ClipboardList,
  Crosshair,
  Dumbbell,
  FileBarChart,
  FileUp,
  Footprints,
  Gauge,
  GitCompareArrows,
  Goal,
  HeartPulse,
  Hourglass,
  LayoutGrid,
  ListOrdered,
  MapPin,
  Medal,
  Radar,
  ScatterChart as ScatterIcon,
  Shield,
  ShieldAlert,
  Stethoscope,
  Swords,
  Target,
  Timer,
  TrendingUp,
  TriangleAlert,
  Trophy,
  UserCheck,
  Users,
  UserX,
  Zap,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { AreaChart, BarChart, Chart, DonutChart, LineChart, RadarChart, ScatterChart } from "../../components/charts";
import { diff, FormStrip, mean, Panel, PanelLink, QuickActions, Segmented, sum, type QuickAction } from "../../components/dashboard/Dash";
import { shortDay } from "../../components/player/charts";
import { dash, Pitch, positionText, StaffAvailabilityBadge, type PitchPlayer } from "../../components/staff/StaffUI";
import { Badge, ResultPill } from "../../components/ui/Badge";
import { axisStyle, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { KpiCard } from "../../components/ui/KpiCard";
import { formatDate, formatDateTime } from "../../lib/format";
import {
  injuryStatusLabels,
  injuryStatusTones,
  recoveryStatusLabels,
  recoveryStatusTones,
  staffApi,
  useStaffContext,
  type OverviewData,
  type StaffMatchDetail,
} from "../../lib/staffApi";
import type { MatchResult } from "../../types";

export interface DashFilters {
  teamId: string;
  season: string;
  /** Fenetre glissante en jours (indicateurs « des N derniers jours » : apercu, charge). */
  days: string;
  /** Bornes effectives de la periode (inclusives), appliquees aux statistiques de match. */
  dateFrom: string;
  dateTo: string;
  custom: boolean;
}
const frDay = (iso: string) => iso.split("-").reverse().join("/");
const periodText = (f: DashFilters) => (f.custom ? `du ${frDay(f.dateFrom)} au ${frDay(f.dateTo)}` : `${f.days} derniers jours`);

const RESULT_COLORS = { W: "#10B981", D: "#F59E0B", L: "#EF4444" } as const;
const DAY_MS = 86_400_000;
const stripFictif = (value: string) => value.replace(/\s*\(fictif\)/, "");
const byDate = <T extends { date: string }>(rows: T[]) => [...rows].sort((a, b) => a.date.localeCompare(b.date));
/** Jours calendaires entre aujourd'hui (fuseau local) et une date AAAA-MM-JJ : 0 aujourd'hui, negatif si depassee. */
const daysUntil = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  const now = new Date();
  return Math.round((Date.UTC(y, m - 1, d) - Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())) / DAY_MS);
};

function lineupSlots(match: StaffMatchDetail): (PitchPlayer | null)[] {
  const starters = match.stats.filter((s) => s.is_starter);
  const slots: (PitchPlayer | null)[] = Array.from({ length: 11 }, () => null);
  const toPlayer = (s: (typeof starters)[number]): PitchPlayer => ({ id: s.player_id, name: s.player_name, number: s.jersey_number });
  starters.filter((s) => s.lineup_slot !== null && s.lineup_slot < 11).forEach((s) => (slots[s.lineup_slot as number] = toPlayer(s)));
  // Titulaires sans poste enregistre : places dans les emplacements libres (ordre de saisie).
  starters.filter((s) => s.lineup_slot === null).forEach((s) => {
    const free = slots.indexOf(null);
    if (free >= 0) slots[free] = toPlayer(s);
  });
  return slots;
}

// =====================================================================
// ENTRAINEUR
// =====================================================================
export function CoachDashboard({ data, filters }: { data: OverviewData; filters: DashFilters }) {
  const ctx = useStaffContext();
  const navigate = useNavigate();
  const [availability, setAvailability] = useState<"all" | "available" | "out">("all");
  const [metric, setMetric] = useState<"pass_accuracy" | "duel_success" | "shots" | "xg">("pass_accuracy");
  const players = useQuery({
    queryKey: ["staff", "dash", "players", filters.teamId],
    queryFn: () => staffApi.players({ team_id: filters.teamId, page_size: 100, sort: "number" }),
    enabled: ctx.hasModule("players"),
  });
  const results = byDate(data.recent_results);
  const lastPlayed = results[results.length - 1];
  const nextMatch = useQuery({
    queryKey: ["staff", "match", data.next_match?.id],
    queryFn: () => staffApi.match(data.next_match!.id),
    enabled: Boolean(data.next_match) && ctx.hasModule("matches"),
  });
  const nextHasLineup = Boolean(nextMatch.data?.stats.some((s) => s.is_starter));
  const lastMatch = useQuery({
    queryKey: ["staff", "match", lastPlayed?.match_id],
    queryFn: () => staffApi.match(lastPlayed!.match_id),
    enabled: Boolean(lastPlayed) && ctx.hasModule("matches") && (!data.next_match || (nextMatch.isFetched && !nextHasLineup)),
  });
  const lineupMatch = nextHasLineup ? nextMatch.data : lastMatch.data?.stats.some((s) => s.is_starter) ? lastMatch.data : undefined;
  const perf = data.performance;
  const series = perf ? byDate(perf.matches) : [];
  const record = perf?.team;

  const filteredPlayers = (players.data?.items ?? []).filter((p) =>
    availability === "all" ? true : availability === "available" ? p.availability.status === "available" : p.availability.status !== "available",
  );

  const actions: QuickAction[] = [
    ...(ctx.can("manage_lineup") && data.next_match ? [{ to: `/staff/matchs/${data.next_match.id}`, label: "Préparer la composition", description: `Prochain match : ${stripFictif(data.next_match.title)}`, icon: LayoutGrid }] : []),
    ...(ctx.hasModule("trainings") ? [{ to: "/staff/entrainements", label: "Planifier un entraînement", description: ctx.can("manage_training") ? "Nouvelle séance, exercices" : "Consulter les séances", icon: Dumbbell }] : []),
    ...(ctx.hasModule("performance") ? [{ to: "/staff/performances", label: "Consulter les performances", description: "7 dimensions par joueur", icon: TrendingUp }] : []),
    ...(ctx.hasModule("availability") ? [{ to: "/staff/disponibilite", label: "Consulter les disponibilités", description: "Statuts partageables", icon: UserCheck }] : []),
  ];

  const metricLabels = { pass_accuracy: "Précision des passes (%)", duel_success: "Duels gagnés (%)", shots: "Tirs", xg: "xG" } as const;
  // Statistiques historiques : periode selectionnee (et saison) ; situation actuelle : aujourd'hui.
  const period = data.period ? (data.period.custom ? `du ${formatDate(data.period.date_from)} au ${formatDate(data.period.date_to)}` : `${data.period.days} derniers jours`) : periodText(filters);
  const scope = `${period}${filters.season ? ` · saison ${filters.season}` : ""}`;
  const planned = data.kpis.matches_planned ?? 0;

  return (
    <div className="dash">
      <div className="kpi-grid kpi-grid-6">
        <KpiCard label="Effectif disponible" value={data.kpis.available} unit={` / ${data.kpis.players}`} icon={UserCheck} tone="green" footnote={`Aujourd’hui · ${data.kpis.limited ? `${data.kpis.limited} en reprise` : "aucun joueur en reprise"}`} to="/staff/disponibilite" hint="Situation actuelle (indépendante de la période) : joueurs sans absence en cours sur vos équipes affectées. Le motif médical n’est jamais détaillé." />
        <KpiCard label="Indisponibles" value={data.kpis.unavailable} icon={UserX} tone="red" footnote="Aujourd’hui · absences en cours" to="/staff/disponibilite" hint="Situation actuelle, indépendante de la période sélectionnée." />
        <KpiCard label="Bilan V-N-D" value={record && record.played ? `${record.wins}-${record.draws}-${record.losses}` : null} icon={Trophy} tone="amber" footnote={record ? `${record.played} match(s) joué(s) · ${scope}` : undefined} hint="Matchs joués avec statistiques saisies sur la période et la saison filtrées (même définition que le tableau de bord Analyste)." />
        <KpiCard label="Buts marqués" value={record && record.played ? record.goals_for : null} icon={Goal} tone="blue" footnote={record && record.played ? `${record.goals_against} encaissé(s) · diff. ${record.goals_for - record.goals_against >= 0 ? "+" : ""}${record.goals_for - record.goals_against} · ${period}` : `Aucun match joué · ${period}`} trend={series.map((m) => m.goals_for)} hint="Buts marqués et encaissés lors des matchs joués sur la période." />
        <KpiCard label="Précision des passes" value={record?.pass_accuracy != null ? record.pass_accuracy.toLocaleString("fr-FR", { maximumFractionDigits: 1 }) : null} unit=" %" icon={Footprints} tone="violet" footnote={`Moyenne des matchs · ${period}`} trend={series.map((m) => m.pass_accuracy)} to={ctx.hasModule("statistics") ? "/staff/statistiques" : undefined} />
        <KpiCard label="Matchs / séances" value={`${data.kpis.matches} / ${data.kpis.trainings}`} icon={CalendarDays} tone="slate" footnote={`${data.kpis.matches_played} joué(s) · ${planned} planifié(s) sans score · ${period}`} to="/staff/calendrier" hint={`Matchs au calendrier sur la période (annulés exclus) : joués avec score saisi ou planifiés sans score. Séances non annulées. ${data.kpis.season_matches} match(s) au total${filters.season ? ` sur la saison ${filters.season}` : ""}.`} />
      </div>

      <QuickActions items={actions} label="Raccourcis de l’entraîneur" />

      <div className="dash-grid">
        <Panel span={5} icon={Swords} title="Prochain adversaire" subtitle={data.next_match ? `${formatDateTime(data.next_match.starts_at)} · ${data.next_match.competition ?? "Match"}` : "Aucun match planifié"} actions={data.next_match ? <PanelLink to={`/staff/matchs/${data.next_match.id}`}>Fiche match</PanelLink> : undefined}>
          {data.next_match ? (
            <>
              <div className="versus">
                <div className="versus-team"><span className="versus-crest">{(data.next_match.team_name ?? "FP").split(" ").map((w) => w[0]).join("").slice(0, 3)}</span><strong>{data.next_match.team_name}</strong></div>
                <div className="versus-mid"><b>VS</b><span>{daysUntil(data.next_match.starts_at) <= 0 ? "Aujourd’hui" : `J-${daysUntil(data.next_match.starts_at)}`}</span></div>
                <div className="versus-team"><span className="versus-crest is-opponent">{stripFictif(data.next_match.title.replace(/^(vs|@)\s*/, "")).slice(0, 3).toUpperCase()}</span><strong>{stripFictif(data.next_match.title.replace(/^(vs|@)\s*/, ""))}</strong></div>
              </div>
              {data.next_match.venue && <p className="dash-note" style={{ justifyContent: "center" }}><MapPin size={12} /> {data.next_match.venue}</p>}
            </>
          ) : (
            <EmptyState compact title="Aucun match planifié" description="Planifiez le prochain match depuis le module Matchs." />
          )}
          <h4 className="dash-subtitle"><LayoutGrid size={13} /> {nextHasLineup ? `Composition prévue · ${nextMatch.data?.formation ?? "4-3-3"}` : lineupMatch ? `Dernière composition (${formatDate(lineupMatch.kickoff_at)}) · ${lineupMatch.formation ?? "4-3-3"}` : "Composition"}</h4>
          {lineupMatch ? (
            <div className="dash-pitch">
              <Pitch formation={lineupMatch.formation ?? "4-3-3"} slots={lineupSlots(lineupMatch)} selected={null} editable onSelect={(index) => { const p = lineupSlots(lineupMatch)[index]; if (p) navigate(`/staff/joueurs/${p.id}`); }} />
              <p className="dash-note">Cliquez sur un joueur pour ouvrir sa fiche 360°.{!nextHasLineup && data.next_match ? " La composition du prochain match n’est pas encore saisie." : ""}</p>
            </div>
          ) : (
            <p className="dash-note">{nextMatch.isLoading || lastMatch.isLoading ? "Chargement de la composition…" : "Aucune composition enregistrée."}</p>
          )}
        </Panel>

        <Panel
          span={7}
          icon={Trophy}
          title="Historique des résultats"
          subtitle={record && record.played ? `${scope} · ${record.wins} V · ${record.draws} N · ${record.losses} D — buts ${record.goals_for}-${record.goals_against}` : `${scope} · aucun match joué`}
          className="chart-card"
          actions={<FormStrip results={results.slice(-5).map((r) => ({ result: r.result, title: `${r.goals_for}-${r.goals_against} vs ${r.opponent}` }))} />}
        >
          <Chart
            height={260}
            exportName="resultats-equipe"
            empty={!series.length}
            emptyLabel="Aucun match joué sur la période sélectionnée."
            option={{
              tooltip: { trigger: "axis", ...tooltipStyle },
              legend: { bottom: 0, icon: "roundRect", itemWidth: 10, itemHeight: 6, textStyle: { color: "#64748B", fontSize: 11 } },
              grid: { left: 6, right: 6, top: 16, bottom: 32, containLabel: true },
              xAxis: { type: "category", data: series.map((m) => `${shortDay(m.date)} ${stripFictif(m.opponent)}`), ...axisStyle, axisLabel: { ...axisStyle.axisLabel, hideOverlap: true } },
              yAxis: [{ type: "value", minInterval: 1, ...axisStyle }, { type: "value", max: 100, ...axisStyle, splitLine: { show: false }, axisLabel: { ...axisStyle.axisLabel, formatter: "{value} %" } }],
              series: [
                { type: "bar", name: "Buts marqués", barMaxWidth: 16, itemStyle: { borderRadius: [4, 4, 0, 0] }, data: series.map((m) => ({ value: m.goals_for, itemStyle: { color: RESULT_COLORS[m.result] } })) },
                { type: "bar", name: "Buts encaissés", barMaxWidth: 16, itemStyle: { color: "#CBD5E1", borderRadius: [4, 4, 0, 0] }, data: series.map((m) => m.goals_against) },
                { type: "line", name: "Précision des passes", yAxisIndex: 1, smooth: 0.3, symbolSize: 5, itemStyle: { color: "#0F172A" }, data: series.map((m) => m.pass_accuracy) },
              ],
            }}
          />
          {results.length > 0 && (
            <ul className="result-list dash-list results-recent">
              {results.slice(-5).reverse().map((r) => (
                <li key={r.match_id}>
                  <ResultPill result={r.result} />
                  <Link to={`/staff/matchs/${r.match_id}`} className="dash-row">
                    <span className="dash-row-copy">
                      <strong>{stripFictif(r.opponent)}</strong>
                      <small>{formatDate(r.date)}{r.team_name ? ` · ${r.team_name}` : ""}</small>
                    </span>
                  </Link>
                  <strong>{r.goals_for}-{r.goals_against}</strong>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel span={4} icon={Medal} title="Victoires, nuls, défaites" subtitle={`Matchs joués · ${scope}`} className="chart-card">
          <DonutChart height={220} centerLabel="matchs" colors={["#10B981", "#F59E0B", "#EF4444"]} items={record && record.played ? [{ label: "Victoires", value: record.wins }, { label: "Nuls", value: record.draws }, { label: "Défaites", value: record.losses }] : []} emptyLabel="Aucun match joué sur la période sélectionnée." />
        </Panel>
        <Panel span={4} icon={Users} title="Répartition par poste" subtitle="Effectif de vos équipes" className="chart-card">
          <DonutChart height={220} centerLabel="joueurs" colors={["#10B981", "#0F172A", "#3B82F6", "#F59E0B"]} items={Object.entries(data.positions).map(([label, value]) => ({ label, value }))} emptyLabel="Aucun joueur dans vos équipes." />
        </Panel>
        <Panel span={4} icon={HeartPulse} title="Joueurs indisponibles" subtitle="Aujourd’hui · statuts partageables (aucun détail médical)" actions={<PanelLink to="/staff/disponibilite">Voir</PanelLink>}>
          {data.unavailable.length === 0 ? (
            <EmptyState compact title="Effectif complet" description="Aucun joueur indisponible ou en reprise." />
          ) : (
            <ul className="dash-list">
              {data.unavailable.map((row) => (
                <li key={row.player_id}>
                  <Link to={`/staff/joueurs/${row.player_id}`} className="dash-row">
                    <span className="dash-row-copy"><strong>{row.name}</strong><small>{row.team_name}{row.until ? ` · retour prévu après le ${formatDate(row.until)}` : ""}</small></span>
                  </Link>
                  <Badge tone={row.status === "limited" ? "amber" : "red"} dot>{row.label}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel
          span={8}
          icon={UserCheck}
          title="Joueurs de l’effectif"
          subtitle={players.data ? `Aujourd’hui : ${players.data.summary.available} disponible(s) · ${players.data.summary.limited} en reprise · ${players.data.summary.unavailable} indisponible(s) — matchs, minutes, B / PD : cumul de tout l’historique` : "Disponibilité et temps de jeu"}
          actions={
            <Segmented label="Filtrer par disponibilité" value={availability} onChange={setAvailability} options={[{ value: "all", label: "Tous" }, { value: "available", label: "Disponibles" }, { value: "out", label: "Indisponibles" }]} />
          }
        >
          {players.isLoading ? (
            <div className="skeleton" style={{ height: 240 }} />
          ) : filteredPlayers.length ? (
            <div className="dash-table-scroll">
              <table className="dash-table">
                <thead><tr><th>N°</th><th>Joueur</th><th>Poste</th><th>Disponibilité</th><th className="num">Matchs</th><th className="num">Min.</th><th className="num">B / PD</th></tr></thead>
                <tbody>
                  {filteredPlayers.map((p) => (
                    <tr key={p.id}>
                      <td>{p.jersey_number ?? "—"}</td>
                      <td><Link className="rank-name" to={`/staff/joueurs/${p.id}`}>{p.first_name} {p.last_name}</Link></td>
                      <td>{positionText(p.primary_position)}</td>
                      <td><StaffAvailabilityBadge availability={p.availability} /></td>
                      <td className="num">{p.stats ? p.stats.matches : "—"}</td>
                      <td className="num">{p.stats ? p.stats.minutes : "—"}</td>
                      <td className="num">{p.stats ? `${p.stats.goals} / ${p.stats.assists}` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState compact title="Aucun joueur" description="Aucun joueur ne correspond à ce filtre." />
          )}
        </Panel>
        <Panel span={4} icon={CalendarClock} title="Prochaines échéances" subtitle="Matchs et séances de vos équipes" actions={<PanelLink to="/staff/calendrier">Calendrier</PanelLink>}>
          {data.upcoming.length ? (
            <ul className="dash-list">
              {data.upcoming.slice(0, 6).map((event) => {
                const d = new Date(event.starts_at);
                return (
                  <li key={`${event.kind}-${event.id}`}>
                    <Link to={event.kind === "match" ? `/staff/matchs/${event.id}` : `/staff/entrainements/${event.id}`} className="dash-row">
                      <span className={`date-tile${event.kind === "training" ? " is-training" : ""}`}><strong>{d.getDate()}</strong><small>{d.toLocaleDateString("fr-FR", { month: "short" })}</small></span>
                      <span className="dash-row-copy"><strong>{event.title}</strong><small>{formatDateTime(event.starts_at)} · {event.team_name}</small></span>
                    </Link>
                    <Badge tone={event.kind === "match" ? "blue" : "violet"}>{event.kind === "match" ? "Match" : "Séance"}</Badge>
                  </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState compact title="Aucune échéance" description="Aucun match ni séance planifié." />
          )}
        </Panel>

        {perf && (
          <Panel
            span={12}
            icon={Activity}
            title="Évolution des performances collectives"
            subtitle={`Indicateur collectif match par match · ${scope} (10 derniers matchs de la période)`}
            className="chart-card"
            actions={<Segmented label="Indicateur collectif" value={metric} onChange={setMetric} options={(Object.keys(metricLabels) as (keyof typeof metricLabels)[]).map((k) => ({ value: k, label: metricLabels[k].replace(" (%)", "") }))} />}
          >
            <AreaChart
              height={230}
              zoom={series.length > 10}
              unit={metric === "pass_accuracy" || metric === "duel_success" ? "%" : ""}
              categories={series.map((m) => `${shortDay(m.date)} ${stripFictif(m.opponent)}`)}
              series={[{ name: metricLabels[metric], data: series.map((m) => m[metric] as number | null), color: "#3B82F6" }]}
              emptyLabel="Aucune donnée pour cet indicateur."
            />
          </Panel>
        )}
      </div>
    </div>
  );
}

// =====================================================================
// PREPARATEUR PHYSIQUE
// =====================================================================
type LoadMetric = "period_load" | "distance_km" | "sprints" | "max_speed_kmh" | "avg_rpe" | "acwr";
const LOAD_METRICS: Record<LoadMetric, { label: string; unit: string }> = {
  period_load: { label: "Charge (UA)", unit: " UA" },
  distance_km: { label: "Distance (km)", unit: " km" },
  sprints: { label: "Sprints", unit: "" },
  max_speed_kmh: { label: "Vitesse max (km/h)", unit: " km/h" },
  avg_rpe: { label: "RPE moyen", unit: "" },
  acwr: { label: "ACWR", unit: "" },
};

export function PhysicalDashboard({ data, filters }: { data: OverviewData; filters: DashFilters }) {
  const ctx = useStaffContext();
  const navigate = useNavigate();
  const [metric, setMetric] = useState<LoadMetric>("period_load");
  const [wellnessView, setWellnessView] = useState<"score" | "fatigue" | "sleep">("score");
  const load = useQuery({ queryKey: ["staff", "load", filters.teamId, filters.days], queryFn: () => staffApi.load({ team_id: filters.teamId, days: filters.days }), enabled: ctx.can("view_load") });
  const recovery = useQuery({ queryKey: ["staff", "recovery", filters.teamId], queryFn: () => staffApi.recovery({ team_id: filters.teamId }), enabled: ctx.hasModule("recovery") });
  const wellness = useQuery({ queryKey: ["staff", "wellness", filters.teamId], queryFn: () => staffApi.wellness({ team_id: filters.teamId }), enabled: ctx.can("view_wellness") });
  const l = load.data;
  const weekly = l?.weekly ?? data.load?.weekly ?? [];
  // Semaines completes uniquement (la semaine en cours est partielle).
  const lastWeeks = weekly.filter((w) => w.sessions > 0 && new Date(w.week).getTime() + 7 * DAY_MS <= Date.now());
  // Variation relative (la KPI est une moyenne par joueur, les semaines sont des totaux d'equipe).
  const prevWeek = lastWeeks.length >= 2 ? lastWeeks[lastWeeks.length - 2].load : 0;
  const weekDelta = prevWeek > 0 ? Math.round(((lastWeeks[lastWeeks.length - 1].load - prevWeek) / prevWeek) * 100) : null;
  const fastest = l ? [...l.players].filter((p) => p.max_speed_kmh !== null).sort((a, b) => (b.max_speed_kmh ?? 0) - (a.max_speed_kmh ?? 0))[0] : undefined;
  const ranking = useMemo(
    () => (l ? [...l.players].filter((p) => p[metric] !== null).sort((a, b) => (b[metric] as number) - (a[metric] as number)).slice(0, 12) : []),
    [l, metric],
  );
  const watch = (recovery.data?.players ?? []).filter((p) => p.status !== "good");
  const series = wellness.data?.series ?? data.wellness?.series ?? [];

  const actions: QuickAction[] = [
    ...(ctx.hasModule("trainings") ? [{ to: "/staff/entrainements", label: "Importer des données GPS", description: "Depuis une séance (modèle CSV fourni)", icon: FileUp }] : []),
    ...(ctx.hasModule("load") ? [{ to: "/staff/charge", label: "Charge physique", description: "ACWR, monotonie, contrainte", icon: Gauge }] : []),
    ...(ctx.hasModule("fatigue") ? [{ to: "/staff/fatigue", label: "Fatigue", description: "Réponses quotidiennes", icon: BatteryLow }] : []),
    ...(ctx.hasModule("recovery") ? [{ to: "/staff/recuperation", label: "Récupération", description: "Signaux par joueur", icon: HeartPulse }] : []),
    ...(ctx.hasModule("reports") ? [{ to: "/staff/rapports", label: "Rapport de charge", description: "PDF / CSV", icon: FileBarChart }] : []),
  ];

  return (
    <div className="dash">
      <div className="kpi-grid kpi-grid-4">
        <KpiCard
          label="Charge hebdo. moyenne"
          value={l?.summary.avg_week_load ?? data.load?.summary.avg_week_load ?? null}
          unit=" UA"
          icon={Gauge}
          tone="green"
          trend={weekly.map((w) => w.load || null)}
          delta={weekDelta !== null ? { value: weekDelta, suffix: " %", label: "charge équipe, dernière sem. complète vs précédente", digits: 0 } : undefined}
          footnote={`${l?.summary.sessions ?? data.load?.summary.sessions ?? 0} séance(s) sur la période`}
          hint="Charge sRPE (RPE × minutes) cumulée par semaine pour l’effectif suivi."
          to="/staff/charge"
        />
        <KpiCard label="ACWR moyen" value={l?.summary.avg_acwr ?? null} icon={Activity} tone={l?.summary.avg_acwr && l.summary.avg_acwr > 1.5 ? "red" : "blue"} footnote={l ? `${l.zones.optimal} en zone optimale · ${l.zones.high} élevé(s)` : undefined} hint="Ratio charge aiguë (7 j) / charge chronique (28 j). « — » si l’historique est insuffisant." />
        <KpiCard label="Distance parcourue" value={l?.summary.total_distance_km ?? null} unit=" km" icon={Footprints} tone="violet" footnote="Cumul GPS de la période" />
        <KpiCard label="Sprints" value={l?.summary.total_sprints ?? null} icon={Zap} tone="amber" footnote="Cumul GPS de la période" />
        <KpiCard label="Vitesse maximale" value={fastest?.max_speed_kmh ?? null} unit=" km/h" icon={Timer} tone="red" footnote={fastest ? fastest.name : "Aucune donnée GPS"} />
        <KpiCard label="RPE moyen" value={l ? (mean(l.players.map((p) => p.avg_rpe)) === null ? null : Math.round((mean(l.players.map((p) => p.avg_rpe)) as number) * 10) / 10) : null} unit="/10" icon={Dumbbell} tone="slate" footnote="Effort perçu déclaré" />
        <KpiCard
          label="Fatigue déclarée (7 j)"
          value={wellness.data?.trend_7d.fatigue ?? data.wellness?.trend_7d.fatigue ?? null}
          unit="/5"
          icon={BatteryLow}
          tone="amber"
          trend={series.map((p) => p.fatigue ?? null)}
          delta={{ value: diff(wellness.data?.trend_7d.fatigue ?? data.wellness?.trend_7d.fatigue, wellness.data?.previous_7d.fatigue ?? data.wellness?.previous_7d.fatigue), label: "vs 7 j précédents", invert: true }}
          to="/staff/fatigue"
        />
        <KpiCard label="Participation questionnaires" value={wellness.data?.participation_7d ?? null} unit=" %" icon={ClipboardCheck} tone="green" footnote={`Aujourd’hui : ${dash(wellness.data?.response_rate ?? data.wellness?.response_rate ?? null, " %")}`} to="/staff/bien-etre" />
      </div>

      <QuickActions items={actions} label="Raccourcis du préparateur physique" />

      <div className="dash-grid">
        <Panel span={8} icon={TrendingUp} title="Courbe de charge" subtitle="Charge aiguë (7 j), chronique (28 j) et ACWR quotidien" className="chart-card" actions={<PanelLink to="/staff/charge">Détail</PanelLink>}>
          <LineChart
            height={260}
            secondAxis
            zoom={(l?.daily.length ?? 0) > 30}
            exportName="courbe-de-charge"
            loading={load.isLoading}
            categories={(l?.daily ?? []).map((d) => shortDay(d.date))}
            series={[
              { name: "Charge aiguë", data: (l?.daily ?? []).map((d) => d.acute), color: "#10B981", area: true },
              { name: "Charge chronique", data: (l?.daily ?? []).map((d) => d.chronic), color: "#0F172A", dashed: true },
              { name: "ACWR", data: (l?.daily ?? []).map((d) => d.acwr), color: "#F59E0B", yAxisIndex: 1 },
            ]}
            emptyLabel="Aucune charge enregistrée sur la période."
          />
        </Panel>
        <Panel span={4} icon={Gauge} title="Zones ACWR" subtitle="Répartition des joueurs (règle documentée)" className="chart-card">
          <DonutChart
            height={260}
            loading={load.isLoading}
            centerLabel="joueurs"
            colors={["#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#94A3B8"]}
            items={l ? [{ label: "Charge basse", value: l.zones.low }, { label: "Optimale", value: l.zones.optimal }, { label: "À surveiller", value: l.zones.watch }, { label: "Élevée", value: l.zones.high }, { label: "Historique insuffisant", value: l.zones.insufficient }] : []}
          />
        </Panel>

        <Panel
          span={7}
          icon={GitCompareArrows}
          title="Comparaison entre joueurs"
          subtitle={`Classement sur la période (${filters.days} j) — cliquez une barre pour ouvrir la fiche`}
          className="chart-card"
          actions={
            <select className="dash-select" aria-label="Indicateur physique" value={metric} onChange={(e) => setMetric(e.target.value as LoadMetric)}>
              {(Object.keys(LOAD_METRICS) as LoadMetric[]).map((k) => <option key={k} value={k}>{LOAD_METRICS[k].label}</option>)}
            </select>
          }
        >
          <BarChart
            height={300}
            horizontal
            loading={load.isLoading}
            unit={LOAD_METRICS[metric].unit}
            categories={ranking.map((p) => p.name)}
            series={[{ name: LOAD_METRICS[metric].label, data: ranking.map((p) => p[metric] as number), color: "#10B981" }]}
            onClick={(index) => ranking[index] && navigate(`/staff/joueurs/${ranking[index].player_id}`)}
            emptyLabel="Aucune donnée pour cet indicateur sur la période."
          />
        </Panel>
        <Panel span={5} icon={HeartPulse} title="Tendances de récupération" subtitle="Statut par règles transparentes (non médical)" className="chart-card" actions={<PanelLink to="/staff/recuperation">Détail</PanelLink>}>
          <DonutChart
            height={200}
            loading={recovery.isLoading}
            centerLabel="joueurs"
            colors={["#10B981", "#F59E0B", "#EF4444"]}
            items={recovery.data ? [{ label: recoveryStatusLabels.good, value: recovery.data.counts.good }, { label: recoveryStatusLabels.attention, value: recovery.data.counts.attention }, { label: recoveryStatusLabels.watch, value: recovery.data.counts.watch }] : []}
          />
          {recovery.data && <p className="dash-note">{recovery.data.disclaimer}</p>}
        </Panel>

        <Panel
          span={6}
          icon={HeartPulse}
          title="Bien-être de l’effectif"
          subtitle="Moyennes quotidiennes des questionnaires"
          className="chart-card"
          actions={<Segmented label="Indicateur de bien-être" value={wellnessView} onChange={setWellnessView} options={[{ value: "score", label: "Score" }, { value: "fatigue", label: "Fatigue" }, { value: "sleep", label: "Sommeil" }]} />}
        >
          <AreaChart
            height={240}
            categories={series.map((p) => shortDay(p.date))}
            unit={wellnessView === "sleep" ? " h" : ""}
            series={[
              wellnessView === "score"
                ? { name: "Score moyen /25", data: series.map((p) => p.score ?? null) }
                : wellnessView === "fatigue"
                  ? { name: "Fatigue moyenne /5", data: series.map((p) => p.fatigue ?? null), color: "#F59E0B" }
                  : { name: "Sommeil moyen (h)", data: series.map((p) => p.sleep_hours ?? null), color: "#3B82F6" },
            ]}
            emptyLabel="Aucun questionnaire sur la période."
          />
        </Panel>
        <Panel span={6} icon={TriangleAlert} title="Joueurs nécessitant une attention" subtitle="Selon les règles existantes (charge, bien-être) — aucun diagnostic" actions={<PanelLink to="/staff/alertes">Alertes</PanelLink>}>
          {recovery.isLoading ? (
            <div className="skeleton" style={{ height: 220 }} />
          ) : watch.length ? (
            <div className="dash-table-scroll">
              <table className="dash-table">
                <thead><tr><th>Joueur</th><th className="num">ACWR</th><th className="num">Fatigue 7 j</th><th>Signaux</th><th>Statut</th></tr></thead>
                <tbody>
                  {watch.map((p) => (
                    <tr key={p.player_id}>
                      <td><Link className="rank-name" to={`/staff/joueurs/${p.player_id}`}>{p.name}</Link></td>
                      <td className="num">{dash(p.acwr, "", 2)}</td>
                      <td className="num">{dash(p.fatigue_7d)}</td>
                      <td className="signals-cell">{p.signals.length ? p.signals.join(" · ") : "—"}</td>
                      <td><Badge tone={recoveryStatusTones[p.status]} dot>{recoveryStatusLabels[p.status]}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState compact title="Aucun signal" description="Aucun joueur ne déclenche de règle d’attention." />
          )}
          {data.alerts && data.alerts.items.length > 0 && (
            <>
              <h4 className="dash-subtitle"><ShieldAlert size={13} /> Dernières alertes ({data.alerts.items.length})</h4>
              <ul className="dash-list">
                {data.alerts.items.slice(0, 3).map((alert, i) => (
                  <li key={i}>
                    <span className={`alert-dot ${alert.level}`} />
                    <span className="dash-row-copy"><strong>{alert.title}{alert.player_name ? ` — ${alert.player_name}` : ""}</strong><small>{alert.detail}</small></span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}

// =====================================================================
// ANALYSTE DE PERFORMANCE
// =====================================================================
type RankKey = "goals" | "assists" | "xg" | "pass_accuracy" | "minutes" | "goals_per90" | "duel_success" | "defensive_actions_per90" | "shots";
const RANK_METRICS: Record<RankKey, { label: string; unit: string; digits: number }> = {
  goals: { label: "Buts", unit: "", digits: 0 },
  assists: { label: "Passes décisives", unit: "", digits: 0 },
  xg: { label: "xG", unit: "", digits: 2 },
  pass_accuracy: { label: "Précision des passes", unit: " %", digits: 1 },
  minutes: { label: "Minutes jouées", unit: " min", digits: 0 },
  goals_per90: { label: "Buts / 90 min", unit: "", digits: 2 },
  duel_success: { label: "Duels gagnés", unit: " %", digits: 1 },
  defensive_actions_per90: { label: "Actions déf. / 90 min", unit: "", digits: 2 },
  shots: { label: "Tirs", unit: "", digits: 0 },
};
type MatchKey = "shots" | "shots_on_target" | "xg" | "pass_accuracy" | "duel_success" | "defensive_actions";
const MATCH_METRICS: Record<MatchKey, string> = {
  shots: "Tirs",
  shots_on_target: "Tirs cadrés",
  xg: "xG",
  pass_accuracy: "Précision des passes (%)",
  duel_success: "Duels gagnés (%)",
  defensive_actions: "Actions défensives",
};
const MONTH_FMT = new Intl.DateTimeFormat("fr-FR", { month: "short", year: "2-digit" });

export function AnalystDashboard({ filters }: { data: OverviewData; filters: DashFilters }) {
  const ctx = useStaffContext();
  const navigate = useNavigate();
  const [rankKey, setRankKey] = useState<RankKey>("goals");
  const [matchKey, setMatchKey] = useState<MatchKey>("xg");
  const [scatter, setScatter] = useState<"xg" | "minutes">("xg");
  const [positionKey, setPositionKey] = useState<"goals_per90" | "pass_accuracy" | "duel_success" | "defensive_actions_per90">("pass_accuracy");
  const stats = useQuery({
    queryKey: ["staff", "statistics", "dash", filters.teamId, filters.season, filters.dateFrom, filters.dateTo],
    queryFn: () => staffApi.statistics({ team_id: filters.teamId, season: filters.season, date_from: filters.dateFrom, date_to: filters.dateTo }),
    placeholderData: keepPreviousData,
    enabled: ctx.can("view_performance"),
  });
  const s = stats.data;
  const players = s?.players ?? [];
  const matches = s ? byDate(s.matches) : [];
  const topIds = useMemo(() => [...players].sort((a, b) => Number(b.minutes ?? 0) - Number(a.minutes ?? 0)).slice(0, 3).map((p) => p.player_id), [players]);
  const [selected, setSelected] = useState<string[]>([]);
  const compareIds = selected.length >= 2 ? selected : topIds;
  const compare = useQuery({
    queryKey: ["staff", "compare", "dash", compareIds, filters.dateFrom, filters.dateTo],
    queryFn: () => staffApi.compare(compareIds, { date_from: filters.dateFrom, date_to: filters.dateTo }),
    enabled: ctx.can("view_performance") && compareIds.length >= 2,
  });
  const num = (v: unknown) => (typeof v === "number" ? v : null);
  const ranking = [...players].filter((p) => num(p[rankKey]) !== null && (rankKey !== "pass_accuracy" && rankKey !== "duel_success" ? true : Number(p.minutes) >= 90)).sort((a, b) => (num(b[rankKey]) as number) - (num(a[rankKey]) as number)).slice(0, 10);
  const totalShots = sum(matches.map((m) => m.shots));
  const onTarget = sum(matches.map((m) => m.shots_on_target));
  const xgTotal = sum(matches.map((m) => m.xg));

  // Histogramme de la precision des passes (joueurs avec au moins 90 minutes).
  const histogram = useMemo(() => {
    const values = players.filter((p) => Number(p.minutes) >= 90).map((p) => num(p.pass_accuracy)).filter((v): v is number => v !== null);
    const bins = [50, 60, 70, 75, 80, 85, 90, 101];
    return {
      labels: ["< 60 %", "60-70 %", "70-75 %", "75-80 %", "80-85 %", "85-90 %", "≥ 90 %"],
      counts: bins.slice(0, -1).map((low, i) => values.filter((v) => (i === 0 ? v < bins[1] : v >= low && v < bins[i + 1])).length),
      n: values.length,
    };
  }, [players]);

  const monthly = useMemo(() => {
    const groups = new Map<string, typeof matches>();
    matches.forEach((m) => {
      const key = m.date.slice(0, 7);
      groups.set(key, [...(groups.get(key) ?? []), m]);
    });
    return [...groups.entries()].map(([key, rows]) => ({
      label: MONTH_FMT.format(new Date(`${key}-01T00:00:00`)),
      goalsFor: Math.round(((sum(rows.map((r) => r.goals_for)) ?? 0) / rows.length) * 100) / 100,
      goalsAgainst: Math.round(((sum(rows.map((r) => r.goals_against)) ?? 0) / rows.length) * 100) / 100,
      pass: mean(rows.map((r) => r.pass_accuracy)),
      xg: mean(rows.map((r) => r.xg)),
    }));
  }, [matches]);

  const actions: QuickAction[] = [
    ...(ctx.hasModule("statistics") ? [{ to: "/staff/statistiques", label: "Statistiques détaillées", description: "Tableau triable, filtres", icon: BarChart3 }] : []),
    ...(ctx.hasModule("comparison") ? [{ to: "/staff/comparaisons", label: "Comparaisons", description: "Joueurs ou périodes", icon: GitCompareArrows }] : []),
    ...(ctx.hasModule("performance") ? [{ to: "/staff/performances", label: "Performances", description: "7 dimensions", icon: Radar }] : []),
    ...(ctx.hasModule("reports") ? [{ to: "/staff/rapports", label: "Rapports", description: "PDF / CSV", icon: FileBarChart }] : []),
  ];
  const record = s?.team;

  return (
    <div className="dash">
      <div className="kpi-grid kpi-grid-4">
        <KpiCard label="Matchs analysés" value={record?.played ?? null} icon={ClipboardList} tone="slate" footnote={record ? `${record.wins} V · ${record.draws} N · ${record.losses} D — ${periodText(filters)}` : periodText(filters)} to="/staff/statistiques" />
        <KpiCard label="Minutes jouées" value={players.length ? (sum(players.map((p) => num(p.minutes))) ?? 0).toLocaleString("fr-FR") : null} unit=" min" icon={Timer} tone="blue" footnote={`${players.length} joueur(s) avec statistiques`} />
        <KpiCard label="Buts · Passes D." value={players.length ? `${sum(players.map((p) => num(p.goals))) ?? 0} · ${sum(players.map((p) => num(p.assists))) ?? 0}` : null} icon={Goal} tone="green" trend={matches.map((m) => m.goals_for)} footnote="Buts de l’équipe par match (courbe)" />
        <KpiCard label="xG cumulé" value={xgTotal === null ? null : Math.round(xgTotal * 100) / 100} icon={Target} tone="violet" trend={matches.map((m) => m.xg)} footnote={xgTotal !== null && record ? `Buts réels : ${record.goals_for}` : "xG non renseigné"} hint="Somme des buts attendus (xG) saisis match par match. Absent si aucune valeur n’est saisie." />
        <KpiCard label="Précision des passes" value={record?.pass_accuracy ?? null} unit=" %" icon={Footprints} tone="green" trend={matches.map((m) => m.pass_accuracy)} footnote="Moyenne des matchs de la période" />
        <KpiCard label="Duels gagnés" value={record?.duel_success ?? null} unit=" %" icon={Swords} tone="amber" trend={matches.map((m) => m.duel_success)} footnote="Moyenne des matchs de la période" />
        <KpiCard label="Tirs cadrés" value={totalShots ? Math.round(((onTarget ?? 0) / totalShots) * 1000) / 10 : null} unit=" %" icon={Crosshair} tone="red" footnote={totalShots ? `${onTarget} / ${totalShots} tirs` : "Aucun tir saisi"} />
        <KpiCard label="Buts encaissés" value={record?.goals_against ?? null} icon={Shield} tone="slate" trend={matches.map((m) => m.goals_against)} footnote={record?.played ? `${(record.goals_against / record.played).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} par match` : undefined} />
      </div>

      <QuickActions items={actions} label="Raccourcis de l’analyste" />

      {stats.isLoading ? (
        <div className="skeleton" style={{ height: 320 }} />
      ) : (
        <div className="dash-grid">
          <Panel
            span={7}
            icon={ListOrdered}
            title="Classement par indicateur"
            subtitle="Top 10 — pourcentages calculés pour les joueurs ayant au moins 90 minutes"
            className="chart-card"
            actions={
              <select className="dash-select" aria-label="Indicateur de classement" value={rankKey} onChange={(e) => setRankKey(e.target.value as RankKey)}>
                {(Object.keys(RANK_METRICS) as RankKey[]).map((k) => <option key={k} value={k}>{RANK_METRICS[k].label}</option>)}
              </select>
            }
          >
            <BarChart
              height={300}
              horizontal
              exportName={`classement-${rankKey}`}
              unit={RANK_METRICS[rankKey].unit}
              categories={ranking.map((p) => p.name)}
              series={[{ name: RANK_METRICS[rankKey].label, data: ranking.map((p) => num(p[rankKey])), color: "#3B82F6" }]}
              onClick={(index) => ranking[index] && navigate(`/staff/joueurs/${ranking[index].player_id}`)}
              emptyLabel="Aucune valeur pour cet indicateur."
            />
          </Panel>
          <Panel span={5} icon={Radar} title="Radar comparatif" subtitle={selected.length >= 2 ? "Joueurs sélectionnés" : "Par défaut : les 3 joueurs les plus utilisés"} className="chart-card" actions={<PanelLink to="/staff/comparaisons">Comparer</PanelLink>}>
            <div className="radar-pickers">
              {[0, 1, 2].map((slot) => (
                <select
                  key={slot}
                  className="dash-select"
                  aria-label={`Joueur ${slot + 1} du radar`}
                  value={compareIds[slot] ?? ""}
                  onChange={(e) => {
                    const next = [...compareIds];
                    next[slot] = e.target.value;
                    setSelected([...new Set(next.filter(Boolean))]);
                  }}
                >
                  <option value="">{slot === 2 ? "— (facultatif)" : "Choisir"}</option>
                  {players.map((p) => <option key={p.player_id} value={p.player_id}>{p.name}</option>)}
                </select>
              ))}
            </div>
            <RadarChart
              height={250}
              loading={compare.isLoading}
              indicators={compare.data?.players[0]?.dimensions.map((d) => d.label) ?? []}
              series={(compare.data?.players ?? []).map((p, i) => ({ name: p.name, values: p.dimensions.map((d) => d.score), color: ["#10B981", "#3B82F6", "#F59E0B"][i] }))}
              emptyLabel="Dimensions insuffisamment renseignées pour ces joueurs (au moins trois notées en commun)."
            />
          </Panel>

          <Panel
            span={6}
            icon={ScatterIcon}
            title="Nuage de points"
            subtitle={scatter === "xg" ? "xG vs buts réels par joueur (taille = minutes)" : "Minutes jouées vs contributions (buts + passes D.)"}
            className="chart-card"
            actions={<Segmented label="Axes du nuage" value={scatter} onChange={setScatter} options={[{ value: "xg", label: "xG / buts" }, { value: "minutes", label: "Minutes / contributions" }]} />}
          >
            <ScatterChart
              height={270}
              exportName="nuage-joueurs"
              xLabel={scatter === "xg" ? "xG" : "Minutes"}
              yLabel={scatter === "xg" ? "Buts" : "Buts + passes D."}
              points={players.map((p) => ({
                name: p.name,
                x: scatter === "xg" ? num(p.xg) : num(p.minutes),
                y: scatter === "xg" ? num(p.goals) : (num(p.goals) ?? 0) + (num(p.assists) ?? 0),
                size: scatter === "xg" ? (num(p.minutes) ?? 0) / 40 : 12,
                color: { Gardiens: "#64748B", Défenseurs: "#0F172A", Milieux: "#3B82F6", Attaquants: "#10B981" }[p.position_group] ?? "#10B981",
              }))}
              onClick={(index) => {
                const valid = players.filter((p) => (scatter === "xg" ? num(p.xg) !== null : num(p.minutes) !== null));
                if (valid[index]) navigate(`/staff/joueurs/${valid[index].player_id}`);
              }}
            />
            <p className="dash-note">Couleur : gris = gardiens, bleu nuit = défenseurs, bleu = milieux, vert = attaquants.</p>
          </Panel>
          <Panel span={6} icon={BarChart3} title="Histogramme — précision des passes" subtitle={`Distribution des joueurs (${histogram.n} joueur(s) ≥ 90 min)`} className="chart-card">
            <BarChart height={270} integer categories={histogram.labels} series={[{ name: "Joueurs", data: histogram.n ? histogram.counts : [], color: "#8B5CF6" }]} emptyLabel="Pas assez de minutes jouées pour la distribution." />
          </Panel>

          <Panel
            span={8}
            icon={GitCompareArrows}
            title="Comparaison entre matchs"
            subtitle="Indicateur collectif par match et buts marqués"
            className="chart-card"
            actions={
              <select className="dash-select" aria-label="Indicateur par match" value={matchKey} onChange={(e) => setMatchKey(e.target.value as MatchKey)}>
                {(Object.keys(MATCH_METRICS) as MatchKey[]).map((k) => <option key={k} value={k}>{MATCH_METRICS[k]}</option>)}
              </select>
            }
          >
            <LineChart
              height={260}
              secondAxis
              zoom={matches.length > 10}
              exportName={`matchs-${matchKey}`}
              categories={matches.map((m) => `${shortDay(m.date)} ${stripFictif(m.opponent)}`)}
              series={[
                { name: MATCH_METRICS[matchKey], data: matches.map((m) => m[matchKey] as number | null), type: "bar", color: "#3B82F6" },
                { name: "Buts marqués", data: matches.map((m) => m.goals_for), color: "#10B981", yAxisIndex: 1 },
              ]}
              emptyLabel="Aucun match joué sur le filtre."
            />
          </Panel>
          <Panel
            span={4}
            icon={Users}
            title="Performances par poste"
            subtitle={`Taux agrégés par ligne (${periodText(filters)}) : réussis / tentés cumulés ; buts et actions défensives pour 90 min cumulées`}
            className="chart-card"
            actions={
              <select className="dash-select" aria-label="Indicateur par poste" value={positionKey} onChange={(e) => setPositionKey(e.target.value as typeof positionKey)}>
                <option value="pass_accuracy">Précision passes</option>
                <option value="duel_success">Duels gagnés</option>
                <option value="goals_per90">Buts / 90</option>
                <option value="defensive_actions_per90">Actions déf. / 90</option>
              </select>
            }
          >
            <BarChart height={260} categories={(s?.by_position ?? []).map((g) => g.group)} series={[{ name: "Valeur", data: (s?.by_position ?? []).map((g) => g[positionKey]), color: "#10B981" }]} emptyLabel="Aucune donnée par poste." />
          </Panel>

          <Panel span={12} icon={TrendingUp} title="Tendances par période" subtitle="Moyennes mensuelles par match (buts, précision des passes, xG)" className="chart-card">
            <LineChart
              height={230}
              secondAxis
              categories={monthly.map((m) => m.label)}
              series={[
                { name: "Buts marqués / match", data: monthly.map((m) => m.goalsFor), color: "#10B981", type: "bar" },
                { name: "Buts encaissés / match", data: monthly.map((m) => m.goalsAgainst), color: "#EF4444", type: "bar" },
                { name: "xG / match", data: monthly.map((m) => (m.xg === null ? null : Math.round(m.xg * 100) / 100)), color: "#8B5CF6" },
                { name: "Précision des passes (%)", data: monthly.map((m) => (m.pass === null ? null : Math.round(m.pass * 10) / 10)), color: "#0F172A", yAxisIndex: 1 },
              ]}
              emptyLabel="Aucun match sur le filtre."
            />
            <p className="dash-note">Aucune carte de chaleur ni donnée de positionnement n’est affichée : ces données ne sont pas collectées.</p>
          </Panel>
        </div>
      )}
    </div>
  );
}

// =====================================================================
// STAFF MEDICAL
// =====================================================================
export function MedicalDashboard({ data, filters }: { data: OverviewData; filters: DashFilters }) {
  const ctx = useStaffContext();
  const navigate = useNavigate();
  const injuries = useQuery({ queryKey: ["staff", "injuries", "dash", filters.teamId], queryFn: () => staffApi.injuries({ team_id: filters.teamId }), enabled: ctx.can("view_medical") });
  const availability = useQuery({ queryKey: ["staff", "availability", "dash", filters.teamId], queryFn: () => staffApi.availability({ team_id: filters.teamId }), enabled: ctx.can("view_availability") });
  const items = injuries.data?.items ?? [];
  const active = items.filter((i) => i.status !== "fit");
  const now = Date.now();
  const upcomingReturns = active.filter((i) => i.expected_return_date).sort((a, b) => (a.expected_return_date as string).localeCompare(b.expected_return_date as string));
  const returns14 = upcomingReturns.filter((i) => { const d = daysUntil(i.expected_return_date as string); return d >= 0 && d <= 14; });
  const stale = active.filter((i) => i.overdue || now - new Date(i.updated_at).getTime() > 7 * DAY_MS);
  const counts = availability.data?.counts ?? { available: data.kpis.available, limited: data.kpis.limited, unavailable: data.kpis.unavailable };

  // Statistiques historiques : dossiers OUVERTS pendant la periode selectionnee (date de blessure), quel que soit leur statut.
  // La situation actuelle (dossiers en cours, retours prevus) ne depend pas de la periode : une blessure ancienne peut rester active.
  const period = periodText(filters);
  const opened = useMemo(() => items.filter((i) => i.injury_date.slice(0, 10) >= filters.dateFrom && i.injury_date.slice(0, 10) <= filters.dateTo), [items, filters.dateFrom, filters.dateTo]);
  const spanDays = Math.round((new Date(`${filters.dateTo}T00:00:00`).getTime() - new Date(`${filters.dateFrom}T00:00:00`).getTime()) / DAY_MS) + 1;
  const daily = spanDays <= 31;
  const history = useMemo(() => {
    const map = new Map<string, number>();
    if (daily) {
      // un point par jour de la periode (zeros explicites : chaque jour est couvert par les dossiers enregistres)
      for (let t = new Date(`${filters.dateFrom}T00:00:00`); t <= new Date(`${filters.dateTo}T00:00:00`); t = new Date(t.getFullYear(), t.getMonth(), t.getDate() + 1)) {
        map.set(`${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`, 0);
      }
      opened.forEach((i) => map.set(i.injury_date.slice(0, 10), (map.get(i.injury_date.slice(0, 10)) ?? 0) + 1));
      return [...map.entries()].map(([k, v]) => ({ label: frDay(k).slice(0, 5), value: v }));
    }
    opened.forEach((i) => map.set(i.injury_date.slice(0, 7), (map.get(i.injury_date.slice(0, 7)) ?? 0) + 1));
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => ({ label: MONTH_FMT.format(new Date(`${k}-01T00:00:00`)), value: v }));
  }, [opened, daily, filters.dateFrom, filters.dateTo]);
  const byArea = useMemo(() => {
    const map = new Map<string, number>();
    opened.forEach((i) => map.set(i.body_area, (map.get(i.body_area) ?? 0) + 1));
    return [...map.entries()].sort((a, b) => b[1] - a[1]);
  }, [opened]);

  // Chronologie : barre empilee [debut -> aujourd'hui] + [aujourd'hui -> retour prevu].
  const timeline = useMemo(() => {
    const rows = active.slice(0, 10);
    if (!rows.length) return null;
    const origin = Math.min(...rows.map((r) => new Date(r.injury_date).getTime()));
    const today = Date.now();
    const day = (t: number) => Math.round((t - origin) / DAY_MS);
    return {
      origin,
      names: rows.map((r) => r.player_name),
      offset: rows.map((r) => day(new Date(r.injury_date).getTime())),
      elapsed: rows.map((r) => Math.max(0, day(today) - day(new Date(r.injury_date).getTime()))),
      remaining: rows.map((r) => (r.expected_return_date ? Math.max(0, day(new Date(r.expected_return_date).getTime()) - day(today)) : null)),
      todayIndex: day(today),
      rows,
    };
  }, [active]);

  const actions: QuickAction[] = [
    ...(ctx.hasModule("injuries") ? [{ to: "/staff/blessures", label: "Dossiers de blessure", description: "Accès tracé", icon: Stethoscope }] : []),
    ...(ctx.hasModule("medical") ? [{ to: "/staff/suivi-medical", label: "Suivi médical", description: "Tableau et journal d’accès", icon: ClipboardList }] : []),
    ...(ctx.hasModule("availability") ? [{ to: "/staff/disponibilite", label: "Disponibilité", description: "Statuts et absences", icon: UserCheck }] : []),
    ...(ctx.hasModule("recovery") ? [{ to: "/staff/recuperation", label: "Récupération", description: "Signaux descriptifs", icon: HeartPulse }] : []),
  ];

  return (
    <div className="dash">
      <p className="dash-note dash-scope-note">
        <CalendarClock size={13} /> Indicateurs ci-dessous : <strong>situation médicale actuelle</strong> (aujourd’hui), indépendante de la période.
        Les retours prévus utilisent une fenêtre fixe de 14 jours. L’historique des blessures et les zones concernées suivent la période sélectionnée ({period}).
      </p>
      <div className="kpi-grid kpi-grid-4">
        <KpiCard label="Joueurs disponibles" value={counts.available} icon={UserCheck} tone="green" footnote={`sur ${counts.available + counts.limited + counts.unavailable} joueur(s) suivi(s)`} to="/staff/disponibilite" />
        <KpiCard label="Indisponibles" value={counts.unavailable} icon={UserX} tone="red" footnote="Tous motifs" to="/staff/disponibilite" />
        <KpiCard label="En reprise" value={counts.limited} icon={Activity} tone="amber" footnote="Retour progressif" />
        <KpiCard label="Blessures en cours" value={injuries.data ? injuries.data.summary.active : null} icon={Stethoscope} tone="red" footnote={injuries.data ? `${injuries.data.summary.injured} blessé(s) · ${injuries.data.summary.rehab} en réathlétisation` : undefined} to="/staff/blessures" />
        <KpiCard label="Retour à l’entraînement" value={injuries.data ? injuries.data.summary.returning : null} icon={Dumbbell} tone="blue" footnote="Étape saisie par le staff médical" />
        <KpiCard label="Retours prévus (14 j)" value={injuries.data ? returns14.length : null} icon={CalendarClock} tone="green" footnote={returns14[0] ? `Fenêtre fixe · prochain : ${formatDate(returns14[0].expected_return_date as string)}` : "Fenêtre fixe · aucune date dans les 14 j"} hint="Fenêtre fixe des 14 prochains jours, indépendante de la période sélectionnée. Dates prévisionnelles saisies dans les dossiers ; les dates dépassées sont comptées dans « Dossiers à suivre ». Aucune prévision automatique." />
        <KpiCard label="Dossiers à suivre" value={injuries.data ? stale.length : null} icon={Hourglass} tone="amber" footnote="Retour dépassé ou sans mise à jour depuis 7 j" />
        <KpiCard label="Jours d’absence cumulés" value={injuries.data ? injuries.data.summary.days_out_total : null} unit=" j" icon={BatteryLow} tone="slate" footnote="Dossiers en cours" />
      </div>

      <QuickActions items={actions} label="Raccourcis du staff médical" />

      <div className="dash-grid">
        <Panel span={8} icon={Hourglass} title="Chronologie de récupération" subtitle="De la date de blessure au retour prévu (saisi) — trait : aujourd’hui" className="chart-card" actions={<PanelLink to="/staff/blessures">Dossiers</PanelLink>}>
          <Chart
            height={Math.max(200, (timeline?.rows.length ?? 0) * 34 + 60)}
            loading={injuries.isLoading}
            empty={!timeline}
            emptyLabel="Aucun dossier de blessure en cours."
            onEvents={{ click: (p: unknown) => { const e = p as { dataIndex: number }; const row = timeline?.rows[e.dataIndex]; if (row) navigate(`/staff/blessures/${row.id}`); } }}
            option={
              timeline
                ? {
                    tooltip: {
                      ...tooltipStyle,
                      trigger: "axis",
                      axisPointer: { type: "shadow" },
                      formatter: (params: unknown) => {
                        const row = timeline.rows[(params as { dataIndex: number }[])[0].dataIndex];
                        return `<strong>${row.player_name}</strong><br/>${injuryStatusLabels[row.status]} · depuis le ${formatDate(row.injury_date)}<br/>${row.expected_return_date ? `Retour prévu : ${formatDate(row.expected_return_date)}` : "Retour prévu : non renseigné"}`;
                      },
                    },
                    legend: { bottom: 0, data: ["Écoulé", "Restant (prévu)"], icon: "roundRect", itemWidth: 10, itemHeight: 6, textStyle: { color: "#64748B", fontSize: 11 } },
                    grid: { left: 6, right: 18, top: 8, bottom: 30, containLabel: true },
                    xAxis: { type: "value", ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => new Date(timeline.origin + v * DAY_MS).toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit" }) } },
                    yAxis: { type: "category", data: timeline.names, inverse: true, ...axisStyle },
                    series: [
                      { type: "bar", stack: "t", name: "base", itemStyle: { color: "transparent" }, emphasis: { disabled: true }, data: timeline.offset, tooltip: { show: false } },
                      { type: "bar", stack: "t", name: "Écoulé", barMaxWidth: 14, itemStyle: { color: "#EF4444", borderRadius: [4, 0, 0, 4] }, data: timeline.elapsed, markLine: { symbol: "none", silent: true, label: { show: false }, lineStyle: { color: "#0F172A", type: "dashed" }, data: [{ xAxis: timeline.todayIndex }] } },
                      { type: "bar", stack: "t", name: "Restant (prévu)", barMaxWidth: 14, itemStyle: { color: "#10B981", borderRadius: [0, 4, 4, 0] }, data: timeline.remaining },
                    ],
                  }
                : {}
            }
          />
        </Panel>
        <Panel span={4} icon={Stethoscope} title="Répartition des statuts" subtitle="Dossiers en cours" className="chart-card">
          <DonutChart
            height={240}
            loading={injuries.isLoading}
            centerLabel="dossiers"
            colors={["#EF4444", "#F59E0B", "#3B82F6"]}
            items={(["injured", "rehab", "return_to_training"] as const).map((st) => ({ label: injuryStatusLabels[st], value: active.filter((i) => i.status === st).length }))}
            emptyLabel="Aucun dossier en cours."
          />
        </Panel>

        <Panel span={4} icon={CalendarDays} title="Calendrier des retours prévus" subtitle={new Date().toLocaleDateString("fr-FR", { month: "long", year: "numeric" })}>
          <MiniCalendar events={upcomingReturns.map((i) => ({ date: i.expected_return_date as string, label: i.overdue ? `${i.player_name} — retour prévu dépassé de ${i.overdue_days ?? "?"} j` : `${i.player_name} — retour prévu`, overdue: i.overdue }))} />
          <ul className="calendar-legend" aria-label="Légende du calendrier">
            <li><i className="is-event" /> Retour prévu (date future)</li>
            <li><i className="is-overdue" /> Date prévue dépassée, dossier ouvert</li>
            <li><i className="is-today" /> Aujourd’hui</li>
          </ul>
          <p className="dash-note">Dates saisies par le staff médical ; une date dépassée ne rend jamais le joueur apte automatiquement.</p>
        </Panel>
        <Panel span={4} icon={CalendarClock} title="Échéances de retour" subtitle="Dépassées (dossier ouvert) puis à venir, par date prévisionnelle">
          {upcomingReturns.length ? (
            <ul className="dash-list">
              {upcomingReturns.slice(0, 6).map((i) => {
                const d = i.overdue ? -(i.overdue_days ?? -daysUntil(i.expected_return_date as string)) : i.days_until_return ?? daysUntil(i.expected_return_date as string);
                return (
                  <li key={i.id}>
                    <Link to={`/staff/blessures/${i.id}`} className="dash-row">
                      <span className="dash-row-copy"><strong>{i.player_name}</strong><small>{formatDate(i.expected_return_date as string)} · {i.team_name ?? ""}</small></span>
                    </Link>
                    <Badge tone={i.overdue || d < 0 ? "red" : d <= 7 ? "amber" : "blue"}>{d < 0 ? `dépassé de ${-d} j` : d === 0 ? "aujourd’hui" : `J-${d}`}</Badge>
                  </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState compact title="Aucune date prévue" description="Aucun dossier en cours avec retour prévu." />
          )}
        </Panel>
        <Panel span={4} icon={ClipboardCheck} title="Dossiers nécessitant un suivi" subtitle="Retour dépassé ou sans mise à jour depuis 7 jours">
          {stale.length ? (
            <ul className="dash-list">
              {stale.slice(0, 6).map((i) => (
                <li key={i.id}>
                  <span className={`alert-dot ${i.overdue ? "critical" : "attention"}`} />
                  <Link to={`/staff/blessures/${i.id}`} className="dash-row">
                    <span className="dash-row-copy"><strong>{i.player_name}</strong><small>{i.overdue ? "Date de retour dépassée" : `Dernière mise à jour ${formatDate(i.updated_at)}`}</small></span>
                  </Link>
                  <Badge tone={injuryStatusTones[i.status]}>{injuryStatusLabels[i.status]}</Badge>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState compact title="Tous les dossiers sont à jour" description="Aucun dossier en retard." />
          )}
        </Panel>

        <Panel span={7} icon={BarChart3} title="Historique des blessures" subtitle={`${period} · ${opened.length} nouveau(x) dossier(s) ouvert(s), par ${daily ? "jour" : "mois"} de blessure (tous statuts actuels)`} className="chart-card">
          <BarChart height={230} integer loading={injuries.isLoading} categories={opened.length ? history.map((m) => m.label) : []} series={[{ name: "Nouvelles blessures", data: opened.length ? history.map((m) => m.value) : [], color: "#EF4444" }]} emptyLabel={`Aucune nouvelle blessure enregistrée sur la période (${period}).`} />
        </Panel>
        <Panel span={5} icon={Activity} title="Zones concernées" subtitle={`Dossiers ouverts sur la période · ${period} (confidentiel, accès tracé)`} className="chart-card">
          <BarChart height={230} horizontal integer loading={injuries.isLoading} categories={byArea.map(([k]) => k)} series={[{ name: "Dossiers", data: byArea.map(([, v]) => v), color: "#F59E0B" }]} emptyLabel={`Aucun dossier ouvert sur la période (${period}).`} />
        </Panel>
      </div>
      <p className="dash-note medical-disclaimer">
        <ShieldAlert size={13} /> Aucun diagnostic, pronostic ni décision automatique de retour au jeu : les statuts, dates prévues et décisions sont saisis par le staff médical. Les données de ce tableau sont confidentielles.
      </p>
    </div>
  );
}

function MiniCalendar({ events }: { events: { date: string; label: string; overdue?: boolean }[] }) {
  const now = new Date();
  const first = new Date(now.getFullYear(), now.getMonth(), 1);
  const start = new Date(first);
  start.setDate(first.getDate() - ((first.getDay() + 6) % 7));
  const days = Array.from({ length: 42 }, (_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
  const key = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const map = new Map<string, typeof events>();
  events.forEach((e) => map.set(e.date.slice(0, 10), [...(map.get(e.date.slice(0, 10)) ?? []), e]));
  const lastRow = days.reduce((last, d, i) => (d.getMonth() === now.getMonth() ? i : last), 0);
  return (
    <div className="mini-calendar" role="grid" aria-label="Calendrier des retours prévus">
      {["L", "M", "M", "J", "V", "S", "D"].map((d, i) => <span key={i} className="mini-calendar-head">{d}</span>)}
      {days.slice(0, Math.ceil((lastRow + 1) / 7) * 7).map((d) => {
        const ev = map.get(key(d));
        const isToday = key(d) === key(now);
        return (
          <span
            key={key(d)}
            role="gridcell"
            className={`mini-calendar-day${d.getMonth() !== now.getMonth() ? " is-out" : ""}${isToday ? " is-today" : ""}${ev ? " has-event" : ""}${ev?.some((e) => e.overdue) ? " is-overdue" : ""}`}
            title={ev ? ev.map((e) => e.label).join("\n") : undefined}
            aria-label={ev ? `${d.toLocaleDateString("fr-FR")} : ${ev.map((e) => e.label).join(", ")}` : undefined}
          >
            {d.getDate()}
            {ev && <i />}
          </span>
        );
      })}
    </div>
  );
}

export type { MatchResult };
