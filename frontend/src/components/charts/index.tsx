/**
 * Bibliotheque de graphiques FootPerf (ECharts, deja installe).
 * Chaque composant recoit des donnees reelles ; une valeur absente reste vide (null), jamais zero.
 * Theme sombre, export PNG, etat de chargement et etat vide sont geres par <Chart>.
 */
import type { EChartsOption } from "echarts";
import { Chart, CHART_COLORS, axisStyle, tooltipStyle } from "../ui/Chart";

export { Chart, CHART_COLORS };

type Num = number | null | undefined;
export interface SeriesSpec {
  name: string;
  data: Num[];
  color?: string;
  type?: "line" | "bar";
  area?: boolean;
  dashed?: boolean;
  yAxisIndex?: number;
  stack?: string;
}

interface Common {
  height?: number;
  exportName?: string;
  loading?: boolean;
  emptyLabel?: string;
  unit?: string;
  onClick?: (index: number, name: string) => void;
}

const legend = { bottom: 0, type: "scroll" as const, icon: "roundRect", itemWidth: 10, itemHeight: 6, textStyle: { color: "#64748B", fontSize: 11 } };
const clean = (values: Num[]) => values.map((v) => (v === undefined ? null : v));
const hasData = (series: { data: Num[] }[]) => series.some((s) => s.data.some((v) => v !== null && v !== undefined));
const clickHandler = (onClick?: (index: number, name: string) => void) =>
  onClick ? { click: (p: unknown) => { const e = p as { dataIndex: number; name: string }; onClick(e.dataIndex, e.name); } } : undefined;

/** Courbes / barres sur un axe de categories, avec zoom optionnel (molette + curseur). */
export function cartesianOption(categories: string[], series: SeriesSpec[], opts: { unit?: string; secondAxis?: boolean; zoom?: boolean; yMax?: number; yMin?: number; horizontal?: boolean; stacked?: boolean; integer?: boolean } = {}): EChartsOption {
  const valueAxis = [
    { type: "value" as const, min: opts.yMin, max: opts.yMax, minInterval: opts.integer ? 1 : undefined, ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: `{value}${opts.unit ?? ""}` } },
    ...(opts.secondAxis ? [{ type: "value" as const, ...axisStyle, splitLine: { show: false } }] : []),
  ];
  const categoryAxis = { type: "category" as const, data: categories, ...axisStyle, splitLine: { show: false }, axisLabel: { ...axisStyle.axisLabel, hideOverlap: true } };
  return {
    tooltip: { trigger: "axis", ...tooltipStyle, valueFormatter: (v) => (v === null || v === undefined || v === "-" ? "—" : `${Number(v).toLocaleString("fr-FR", { maximumFractionDigits: 2 })}${opts.unit ?? ""}`) },
    legend: series.length > 1 ? legend : undefined,
    grid: { left: 6, right: opts.secondAxis ? 6 : 14, top: 16, bottom: series.length > 1 ? (opts.zoom ? 58 : 32) : opts.zoom ? 40 : 6, containLabel: true },
    xAxis: opts.horizontal ? valueAxis[0] : categoryAxis,
    yAxis: opts.horizontal ? { ...categoryAxis, inverse: true } : valueAxis,
    dataZoom: opts.zoom
      ? [
          { type: "inside", xAxisIndex: 0 },
          { type: "slider", xAxisIndex: 0, height: 14, bottom: series.length > 1 ? 26 : 6, borderColor: "transparent", backgroundColor: "#F1F5F9", fillerColor: "rgba(16,185,129,.18)", handleSize: 12, showDetail: false, brushSelect: false },
        ]
      : undefined,
    series: series.map((s, i) => ({
      name: s.name,
      type: s.type ?? "line",
      data: clean(s.data),
      yAxisIndex: s.yAxisIndex ?? 0,
      stack: s.stack ?? (opts.stacked ? "total" : undefined),
      smooth: 0.35,
      connectNulls: false,
      showSymbol: s.data.length < 24,
      symbolSize: 6,
      barMaxWidth: opts.horizontal ? 16 : 26,
      emphasis: { focus: "series" },
      itemStyle: { color: s.color ?? CHART_COLORS[i % CHART_COLORS.length], borderRadius: s.type === "bar" ? (opts.horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]) : undefined },
      lineStyle: { width: 2.4, type: s.dashed ? "dashed" : "solid" },
      areaStyle: s.area
        ? { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: `${s.color ?? CHART_COLORS[i % CHART_COLORS.length]}55` }, { offset: 1, color: `${s.color ?? CHART_COLORS[i % CHART_COLORS.length]}05` }] } }
        : undefined,
    })),
  } as EChartsOption;
}

