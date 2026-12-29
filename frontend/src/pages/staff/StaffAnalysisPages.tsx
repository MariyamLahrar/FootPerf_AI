import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { BarChart3, CalendarRange, ChartNoAxesCombined, ClipboardList, Dumbbell, FileBarChart, HeartPulse, Shield, Trophy, UserRound, X } from "lucide-react";
import { Link } from "react-router-dom";
import { cartesian, radar, radarReady, shortDay, statLabels, statText } from "../../components/player/charts";
import { RulesNote, scoreTone, SectionCard, TrendBadge } from "../../components/player/PlayerUI";
import { dash, ExportButtons, PlayerLink, positionText, StaffGate, TeamSelect } from "../../components/staff/StaffUI";
import { dimensionStatusLabel, IpgRankingTable, IpgSection, UnscoredDimensionsNote } from "../../components/ipg/Ipg";
import { Badge } from "../../components/ui/Badge";
import { Chart, CHART_COLORS, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { Field, SelectInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { Tabs } from "../../components/ui/Tabs";
import { formatDate, formatDateTime, options, positionLabels, todayIso } from "../../lib/format";
import { reportPath, staffApi, useStaffContext, type StatisticsRow } from "../../lib/staffApi";

/** Liste des joueurs accessibles (pour les selecteurs). */
function usePlayerOptions(teamId = "") {
  const query = useQuery({ queryKey: ["staff", "players", "options", teamId], queryFn: () => staffApi.players({ team_id: teamId, page_size: 100, sort: "name" }) });
  return {
    players: query.data?.items ?? [],
    options: (query.data?.items ?? []).map((p) => ({ value: p.id, label: `${p.jersey_number ? `${p.jersey_number}. ` : ""}${p.first_name} ${p.last_name} — ${p.team_name ?? ""}` })),
  };
}

// ------------------------------------------------------------------ statistiques
const STAT_TABLE: { key: string; label: string }[] = [
  { key: "matches", label: "MJ" },
  { key: "minutes", label: "Min" },
  { key: "goals", label: "B" },
  { key: "assists", label: "PD" },
  { key: "shots", label: "Tirs" },
  { key: "pass_accuracy", label: "Passes %" },
  { key: "duel_success", label: "Duels %" },
  { key: "dribble_success", label: "Drb %" },
  { key: "tackles", label: "Tac" },
  { key: "interceptions", label: "Int" },
  { key: "xg", label: "xG" },
  { key: "goals_per90", label: "B/90" },
  { key: "cards", label: "Cartons" },
];

export function StaffStatisticsPage() {
  return (
    <StaffGate module="statistics">
      <StatisticsContent />
    </StaffGate>
  );
}

function StatisticsContent() {
  const context = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const [season, setSeason] = useState("");
  const [competition, setCompetition] = useState("");
  const [position, setPosition] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sort, setSort] = useState("minutes");
  const [desc, setDesc] = useState(true);
  const query = useQuery({
    queryKey: ["staff", "statistics", teamId, season, competition, position, dateFrom, dateTo],
    queryFn: () => staffApi.statistics({ team_id: teamId, season, competition, position, date_from: dateFrom, date_to: dateTo }),
    placeholderData: keepPreviousData,
  });
  const rows = useMemo(() => {
    const items = [...(query.data?.players ?? [])];
    items.sort((a, b) => {
      const va = a[sort] as number | null;
      const vb = b[sort] as number | null;
      if (va === vb) return 0;
      if (va === null) return 1;
      if (vb === null) return -1;
      return desc ? vb - va : va - vb;
    });
    return items;
  }, [query.data, sort, desc]);
  const data = query.data;
  const toggle = (key: string) => {
    if (sort === key) setDesc(!desc);
    else {
      setSort(key);
      setDesc(true);
    }
  };
  return (
    <div className="module-page">
      <PageHeader eyebrow="ANALYSE" title="Statistiques" description="Statistiques individuelles et collectives calculées à partir des feuilles de match. Valeur absente = « — »." />
      <section className="panel-card filter-bar filter-bar-standalone" style={{ marginBottom: 14 }}>
        <TeamSelect value={teamId} onChange={setTeamId} />
        <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={(context.data?.seasons ?? []).map((s) => ({ value: s, label: s }))} onChange={(e) => setSeason(e.target.value)} />
        <SelectInput aria-label="Compétition" value={competition} placeholder="Toutes les compétitions" options={(data?.filters.competitions ?? []).map((c) => ({ value: c, label: c }))} onChange={(e) => setCompetition(e.target.value)} />
        <SelectInput aria-label="Poste" value={position} placeholder="Tous les postes" options={options(positionLabels)} onChange={(e) => setPosition(e.target.value)} />
        <input className="input" type="date" aria-label="Du" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <input className="input" type="date" aria-label="Au" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
      </section>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des statistiques">
        {data && (
          <div className="staff-stack">
            <div className="kpi-grid kpi-grid-5">
              <KpiCard label="Matchs joués" value={data.team.played} icon={Trophy} tone="slate" footnote={`${data.team.wins} V · ${data.team.draws} N · ${data.team.losses} D`} />
              <KpiCard label="Buts pour / contre" value={`${data.team.goals_for} / ${data.team.goals_against}`} icon={ChartNoAxesCombined} tone="green" />
              <KpiCard label="Précision des passes" value={dash(data.team.pass_accuracy, " %")} icon={BarChart3} tone="blue" />
              <KpiCard label="Duels gagnés" value={dash(data.team.duel_success, " %")} icon={Shield} tone="violet" />
              <KpiCard label="Joueurs utilisés" value={data.players.length} icon={UserRound} tone="amber" />
            </div>
            {data.matches.length > 0 && (
              <div className="staff-two">
                <SectionCard title="Évolution match par match" className="staff-section">
                  <Chart
                    height={260}
                    option={cartesian(
                      data.matches.map((m) => `${shortDay(m.date)} ${m.opponent.replace(" (fictif)", "")}`),
                      [
                        { name: "Tirs", data: data.matches.map((m) => m.shots), type: "bar", color: "#CBD5E1" },
                        { name: "Tirs cadrés", data: data.matches.map((m) => m.shots_on_target), type: "bar" },
                        { name: "Passes réussies %", data: data.matches.map((m) => m.pass_accuracy), yAxisIndex: 1, color: "#0F172A" },
                        { name: "Duels gagnés %", data: data.matches.map((m) => m.duel_success), yAxisIndex: 1, color: "#F59E0B" },
                      ],
                      { secondAxis: true },
                    )}
                  />
                </SectionCard>
                <SectionCard title="Par ligne" className="staff-section" subtitle="Moyennes par groupe de postes">
                  <Chart
                    height={260}
                    option={cartesian(
                      data.by_position.map((g) => g.group),
                      [
                        { name: "Buts", data: data.by_position.map((g) => g.goals), type: "bar" },
                        { name: "Passes décisives", data: data.by_position.map((g) => g.assists), type: "bar", color: "#3B82F6" },
                        { name: "Actions déf. / 90", data: data.by_position.map((g) => g.defensive_actions_per90), type: "bar", color: "#0F172A" },
                      ],
                    )}
                  />
                </SectionCard>
              </div>
            )}
            <section className="panel-card table-card">
              <div className="panel-heading" style={{ padding: "14px 16px 0" }}><div><h3>Statistiques individuelles</h3><p>Cliquez un en-tête pour trier.</p></div></div>
              {rows.length === 0 ? <div className="table-empty"><EmptyState title="Aucune donnée" description="Aucune statistique pour ces filtres." /></div> : (
                <div className="table-scroll">
                  <table className="data-table compact-table">
                    <thead>
                      <tr>
                        <th className="sticky-name">Joueur</th><th>Poste</th>
                        {STAT_TABLE.map((c) => (
                          <th key={c.key} style={{ cursor: "pointer" }} onClick={() => toggle(c.key)} title={statLabels[c.key]?.label}>
                            {c.label}{sort === c.key ? (desc ? " ▼" : " ▲") : ""}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((r: StatisticsRow) => (
                        <tr key={r.player_id}>
                          <td className="sticky-name"><PlayerLink id={r.player_id} name={r.name} photo={r.photo} sub={r.team_name} /></td>
                          <td>{positionText(r.position)}</td>
                          {STAT_TABLE.map((c) => <td key={c.key}>{c.key.endsWith("accuracy") || c.key.endsWith("success") ? dash(r[c.key] as number | null, " %") : dash(r[c.key] as number | null, "", 2)}</td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ performances individuelles
export function StaffPerformancePage() {
  return (
    <StaffGate module="performance">
      <PerformanceContent />
    </StaffGate>
  );
}

function PerformanceContent() {
  const [teamId, setTeamId] = useState("");
  const { options: playerOptions } = usePlayerOptions(teamId);
  const [playerId, setPlayerId] = useState("");
  const [periodDays, setPeriodDays] = useState("45");
  const selected = playerId || playerOptions[0]?.value || "";
  const query = useQuery({
    queryKey: ["staff", "performance", selected, periodDays],
    queryFn: () => staffApi.performance(selected, Number(periodDays)),
    enabled: Boolean(selected),
  });
  const data = query.data;
  const ranking = useQuery({
    queryKey: ["staff", "ipg-ranking", teamId, periodDays],
    queryFn: () => staffApi.ipgRanking({ team_id: teamId, period_days: Number(periodDays) }),
    placeholderData: keepPreviousData,
  });
  return (
    <div className="module-page">
      <PageHeader eyebrow="ANALYSE" title="Performances" description="Sept dimensions et indice de performance global (IPG) par joueur. Un IPG n’est publié qu’avec une couverture suffisante des données ; les dimensions non accessibles à votre profil en sont exclues." />
      <section className="panel-card filter-bar filter-bar-standalone" style={{ marginBottom: 14 }}>
        <TeamSelect value={teamId} onChange={(v) => { setTeamId(v); setPlayerId(""); }} />
        <SelectInput aria-label="Joueur" value={selected} options={playerOptions} onChange={(e) => setPlayerId(e.target.value)} />
        <SelectInput aria-label="Période" value={periodDays} options={[{ value: "30", label: "30 jours" }, { value: "45", label: "45 jours" }, { value: "90", label: "90 jours" }, { value: "180", label: "180 jours" }]} onChange={(e) => setPeriodDays(e.target.value)} />
        {selected && <Link className="btn btn-ghost" to={`/staff/joueurs/${selected}`}>Fiche 360°</Link>}
      </section>
      <SectionCard title="Classement IPG" subtitle={`Joueurs de vos équipes, ${periodDays} derniers jours, par poste`} className="staff-section" >
        <QueryState isLoading={ranking.isLoading} error={ranking.error} onRetry={() => void ranking.refetch()} label="Calcul des IPG">
          {ranking.data && <IpgRankingTable rows={ranking.data.players} renderName={(r) => <button type="button" className="link-button" onClick={() => setPlayerId(r.player_id)}>{r.name}</button>} />}
        </QueryState>
      </SectionCard>
      <div style={{ height: 14 }} />
      {!selected ? <section className="panel-card"><EmptyState title="Aucun joueur" description="Aucun joueur dans vos équipes." /></section> : (
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des dimensions">
          {data && (
            <div className="staff-stack">
              <div className="staff-two">
                <SectionCard title="Radar des dimensions" subtitle={`Récente : ${data.periods.recent.filter(Boolean).map((d) => formatDate(d)).join(" → ")}`} className="staff-section">
                  {radarReady(data.dimensions) ? <Chart height={320} option={radar(data.dimensions)} /> : <EmptyState compact title="Radar indisponible" description="Moins de trois dimensions disposent de données suffisantes sur la période." />}
                  <UnscoredDimensionsNote dimensions={data.dimensions} />
                </SectionCard>
                <SectionCard title="Points forts et axes de progression" className="staff-section">
                  <h4 className="sub-heading">Points forts</h4>
                  {data.strengths.length ? <div className="chip-list">{data.strengths.map((s) => <span key={s.dimension} className="chip chip-green">{s.dimension} · {s.score.toFixed(0)}</span>)}</div> : <p className="muted-note">Aucune dimension ≥ 75/100.</p>}
                  <h4 className="sub-heading" style={{ marginTop: 12 }}>Axes de progression</h4>
                  {data.improvements.length ? <div className="chip-list">{data.improvements.map((s) => <span key={s.dimension} className="chip">{s.dimension} · {s.score.toFixed(0)}</span>)}</div> : <p className="muted-note">Aucune dimension sous le seuil.</p>}
                  <h4 className="sub-heading" style={{ marginTop: 12 }}>Meilleures performances</h4>
                  <ul className="recent-list">
                    {data.best.map((b) => <li key={b.label}><div><strong>{b.label}</strong><small>{b.context} · {formatDate(b.date)}</small></div><Badge tone="green">{b.value}</Badge></li>)}
                  </ul>
                </SectionCard>
              </div>
              <IpgSection ipg={data.ipg} dimensions={data.dimensions} />
              <div className="dimension-grid">
                {data.dimensions.map((d) => (
                  <article key={d.key} className="panel-card dimension-card">
                    <div className="panel-heading">
                      <div><h3>{d.label}</h3><p>{d.score_rule}</p></div>
                      {d.score !== null ? <Badge tone={scoreTone(d.score)}>{d.score.toFixed(0)}/100</Badge> : <span className={`dimension-status${d.status === "restricted" ? " is-restricted" : ""}`}>{dimensionStatusLabel(d)}</span>}
                    </div>
                    <ul className="indicator-list">
                      {d.indicators.map((i) => (
                        <li key={i.key}>
                          <span>{i.label}</span>
                          <strong>{dash(i.value, i.unit ? ` ${i.unit}` : "")}</strong>
                          <small>préc. {dash(i.previous)}</small>
                          <TrendBadge trend={i.trend} />
                        </li>
                      ))}
                    </ul>
                  </article>
                ))}
              </div>
              {data.match_series.length > 0 && (
                <SectionCard title="Courbe match par match" className="staff-section">
                  <Chart
                    height={260}
                    option={cartesian(
                      data.match_series.map((m) => shortDay(m.date)),
                      [
                        { name: "Précision des passes %", data: data.match_series.map((m) => m.pass_accuracy) },
                        { name: "Duels gagnés %", data: data.match_series.map((m) => m.duel_success), color: "#F59E0B" },
                        { name: "Minutes", data: data.match_series.map((m) => m.minutes), type: "bar", yAxisIndex: 1, color: "#CBD5E1" },
                      ],
                      { secondAxis: true },
                    )}
                  />
                </SectionCard>
              )}
              <RulesNote rules={data.rules} />
            </div>
          )}
        </QueryState>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ comparaisons
type CompareTab = "players" | "periods";

export function StaffComparisonPage() {
  return (
    <StaffGate module="comparison">
      <ComparisonContent />
    </StaffGate>
  );
}

function ComparisonContent() {
  const [tab, setTab] = useState<CompareTab>("players");
  return (
    <div className="module-page">
      <PageHeader eyebrow="ANALYSE" title="Comparaisons" description="Comparer 2 à 4 joueurs sur la même période, ou deux périodes pour un joueur ou le collectif." />
      <div style={{ marginBottom: 12 }}>
        <Tabs<CompareTab> value={tab} onChange={setTab} tabs={[{ value: "players", label: "Joueurs" }, { value: "periods", label: "Périodes" }]} />
      </div>
      {tab === "players" ? <ComparePlayers /> : <ComparePeriods />}
    </div>
  );
}

function ComparePlayers() {
  const { options: playerOptions } = usePlayerOptions();
  const [ids, setIds] = useState<string[]>([]);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const query = useQuery({
    queryKey: ["staff", "compare", ids, dateFrom, dateTo],
    queryFn: () => staffApi.compare(ids, { date_from: dateFrom, date_to: dateTo }),
    enabled: ids.length >= 2,
  });
  const data = query.data;
  const labels = data?.players[0]?.dimensions.map((d) => d.label) ?? [];
  // Radar : uniquement les dimensions notees pour TOUS les joueurs compares (jamais de zero a la place d'un manque).
  const radarIndexes = labels.map((_, index) => index).filter((index) => data?.players.every((p) => p.dimensions[index]?.score !== null));
  const metricKeys = ["matches", "minutes", "goals", "assists", "goals_per90", "xg_per90", "pass_accuracy", "duel_success", "dribble_success", "defensive_actions_per90", "cards"];
  return (
    <div className="staff-stack">
      <section className="panel-card staff-section">
        <div className="filter-bar" style={{ margin: 0 }}>
          <SelectInput aria-label="Ajouter un joueur" value="" placeholder={ids.length >= 4 ? "4 joueurs maximum" : "Ajouter un joueur…"} disabled={ids.length >= 4} options={playerOptions.filter((o) => !ids.includes(o.value))} onChange={(e) => e.target.value && setIds([...ids, e.target.value])} />
          <input className="input" type="date" aria-label="Du" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <input className="input" type="date" aria-label="Au" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        </div>
        <div className="compare-picks" style={{ marginTop: 10 }}>
          {ids.map((id) => (
            <span key={id} className="compare-pick">
              {playerOptions.find((o) => o.value === id)?.label.split(" — ")[0] ?? id}
              <button type="button" aria-label="Retirer" onClick={() => setIds(ids.filter((x) => x !== id))}><X size={11} /></button>
            </span>
          ))}
          {ids.length < 2 && <span className="muted-note">Sélectionnez au moins deux joueurs.</span>}
        </div>
      </section>
      {ids.length >= 2 && (
        <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Comparaison">
          {data && (
            <>
              <div className="staff-two">
                <SectionCard title="Radar comparatif" subtitle="Dimensions notées pour tous les joueurs comparés (sur 100)" className="staff-section">
                  {radarIndexes.length >= 3 ? (
                    <Chart
                      height={340}
                      option={{
                        tooltip: { ...tooltipStyle },
                        legend: { bottom: 0, textStyle: { color: "#64748B", fontSize: 11 } },
                        radar: { indicator: radarIndexes.map((index) => ({ name: labels[index], max: 100 })), radius: "62%", axisName: { color: "#334155", fontSize: 11 }, splitArea: { areaStyle: { color: ["#F8FAFC", "#FFFFFF"] } } },
                        series: [{ type: "radar", data: data.players.map((p, i) => ({ name: p.name, value: radarIndexes.map((index) => p.dimensions[index].score as number), itemStyle: { color: CHART_COLORS[i] }, areaStyle: { opacity: 0.08 } })) }],
                      }}
                    />
                  ) : <EmptyState compact title="Radar indisponible" description="Moins de trois dimensions sont notées pour l’ensemble des joueurs comparés." />}
                </SectionCard>
                <SectionCard title="Scores par dimension" className="staff-section">
                  <div className="table-scroll">
                    <table className="data-table compact-table">
                      <thead><tr><th>Dimension</th>{data.players.map((p) => <th key={p.player_id}>{p.name}</th>)}</tr></thead>
                      <tbody>
                        {labels.map((label, index) => (
                          <tr key={label}><td>{label}</td>{data.players.map((p) => {
                            const d = p.dimensions[index];
                            return <td key={p.player_id}>{d?.score !== null && d?.score !== undefined ? dash(d.score, "", 0) : <small className="cell-sub">{d ? dimensionStatusLabel(d) : "—"}</small>}</td>;
                          })}</tr>
                        ))}
                        <tr><td><strong>IPG</strong></td>{data.players.map((p) => (
                          <td key={p.player_id}>{p.ipg.value !== null ? <strong>{dash(p.ipg.value, "", 0)}</strong> : "—"}<small className="cell-sub">{p.ipg.value !== null ? `${p.ipg.status === "complete" ? "complet" : "partiel"} · ${dash(p.ipg.coverage, " %", 0)}` : "non calculé"}</small></td>
                        ))}</tr>
                      </tbody>
                    </table>
                  </div>
                </SectionCard>
              </div>
              <section className="panel-card table-card">
                <div className="table-scroll">
                  <table className="data-table compact-table compare-table">
                    <thead><tr><th>Indicateur</th>{data.players.map((p) => <th key={p.player_id}>{p.name}<br /><small>{positionText(p.position)} · {p.team_name}</small></th>)}</tr></thead>
                    <tbody>
                      {metricKeys.map((key) => (
                        <tr key={key}><td>{statLabels[key]?.label ?? key}</td>{data.players.map((p) => <td key={p.player_id}>{statText(key, p.totals[key] ?? null)}</td>)}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
              <div className="staff-two">
                <SectionCard title="Volumes pour 90 minutes" subtitle={`Valeurs brutes, même période (${formatDate(data.period[0] ?? "")} → ${formatDate(data.period[1] ?? "")})`} className="staff-section">
                  <Chart
                    height={250}
                    option={cartesian(
                      ["Buts / 90 min", "xG / 90 min", "Actions déf. / 90 min"],
                      data.players.map((p, i) => ({
                        name: p.name,
                        type: "bar" as const,
                        color: CHART_COLORS[i],
                        data: [p.totals.goals_per90 ?? null, p.totals.xg_per90 ?? null, p.totals.defensive_actions_per90 ?? null],
                      })),
                    )}
                  />
                </SectionCard>
                <SectionCard title="Taux de réussite (%)" subtitle="Pourcentages réels, sans normalisation ; valeur absente si aucune tentative" className="staff-section">
                  <Chart
                    height={250}
                    option={cartesian(
                      ["Passes réussies", "Duels gagnés", "Dribbles réussis"],
                      data.players.map((p, i) => ({
                        name: p.name,
                        type: "bar" as const,
                        color: CHART_COLORS[i],
                        data: [p.totals.pass_accuracy ?? null, p.totals.duel_success ?? null, p.totals.dribble_success ?? null],
                      })),
                      { yMax: 100, unit: " %" },
                    )}
                  />
                </SectionCard>
              </div>
              <RulesNote rules={data.rules} />
            </>
          )}
        </QueryState>
      )}
    </div>
  );
}

function isoDaysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function ComparePeriods() {
  const { options: playerOptions } = usePlayerOptions();
  const [teamId, setTeamId] = useState("");
  const [playerId, setPlayerId] = useState("");
  const [range, setRange] = useState({ a_from: isoDaysAgo(60), a_to: isoDaysAgo(31), b_from: isoDaysAgo(30), b_to: todayIso() });
  const query = useQuery({
    queryKey: ["staff", "periods", teamId, playerId, range],
    queryFn: () => staffApi.periods({ ...range, team_id: teamId, player_id: playerId }),
  });
  const data = query.data;
  return (
    <div className="staff-stack">
      <section className="panel-card staff-section">
        <div className="form-grid">
          <Field label="Sujet"><SelectInput value={playerId} placeholder="Collectif" options={playerOptions} onChange={(e) => setPlayerId(e.target.value)} /></Field>
          {!playerId && <Field label="Équipe"><TeamSelect value={teamId} onChange={setTeamId} /></Field>}
          <Field label="Période A — du"><input className="input" type="date" value={range.a_from} onChange={(e) => setRange({ ...range, a_from: e.target.value })} /></Field>
          <Field label="Période A — au"><input className="input" type="date" value={range.a_to} onChange={(e) => setRange({ ...range, a_to: e.target.value })} /></Field>
          <Field label="Période B — du"><input className="input" type="date" value={range.b_from} onChange={(e) => setRange({ ...range, b_from: e.target.value })} /></Field>
          <Field label="Période B — au"><input className="input" type="date" value={range.b_to} onChange={(e) => setRange({ ...range, b_to: e.target.value })} /></Field>
        </div>
      </section>
      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Comparaison des périodes">
        {data && (
          <section className="panel-card table-card">
            <div className="panel-heading" style={{ padding: "14px 16px 0" }}>
              <div><h3><CalendarRange size={15} /> {data.subject}</h3><p>A : {formatDate(data.periods.a[0])} → {formatDate(data.periods.a[1])} · B : {formatDate(data.periods.b[0])} → {formatDate(data.periods.b[1])}</p></div>
            </div>
            <div className="table-scroll">
              <table className="data-table compact-table">
                <thead><tr><th>Indicateur</th><th>Période A</th><th>Période B</th><th>Écart (B − A)</th></tr></thead>
                <tbody>
                  {data.rows.map((r) => {
                    const lowerBetter = ["cards", "goals_against"].includes(r.key);
                    const good = r.delta !== null && r.delta !== 0 && (r.delta > 0) !== lowerBetter;
                    return (
                      <tr key={r.key}>
                        <td>{statLabels[r.key]?.label ?? { cards: "Cartons", goals_against: "Buts encaissés", matches: "Matchs" }[r.key] ?? r.key}</td>
                        <td>{statText(r.key, r.a)}</td>
                        <td>{statText(r.key, r.b)}</td>
                        <td className={r.delta ? (good ? "delta-up" : "delta-down") : ""}>{r.delta === null ? "—" : `${r.delta > 0 ? "+" : ""}${Number.isInteger(r.delta) ? r.delta : r.delta.toFixed(1)}`}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="table-footnote">Écart descriptif entre deux périodes ; aucune projection n’est calculée.</p>
          </section>
        )}
      </QueryState>
    </div>
  );
}

// ------------------------------------------------------------------ rapports
export function StaffReportsPage() {
  return (
    <StaffGate module="reports">
      <ReportsContent />
    </StaffGate>
  );
}

function ReportsContent() {
  const { can, teamOptions } = useStaffContext();
  const [teamId, setTeamId] = useState("");
  const { options: playerOptions } = usePlayerOptions();
  const [playerId, setPlayerId] = useState("");
  const [matchId, setMatchId] = useState("");
  const [trainingId, setTrainingId] = useState("");
  const [days, setDays] = useState("28");
  const matches = useQuery({ queryKey: ["staff", "matches", "report"], queryFn: () => staffApi.matches({ page_size: 100 }) });
  const trainings = useQuery({ queryKey: ["staff", "trainings", "report"], queryFn: () => staffApi.trainings({ page_size: 100 }) });
  const team = teamId || teamOptions[0]?.value || "";
  const cards = [
    { key: "player", show: true, icon: UserRound, title: "Rapport joueur", text: "Profil, statistiques, sept dimensions et charge (selon votre profil).", select: <SelectInput aria-label="Joueur" value={playerId} placeholder="Choisir un joueur" options={playerOptions} onChange={(e) => setPlayerId(e.target.value)} />, path: playerId ? reportPath.player(playerId) : null },
    { key: "team", show: true, icon: Shield, title: "Rapport d’équipe", text: "Effectif, disponibilité, résultats et indicateurs collectifs.", select: <SelectInput aria-label="Équipe" value={team} options={teamOptions} onChange={(e) => setTeamId(e.target.value)} />, path: team ? reportPath.team(team) : null },
    { key: "match", show: true, icon: Trophy, title: "Rapport de match", text: "Score, composition, temps de jeu et statistiques individuelles.", select: <SelectInput aria-label="Match" value={matchId} placeholder="Choisir un match" options={(matches.data?.items ?? []).map((m) => ({ value: m.id, label: `${formatDateTime(m.kickoff_at)} — ${m.team_name} ${m.is_home ? "vs" : "@"} ${m.opponent}` }))} onChange={(e) => setMatchId(e.target.value)} />, path: matchId ? reportPath.match(matchId) : null },
    { key: "training", show: true, icon: Dumbbell, title: "Rapport d’entraînement", text: "Objectif, exercices, présences et données physiques autorisées.", select: <SelectInput aria-label="Séance" value={trainingId} placeholder="Choisir une séance" options={(trainings.data?.items ?? []).map((t) => ({ value: t.id, label: `${formatDateTime(t.starts_at)} — ${t.team_name} · ${t.objective ?? ""}` }))} onChange={(e) => setTrainingId(e.target.value)} />, path: trainingId ? reportPath.training(trainingId) : null },
    { key: "load", show: can("view_load"), icon: HeartPulse, title: "Charge physique", text: "Charge aiguë / chronique, ACWR et données GPS par joueur.", select: <SelectInput aria-label="Période" value={days} options={[{ value: "7", label: "7 jours" }, { value: "28", label: "28 jours" }, { value: "56", label: "56 jours" }]} onChange={(e) => setDays(e.target.value)} />, path: reportPath.load(), params: { days, team_id: teamId || undefined } },
    { key: "availability", show: can("view_availability"), icon: ClipboardList, title: "Disponibilité", text: "Statuts partageables et absences non médicales (aucun détail médical).", select: null, path: reportPath.availability(), params: { team_id: teamId || undefined } },
  ];
  return (
    <div className="module-page">
      <PageHeader eyebrow="ANALYSE" title="Rapports" description="Exports PDF et CSV soumis aux mêmes permissions que l’API. Chaque export est tracé dans le journal d’activité." />
      <div className="report-grid">
        {cards.filter((c) => c.show).map((c) => (
          <article key={c.key} className="panel-card report-card">
            <div className="report-copy">
              <span className="report-icon"><c.icon size={18} /></span>
              <div><h3>{c.title}</h3><p>{c.text}</p></div>
            </div>
            {c.select}
            {c.path ? <ExportButtons path={c.path} params={c.params} /> : <p className="muted-note"><FileBarChart size={13} /> Sélectionnez un élément pour exporter.</p>}
          </article>
        ))}
      </div>
    </div>
  );
}
