import { useEffect, useRef } from "react";
import * as echarts from "echarts";

export interface Point {
  t: number;
  cpu: number;
  rss: number;
}

export default function CpuMemChart({ points }: { points: Point[] }) {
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
      legend: { data: ["CPU %", "RSS MB"] },
      xAxis: {
        type: "category",
        data: points.map((p) => new Date(p.t * 1000).toLocaleTimeString()),
      },
      yAxis: [
        { type: "value", name: "CPU %" },
        { type: "value", name: "RSS MB" },
      ],
      series: [
        { name: "CPU %", type: "line", showSymbol: false, data: points.map((p) => p.cpu) },
        { name: "RSS MB", type: "line", showSymbol: false, yAxisIndex: 1, data: points.map((p) => p.rss) },
      ],
    });
  }, [points]);

  return <div ref={ref} style={{ width: "100%", height: 280 }} />;
}