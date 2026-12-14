import Chart from "./Chart";
import { SEVERITY, axis, legend, tooltip } from "./theme";
import type { ChartTheme } from "./theme";
import type { FindingMark, InvTimeline } from "../services/api";

// Panels stacked on one shared time axis (seconds since the start): CPU,
// resident memory, system-call rate (only when traced) and blocked threads.
// Each finding is shaded on the panel its evidence comes from. A confirmed
// finding has a solid outline, a suspected one a dashed outline.

type Key = "cpu" | "mem" | "sys" | "blocked";

const PANEL_OF: Record<string, Key> = {
  cpu_spike: "cpu",
  memory_growth: "mem",
  repeated_failures: "sys",
  deadlock: "blocked",
};

const TITLES: Record<Key, string> = {
  cpu: "CPU (%)",
  mem: "Resident memory (MB)",
  sys: "System calls per second",
  blocked: "Threads waiting 2 s or more with no CPU progress",
};

const PANEL_H = 84;
const STEP = 122;
const TOP0 = 30;

function layout(hasSyscalls: boolean) {
  const keys: Key[] = hasSyscalls ? ["cpu", "mem", "sys", "blocked"] : ["cpu", "mem", "blocked"];
  const tops = keys.map((_, i) => TOP0 + i * STEP);
  return { keys, tops, height: tops[tops.length - 1] + PANEL_H + 58 };
}

function areas(marks: FindingMark[], key: Key, bucket: number, t: ChartTheme) {
  return marks
    .filter((m) => PANEL_OF[m.type] === key)
    .map((m) => {
      const color = t[SEVERITY[m.severity] ?? "info"] as string;
      const suspected = m.confidence === "suspected";
      return [
        {
          name: `${m.type.replace("_", " ")} (${m.confidence})`,
          xAxis: m.start,
          itemStyle: {
            color: color + (suspected ? "14" : "26"),
            borderColor: color,
            borderWidth: 1.5,
            borderType: suspected ? "dashed" : "solid",
          },
          label: { color, fontSize: 12, fontWeight: 600 },
        },
        // a zero-width window would be invisible, so give it half a bucket
        { xAxis: m.end > m.start ? m.end : m.start + bucket / 2 },
      ];
    });
}

export default function CombinedTimeline({ data }: { data: InvTimeline }) {
  const sys = data.has_syscalls;
  const { height } = layout(sys);

  return (
    <Chart
      height={height}
      label="Timeline of CPU, memory, system calls and blocked threads, with findings shaded"
      deps={[data]}
      build={(t) => {
        const { keys, tops } = layout(sys);
        const idx = (k: Key) => keys.indexOf(k);
        const p = data.points;
        const xy = (get: (r: (typeof p)[number]) => number | null) => p.map((r) => [r.t, get(r)]);
        const line = (color: string, width = 2) => ({
          lineStyle: { color, width },
          itemStyle: { color },
        });
        const last = keys.length - 1;
        const series: Record<string, unknown>[] = [
          {
            name: "CPU %", type: "line", xAxisIndex: idx("cpu"), yAxisIndex: idx("cpu"), showSymbol: false,
            data: xy((r) => r.cpu), ...line(t.accent),
            markArea: { data: areas(data.findings, "cpu", data.bucket, t) },
          },
          {
            name: "RSS MB", type: "line", xAxisIndex: idx("mem"), yAxisIndex: idx("mem"), showSymbol: false,
            data: xy((r) => r.rss_mb), ...line(t.cat[1]),
            markArea: { data: areas(data.findings, "mem", data.bucket, t) },
          },
        ];
        if (sys) {
          const i = idx("sys");
          series.push(
            {
              name: "all calls", type: "line", xAxisIndex: i, yAxisIndex: i, showSymbol: false,
              data: xy((r) => r.syscalls_per_s), ...line(t.cat[2]),
              markArea: { data: areas(data.findings, "sys", data.bucket, t) },
            },
            {
              name: "mmap/brk/mremap", type: "line", xAxisIndex: i, yAxisIndex: i, showSymbol: false,
              data: xy((r) => r.memory_calls_per_s), ...line(t.cat[3]),
            },
            {
              name: "failed", type: "line", xAxisIndex: i, yAxisIndex: i, showSymbol: false,
              data: xy((r) => r.failed_per_s), ...line(t.crit),
            }
          );
        }
        series.push({
          name: "blocked threads", type: "line", step: "end", xAxisIndex: last, yAxisIndex: last,
          showSymbol: false, data: xy((r) => r.blocked_threads), ...line(t.cat[3]),
          areaStyle: { color: t.cat[3] + "30" },
          markArea: { data: areas(data.findings, "blocked", data.bucket, t) },
        });

        return {
          title: keys.map((k, i) => ({
            text: TITLES[k],
            top: tops[i] - 24,
            left: 4,
            textStyle: { fontSize: 13, fontWeight: 600, color: t.ink },
          })),
          legend: sys
            ? legend(t, ["all calls", "mmap/brk/mremap", "failed"], {
                top: tops[idx("sys")] - 26, right: 16, textStyle: { color: t.ink2, fontSize: 12 },
              })
            : { show: false },
          tooltip: { ...tooltip(t), axisPointer: { type: "line" } },
          axisPointer: { link: [{ xAxisIndex: "all" }] },
          grid: tops.map((top) => ({ left: 56, right: 24, top, height: PANEL_H })),
          xAxis: keys.map((_, i) => ({
            type: "value", gridIndex: i, min: 0, max: "dataMax", ...axis(t),
            axisLabel: { show: i === last, formatter: "{value} s", color: t.ink2 },
            axisTick: { show: i === last },
          })),
          yAxis: keys.map((k, i) => ({
            gridIndex: i, type: "value", ...axis(t),
            ...(k === "cpu" ? { min: 0, max: (v: { max: number }) => Math.max(100, Math.ceil(v.max)) } : {}),
            ...(k === "mem" ? { scale: true } : {}),
            ...(k === "sys" ? { min: 0 } : {}),
            ...(k === "blocked" ? { min: 0, minInterval: 1 } : {}),
          })),
          dataZoom: [
            { type: "inside", xAxisIndex: keys.map((_, i) => i) },
            {
              type: "slider", xAxisIndex: keys.map((_, i) => i), bottom: 6, height: 18,
              borderColor: t.rule, fillerColor: t.accent + "22", textStyle: { color: t.ink2 },
              handleStyle: { color: t.accent, borderColor: t.accent },
              dataBackground: { lineStyle: { color: t.ruleStrong }, areaStyle: { color: t.rule } },
            },
          ],
          series,
        };
      }}
    />
  );
}
