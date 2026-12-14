import Chart from "./Chart";
import { axis, tooltip } from "./theme";

export default function MappingBreakdown({ byKind }: { byKind: Record<string, number> }) {
  const kinds = Object.keys(byKind);
  return (
    <Chart
      height={220}
      label="Memory mapped by kind, in megabytes"
      deps={[byKind]}
      build={(t) => ({
        tooltip: tooltip(t),
        grid: { left: 56, right: 16, top: 16, bottom: 28 },
        xAxis: { type: "category", data: kinds, ...axis(t) },
        yAxis: { type: "value", name: "MB", ...axis(t) },
        series: [
          {
            type: "bar",
            data: kinds.map((k) => Math.round((byKind[k] / 1048576) * 100) / 100),
            itemStyle: { color: t.accent },
            barMaxWidth: 46,
          },
        ],
      })}
    />
  );
}
