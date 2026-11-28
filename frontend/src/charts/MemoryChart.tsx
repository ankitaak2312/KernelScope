import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { HistPoint } from "../services/api";

export default function MemoryChart({ points }: { points: HistPoint[] }) {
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
    const mb = (n: number) => Math.round((n / 1048576) * 10) / 10;
    chart.current?.setOption({
      tooltip: { trigger: "axis" },
      legend: { data: ["VSZ MB", "RSS MB"] },
      xAxis: {
        type: "category",
        data: points.map((p) => new Date(p.ts * 1000).toLocaleTimeString()),
      },
      yAxis: [
        { type: "value", name: "RSS MB", scale: true },
        { type: "value", name: "VSZ MB", scale: true, splitLine: { show: false } },
      ],
      series: [
        { name: "RSS MB", type: "line", showSymbol: false, data: points.map((p) => mb(p.rss)) },
        { name: "VSZ MB", type: "line", showSymbol: false, yAxisIndex: 1, data: points.map((p) => mb(p.vsz)) },
      ],
    });
  }, [points]);

  return <div ref={ref} style={{ width: "100%", height: 260 }} />;
}