export function LineChart({ categories, series, zoom, secondAxis, yMax, yMin, ...common }: Common & { categories: string[]; series: SeriesSpec[]; zoom?: boolean; secondAxis?: boolean; yMax?: number; yMin?: number }) {
  return (
    <Chart
      height={common.height ?? 260}
      exportName={common.exportName}
      loading={common.loading}
      empty={!categories.length || !hasData(series)}
      emptyLabel={common.emptyLabel}
      onEvents={clickHandler(common.onClick)}
      option={cartesianOption(categories, series, { unit: common.unit, zoom, secondAxis, yMax, yMin })}
    />
  );
}

export function AreaChart(props: Common & { categories: string[]; series: SeriesSpec[]; zoom?: boolean; secondAxis?: boolean; yMax?: number; yMin?: number }) {
  return <LineChart {...props} series={props.series.map((s) => ({ area: s.type !== "bar", ...s }))} />;
}

export function BarChart({ categories, series, horizontal, stacked, zoom, integer, ...common }: Common & { categories: string[]; series: SeriesSpec[]; horizontal?: boolean; stacked?: boolean; zoom?: boolean; integer?: boolean }) {
  return (
    <Chart
      height={common.height ?? 260}
      exportName={common.exportName}
      loading={common.loading}
      empty={!categories.length || !hasData(series)}
      emptyLabel={common.emptyLabel}
      onEvents={clickHandler(common.onClick)}
      option={cartesianOption(categories, series.map((s) => ({ type: "bar", ...s })), { unit: common.unit, horizontal, stacked, zoom, integer })}
    />
  );
}

export function DonutChart({ items, colors, centerLabel, ...common }: Common & { items: { label: string; value: number }[]; colors?: string[]; centerLabel?: string }) {
  const total = items.reduce((sum, item) => sum + item.value, 0);
  return (
    <Chart
      height={common.height ?? 240}
      exportName={common.exportName}
      loading={common.loading}
      empty={total === 0}
      emptyLabel={common.emptyLabel}
      onEvents={clickHandler(common.onClick)}
      option={{
        tooltip: { trigger: "item", ...tooltipStyle, formatter: "{b} : {c} ({d} %)" },
        legend: { ...legend, bottom: 0 },
        title: centerLabel
          ? { text: String(total), subtext: centerLabel, left: "center", top: "33%", textStyle: { fontSize: 22, fontWeight: 750, color: "#0F172A" }, subtextStyle: { fontSize: 10, color: "#64748B" }, itemGap: 2 }
          : undefined,
        series: [
          {
            type: "pie",
            radius: ["54%", "76%"],
            center: ["50%", "44%"],
            avoidLabelOverlap: true,
            label: { show: false },
            emphasis: { scale: true, scaleSize: 4 },
            itemStyle: { borderColor: "#FFFFFF", borderWidth: 2, borderRadius: 4 },
            data: items.filter((i) => i.value > 0).map((item, i) => ({ name: item.label, value: item.value, itemStyle: colors ? { color: colors[items.indexOf(item)] ?? colors[i % colors.length] } : undefined })),
          },
        ],
      }}
    />
  );
}

export function RadarChart({ indicators, series, max = 100, ...common }: Common & { indicators: string[]; series: { name: string; values: Num[]; color?: string; dashed?: boolean }[]; max?: number }) {
  // Seules les dimensions renseignees pour toutes les series sont tracees (aucune valeur absente mise a zero).
  const kept = indicators.map((_, i) => i).filter((i) => series.every((s) => s.values[i] !== null && s.values[i] !== undefined));
  const usable = kept.length >= 3 && series.length > 0;
  return (
    <Chart
      height={common.height ?? 280}
      exportName={common.exportName}
      loading={common.loading}
      empty={!usable}
      emptyLabel={common.emptyLabel ?? "Au moins trois dimensions notées sont nécessaires pour tracer le radar."}
      option={{
        tooltip: { ...tooltipStyle },
        legend: series.length > 1 ? legend : undefined,
        radar: {
          indicator: kept.map((i) => ({ name: indicators[i], max })),
          radius: "56%",
          center: ["50%", series.length > 1 ? "46%" : "52%"],
          axisName: { color: "#334155", fontSize: 10, width: 90, overflow: "break" },
          splitLine: { lineStyle: { color: "#E2E8F0" } },
          splitArea: { areaStyle: { color: ["#F8FAFC", "#FFFFFF"] } },
          axisLine: { lineStyle: { color: "#E2E8F0" } },
        },
        series: [
          {
            type: "radar",
            emphasis: { focus: "self" },
            data: series.map((s, i) => {
              const color = s.color ?? CHART_COLORS[i % CHART_COLORS.length];
              return {
                name: s.name,
                value: kept.map((k) => s.values[k] as number),
                itemStyle: { color },
                lineStyle: { color, type: s.dashed ? ("dashed" as const) : ("solid" as const), width: 2 },
                areaStyle: { color, opacity: s.dashed ? 0.04 : 0.18 },
              };
            }),
          },
        ],
      }}
    />
  );
}

