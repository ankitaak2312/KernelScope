import Chart from "./Chart";
import { axis, legend, tooltip } from "./theme";
import type { HistSnap } from "../services/api";

export default function ThreadCpuChart({ history }: { history: HistSnap[] }) {
  const tids = Array.from(new Set(history.flatMap((h) => h.threads.map((t) => t.tid)))).sort(
    (a, b) => a - b
  );
  return (
    <Chart
      height={240}
      label="CPU use of each thread over time"
      deps={[history]}
      build={(t) => ({
        tooltip: tooltip(t),
        legend: legend(t, tids.map(String), { top: 0 }),
        grid: { left: 52, right: 16, top: 36, bottom: 28 },
        xAxis: {
          type: "category",
          data: history.map((h) => new Date(h.ts * 1000).toLocaleTimeString()),
          ...axis(t),
        },
        yAxis: { type: "value", name: "CPU %", min: 0, max: (v: { max: number }) => Math.max(10, Math.ceil(v.max / 10) * 10), ...axis(t) },
        series: tids.map((tid, i) => ({
          name: String(tid),
          type: "line",
          showSymbol: false,
          connectNulls: true,
          lineStyle: { color: t.cat[i % t.cat.length], width: 1.75 },
          itemStyle: { color: t.cat[i % t.cat.length] },
          data: history.map((h) => h.threads.find((x) => x.tid === tid)?.cpu_percent ?? null),
        })),
      })}
    />
  );
}
