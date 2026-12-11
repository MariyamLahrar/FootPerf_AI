import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeftRight, CalendarCheck, Clock, Crosshair, Footprints, Goal, Shield, Sparkles, Swords, Table2, Target, TrendingUp } from "lucide-react";
import { Link } from "react-router-dom";
import { cartesian, shortDay, statLabels, statText } from "../../components/player/charts";
import { PlayerQuery, SectionCard, TrendBadge } from "../../components/player/PlayerUI";
import { ResultPill } from "../../components/ui/Badge";
import { Chart } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { formatDate, positionLabels } from "../../lib/format";
import { playerApi, type Statistics } from "../../lib/playerApi";

const COMPARISON_KEYS = [
  "minutes_per_match",
  "goals_per_match",
  "assists_per_match",
  "shots_per_match",
  "xg_per_match",
  "pass_accuracy",
  "duel_success",
  "dribble_success",
  "defensive_actions_per90",
];

const DETAIL_KEYS = [
  "shots", "shots_on_target", "shot_accuracy", "conversion_rate", "xg", "xa", "goals_per90", "assists_per90", "xg_per90", "xa_per90",
  "shots_per90", "pass_accuracy", "dribble_success", "duel_success", "tackles", "interceptions", "defensive_actions_per90", "fouls", "cards",
];

