import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { HistSnap } from "../services/api";

export default function ThreadCpuChart({ history }: { history: HistSnap[] }) {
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
    const tids = Array.from(new Set(history.flatMap((h) => h.threads.map((t) => t.tid)))).sort(
      (a, b) => a - b
    );
    chart.current?.setOption(
      {
        tooltip: { trigger: "axis" },
        legend: { data: tids.map(String) },
        xAxis: {
          type: "category",
          data: history.map((h) => new Date(h.ts * 1000).toLocaleTimeString()),
        },
        yAxis: { type: "value", name: "CPU %" },
        series: tids.map((tid) => ({
          name: String(tid),
          type: "line",
          showSymbol: false,
          connectNulls: true,
          data: history.map((h) => h.threads.find((t) => t.tid === tid)?.cpu_percent ?? null),
        })),
      },
      true
    );
  }, [history]);

  return <div ref={ref} style={{ width: "100%", height: 240 }} />;
}