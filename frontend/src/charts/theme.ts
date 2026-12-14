// Chart colours come from the CSS tokens, so charts follow the light or dark theme.

export interface ChartTheme {
  ink: string;
  ink2: string;
  panel: string;
  rule: string;
  ruleStrong: string;
  accent: string;
  accentInk: string;
  crit: string;
  high: string;
  med: string;
  low: string;
  info: string;
  ok: string;
  cat: string[];
  font: string;
}

function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export function chartTheme(): ChartTheme {
  return {
    ink: token("--ink"),
    ink2: token("--ink-2"),
    panel: token("--panel"),
    rule: token("--rule"),
    ruleStrong: token("--rule-strong"),
    accent: token("--accent"),
    accentInk: token("--accent-ink"),
    crit: token("--crit"),
    high: token("--high"),
    med: token("--med"),
    low: token("--low"),
    info: token("--info"),
    ok: token("--ok"),
    cat: ["--c1", "--c2", "--c3", "--c4", "--c5", "--c6"].map(token),
    font: token("--font"),
  };
}

export const SEVERITY: Record<string, keyof ChartTheme> = {
  critical: "crit",
  high: "high",
  medium: "med",
  low: "low",
  info: "info",
};

export function axis(t: ChartTheme) {
  return {
    axisLine: { lineStyle: { color: t.ruleStrong } },
    axisTick: { lineStyle: { color: t.ruleStrong } },
    axisLabel: { color: t.ink2 },
    splitLine: { lineStyle: { color: t.rule } },
    nameTextStyle: { color: t.ink2 },
  };
}

export function tooltip(t: ChartTheme, trigger: "axis" | "item" = "axis") {
  return {
    trigger,
    backgroundColor: t.panel,
    borderColor: t.rule,
    textStyle: { color: t.ink, fontFamily: t.font },
  };
}

export function legend(t: ChartTheme, data: string[], extra: object = {}) {
  return { data, textStyle: { color: t.ink2 }, itemWidth: 16, ...extra };
}
