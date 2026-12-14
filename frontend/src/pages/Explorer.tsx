import { useEffect, useRef, useState } from "react";
import ProcessTable from "../components/ProcessTable";
import ProcessDetail from "../components/ProcessDetail";
import MemoryTab from "./MemoryTab";
import SyscallTab from "./SyscallTab";
import ConcurrencyTab from "./ConcurrencyTab";
import Investigation from "./Investigation";
import { formatBytes, listProcesses } from "../services/api";
import type { Proc } from "../services/api";

type Tab = "overview" | "memory" | "syscalls" | "threads" | "investigation";
const TABS: { key: Tab; label: string }[] = [
  { key: "overview", label: "Overview" },
  { key: "memory", label: "Memory" },
  { key: "syscalls", label: "System calls" },
  { key: "threads", label: "Threads" },
  { key: "investigation", label: "Investigation" },
];

export default function Explorer({ user }: { user: string | null }) {
  const [rows, setRows] = useState<Proc[]>([]);
  const [listError, setListError] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const [last, setLast] = useState<Proc | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const selectedRef = useRef<number | null>(null);

  // the whole process list is polled here, so the rail and the header agree
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const data = await listProcesses("");
        if (!alive) return;
        setRows(data);
        setListError("");
        const now = data.find((p) => p.pid === selectedRef.current);
        if (now) setLast(now); // remembered so an exited process keeps its header
      } catch {
        if (alive) setListError("Cannot reach the backend.");
      }
    };
    load();
    const timer = window.setInterval(load, 2000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  const row = rows.find((p) => p.pid === selected) ?? null;
  const select = (pid: number) => {
    selectedRef.current = pid;
    setSelected(pid);
  };

  const shown = row ?? (last && last.pid === selected ? last : null);
  const gone = selected !== null && row === null && rows.length > 0;

  return (
    <div className="shell">
      <aside className="rail">
        <ProcessTable rows={rows} selected={selected} onSelect={select} user={user} error={listError} />
      </aside>

      <main className="workspace">
        {selected === null || !shown ? (
          <div className="empty">
            <h2>Pick a process</h2>
            <p>
              Choose one on the left to watch its CPU, memory, system calls and threads live.
            </p>
            <h3>Find out what is wrong with it</h3>
            <p>
              Open the Investigation tab and start a recording. KernelScope samples the process
              on one clock and checks it against fixed rules for CPU spikes, memory growth,
              failing system calls and deadlocks. Each finding says whether it is confirmed
              or only suspected, shows its evidence and suggests what to try next.
            </p>
          </div>
        ) : (
          <>
            <header className="strip">
              <div className="titleline">
                <h2>{shown.name}</h2>
                <span className="cmd" title={shown.cmdline}>
                  {shown.cmdline}
                </span>
              </div>
              <dl className="facts">
                <div><dt>PID</dt><dd>{shown.pid}</dd></div>
                <div><dt>Owner</dt><dd>{shown.owner}</dd></div>
                <div><dt>State</dt><dd>{shown.state_label}</dd></div>
                <div><dt>CPU</dt><dd>{shown.cpu_percent.toFixed(1)} %</dd></div>
                <div><dt>Memory</dt><dd>{formatBytes(shown.rss)}</dd></div>
                <div><dt>Threads</dt><dd>{shown.threads}</dd></div>
              </dl>
              {gone && (
                <p className="warn">
                  This process has exited. The numbers above are the last ones seen, and the
                  live tabs will report that the process is gone.
                </p>
              )}
              <div className="tablist" role="tablist">
                {TABS.map((t) => (
                  <button
                    key={t.key}
                    role="tab"
                    aria-selected={tab === t.key}
                    onClick={() => setTab(t.key)}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </header>
            <section className="panel" role="tabpanel">
              {tab === "overview" && <ProcessDetail key={selected} pid={selected} />}
              {tab === "memory" && <MemoryTab key={selected} pid={selected} />}
              {tab === "syscalls" && <SyscallTab key={selected} pid={selected} />}
              {tab === "threads" && <ConcurrencyTab key={selected} pid={selected} />}
              {tab === "investigation" && <Investigation key={selected} pid={selected} />}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
