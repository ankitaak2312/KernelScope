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
  const [optionsOpen, setOptionsOpen] = useState(false);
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
    setOptionsOpen(false);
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
      <div className="runbar">
        <div className="runstate">
          {run ? (
            <>
              <span className={`live ${run.running ? "on" : ""}`} aria-hidden="true" />
              <strong>{run.running ? "Recording" : "Finished"}</strong>
              <span className="dim">
                {run.duration_s} s, {run.samples.process ?? 0} samples
              </span>
            </>
          ) : (
            <span className="dim">{id !== null ? "Starting..." : "Not started"}</span>
          )}
        </div>
        <div className="actions">
          <button className="primary" onClick={start} disabled={running || starting}>
            Start investigation
          </button>
          <button onClick={stop} disabled={!running}>
            Stop
          </button>
          <ReportButton id={id} />
        </div>
      </div>

      <details
        className="options"
        open={optionsOpen}
        onToggle={(e) => setOptionsOpen(e.currentTarget.open)}
      >
        <summary>Options</summary>
        <div className="controls">
          <label>
            <input
              type="checkbox"
              checked={syscalls}
              disabled={running}
              onChange={(e) => setSyscalls(e.target.checked)}
            />
            Trace system calls (strace slows syscall-heavy programs and needs ptrace permission)
          </label>
          <label>
            Sampling interval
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
          <label className="stack-label">
            Lock log, needed to confirm a deadlock instead of only suspecting it
            <input
              placeholder="path under /tmp, for example /tmp/locks.log"
              value={lockLog}
              disabled={running}
              onChange={(e) => setLockLog(e.target.value)}
            />
          </label>
        </div>
      </details>

      {error && <p className="error">{error}</p>}
      {analysis?.notes.map((n) => (
        <p key={n} className="warn">
          {n}
        </p>
      ))}

      {!analysis && id === null && (
        <div className="empty" style={{ paddingTop: 28 }}>
          <h3>Record this process</h3>
          <p>
            An investigation samples CPU, memory and threads once a second, and system calls
            if you turn tracing on. Fixed rules, not AI, turn the samples into findings.
            It takes about ten seconds to say anything and a minute or two to be convincing.
          </p>
          <p>
            Confirmed means measured or proven from more than one source. Suspected means a
            pattern that needs follow-up, such as memory that keeps growing but may be a cache.
          </p>
        </div>
      )}

      {analysis && run && (
        <>
          <div className="section-head">
            <h3>
              Findings
              {analysis.findings.length > 0 && <span className="dim"> {counts(analysis)}</span>}
            </h3>
            <div className="legend" aria-label="How to read confidence">
              <span><span className="key" />Confirmed: measured or proven</span>
              <span><span className="key dashed" />Suspected: needs follow-up</span>
            </div>
          </div>
          <FindingsList findings={analysis.findings} t0={run.started_at} running={run.running} />
        </>
      )}

      {timeline && timeline.points.length > 0 && (
        <>
          <div className="section-head">
            <h3>Timeline</h3>
            <span className="small">Shaded bands mark findings. A dashed outline means suspected.</span>
          </div>
          <CombinedTimeline data={timeline} />
          {!timeline.has_syscalls && (
            <p className="small">
              System calls were not traced in this run. Turn on tracing under Options to see
              them here.
            </p>
          )}
        </>
      )}
    </div>
  );
}
