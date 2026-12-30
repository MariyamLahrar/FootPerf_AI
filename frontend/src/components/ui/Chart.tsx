import { memo, useMemo } from "react";
import ReactEChartsCore from "echarts-for-react/lib/core";
import * as echarts from "echarts/core";
import { BarChart, LineChart, PieChart, RadarChart, ScatterChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  RadarComponent,
  ToolboxComponent,
  TitleComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";
import { BarChart3 } from "lucide-react";
import { useTheme } from "../../lib/theme";

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  RadarChart,
  ScatterChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  RadarComponent,
  MarkLineComponent,
  MarkAreaComponent,
  DataZoomComponent,
  ToolboxComponent,
  TitleComponent,
  CanvasRenderer,
]);

/**
 * Themes ECharts : valeurs par defaut pour tout ce que les options ne precisent pas (axes, legendes,
 * titres, infobulles, radar, etiquettes, camemberts). Sans eux, ECharts garde ses gris clairs et ses
 * infobulles blanches, illisibles en mode sombre.
 */
const axisTheme = (line: string, label: string, split: string) => ({
  axisLine: { lineStyle: { color: line } },
  axisTick: { lineStyle: { color: line } },
  axisLabel: { color: label },
  splitLine: { lineStyle: { color: [split] } },
  nameTextStyle: { color: label },
});
function themeOf(dark: boolean) {
  const text = dark ? "#CBD5E1" : "#334155";
  const muted = dark ? "#A3B1C6" : "#64748B";
  const line = dark ? "#3B4A63" : "#E2E8F0";
  const split = dark ? "#1D2840" : "#F1F5F9";
  const axis = axisTheme(line, muted, split);
  return {
    textStyle: { color: text },
    title: { textStyle: { color: dark ? "#E2E8F0" : "#0F172A" }, subtextStyle: { color: muted } },
    legend: { textStyle: { color: text }, pageTextStyle: { color: text }, pageIconColor: muted },
    tooltip: { backgroundColor: "#0B1220", borderColor: dark ? "#2A3650" : "#0B1220", textStyle: { color: "#F8FAFC" } },
    categoryAxis: axis, valueAxis: axis, timeAxis: axis, logAxis: axis,
    radar: {
      axisName: { color: text },
      axisLine: { lineStyle: { color: line } },
      splitLine: { lineStyle: { color: line } },
      splitArea: { areaStyle: { color: dark ? ["rgba(255,255,255,0.02)", "rgba(255,255,255,0.05)"] : ["#FFFFFF", "#F8FAFC"] } },
    },
    line: { label: { color: text } },
    bar: { label: { color: text } },
    pie: { label: { color: text }, labelLine: { lineStyle: { color: muted } }, itemStyle: { borderColor: dark ? "#111A2E" : "#FFFFFF" } },
    markLine: { label: { color: text } },
  };
}
echarts.registerTheme("footperf-light", themeOf(false));
echarts.registerTheme("footperf-dark", themeOf(true));

/** Palette FootPerf : bleu nuit, émeraude, puis teintes complémentaires lisibles. */
export const CHART_COLORS = ["#10B981", "#0F172A", "#3B82F6", "#F59E0B", "#8B5CF6", "#EF4444", "#14B8A6", "#64748B"];

export const axisStyle = {
  axisLine: { lineStyle: { color: "#E2E8F0" } },
  axisTick: { show: false },
  axisLabel: { color: "#64748B", fontSize: 11 },
  splitLine: { lineStyle: { color: "#F1F5F9" } },
};

export const tooltipStyle = {
  backgroundColor: "#0F172A",
  borderWidth: 0,
  textStyle: { color: "#F8FAFC", fontSize: 12 },
  extraCssText: "border-radius:8px;box-shadow:0 8px 24px rgba(15,23,42,.25);",
};

/**
 * Theme sombre : les options sont ecrites pour le theme clair ; les couleurs neutres
 * (axes, grilles, textes, bleu nuit) sont converties pour rester lisibles sur fond sombre.
 */
const DARK_MAP: Record<string, string> = {
  "#E2E8F0": "#2A3650",
  "#F1F5F9": "#1D2840",
  "#F8FAFC": "#131C30",
  "#FFFFFF": "#111A2E",
  "#FFF": "#111A2E",
  "#64748B": "#94A3B8",
  "#475569": "#A3B1C6",
  "#334155": "#CBD5E1",
  "#0F172A": "#CBD5E1",
  "#CBD5E1": "#3B4A63",
};

