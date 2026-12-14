import { useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import { chartTheme } from "./theme";
import type { ChartTheme } from "./theme";

// One wrapper for every chart. It reads the colours from the CSS tokens, so the
// charts follow the light or dark theme, and it redraws when the theme changes.

function useDarkMode(): boolean {
  const [dark, setDark] = useState(() => window.matchMedia("(prefers-color-scheme: dark)").matches);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const on = () => setDark(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return dark;
}

interface Props {
  build: (t: ChartTheme) => Record<string, unknown>;
  deps: unknown[];
  height: number;
  label: string;
  replace?: boolean;
}

export default function Chart({ build, deps, height, label, replace = false }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const dark = useDarkMode();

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
    const t = chartTheme();
    const option = {
      animation: false,
      textStyle: { color: t.ink2, fontFamily: t.font, fontSize: 12 },
      ...build(t),
    };
    chart.current?.setOption(option as echarts.EChartsOption, replace);
    // build changes on every render, so the data it closes over is listed in deps
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, dark]);

  return <div ref={ref} className="chart" style={{ height }} role="img" aria-label={label} />;
}
