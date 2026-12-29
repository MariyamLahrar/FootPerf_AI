import { useMemo, useState, type ReactNode } from "react";
import type { EChartsOption } from "echarts";
import { Gauge, History, Info, ListOrdered, Ruler } from "lucide-react";
import { cartesian, shortDay } from "../player/charts";
import { ProgressBar, scoreTone, SectionCard, show } from "../player/PlayerUI";
import { Badge, type BadgeTone } from "../ui/Badge";
import { axisStyle, Chart, tooltipStyle } from "../ui/Chart";
import { EmptyState } from "../ui/EmptyState";
import type { Dimension, Ipg, IpgRankingRow, IpgStatus } from "../../lib/playerApi";
import "./ipg.css";

const STATUS: Record<IpgStatus, { label: string; tone: BadgeTone }> = {
  complete: { label: "IPG complet", tone: "green" },
  partial: { label: "IPG partiel", tone: "amber" },
  not_computed: { label: "Non calculé", tone: "slate" },
};
const CONFIDENCE_TONE: Record<string, BadgeTone> = { high: "green", medium: "amber", low: "red" };
const METHOD_LABELS: Record<string, string> = {
  reference: "Référentiel du poste",
  team: "Effectif (même période)",
  absolute: "Pourcentage",
  zone: "Zone de référence",
};

/** Libelle d'une dimension sans score : jamais affichee comme un zero. */
export function dimensionStatusLabel(d: Pick<Dimension, "status">): string {
  return d.status === "restricted" ? "Non accessible" : "Non évaluée";
}

export function IpgStatusBadge({ status }: { status: IpgStatus }) {
  return <Badge tone={STATUS[status].tone}>{STATUS[status].label}</Badge>;
}

