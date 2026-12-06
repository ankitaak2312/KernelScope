import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { TimelineRow } from "../services/api";

const CATEGORIES = ["file_io", "network", "process", "memory", "ipc_sync", "other"];

export default function SyscallTimeline({ rows }: { rows: TimelineRow[] }) {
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
    chart.current?.setOption({
      tooltip: { trigger: "axis" },
      legend: { data: CATEGORIES },
      xAxis: {
        type: "category",
        data: rows.map((r) => new Date(r.t * 1000).toLocaleTimeString()),
      },
      yAxis: { type: "value", name: "calls per second" },
      series: CATEGORIES.map((cat) => ({
        name: cat,
        type: "bar",
        stack: "calls",
        data: rows.map((r) => r[cat] ?? 0),
      })),
    });
  }, [rows]);

  return <div ref={ref} style={{ width: "100%", height: 260 }} />;
}