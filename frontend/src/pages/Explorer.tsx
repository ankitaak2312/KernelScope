import { useState } from "react";
import ProcessTable from "../components/ProcessTable";
import ProcessDetail from "../components/ProcessDetail";
import MemoryTab from "./MemoryTab";
import SyscallTab from "./SyscallTab";
import ConcurrencyTab from "./ConcurrencyTab";
import Investigation from "./Investigation";

type Tab = "overview" | "memory" | "syscalls" | "threads" | "investigation";
const TABS: { key: Tab; label: string }[] = [
  { key: "overview", label: "Overview" },
  { key: "memory", label: "Memory" },
  { key: "syscalls", label: "System calls" },
  { key: "threads", label: "Threads" },
  { key: "investigation", label: "Investigation" },
];

export default function Explorer() {
  const [selected, setSelected] = useState<number | null>(null);
  const [tab, setTab] = useState<Tab>("overview");

  return (
    // the investigation dashboard needs room, so the process list gets narrower
    <div className={selected && tab === "investigation" ? "layout wide" : "layout"}>
      <ProcessTable selected={selected} onSelect={setSelected} />
      {selected ? (
        <div>
          <div className="tabs">
            {TABS.map((t) => (
              <button
                key={t.key}
                className={tab === t.key ? "active" : ""}
                onClick={() => setTab(t.key)}
              >
                {t.label}
              </button>
            ))}
          </div>
          {tab === "overview" && <ProcessDetail key={selected} pid={selected} />}
          {tab === "memory" && <MemoryTab key={selected} pid={selected} />}
          {tab === "syscalls" && <SyscallTab key={selected} pid={selected} />}
          {tab === "threads" && <ConcurrencyTab key={selected} pid={selected} />}
          {tab === "investigation" && <Investigation key={selected} pid={selected} />}
        </div>
      ) : (
        <p>select a process</p>
      )}
    </div>
  );
}