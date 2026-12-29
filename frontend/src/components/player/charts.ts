import type { EChartsOption } from "echarts";
import { axisStyle, CHART_COLORS, tooltipStyle } from "../ui/Chart";

/** Libelles et unites des indicateurs individuels. */
export const statLabels: Record<string, { label: string; unit?: string; digits?: number }> = {
  matches: { label: "Matchs joués" },
  starts: { label: "Titularisations" },
  minutes: { label: "Minutes", unit: " min" },
  goals: { label: "Buts" },
  assists: { label: "Passes décisives" },
  xg: { label: "xG", digits: 2 },
  xa: { label: "xA", digits: 2 },
  shots: { label: "Tirs" },
  shots_on_target: { label: "Tirs cadrés" },
  pass_accuracy: { label: "Précision des passes", unit: " %" },
  shot_accuracy: { label: "Tirs cadrés (%)", unit: " %" },
  conversion_rate: { label: "Taux de conversion", unit: " %" },
  dribble_success: { label: "Dribbles réussis", unit: " %" },
  duel_success: { label: "Duels gagnés", unit: " %" },
  goal_contributions: { label: "Contributions (B + PD)" },
  goals_per90: { label: "Buts / 90 min", digits: 2 },
  assists_per90: { label: "Passes D. / 90 min", digits: 2 },
  xg_per90: { label: "xG / 90 min", digits: 2 },
  xa_per90: { label: "xA / 90 min", digits: 2 },
  shots_per90: { label: "Tirs / 90 min", digits: 2 },
  defensive_actions_per90: { label: "Actions déf. / 90 min", digits: 2 },
  tackles: { label: "Tacles" },
  interceptions: { label: "Interceptions" },
  fouls: { label: "Fautes commises" },
  cards: { label: "Cartons" },
  minutes_per_match: { label: "Minutes / match", unit: " min" },
  goals_per_match: { label: "Buts / match", digits: 2 },
  assists_per_match: { label: "Passes D. / match", digits: 2 },
  shots_per_match: { label: "Tirs / match", digits: 2 },
  xg_per_match: { label: "xG / match", digits: 2 },
};

export function statText(key: string, value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const meta = statLabels[key];
  return `${value.toLocaleString("fr-FR", { maximumFractionDigits: meta?.digits ?? 1 })}${meta?.unit ?? ""}`;
}

const dayFormatter = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "2-digit" });
export const shortDay = (value: string) => dayFormatter.format(new Date(value));

interface Series {
  name: string;
  data: (number | null)[];
  type?: "line" | "bar";
  yAxisIndex?: number;
  color?: string;
  area?: boolean;
}

/** Courbes / barres sur un axe de categories, valeurs nulles laissees vides (jamais a zero). */
export function cartesian(categories: string[], series: Series[], options: { yMax?: number; yMin?: number; secondAxis?: boolean; unit?: string } = {}): EChartsOption {
  const yAxis = [
    { type: "value" as const, min: options.yMin, max: options.yMax, ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: `{value}${options.unit ?? ""}` } },
    ...(options.secondAxis ? [{ type: "value" as const, ...axisStyle, splitLine: { show: false } }] : []),
  ];
  return {
    tooltip: { trigger: "axis", ...tooltipStyle },
    legend: { bottom: 0, icon: "roundRect", itemWidth: 10, itemHeight: 6, textStyle: { color: "#64748B", fontSize: 11 } },
    grid: { left: 8, right: options.secondAxis ? 8 : 14, top: 18, bottom: 34, containLabel: true },
    xAxis: { type: "category", data: categories, ...axisStyle, splitLine: { show: false } },
    yAxis,
    series: series.map((s, i) => ({
      name: s.name,
      type: s.type ?? "line",
      data: s.data,
      yAxisIndex: s.yAxisIndex ?? 0,
      smooth: true,
      connectNulls: false,
      symbolSize: 6,
      barMaxWidth: 22,
      itemStyle: { color: s.color ?? CHART_COLORS[i % CHART_COLORS.length], borderRadius: s.type === "bar" ? [4, 4, 0, 0] : undefined },
      lineStyle: { width: 2.5 },
      areaStyle: s.area ? { opacity: 0.12 } : undefined,
    })),
  };
}

/** Radar des dimensions disponibles (score 0-100), periode recente vs precedente. */
export function radar(dimensions: { label: string; score: number | null; previous_score: number | null }[]): EChartsOption {
  // Seules les dimensions notees sont tracees ; la periode precedente n'apparait que si elle est complete.
  const scored = dimensions.filter((d) => d.score !== null);
  const withPrevious = scored.every((d) => d.previous_score !== null);
  return {
    tooltip: { ...tooltipStyle },
    legend: { bottom: 0, textStyle: { color: "#64748B", fontSize: 11 } },
    radar: {
      indicator: scored.map((d) => ({ name: d.label, max: 100 })),
      radius: "58%",
      axisName: { color: "#334155", fontSize: 11, width: 96, overflow: "break" },
      splitLine: { lineStyle: { color: "#E2E8F0" } },
      splitArea: { areaStyle: { color: ["#F8FAFC", "#FFFFFF"] } },
      axisLine: { lineStyle: { color: "#E2E8F0" } },
    },
    series: [
      {
        type: "radar",
        data: [
          { name: "Période récente", value: scored.map((d) => d.score as number), itemStyle: { color: "#10B981" }, areaStyle: { opacity: 0.25 } },
          ...(withPrevious
            ? [{ name: "Période précédente", value: scored.map((d) => d.previous_score as number), itemStyle: { color: "#0F172A" }, lineStyle: { type: "dashed" as const } }]
            : []),
        ],
      },
    ],
  };
}

/** Le radar n'a de sens qu'avec au moins trois dimensions notees. */
export function radarReady(dimensions: { score: number | null }[]): boolean {
  return dimensions.filter((d) => d.score !== null).length >= 3;
}