/** Score global, couverture, confiance, explication et detail du calcul. */
export function IpgSummary({ ipg, compact = false }: { ipg: Ipg; compact?: boolean }) {
  const delta = ipg.value !== null && ipg.previous_value !== null ? Math.round((ipg.value - ipg.previous_value) * 10) / 10 : null;
  return (
    <div className="ipg-summary">
      <div className="ipg-head">
        <div className={`ipg-score tone-${scoreTone(ipg.value)}`} aria-label="Indice de performance global">
          {ipg.value !== null ? <>{show(ipg.value, "", 0)}<small>/100</small></> : <span className="ipg-none">—</span>}
        </div>
        <div className="ipg-meta">
          <div className="chip-list">
            <IpgStatusBadge status={ipg.status} />
            {ipg.confidence_label && <Badge tone={CONFIDENCE_TONE[ipg.confidence ?? "low"]}>Confiance {ipg.confidence_label.toLowerCase()}</Badge>}
            {ipg.role_label && <Badge tone="blue">{ipg.role_label}</Badge>}
          </div>
          <div className="ipg-coverage">
            <span>Couverture des données : <strong>{show(ipg.coverage, " %", 0)}</strong>{ipg.min_coverage ? <small> (minimum {ipg.min_coverage} %)</small> : null}</span>
            <ProgressBar value={ipg.coverage} tone={ipg.coverage >= 90 ? "green" : ipg.coverage >= (ipg.min_coverage ?? 60) ? "amber" : "red"} label="Couverture des données" />
          </div>
          {delta !== null && <small className="dimension-prev">Période précédente : {show(ipg.previous_value, "/100", 0)} ({delta > 0 ? "+" : ""}{delta})</small>}
        </div>
      </div>
      <p className="ipg-message">{ipg.message}</p>
      {!compact && ipg.contributions.length > 0 && (
        <div className="table-scroll ipg-table-scroll">
        <table className="data-table compact-table ipg-table">
          <thead><tr><th>Dimension</th><th className="number-cell">Score</th><th className="number-cell">Poids</th><th className="number-cell">Poids effectif</th><th className="number-cell">Contribution</th></tr></thead>
          <tbody>
            {ipg.contributions.map((c) => (
              <tr key={c.key}>
                <td>{c.label}</td>
                <td className="number-cell">{show(c.score, "", 0)}</td>
                <td className="number-cell">{c.weight} %</td>
                <td className="number-cell">{show(c.effective_weight, " %")}</td>
                <td className="number-cell"><strong>{show(c.contribution)}</strong></td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
      {ipg.missing.length > 0 && (
        <p className="muted-note">
          <strong>Dimensions exclues :</strong>{" "}
          {ipg.missing.map((m) => `${m.label} (${dimensionStatusLabel(m)}, poids ${m.weight} %)`).join(" · ")}
        </p>
      )}
      {!compact && (
        <p className="muted-note ipg-formula">
          <Info size={13} /> IPG = Σ(poids × score) / Σ(poids) sur les dimensions évaluées, pondérations par rôle renormalisées. {ipg.disclaimer}
        </p>
      )}
    </div>
  );
}

/** Evolution de l'IPG sur des fenetres consecutives (les fenetres non calculees restent vides). */
export function IpgHistoryChart({ ipg, height = 240 }: { ipg: Ipg; height?: number }) {
  const computed = ipg.history.filter((h) => h.value !== null).length;
  if (!computed) return <EmptyState compact title="Aucun IPG calculé" description="Aucune fenêtre ne dispose d'une couverture suffisante." />;
  return (
    <Chart
      height={height}
      option={cartesian(
        ipg.history.map((h) => shortDay(h.end)),
        [
          { name: "IPG", data: ipg.history.map((h) => h.value), area: true },
          { name: "Couverture (%)", data: ipg.history.map((h) => h.coverage), type: "bar", color: "#CBD5E1", yAxisIndex: 1 },
        ],
        { yMin: 0, yMax: 100, secondAxis: true },
      )}
    />
  );
}

/** Centiles des KPI notes, la mediane du referentiel (50) en repere. */
function positionOption(rows: { label: string; score: number; method: string }[]): EChartsOption {
  return {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, ...tooltipStyle },
    grid: { left: 8, right: 24, top: 10, bottom: 8, containLabel: true },
    xAxis: { type: "value", min: 0, max: 100, ...axisStyle },
    yAxis: { type: "category", data: rows.map((r) => r.label), ...axisStyle, splitLine: { show: false } },
    series: [
      {
        type: "bar",
        name: "Score",
        data: rows.map((r) => ({ value: r.score, itemStyle: { color: r.score >= 75 ? "#10B981" : r.score >= 50 ? "#3B82F6" : r.score >= 25 ? "#F59E0B" : "#EF4444", borderRadius: [0, 4, 4, 0] } })),
        barMaxWidth: 16,
        label: { show: true, position: "right", fontSize: 10, formatter: "{c}" },
        markLine: { symbol: "none", silent: true, lineStyle: { type: "dashed", color: "#64748B" }, label: { formatter: "médiane", fontSize: 10 }, data: [{ xAxis: 50 }] },
      },
    ],
  };
}

export function PositionComparison({ dimensions, roleLabel }: { dimensions: Dimension[]; roleLabel?: string }) {
  const rows = dimensions.flatMap((d) => d.kpis.filter((k) => k.score !== null && (k.method === "reference" || k.method === "team"))
    .map((k) => ({ label: k.label, score: k.score as number, method: k.method, rule: k.rule })));
  if (!rows.length) {
    return <EmptyState compact title="Comparaison indisponible" description="Aucun KPI comparable : volume de jeu ou de séances insuffisant, ou aucun référentiel pour ce poste." />;
  }
  return (
    <>
      <Chart height={Math.max(160, rows.length * 34 + 30)} option={positionOption(rows)} />
      <ul className="ipg-kpi-notes">
        {rows.map((r) => <li key={r.label}><strong>{r.label}</strong> · {METHOD_LABELS[r.method]} — {r.rule}</li>)}
      </ul>
      <p className="muted-note">
        Score = centile : 50 correspond à la médiane {roleLabel ? `des ${roleLabel.toLowerCase()}s ` : ""}du référentiel (vitesse, technique)
        ou de l'effectif (volumes physiques). Référentiels externes expérimentaux : Wyscout 2017/18 (CC BY 4.0), SkillCorner 2024/25 (MIT).
      </p>
    </>
  );
}

/** Bloc complet pour une fiche joueur : score, explication, evolution et comparaison par poste. */
export function IpgSection({ ipg, dimensions }: { ipg: Ipg; dimensions: Dimension[] }) {
  return (
    <div className="ipg-stack">
      <div className="chart-grid">
        <SectionCard title="Indice de performance global" icon={<Gauge size={16} />} subtitle="Score sur 100, couverture et confiance" className="chart-card">
          <IpgSummary ipg={ipg} />
        </SectionCard>
        <SectionCard title="Évolution de l'IPG" icon={<History size={16} />} subtitle={`Fenêtres glissantes de ${ipg.history_window_days} jours`} className="chart-card">
          <IpgHistoryChart ipg={ipg} />
        </SectionCard>
      </div>
      <SectionCard title="Comparaison par poste" icon={<Ruler size={16} />} subtitle="Centiles des KPI par rapport au référentiel du poste ou à l'effectif" className="chart-card">
        <PositionComparison dimensions={dimensions} roleLabel={ipg.role_label} />
      </SectionCard>
    </div>
  );
}

/** Mention explicite des dimensions sans score sous le radar. */
export function UnscoredDimensionsNote({ dimensions }: { dimensions: Pick<Dimension, "label" | "score" | "status">[] }) {
  const missing = dimensions.filter((d) => d.score === null);
  if (!missing.length) return null;
  return <p className="muted-note">Non représentées : {missing.map((d) => `${d.label} (${dimensionStatusLabel(d)})`).join(" · ")}.</p>;
}

/** Classement IPG (STAFF / ADMIN) avec filtre par groupe de postes. */
export function IpgRankingTable({ rows, renderName }: { rows: IpgRankingRow[]; renderName?: (row: IpgRankingRow) => ReactNode }) {
  const groups = useMemo(() => Array.from(new Set(rows.map((r) => r.position_group))), [rows]);
  const [group, setGroup] = useState("");
  const shown = group ? rows.filter((r) => r.position_group === group) : rows;
  if (!rows.length) return <EmptyState compact title="Aucun joueur" description="Aucun joueur accessible pour ce périmètre." />;
  return (
    <>
      <div className="chip-list ipg-filter" role="group" aria-label="Filtrer par poste">
        <button type="button" className={`chip${group === "" ? " chip-green" : ""}`} onClick={() => setGroup("")}>Tous les postes</button>
        {groups.map((g) => <button key={g} type="button" className={`chip${group === g ? " chip-green" : ""}`} onClick={() => setGroup(g)}>{g}</button>)}
      </div>
      <div className="table-scroll">
        <table className="data-table compact-table">
          <thead>
            <tr><th>#</th><th>Joueur</th><th>Poste</th><th className="number-cell">IPG</th><th>Statut</th><th className="number-cell">Couverture</th><th>Confiance</th><th className="number-cell">Moy. du poste</th></tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.player_id}>
                <td>{r.rank ?? "—"}</td>
                <td>{renderName ? renderName(r) : r.name}<small className="cell-sub">{r.team_name ?? ""}</small></td>
                <td>{r.position}<small className="cell-sub">{r.position_group}</small></td>
                <td className="number-cell">{r.ipg !== null ? <Badge tone={scoreTone(r.ipg) === "navy" ? "navy" : scoreTone(r.ipg)}>{show(r.ipg, "", 0)}</Badge> : "—"}</td>
                <td><IpgStatusBadge status={r.status} /></td>
                <td className="number-cell">{show(r.coverage, " %", 0)}</td>
                <td>{r.confidence_label ?? "—"}</td>
                <td className="number-cell">{show(r.position_group_mean, "", 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted-note"><ListOrdered size={13} /> Classement des IPG calculés uniquement ; « Moy. du poste » n'est affichée qu'à partir de 3 joueurs évalués du même groupe. Un IPG partiel n'est pas un score complet : vérifier la couverture.</p>
    </>
  );
}
