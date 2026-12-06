import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { CategoryRow } from "../services/api";

export default function CategoryChart({ data }: { data: Record<string, CategoryRow> }) {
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
    const names = Object.keys(data);
    chart.current?.setOption({
      tooltip: { trigger: "axis" },
      legend: { data: ["calls", "failed"] },
      xAxis: { type: "category", data: names },
      yAxis: { type: "value", name: "calls" },
      series: [
        { name: "calls", type: "bar", data: names.map((n) => data[n].count) },
        { name: "failed", type: "bar", data: names.map((n) => data[n].failures) },
      ],
    });
  }, [data]);

  return <div ref={ref} style={{ width: "100%", height: 240 }} />;
}