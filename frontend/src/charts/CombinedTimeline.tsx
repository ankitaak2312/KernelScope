import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { FindingMark, InvTimeline } from "../services/api";

// Four panels stacked on one shared time axis (seconds since the start):
// CPU, resident memory, system-call rate and blocked threads. Each finding is
// shaded on the panel its evidence comes from, coloured by severity.

const SEVERITY_COLOR: Record<string, string> = {
  critical: "#b3001b",
  high: "#d33",
  medium: "#e0a31e",
  low: "#4a90e2",
  info: "#888",
};

const PANEL_OF: Record<string, number> = {
  cpu_spike: 0,
  memory_growth: 1,
  repeated_failures: 2,
  deadlock: 3,
};

const PANEL_H = 86;
const STEP = 124;
const TOPS = [28, 28 + STEP, 28 + 2 * STEP, 28 + 3 * STEP];
const HEIGHT = TOPS[3] + PANEL_H + 56;

function areas(marks: FindingMark[], panel: number, bucket: number) {
  return marks
    .filter((m) => PANEL_OF[m.type] === panel)
    .map((m) => [
      {
        name: `${m.type.replace("_", " ")} (${m.confidence})`,
        xAxis: m.start,
        itemStyle: { color: (SEVERITY_COLOR[m.severity] ?? "#888") + "33" },
        label: { color: SEVERITY_COLOR[m.severity] ?? "#888", fontSize: 11 },
      },
      // a zero-width window would be invisible, so give it half a bucket
      { xAxis: m.end > m.start ? m.end : m.start + bucket / 2 },
    ]);
}

export default function CombinedTimeline({ data }: { data: InvTimeline }) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    chart.current = echarts.init(ref.current);
    const onResize = () => chart.current?.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.current?.dispose();
    };
  }, []);

  useEffect(() => {
    const p = data.points;
    const sys = data.has_syscalls;
    const xy = (get: (r: (typeof p)[number]) => number | null) =>
      p.map((r) => [r.t, get(r)]);
    const all = [0, 1, 2, 3];
    const titles = [
      "CPU %",
      "Resident memory (MB)",
      sys ? "System calls per second" : "System calls per second (not traced in this run)",
      "Threads waiting 2 s or more with no CPU progress (sleep, futex, poll...)",
    ];

    chart.current?.setOption({
      animation: false,
      title: titles.map((text, i) => ({
        text,
        top: TOPS[i] - 22,
        left: 4,
        textStyle: { fontSize: 12, fontWeight: "normal" },
      })),
      legend: {
        data: ["all calls", "mmap/brk/mremap", "failed"],
        top: TOPS[2] - 24,
        right: 24,
        textStyle: { fontSize: 11 },
        itemWidth: 14,
      },
      tooltip: { trigger: "axis", axisPointer: { type: "line" } },
      axisPointer: { link: [{ xAxisIndex: "all" }] },
      grid: TOPS.map((top) => ({ left: 56, right: 24, top, height: PANEL_H })),
      xAxis: all.map((i) => ({
        type: "value",
        gridIndex: i,
        min: 0,
        max: "dataMax",
        axisLabel: { show: i === 3, formatter: "{value} s" },
        axisTick: { show: i === 3 },
      })),
      yAxis: [
        { gridIndex: 0, type: "value", min: 0, max: (v: { max: number }) => Math.max(100, Math.ceil(v.max)) },
        { gridIndex: 1, type: "value", scale: true },
        { gridIndex: 2, type: "value", min: 0 },
        { gridIndex: 3, type: "value", min: 0, minInterval: 1 },
      ],
      dataZoom: [
        { type: "inside", xAxisIndex: all },
        { type: "slider", xAxisIndex: all, bottom: 6, height: 18 },
      ],
      series: [
        {
          name: "CPU %", type: "line", xAxisIndex: 0, yAxisIndex: 0, showSymbol: false,
          data: xy((r) => r.cpu), lineStyle: { color: "#4a90e2" }, itemStyle: { color: "#4a90e2" },
          markArea: { data: areas(data.findings, 0, data.bucket) },
        },
        {
          name: "RSS MB", type: "line", xAxisIndex: 1, yAxisIndex: 1, showSymbol: false,
          data: xy((r) => r.rss_mb), lineStyle: { color: "#2a9d4b" }, itemStyle: { color: "#2a9d4b" },
          markArea: { data: areas(data.findings, 1, data.bucket) },
        },
        {
          name: "all calls", type: "line", xAxisIndex: 2, yAxisIndex: 2, showSymbol: false,
          data: sys ? xy((r) => r.syscalls_per_s) : [],
          lineStyle: { color: "#7b61c9" }, itemStyle: { color: "#7b61c9" },
          markArea: { data: areas(data.findings, 2, data.bucket) },
        },
        {
          name: "mmap/brk/mremap", type: "line", xAxisIndex: 2, yAxisIndex: 2, showSymbol: false,
          data: sys ? xy((r) => r.memory_calls_per_s) : [],
          lineStyle: { color: "#e08a1e" }, itemStyle: { color: "#e08a1e" },
        },
        {
          name: "failed", type: "line", xAxisIndex: 2, yAxisIndex: 2, showSymbol: false,
          data: sys ? xy((r) => r.failed_per_s) : [],
          lineStyle: { color: "#d33" }, itemStyle: { color: "#d33" },
        },
        {
          name: "blocked threads", type: "line", step: "end", xAxisIndex: 3, yAxisIndex: 3,
          showSymbol: false, data: xy((r) => r.blocked_threads),
          lineStyle: { color: "#a05a2c" }, itemStyle: { color: "#a05a2c" },
          areaStyle: { color: "#a05a2c33" },
          markArea: { data: areas(data.findings, 3, data.bucket) },
        },
      ],
    });
  }, [data]);

  return <div ref={ref} style={{ width: "100%", height: HEIGHT }} />;
}
