import Chart from "./Chart";
import type { GraphEdge, GraphNode } from "../services/api";

interface Props {
  nodes: GraphNode[];
  edges: GraphEdge[];
  // a confirmed cycle is drawn solid, a suspected one dashed
  confirmed?: boolean;
}

export default function WaitForGraph({ nodes, edges, confirmed = true }: Props) {
  return (
    <Chart
      height={300}
      replace
      label="Wait-for graph: threads, locks and which waits for which"
      deps={[nodes, edges, confirmed]}
      build={(t) => ({
        tooltip: { trigger: "item", backgroundColor: t.panel, borderColor: t.rule, textStyle: { color: t.ink } },
        series: [
          {
            type: "graph",
            layout: "circular",
            roam: false,
            symbolSize: 50,
            edgeSymbol: ["none", "arrow"],
            edgeSymbolSize: 11,
            data: nodes.map((n) => ({
              name: n.id,
              value: n.label,
              symbol: n.kind === "lock" ? "rect" : "circle",
              itemStyle: { color: n.kind === "lock" ? t.cat[3] : t.accent },
              label: {
                show: true,
                color: n.kind === "lock" ? "#1b2330" : t.accentInk,
                fontWeight: 600,
                formatter: n.kind === "lock" ? `lock ${n.label}` : n.label,
              },
            })),
            links: edges.map((e) => ({
              source: e.source,
              target: e.target,
              value: e.kind === "waits_for" ? "waits for" : "held by",
              lineStyle: {
                color: e.in_cycle ? t.crit : t.ruleStrong,
                width: e.in_cycle ? 4 : 1.5,
                type: e.in_cycle && !confirmed ? "dashed" : "solid",
                curveness: 0.2,
                opacity: 1,
              },
            })),
          },
        ],
      })}
    />
  );
}
