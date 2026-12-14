import Chart from "./Chart";
import { axis, legend, tooltip } from "./theme";
import type { HistPoint } from "../services/api";

export default function MemoryChart({ points }: { points: HistPoint[] }) {
  const mb = (n: number) => Math.round((n / 1048576) * 10) / 10;
  return (
    <Chart
      height={260}
      label="Resident and virtual memory over time"
      deps={[points]}
      build={(t) => ({
        tooltip: tooltip(t),
        legend: legend(t, ["RSS MB", "VSZ MB"], { top: 0 }),
        grid: { left: 56, right: 56, top: 36, bottom: 28 },
        xAxis: {
          type: "category",
          data: points.map((p) => new Date(p.ts * 1000).toLocaleTimeString()),
          ...axis(t),
        },
        yAxis: [
          { type: "value", name: "RSS MB", scale: true, ...axis(t) },
          { type: "value", name: "VSZ MB", scale: true, ...axis(t), splitLine: { show: false } },
        ],
        series: [
          { name: "RSS MB", type: "line", showSymbol: false, data: points.map((p) => mb(p.rss)),
            lineStyle: { color: t.accent, width: 2 }, itemStyle: { color: t.accent } },
          { name: "VSZ MB", type: "line", showSymbol: false, yAxisIndex: 1, data: points.map((p) => mb(p.vsz)),
            lineStyle: { color: t.info, width: 1.5 }, itemStyle: { color: t.info } },
        ],
      })}
    />
  );
}