export function ScatterChart({ points, xLabel, yLabel, ...common }: Common & { points: { name: string; x: number | null; y: number | null; size?: number | null; color?: string }[]; xLabel: string; yLabel: string }) {
  const valid = points.filter((p) => p.x !== null && p.y !== null);
  return (
    <Chart
      height={common.height ?? 280}
      exportName={common.exportName}
      loading={common.loading}
      empty={valid.length < 3}
      emptyLabel={common.emptyLabel ?? "Au moins trois joueurs avec des valeurs sont nécessaires pour le nuage de points."}
      onEvents={clickHandler(common.onClick)}
      option={{
        tooltip: {
          ...tooltipStyle,
          formatter: (p: unknown) => {
            const e = p as { data: { name: string; value: [number, number] } };
            return `<strong>${e.data.name}</strong><br/>${xLabel} : ${e.data.value[0].toLocaleString("fr-FR")}<br/>${yLabel} : ${e.data.value[1].toLocaleString("fr-FR")}`;
          },
        },
        grid: { left: 8, right: 18, top: 26, bottom: 28, containLabel: true },
        xAxis: { type: "value", name: xLabel, nameLocation: "middle", nameGap: 26, nameTextStyle: { color: "#64748B", fontSize: 11 }, scale: true, ...axisStyle },
        yAxis: { type: "value", name: yLabel, nameTextStyle: { color: "#64748B", fontSize: 11, align: "left" }, scale: true, ...axisStyle },
        series: [
          {
            type: "scatter",
            emphasis: { focus: "self", label: { show: true, formatter: "{b}", position: "top", color: "#0F172A", fontSize: 11 } },
            data: valid.map((p) => ({
              name: p.name,
              value: [p.x as number, p.y as number],
              symbolSize: p.size ? Math.max(8, Math.min(28, p.size)) : 12,
              itemStyle: { color: p.color ?? "#10B981", opacity: 0.85, borderColor: "#FFFFFF", borderWidth: 1 },
            })),
          },
        ],
      }}
    />
  );
}

/** Comparaison de plusieurs sujets sur plusieurs indicateurs (barres groupees horizontales). */
export function CompareChart({ indicators, subjects, ...common }: Common & { indicators: string[]; subjects: { name: string; values: Num[]; color?: string }[] }) {
  return <BarChart {...common} horizontal categories={indicators} series={subjects.map((s) => ({ name: s.name, data: s.values, color: s.color }))} />;
}

/** Mini-courbe SVG (sans instance ECharts) pour les cartes KPI : n'apparait qu'avec un historique reel. */
export function Sparkline({ values, color = "#10B981", width = 92, height = 30, label }: { values: Num[]; color?: string; width?: number; height?: number; label?: string }) {
  const points = values.map((v, i) => ({ v, i })).filter((p): p is { v: number; i: number } => p.v !== null && p.v !== undefined);
  if (points.length < 2) return null;
  const min = Math.min(...points.map((p) => p.v));
  const max = Math.max(...points.map((p) => p.v));
  const span = max - min || 1;
  const x = (i: number) => (i / Math.max(values.length - 1, 1)) * (width - 4) + 2;
  const y = (v: number) => height - 3 - ((v - min) / span) * (height - 6);
  const path = points.map((p, k) => `${k ? "L" : "M"}${x(p.i).toFixed(1)},${y(p.v).toFixed(1)}`).join(" ");
  const last = points[points.length - 1];
  const gradientId = `spark-${color.replace("#", "")}`;
  return (
    <svg className="sparkline" width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label ?? "Évolution"}>
      <defs>
        <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity=".28" />
          <stop offset="1" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${path} L${x(last.i).toFixed(1)},${height} L${x(points[0].i).toFixed(1)},${height} Z`} fill={`url(#${gradientId})`} />
      <path d={path} fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={x(last.i)} cy={y(last.v)} r="2.6" fill={color} />
    </svg>
  );
}
