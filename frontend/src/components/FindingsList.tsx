import type { EngineFinding, GraphEdge, GraphNode } from "../services/api";
import WaitForGraph from "../charts/WaitForGraph";

// Findings from the rule-based engine, most severe first. Every finding shows
// its confidence (confirmed = measured fact, suspected = pattern that needs
// follow-up), the evidence numbers behind it and suggested next steps.

const RANK = ["critical", "high", "medium", "low", "info"];

const TITLE: Record<string, string> = {
  cpu_spike: "CPU spike",
  memory_growth: "Memory growth",
  repeated_failures: "Repeated failing system call",
  deadlock: "Deadlock",
};

// shown elsewhere in the card, or too large for a table
const SKIP = new Set(["graph", "correlation", "evidence"]);

function fmt(key: string, value: unknown, t0: number): string {
  if (value === null || value === undefined) return "-";
  if (typeof value === "number") {
    if (key.endsWith("_ts")) return `+${(value - t0).toFixed(1)} s`;
    return Number.isInteger(value) ? String(value) : value.toFixed(2);
  }
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (Array.isArray(value)) return JSON.stringify(value);
  if (typeof value === "object") {
    return Object.entries(value as Record<string, unknown>)
      .map(([k, v]) => `${k} ${String(v)}`)
      .join(", ");
  }
  return String(value);
}

function EvidenceTable({ ev, t0 }: { ev: Record<string, unknown>; t0: number }) {
  const rows = Object.entries(ev).filter(([k]) => !SKIP.has(k));
  if (!rows.length) return null;
  return (
    <table className="evidence">
      <tbody>
        {rows.map(([k, v]) => (
          <tr key={k}>
            <td>{k}</td>
            <td>{fmt(k, v, t0)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface Props {
  findings: EngineFinding[];
  t0: number;
  running: boolean;
}

export default function FindingsList({ findings, t0, running }: Props) {
  if (!findings.length) {
    return (
      <p className="note">
        {running
          ? "No findings yet. The detectors need about 10 samples before they can say anything."
          : "No findings. Nothing crossed the rule thresholds during this investigation."}
      </p>
    );
  }

  const sorted = [...findings].sort(
    (a, b) => RANK.indexOf(a.severity) - RANK.indexOf(b.severity) || a.start_ts - b.start_ts
  );

  return (
    <ul className="findings">
      {sorted.map((f, i) => {
        const corr = f.evidence.correlation as Record<string, unknown> | undefined;
        const lines = f.type === "deadlock" ? (f.evidence.evidence as string[] | undefined) : undefined;
        const graph = f.type === "deadlock"
          ? (f.evidence.graph as { nodes: GraphNode[]; edges: GraphEdge[] } | undefined)
          : undefined;
        return (
          <li key={`${f.type}-${f.start_ts}-${i}`} className={`finding sev-${f.severity}`}>
            <div className="finding-head">
              <span className={`sev ${f.severity}`}>{f.severity}</span>
              <span className={`conf ${f.confidence}`}>{f.confidence}</span>
              <strong>{TITLE[f.type] ?? f.type}</strong>
              <span className="note">
                {fmt("start_ts", f.start_ts, t0)} to {fmt("end_ts", f.end_ts, t0)}
              </span>
            </div>
            <p>{f.summary}</p>
            {f.explanation && (
              <p className="explain">
                {f.explanation} <span className="note">(rule {f.rule})</span>
              </p>
            )}
            {lines && lines.length > 0 && (
              <ul className="ev-lines">
                {lines.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            )}
            {graph && graph.nodes.length > 0 && (
              <>
                <p className="steps-title">Wait-for graph (cycle in red)</p>
                <WaitForGraph nodes={graph.nodes} edges={graph.edges} />
              </>
            )}
            <details>
              <summary>Evidence numbers</summary>
              <EvidenceTable ev={f.evidence} t0={t0} />
              {corr && (
                <>
                  <p className="note">Correlated evidence (rule {f.rule || "-"}):</p>
                  <EvidenceTable ev={corr} t0={t0} />
                </>
              )}
            </details>
            {f.suggestions.length > 0 && (
              <>
                <p className="steps-title">Suggested next steps</p>
                <ul className="steps">
                  {f.suggestions.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </>
            )}
            <p className="note">Severity: {f.severity_reason}</p>
          </li>
        );
      })}
    </ul>
  );
}
