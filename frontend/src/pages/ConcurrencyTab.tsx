import { useEffect, useRef, useState } from "react";
import {
  errorText, getCompare, getDeadlock, getStacks, getThreadHistory, getThreads,
  startThreadWatch, stopThreadWatch,
} from "../services/api";
import type {
  CompareResult, DeadlockResult, HistSnap, StacksResult, ThreadsNow,
} from "../services/api";
import DeadlockBadge from "../components/DeadlockBadge";
import ThreadTable from "../components/ThreadTable";
import BeforeAfter from "../components/BeforeAfter";
import StacksPanel from "../components/StacksPanel";
import ThreadCpuChart from "../charts/ThreadCpuChart";
import WaitForGraph from "../charts/WaitForGraph";

export default function ConcurrencyTab({ pid }: { pid: number }) {
  const [id, setId] = useState<number | null>(null);
  const [lockLog, setLockLog] = useState("");
  const [now, setNow] = useState<ThreadsNow | null>(null);
  const [deadlock, setDeadlock] = useState<DeadlockResult | null>(null);
  const [history, setHistory] = useState<HistSnap[]>([]);
  const [cmp, setCmp] = useState<CompareResult | null>(null);
  const [stacks, setStacks] = useState<StacksResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const idRef = useRef<number | null>(null);
  const lastRef = useRef(0);

  // poll the watch
  useEffect(() => {
    if (id === null) return;
    let alive = true;
    let timer: number | undefined;
    const tick = async () => {
      try {
        const [n, d, h, c] = await Promise.all([
          getThreads(id),
          getDeadlock(id),
          getThreadHistory(id, lastRef.current),
          getCompare(id),
        ]);
        if (!alive) return;
        setNow(n);
        setDeadlock(d);
        setCmp(c);
        if (h.length) {
          lastRef.current = h[h.length - 1].ts;
          setHistory((prev) => [...prev, ...h].slice(-120));
        }
        if (!n.running) window.clearInterval(timer);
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

  // leaving the tab stops the watch
  useEffect(() => {
    return () => {
      if (idRef.current !== null) stopThreadWatch(idRef.current).catch(() => {});
    };
  }, []);

  const start = async () => {
    setError("");
    setNow(null);
    setDeadlock(null);
    setHistory([]);
    setCmp(null);
    setStacks(null);
    lastRef.current = 0;
    try {
      const wid = await startThreadWatch(pid, lockLog.trim());
      idRef.current = wid;
      setId(wid);
    } catch (e) {
      setError(errorText(e));
    }
  };

  const stop = async () => {
    if (id === null) return;
    try {
      await stopThreadWatch(id);
    } catch (e) {
      setError(errorText(e));
    }
  };

  const capture = async () => {
    setBusy(true);
    try {
      setStacks(await getStacks(pid));
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  };

  const running = now?.running ?? false;

  return (
    <div>
      <p>
        Without a lock log a deadlock can only be suspected. To confirm one, run the
        program with KS_LOCKLOG=/tmp/something.log and enter that path.
      </p>
      <input
        placeholder="lock log path under /tmp (optional)"
        value={lockLog}
        onChange={(e) => setLockLog(e.target.value)}
        disabled={running}
      />
      <div className="actions">
        <button className="primary" onClick={start} disabled={running}>
          Start watching
        </button>
        <button onClick={stop} disabled={!running}>
          Stop
        </button>
        <button onClick={capture} disabled={busy}>
          Capture stack traces
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      {now?.error && <p className="error">{now.error}</p>}
      {now && deadlock && (
        <div>
          <p>
            <DeadlockBadge status={deadlock.status} /> {now.count} threads,{" "}
            {running ? "watching" : "stopped"}
          </p>
          {deadlock.evidence.map((e) => (
            <p key={e}>{e}</p>
          ))}
          <p className="note">{deadlock.note}</p>
          <h3>Threads</h3>
          <ThreadTable rows={now.threads} />
          <h3>CPU per thread</h3>
          <ThreadCpuChart history={history} />
          <h3>Wait-for graph</h3>
          {deadlock.graph.nodes.length === 0 ? (
            <p>No lock activity recorded, so there is no graph.</p>
          ) : (
            <WaitForGraph
              nodes={deadlock.graph.nodes}
              edges={deadlock.graph.edges}
              confirmed={deadlock.status === "confirmed"}
            />
          )}
          <h3>Before and after blocking</h3>
          {cmp && <BeforeAfter data={cmp} />}
        </div>
      )}
      {stacks && (
        <div>
          <h3>Stack traces</h3>
          <StacksPanel data={stacks} />
        </div>
      )}
    </div>
  );
}