import ReactEChartsCore from "echarts-for-react/lib/core";
import * as echarts from "echarts/core";
import { BarChart, LineChart, PieChart, RadarChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  RadarComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  RadarChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  RadarComponent,
  MarkLineComponent,
  DataZoomComponent,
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

export function Chart({ option, height = 280 }: { option: EChartsOption; height?: number }) {
  return (
    <ReactEChartsCore
      echarts={echarts}
      option={{ color: CHART_COLORS, textStyle: { fontFamily: "Inter, Segoe UI, sans-serif" }, ...option }}
      style={{ height, width: "100%" }}
      opts={{ renderer: "canvas" }}
      notMerge
      lazyUpdate
    />
  );
}
