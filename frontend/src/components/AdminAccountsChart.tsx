import ReactEChartsCore from "echarts-for-react/lib/core";
import * as echarts from "echarts/core";
import { PieChart } from "echarts/charts";
import { LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";
import type { AdminKpis } from "../types";

echarts.use([PieChart, LegendComponent, TooltipComponent, CanvasRenderer]);

export function AdminAccountsChart({ kpis }: { kpis: AdminKpis }) {
  const chartData = [
    { name: "Administrateurs", value: kpis.admins },
    { name: "Staff", value: kpis.staff },
    { name: "Joueurs", value: kpis.players },
  ];
  const chartOption: EChartsOption = {
    color: ["#0F172A", "#10B981", "#60A5FA"],
    tooltip: { trigger: "item", formatter: "{b}: {c} ({d}%)" },
    legend: {
      bottom: 4,
      left: "center",
      icon: "circle",
      itemWidth: 8,
      itemHeight: 8,
      textStyle: { color: "#64748B", fontSize: 12 },
    },
    series: [
      {
        type: "pie",
        radius: ["58%", "78%"],
        center: ["50%", "44%"],
        avoidLabelOverlap: true,
        itemStyle: { borderRadius: 6, borderColor: "#FFFFFF", borderWidth: 4 },
        label: { show: false },
        emphasis: {
          scale: true,
          scaleSize: 8,
          label: { show: true, fontSize: 18, fontWeight: 700, formatter: "{c}" },
        },
        data: chartData,
      },
    ],
  };

  return (
    <div className="chart-wrap">
      <ReactEChartsCore
        echarts={echarts}
        option={chartOption}
        style={{ height: 270, width: "100%" }}
        opts={{ renderer: "canvas" }}
        notMerge
        lazyUpdate
      />
      <div className="chart-center-label">
        <strong>{kpis.total_users}</strong>
        <span>COMPTES</span>
      </div>
    </div>
  );
}
