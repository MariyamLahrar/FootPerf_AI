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
    return theme === "dark" ? (darken(base) as EChartsOption) : base;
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
      option={finalOption}
      style={{ height, width: "100%" }}
      opts={{ renderer: "canvas" }}
      onEvents={onEvents}
      notMerge
      lazyUpdate
    />
  );
});