export function PlayerStatisticsPage() {
  const [season, setSeason] = useState("");
  const [competition, setCompetition] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const invalidRange = Boolean(dateFrom && dateTo && dateFrom > dateTo);
  const query = useQuery({
    queryKey: ["player", "statistics", season, competition, dateFrom, dateTo],
    queryFn: () => playerApi.statistics({ season, competition, date_from: dateFrom, date_to: dateTo }),
    placeholderData: keepPreviousData,
    enabled: !invalidRange,
  });
  // Les listes de filtres viennent de la reponse sans filtre (toutes mes saisons / competitions).
  const filtersQuery = useQuery({ queryKey: ["player", "statistics", "", "", "", ""], queryFn: () => playerApi.statistics() });
  const filters = filtersQuery.data?.filters ?? query.data?.filters;
  const active = Boolean(season || competition || dateFrom || dateTo);

  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="PERFORMANCES SPORTIVES" title="Mes statistiques" description="Vos statistiques individuelles officielles, saisies par le staff (lecture seule)." />
      <section className="panel-card filter-bar filter-bar-standalone">
        <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={(filters?.seasons ?? []).map((s) => ({ value: s, label: s }))} onChange={(e) => setSeason(e.target.value)} />
        <SelectInput aria-label="Compétition" value={competition} placeholder="Toutes les compétitions" options={(filters?.competitions ?? []).map((c) => ({ value: c, label: c }))} onChange={(e) => setCompetition(e.target.value)} />
        <label className="inline-field">Du <TextInput type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} aria-label="Date de début" /></label>
        <label className="inline-field">au <TextInput type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} aria-label="Date de fin" /></label>
        {active && <button type="button" className="text-button" onClick={() => { setSeason(""); setCompetition(""); setDateFrom(""); setDateTo(""); }}>Réinitialiser</button>}
        {invalidRange && <span className="field-error">La date de début doit précéder la date de fin.</span>}
      </section>
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <StatsContent data={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function StatsContent({ data }: { data: Statistics }) {
  const t = data.totals;
  if (!data.matches.length) {
    return <section className="panel-card"><EmptyState title="Aucune statistique" description="Aucun match joué ne correspond à ces filtres." /></section>;
  }
  const chronological = [...data.matches].reverse();
  const labels = chronological.map((m) => shortDay(m.kickoff_at));
  const comparison = data.comparison;

  return (
    <>
      <div className="kpi-grid">
        <KpiCard label="Matchs · titularisations" value={`${t.matches} · ${t.starts}`} icon={CalendarCheck} tone="green" />
        <KpiCard label="Minutes jouées" value={t.minutes.toLocaleString("fr-FR")} icon={Clock} tone="blue" footnote={`${statText("minutes_per_match", t.matches ? Math.round(t.minutes / t.matches) : null)} par match`} />
        <KpiCard label="Buts · passes D." value={`${t.goals} · ${t.assists}`} icon={Goal} tone="violet" footnote={`${t.goal_contributions ?? 0} contribution(s)`} />
        <KpiCard label="xG · xA" value={`${statText("xg", t.xg)} · ${statText("xa", t.xa)}`} icon={Sparkles} tone="slate" footnote={t.xg === null ? "Non renseigné par le staff" : `xG/90 ${statText("xg_per90", t.xg_per90)}`} />
        <KpiCard label="Précision des passes" value={statText("pass_accuracy", t.pass_accuracy)} icon={Footprints} tone="green" footnote={`${t.passes_completed}/${t.passes_attempted} passes`} />
        <KpiCard label="Duels gagnés" value={statText("duel_success", t.duel_success)} icon={Swords} tone="amber" footnote={`${t.duels_won}/${t.duels} duels`} />
        <KpiCard label="Tirs cadrés" value={statText("shot_accuracy", t.shot_accuracy)} icon={Crosshair} tone="red" footnote={`${t.shots_on_target}/${t.shots} tirs`} />
        <KpiCard label="Actions déf. / 90" value={statText("defensive_actions_per90", t.defensive_actions_per90)} icon={Shield} tone="blue" footnote={`${t.tackles} tacles · ${t.interceptions} interceptions`} />
      </div>

      <div className="chart-grid">
        <SectionCard title="Efficacité offensive" icon={<Target size={16} />} subtitle="Buts réels comparés aux xG par match" className="chart-card">
          <Chart height={250} option={cartesian(labels, [
            { name: "Buts", data: chronological.map((m) => m.goals), type: "bar", color: "#10B981" },
            { name: "xG", data: chronological.map((m) => m.xg), color: "#0F172A" },
            { name: "xA", data: chronological.map((m) => m.xa), color: "#8B5CF6" },
          ])} />
        </SectionCard>
        <SectionCard title="Qualité technique" icon={<TrendingUp size={16} />} subtitle="Passes, duels et dribbles réussis (%)" className="chart-card">
          <Chart height={250} option={cartesian(labels, [
            { name: "Passes", data: chronological.map((m) => m.derived.pass_accuracy), area: true },
            { name: "Duels", data: chronological.map((m) => m.derived.duel_success) },
            { name: "Dribbles", data: chronological.map((m) => m.derived.dribble_success), color: "#3B82F6" },
          ], { yMax: 100, unit: "%" })} />
        </SectionCard>
      </div>

      <div className="chart-grid">
        <SectionCard
          title="Forme récente"
          icon={<ArrowLeftRight size={16} />}
          subtitle={comparison ? `${comparison.recent.matches ?? 0} derniers matchs comparés aux ${comparison.previous.matches ?? 0} précédents` : "Derniers matchs comparés aux précédents"}
        >
          {comparison ? (
            <table className="data-table compact-table">
              <thead><tr><th>Indicateur</th><th className="number-cell">Récent</th><th className="number-cell">Précédent</th><th>Tendance</th></tr></thead>
              <tbody>
                {COMPARISON_KEYS.map((key) => (
                  <tr key={key}>
                    <td>{statLabels[key]?.label ?? key}</td>
                    <td className="number-cell"><strong>{statText(key, comparison.recent[key])}</strong></td>
                    <td className="number-cell">{statText(key, comparison.previous[key])}</td>
                    <td><TrendBadge trend={comparison.trends[key] ?? null} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <EmptyState compact title="Comparaison indisponible" description="Il faut plus de 3 matchs joués pour comparer vos derniers matchs aux précédents." />}
        </SectionCard>
        <SectionCard title="Indicateurs détaillés" icon={<Table2 size={16} />} subtitle={`Poste : ${data.position_group} · indicateurs clés surlignés`}>
          <dl className="stat-list">
            {DETAIL_KEYS.map((key) => (
              <div key={key} className={data.focus.includes(key) ? "is-focus" : undefined}>
                <dt>{statLabels[key]?.label ?? key}</dt>
                <dd>{statText(key, t[key as keyof typeof t] as number | null)}</dd>
              </div>
            ))}
          </dl>
        </SectionCard>
      </div>

      <SectionCard title="Historique par match" icon={<CalendarCheck size={16} />} subtitle="Un tiret signifie que la donnée n’a pas été saisie." className="table-card">
        <div className="table-scroll">
          <table className="data-table stats-table">
            <thead>
              <tr>
                <th>Match</th><th>Rés.</th><th>Poste</th><th>Min</th><th>B</th><th>PD</th><th>Tirs</th><th>Cadrés</th><th>xG</th><th>xA</th>
                <th>Passes</th><th>% passes</th><th>Dribbles</th><th>Duels</th><th>% duels</th><th>Tacles</th><th>Interc.</th><th>Fautes</th><th>Cartons</th>
              </tr>
            </thead>
            <tbody>
              {data.matches.map((m) => (
                <tr key={m.match_id}>
                  <td>
                    <Link to={`/player/matchs/${m.match_id}`} className="link-cell"><strong>{m.is_home ? "vs" : "@"} {m.opponent}</strong></Link>
                    <small className="cell-sub">{formatDate(m.kickoff_at)} · {m.competition ?? "—"}</small>
                  </td>
                  <td><ResultPill result={m.result} /></td>
                  <td>{m.position ? positionLabels[m.position] : "—"}{m.is_starter ? "" : " (remp.)"}</td>
                  <td className="number-cell">{m.minutes}</td>
                  <td className="number-cell">{m.goals}</td>
                  <td className="number-cell">{m.assists}</td>
                  <td className="number-cell">{m.shots}</td>
                  <td className="number-cell">{m.shots_on_target}</td>
                  <td className="number-cell">{statText("xg", m.xg)}</td>
                  <td className="number-cell">{statText("xa", m.xa)}</td>
                  <td className="number-cell">{m.passes_completed}/{m.passes_attempted}</td>
                  <td className="number-cell">{statText("pass_accuracy", m.derived.pass_accuracy)}</td>
                  <td className="number-cell">{m.dribbles_completed}/{m.dribbles_attempted}</td>
                  <td className="number-cell">{m.duels_won}/{m.duels}</td>
                  <td className="number-cell">{statText("duel_success", m.derived.duel_success)}</td>
                  <td className="number-cell">{m.tackles}</td>
                  <td className="number-cell">{m.interceptions}</td>
                  <td className="number-cell">{m.fouls}</td>
                  <td className="number-cell">{m.yellow_cards ? `🟨${m.yellow_cards}` : ""}{m.red_cards ? ` 🟥${m.red_cards}` : ""}{!m.yellow_cards && !m.red_cards ? "0" : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </>
  );
}
