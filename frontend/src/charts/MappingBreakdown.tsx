import { useEffect, useRef } from "react";
import * as echarts from "echarts";

export default function MappingBreakdown({ byKind }: { byKind: Record<string, number> }) {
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
    const kinds = Object.keys(byKind);
    chart.current?.setOption({
      tooltip: { trigger: "axis" },
      xAxis: { type: "category", data: kinds },
      yAxis: { type: "value", name: "MB" },
      series: [
        {
          type: "bar",
          data: kinds.map((k) => Math.round((byKind[k] / 1048576) * 100) / 100),
        },
      ],
    });
  }, [byKind]);

  return <div ref={ref} style={{ width: "100%", height: 220 }} />;
}