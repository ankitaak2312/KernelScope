import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { GraphEdge, GraphNode } from "../services/api";

interface Props {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export default function WaitForGraph({ nodes, edges }: Props) {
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
    chart.current?.setOption(
      {
        tooltip: {},
        series: [
          {
            type: "graph",
            layout: "circular",
            roam: false,
            symbolSize: 46,
            edgeSymbol: ["none", "arrow"],
            edgeSymbolSize: 10,
            label: { show: true, color: "#fff" },
            data: nodes.map((n) => ({
              name: n.id,
              value: n.label,
              symbol: n.kind === "lock" ? "rect" : "circle",
              itemStyle: { color: n.kind === "lock" ? "#e08a1e" : "#4a90e2" },
              label: { formatter: n.kind === "lock" ? `lock ${n.label}` : n.label },
            })),
            links: edges.map((e) => ({
              source: e.source,
              target: e.target,
              value: e.kind === "waits_for" ? "waits for" : "held by",
              lineStyle: {
                color: e.in_cycle ? "#d33" : "#888",
                width: e.in_cycle ? 4 : 1.5,
                curveness: 0.2,
              },
            })),
          },
        ],
      },
      true
    );
  }, [nodes, edges]);

  return <div ref={ref} style={{ width: "100%", height: 300 }} />;
}