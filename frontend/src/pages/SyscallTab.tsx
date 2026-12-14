import { useEffect, useRef, useState } from "react";
import {
  errorText, getTraceFailures, getTraceFiles, getTraceSummary,
  getTraceTimeline, startTrace, stopTrace,
} from "../services/api";
import type {
  TimelineRow, TraceFailures, TraceFile, TraceSummary,
} from "../services/api";
import CategoryChart from "../charts/CategoryChart";
import SyscallTimeline from "../charts/SyscallTimeline";
import TopSyscallsTable from "../components/TopSyscallsTable";
import FailuresTable from "../components/FailuresTable";
import FilesTable from "../components/FilesTable";

const TRACE_SECONDS = 20;

export default function SyscallTab({ pid }: { pid: number }) {
  const [id, setId] = useState<number | null>(null);
  const [summary, setSummary] = useState<TraceSummary | null>(null);
  const [timeline, setTimeline] = useState<TimelineRow[]>([]);
  const [fails, setFails] = useState<TraceFailures | null>(null);
  const [files, setFiles] = useState<TraceFile[]>([]);
  const [error, setError] = useState("");
  const idRef = useRef<number | null>(null);

  // poll the trace while it runs
  useEffect(() => {
    if (id === null) return;
    let alive = true;
    let timer: number | undefined;
    const tick = async () => {
      try {
        const [s, t, f, fl] = await Promise.all([
          getTraceSummary(id),
          getTraceTimeline(id),
          getTraceFailures(id),
          getTraceFiles(id),
        ]);
        if (!alive) return;
        setSummary(s);
        setTimeline(t);
        setFails(f);
        setFiles(fl);
        if (!s.running) window.clearInterval(timer);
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

  // leaving the tab or the process stops the trace
  useEffect(() => {
    return () => {
      if (idRef.current !== null) stopTrace(idRef.current).catch(() => {});
    };
  }, []);

  const start = async () => {
    setError("");
    setSummary(null);
    setTimeline([]);
    setFails(null);
    setFiles([]);
    try {
      const tid = await startTrace(pid, TRACE_SECONDS);
      idRef.current = tid;
      setId(tid);
    } catch (e) {
      setError(errorText(e));
    }
  };

  const stop = async () => {
    if (id === null) return;
    try {
      await stopTrace(id);
    } catch (e) {
      setError(errorText(e));
    }
  };

  const running = summary?.running ?? false;

  return (
    <div>
      <p>
        Tracing slows the process, so a trace runs for {TRACE_SECONDS} seconds at most.
      </p>
      <div className="actions">
        <button className="primary" onClick={start} disabled={running}>
          Start trace
        </button>
        <button onClick={stop} disabled={!running}>
          Stop
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      {summary && (
        <div>
          <div className={`banner ${running ? "normal" : ""}`}>
            <strong>{running ? "Tracing..." : "Trace finished"}</strong>
            <p>
              {summary.total_calls} calls, {(summary.total_time * 1000).toFixed(1)} ms
              spent in the kernel
              {summary.dropped > 0 ? `, ${summary.dropped} calls dropped` : ""}
            </p>
          </div>
          <h3>Calls by category</h3>
          <CategoryChart data={summary.by_category} />
          <h3>Activity over time</h3>
          <SyscallTimeline rows={timeline} />
          <h3>Top syscalls</h3>
          <TopSyscallsTable rows={summary.by_syscall} />
          <h3>Failing calls</h3>
          {fails && <FailuresTable failures={fails.failures} repeated={fails.repeated} />}
          <h3>Files accessed</h3>
          <FilesTable files={files} />
        </div>
      )}
    </div>
  );
}