function darken(value: unknown, key = ""): unknown {
  if (typeof value === "string") return DARK_MAP[value.toUpperCase()] ?? value;
  if (Array.isArray(value)) return value.map((item) => darken(item, key));
  if (value && typeof value === "object" && !(value instanceof Date)) {
    if (key === "tooltip") return value; // l'infobulle reste sombre dans les deux themes
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, typeof v === "function" ? v : darken(v, k)]));
  }
  return value;
}

/** Valeur d'infobulle lisible : arrondi a 2 decimales au format francais, jamais de « 8.870000000000001 ». */
export function formatChartValue(value: unknown): string {
  if (value === null || value === undefined || value === "-" || value === "") return "—";
  if (Array.isArray(value)) return value.map(formatChartValue).join(" · ");
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n.toLocaleString("fr-FR", { maximumFractionDigits: 2 }) : String(value);
}

/** Infobulles homogenes : fond sombre dans les deux themes et valeurs arrondies, sauf formateur explicite. */
function withTooltip(tooltip: EChartsOption["tooltip"]): EChartsOption["tooltip"] {
  if (!tooltip || Array.isArray(tooltip)) return tooltip;
  return { valueFormatter: (v: unknown) => formatChartValue(v), ...tooltip, ...tooltipStyle, textStyle: { ...tooltipStyle.textStyle } } as EChartsOption["tooltip"];
}

interface ChartProps {
  option: EChartsOption;
  height?: number;
  /** Nom du fichier PNG : affiche l'export d'image (ECharts toolbox). */
  exportName?: string;
  loading?: boolean;
  /** Etat sans donnees : le graphique n'est pas trace (aucune valeur fictive). */
  empty?: boolean;
  emptyLabel?: string;
  onEvents?: Record<string, (params: unknown) => void>;
}

export const Chart = memo(function Chart({ option, height = 280, exportName, loading, empty, emptyLabel, onEvents }: ChartProps) {
  const { theme } = useTheme();
  const finalOption = useMemo(() => {
    const base: EChartsOption = {
      color: CHART_COLORS,
      backgroundColor: "transparent",
      textStyle: { fontFamily: "Inter, Segoe UI, sans-serif" },
      animationDuration: 500,
      ...option,
      tooltip: withTooltip(option.tooltip),
    };
    if (exportName) {
      base.toolbox = {
        right: 4,
        top: 0,
        itemSize: 13,
        iconStyle: { borderColor: "#94A3B8" },
        feature: {
          saveAsImage: {
            title: "Exporter en PNG",
            name: exportName,
            pixelRatio: 2,
            backgroundColor: theme === "dark" ? "#111A2E" : "#FFFFFF",
          },
        },
      };
    }
    if (theme !== "dark") return base;
    const dark = darken(base) as EChartsOption;
    // Mode sombre : l'infobulle se detache de la carte (fond plus clair, bordure contrastee) et la bande de survol reste discrete.
    if (dark.tooltip && !Array.isArray(dark.tooltip)) {
      const tip = dark.tooltip as Record<string, unknown> & { axisPointer?: Record<string, unknown> };
      dark.tooltip = {
        ...tip,
        backgroundColor: "#1E293B",
        borderColor: "#64748B",
        borderWidth: 1,
        textStyle: { color: "#F8FAFC", fontSize: 12 },
        extraCssText: "border-radius:8px;box-shadow:0 10px 28px rgba(0,0,0,.55);",
        ...(tip.axisPointer?.type === "shadow" ? { axisPointer: { ...tip.axisPointer, shadowStyle: { color: "rgba(148,163,184,0.10)" } } } : {}),
      } as EChartsOption["tooltip"];
    }
    return dark;
  }, [option, theme, exportName]);

  if (loading) return <div className="chart-skeleton skeleton" style={{ height }} aria-label="Chargement du graphique" />;
  if (empty) {
    return (
      <div className="chart-empty" style={{ height }}>
        <BarChart3 size={22} />
        <span>{emptyLabel ?? "Aucune donnée disponible pour ce graphique."}</span>
      </div>
    );
  }
  return (
    <ReactEChartsCore
      echarts={echarts}
      theme={theme === "dark" ? "footperf-dark" : "footperf-light"}
      option={finalOption}
      style={{ height, width: "100%" }}
      opts={{ renderer: "canvas" }}
      onEvents={onEvents}
      notMerge
      lazyUpdate
    />
  );
});
