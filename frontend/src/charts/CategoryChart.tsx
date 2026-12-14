import Chart from "./Chart";
import { axis, legend, tooltip } from "./theme";
import type { CategoryRow } from "../services/api";

export default function CategoryChart({ data }: { data: Record<string, CategoryRow> }) {
  const names = Object.keys(data);
  return (
    <Chart
      height={240}
      label="System calls and failures by category"
      deps={[data]}
      build={(t) => ({
        tooltip: tooltip(t),
        legend: legend(t, ["calls", "failed"], { top: 0 }),
        grid: { left: 56, right: 16, top: 36, bottom: 28 },
        xAxis: { type: "category", data: names, ...axis(t) },
        yAxis: { type: "value", name: "calls", ...axis(t) },
        series: [
          { name: "calls", type: "bar", data: names.map((n) => data[n].count),
            itemStyle: { color: t.accent }, barMaxWidth: 40 },
          { name: "failed", type: "bar", data: names.map((n) => data[n].failures),
            itemStyle: { color: t.crit }, barMaxWidth: 40 },
        ],
      })}
    />
  );
}
