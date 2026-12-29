import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Activity, Gauge, Goal, Timer, X } from "lucide-react";
import { Link } from "react-router-dom";
import { Avatar } from "../../components/ui/Avatar";
import { Badge } from "../../components/ui/Badge";
import { Chart, axisStyle, tooltipStyle } from "../../components/ui/Chart";
import { EmptyState } from "../../components/ui/EmptyState";
import { SelectInput, TextInput } from "../../components/ui/Field";
import { KpiCard } from "../../components/ui/KpiCard";
import { PageHeader } from "../../components/ui/PageHeader";
import { QueryState } from "../../components/ui/QueryState";
import { useSeasonOptions, useTeamOptions } from "../../hooks/useAdminOptions";
import { adminApi } from "../../lib/adminApi";
import { formatNumber, formatPercent, options, positionLabels } from "../../lib/format";
import type { PerformanceRow } from "../../types";
import { IpgRankingTable } from "../../components/ipg/Ipg";

type SortKey = "minutes" | "goals" | "assists" | "pass_accuracy" | "duel_success" | "training_load" | "training_distance_km";
const SORTS: Record<SortKey, string> = {
  minutes: "Minutes jouées",
  goals: "Buts",
  assists: "Passes décisives",
  pass_accuracy: "Précision de passe",
  duel_success: "Duels gagnés",
  training_load: "Charge d’entraînement",
  training_distance_km: "Distance à l’entraînement",
};
const num = (value: number | null | undefined) => value ?? 0;
const MAX_COMPARE = 4;

/** Axes du radar : valeurs normalisées sur le maximum observé dans le groupe filtré. */
const RADAR_AXES: { key: keyof PerformanceRow; label: string }[] = [
  { key: "goals_per90", label: "Buts /90" },
  { key: "assists_per90", label: "Passes déc. /90" },
  { key: "pass_accuracy", label: "Précision passe" },
  { key: "duel_success", label: "Duels gagnés" },
  { key: "defensive_actions_per90", label: "Actions déf. /90" },
  { key: "training_attendance_rate", label: "Assiduité" },
];

