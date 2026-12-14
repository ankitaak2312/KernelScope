import Chart from "./Chart";
import { axis, legend, tooltip } from "./theme";
import type { TimelineRow } from "../services/api";

const CATEGORIES = ["file_io", "network", "process", "memory", "ipc_sync", "other"];

export default function SyscallTimeline({ rows }: { rows: TimelineRow[] }) {
  return (
    <Chart
      height={260}
      label="System calls per second by category"
      deps={[rows]}
      build={(t) => ({
        tooltip: tooltip(t),
        legend: legend(t, CATEGORIES, { top: 0 }),
        grid: { left: 56, right: 16, top: 40, bottom: 28 },
        xAxis: {
          type: "category",
          data: rows.map((r) => new Date(r.t * 1000).toLocaleTimeString()),
          ...axis(t),
        },
        yAxis: { type: "value", name: "calls per second", ...axis(t) },
        series: CATEGORIES.map((cat, i) => ({
          name: cat,
          type: "bar",
          stack: "calls",
          data: rows.map((r) => r[cat] ?? 0),
          itemStyle: { color: t.cat[i] },
        })),
      })}
    />
  );
}
