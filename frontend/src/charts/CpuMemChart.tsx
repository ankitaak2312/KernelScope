import Chart from "./Chart";
import { axis, legend, tooltip } from "./theme";

export interface Point {
  t: number;
  cpu: number;
  rss: number;
}

export default function CpuMemChart({ points }: { points: Point[] }) {
  return (
    <Chart
      height={260}
      label="CPU and resident memory over the last minute"
      deps={[points]}
      build={(t) => ({
        tooltip: tooltip(t),
        legend: legend(t, ["CPU %", "RSS MB"], { top: 0 }),
        grid: { left: 52, right: 52, top: 36, bottom: 28 },
        xAxis: {
          type: "category",
          data: points.map((p) => new Date(p.t * 1000).toLocaleTimeString()),
          ...axis(t),
        },
        yAxis: [
          { type: "value", name: "CPU %", min: 0, max: (v: { max: number }) => Math.max(10, Math.ceil(v.max / 10) * 10), ...axis(t) },
          { type: "value", name: "RSS MB", scale: true, ...axis(t), splitLine: { show: false } },
        ],
        series: [
          { name: "CPU %", type: "line", showSymbol: false, data: points.map((p) => p.cpu),
            lineStyle: { color: t.accent, width: 2 }, itemStyle: { color: t.accent } },
          { name: "RSS MB", type: "line", showSymbol: false, yAxisIndex: 1, data: points.map((p) => p.rss),
            lineStyle: { color: t.cat[1], width: 2 }, itemStyle: { color: t.cat[1] } },
        ],
      })}
    />
  );
}
