import { useEffect, useRef, useState } from "react";
import {
  errorText, getAnalysis, getInvTimeline, startFullInvestigation, stopInvestigation,
} from "../services/api";
import type { Analysis, InvTimeline } from "../services/api";
import CombinedTimeline from "../charts/CombinedTimeline";
import FindingsList from "../components/FindingsList";
import ReportButton from "../components/ReportButton";

// One investigation of one process: process, memory and thread collectors (and
// strace when ticked) sample on the shared clock, and the rule-based engine
// turns the samples into findings with evidence.

const INTERVALS: { label: string; value: number | null }[] = [
  { label: "default", value: null },
  { label: "0.5 s", value: 0.5 },
  { label: "1 s", value: 1 },
  { label: "2 s", value: 2 },
];

function counts(a: Analysis) {
  const by: Record<string, number> = {};
  for (const f of a.findings) by[f.severity] = (by[f.severity] ?? 0) + 1;
  return ["critical", "high", "medium", "low", "info"]
    .filter((s) => by[s])
    .map((s) => `${by[s]} ${s}`)
    .join(", ");
}

export default function Investigation({ pid }: { pid: number }) {
  const [syscalls, setSyscalls] = useState(false);
  const [lockLog, setLockLog] = useState("");
  const [interval, setIntervalChoice] = useState<number | null>(null);
  const [id, setId] = useState<number | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [timeline, setTimeline] = useState<InvTimeline | null>(null);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const idRef = useRef<number | null>(null);

  // poll while the investigation runs, then once more to get the final state
  useEffect(() => {
    if (id === null) return;
    let alive = true;
    let timer: number | undefined;
    const tick = async () => {
      try {
        const [a, t] = await Promise.all([getAnalysis(id), getInvTimeline(id)]);
        if (!alive) return;
        setAnalysis(a);
        setTimeline(t);
        if (!a.run.running) window.clearInterval(timer);
      } catch (e) {
        if (alive) setError(errorText(e));
      }
    };
    tick();
    timer = window.setInterval(tick, 2000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [id]);

  // leaving the tab stops the investigation, so no sampler or strace is left
  // behind. Stopping one that already ended just releases it (a 404 is fine).
  useEffect(() => {
    return () => {
      if (idRef.current !== null) stopInvestigation(idRef.current).catch(() => {});
    };
  }, []);

  const start = async () => {
    setError("");
    setAnalysis(null);
    setTimeline(null);
    setStarting(true);
    if (idRef.current !== null) stopInvestigation(idRef.current).catch(() => {});
    try {
      const newId = await startFullInvestigation(pid, {
        syscalls, lockLog: lockLog.trim(), interval,
      });
      idRef.current = newId;
      setId(newId);
    } catch (e) {
      setError(errorText(e));
    }
    setStarting(false);
  };

  const stop = async () => {
    if (id === null) return;
    try {
      await stopInvestigation(id);
    } catch (e) {
      // 404 means it already ended by itself (the process exited)
      setError(errorText(e));
    }
  };

  const run = analysis?.run;
  const running = id !== null && (run ? run.running : true);

  return (
    <div>
      <p className="note">
        Samples process, memory and threads together on one clock. Findings come from
        fixed rules, not AI. Confirmed means a measured fact; suspected means a pattern
        that needs follow-up.
      </p>
      <div className="controls">
        <label>
          <input
            type="checkbox"
            checked={syscalls}
            disabled={running}
            onChange={(e) => setSyscalls(e.target.checked)}
          />{" "}
          Trace system calls (strace: slows syscall-heavy programs, needs ptrace permission)
        </label>
        <label>
          Sampling interval{" "}
          <select
            value={interval ?? ""}
            disabled={running}
            onChange={(e) => setIntervalChoice(e.target.value ? Number(e.target.value) : null)}
          >
            {INTERVALS.map((o) => (
              <option key={o.label} value={o.value ?? ""}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <input
        placeholder="lock log path under /tmp (optional, needed to confirm a deadlock)"
        value={lockLog}
        disabled={running}
        onChange={(e) => setLockLog(e.target.value)}
      />
      <div className="tabs">
        <button onClick={start} disabled={running || starting}>
          Start investigation
        </button>
        <button onClick={stop} disabled={!running}>
          Stop
        </button>
        <ReportButton id={id} />
      </div>
      {error && <p className="error">{error}</p>}

      {run && (
        <p>
          Investigation #{run.id} on pid {run.pid}: {run.running ? "recording" : "finished"},{" "}
          {run.duration_s} s.{" "}
          <span className="note">
            Samples: {Object.entries(run.samples).map(([k, v]) => `${k} ${v}`).join(", ") || "none yet"}
          </span>
        </p>
      )}
      {analysis?.notes.map((n) => (
        <p key={n} className="warn">
          {n}
        </p>
      ))}

      {timeline && timeline.points.length > 0 && (
        <>
          <h3>Timeline</h3>
          <CombinedTimeline data={timeline} />
        </>
      )}
      {analysis && run && (
        <>
          <h3>
            Findings{analysis.findings.length > 0 && <span className="note"> ({counts(analysis)})</span>}
          </h3>
          <FindingsList findings={analysis.findings} t0={run.started_at} running={run.running} />
        </>
      )}
    </div>
  );
}