export function PerformancePage() {
  const { options: teamOptions } = useTeamOptions();
  const { seasons } = useSeasonOptions();
  const [teamId, setTeamId] = useState("");
  const [position, setPosition] = useState("");
  const [season, setSeason] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sort, setSort] = useState<SortKey>("minutes");
  const [selected, setSelected] = useState<string[]>([]);

  const query = useQuery({
    queryKey: ["performance", teamId, position, season, dateFrom, dateTo],
    queryFn: () => adminApi.performance({ team_id: teamId, position, season, date_from: dateFrom, date_to: dateTo }),
    placeholderData: keepPreviousData,
  });
  const ranking = useQuery({
    queryKey: ["performance", "ipg", teamId],
    queryFn: () => adminApi.ipgRanking({ team_id: teamId }),
    placeholderData: keepPreviousData,
  });
  const rows = useMemo(
    () => [...(query.data?.players ?? [])].sort((a, b) => num(b[sort] as number) - num(a[sort] as number)),
    [query.data, sort],
  );
  const compared = rows.filter((row) => selected.includes(row.player_id));
  const withMinutes = rows.filter((row) => row.minutes > 0);
  const totals = {
    goals: rows.reduce((sum, row) => sum + num(row.goals), 0),
    minutes: rows.reduce((sum, row) => sum + row.minutes, 0),
    load: rows.reduce((sum, row) => sum + num(row.training_load), 0),
    passes: rows.reduce((sum, row) => sum + num(row.passes_completed), 0),
    attempted: rows.reduce((sum, row) => sum + num(row.passes_attempted), 0),
  };

  function toggle(id: string) {
    setSelected((current) => (current.includes(id) ? current.filter((x) => x !== id) : current.length >= MAX_COMPARE ? current : [...current, id]));
  }

  const top = rows.slice(0, 12);
  const barOption = {
    tooltip: { ...tooltipStyle, trigger: "axis" as const },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    xAxis: { type: "value" as const, ...axisStyle },
    yAxis: { type: "category" as const, inverse: true, data: top.map((r) => r.name), ...axisStyle },
    series: [{
      type: "bar" as const,
      name: SORTS[sort],
      barMaxWidth: 16,
      itemStyle: { borderRadius: [0, 6, 6, 0] },
      data: top.map((r) => (r[sort] as number | null | undefined) ?? null),
    }],
  };

  const maxima = RADAR_AXES.map(({ key }) => Math.max(0, ...rows.map((r) => num(r[key] as number))));
  const radarOption = {
    tooltip: { ...tooltipStyle },
    legend: { bottom: 0, textStyle: { color: "#64748B" } },
    radar: {
      radius: "58%",
      indicator: RADAR_AXES.map((axis, i) => ({ name: axis.label, max: maxima[i] || 1 })),
      axisName: { color: "#475569", fontSize: 11, width: 96, overflow: "break" as const },
      splitLine: { lineStyle: { color: "#E2E8F0" } },
      splitArea: { areaStyle: { color: ["#FFFFFF", "#F8FAFC"] } },
    },
    series: [{
      type: "radar" as const,
      areaStyle: { opacity: 0.12 },
      data: compared.map((r) => ({ name: r.name, value: RADAR_AXES.map(({ key }) => Math.round(num(r[key] as number) * 100) / 100) })),
    }],
  };

  return (
    <div className="module-page">
      <PageHeader
        eyebrow="ANALYSE"
        title="Performances"
        description="Statistiques réelles agrégées à partir des matchs joués et des séances d’entraînement enregistrées."
      />
      <section className="panel-card filter-bar filter-bar-standalone">
        <SelectInput aria-label="Équipe" value={teamId} placeholder="Toutes les équipes" options={teamOptions} onChange={(e) => setTeamId(e.target.value)} />
        <SelectInput aria-label="Poste" value={position} placeholder="Tous les postes" options={options(positionLabels)} onChange={(e) => setPosition(e.target.value)} />
        <SelectInput aria-label="Saison" value={season} placeholder="Toutes les saisons" options={seasons} onChange={(e) => setSeason(e.target.value)} />
        <label className="inline-field">Du <TextInput type="date" value={dateFrom} max={dateTo || undefined} onChange={(e) => setDateFrom(e.target.value)} /></label>
        <label className="inline-field">au <TextInput type="date" value={dateTo} min={dateFrom || undefined} onChange={(e) => setDateTo(e.target.value)} /></label>
        {(teamId || position || season || dateFrom || dateTo) && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setTeamId(""); setPosition(""); setSeason(""); setDateFrom(""); setDateTo(""); }}>
            <X size={14} /> Réinitialiser
          </button>
        )}
      </section>

      <QueryState isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()} label="Calcul des performances">
        <div className="kpi-grid">
          <KpiCard label="Joueurs analysés" value={rows.length} icon={Activity} footnote={`${withMinutes.length} avec du temps de jeu`} />
          <KpiCard label="Buts marqués" value={formatNumber(totals.goals)} icon={Goal} tone="blue" />
          <KpiCard label="Minutes jouées" value={formatNumber(totals.minutes)} icon={Timer} tone="violet" />
          <KpiCard label="Précision de passe" value={formatPercent(totals.attempted ? (100 * totals.passes) / totals.attempted : null)} icon={Gauge} tone="amber" footnote={`Charge cumulée : ${formatNumber(totals.load)} UA`} />
        </div>

        <div className="chart-grid">
          <section className="panel-card chart-card">
            <div className="chart-card-head">
              <div><h3>Classement</h3><p>12 premiers joueurs du filtre</p></div>
              <select className="input input-sm" aria-label="Indicateur du classement" value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
                {Object.entries(SORTS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
            {top.length ? <Chart option={barOption} height={340} /> : <EmptyState compact title="Aucune donnée" description="Aucun joueur ne correspond aux filtres." />}
          </section>
          <section className="panel-card chart-card">
            <div className="chart-card-head">
              <div><h3>Comparaison de joueurs</h3><p>Sélectionnez 2 à {MAX_COMPARE} joueurs dans le tableau</p></div>
              {selected.length > 0 && <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSelected([])}>Effacer</button>}
            </div>
            {compared.length >= 2 ? (
              <Chart option={radarOption} height={340} />
            ) : (
              <EmptyState compact title="Comparaison inactive" description="Cochez au moins deux joueurs ci-dessous. Les axes sont normalisés sur le meilleur joueur du filtre." />
            )}
          </section>
        </div>

        <section className="panel-card table-card">
          <div className="table-toolbar">
            <div><h3>Classement IPG (45 derniers jours)</h3><p>Indice de performance global sur 100, par poste ; pondérations provisoires, publication à partir de 60 % de couverture.</p></div>
          </div>
          <QueryState isLoading={ranking.isLoading} error={ranking.error} onRetry={() => void ranking.refetch()} label="Calcul des IPG">
            {ranking.data && <IpgRankingTable rows={ranking.data.players} renderName={(r) => <Link to={`/admin/joueurs/${r.player_id}`}>{r.name}</Link>} />}
          </QueryState>
        </section>

        <section className="panel-card table-card">
          <div className="table-toolbar">
            <div><h3>Statistiques par joueur</h3><p>Les ratios s’affichent « — » lorsque la donnée de base n’existe pas.</p></div>
          </div>
          {rows.length === 0 ? (
            <EmptyState title="Aucun joueur" description="Aucun joueur actif ne correspond aux filtres." />
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th aria-label="Comparer" />
                    <th>Joueur</th><th>Poste</th><th>MJ</th><th>Min</th><th>Buts</th><th>PD</th><th>xG</th>
                    <th>Passes</th><th>Duels</th><th>Buts /90</th><th>Séances</th><th>Assiduité</th><th>Charge</th><th>Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.player_id}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Comparer ${r.name}`}
                          checked={selected.includes(r.player_id)}
                          disabled={!selected.includes(r.player_id) && selected.length >= MAX_COMPARE}
                          onChange={() => toggle(r.player_id)}
                        />
                      </td>
                      <td>
                        <div className="identity-cell">
                          <Avatar name={r.name} src={r.photo} size="sm" />
                          <div><Link className="link-cell" to={`/admin/joueurs/${r.player_id}`}><strong>{r.name}</strong></Link><small className="cell-sub">{r.team_name ?? "Sans équipe"}</small></div>
                        </div>
                      </td>
                      <td>{positionLabels[r.position]}</td>
                      <td className="number-cell">{r.matches}</td>
                      <td className="number-cell">{formatNumber(r.minutes)}</td>
                      <td className="number-cell">{r.goals ?? 0}</td>
                      <td className="number-cell">{r.assists ?? 0}</td>
                      <td className="number-cell">{formatNumber(r.xg, 2)}</td>
                      <td className="number-cell">{formatPercent(r.pass_accuracy)}</td>
                      <td className="number-cell">{formatPercent(r.duel_success)}</td>
                      <td className="number-cell">{formatNumber(r.goals_per90, 2)}</td>
                      <td className="number-cell">{r.training_sessions ?? 0}</td>
                      <td className="number-cell">{formatPercent(r.training_attendance_rate)}</td>
                      <td className="number-cell">{r.training_load ? formatNumber(r.training_load) : "—"}</td>
                      <td><Badge tone={r.availability === "available" ? "green" : "red"} dot>{r.availability === "available" ? "Disponible" : "Indisponible"}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </QueryState>
    </div>
  );
}
