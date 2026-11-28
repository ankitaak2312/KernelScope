import { useState } from "react";
import ProcessTable from "../components/ProcessTable";
import ProcessDetail from "../components/ProcessDetail";
import MemoryTab from "./MemoryTab";

export default function Explorer() {
  const [selected, setSelected] = useState<number | null>(null);
  const [tab, setTab] = useState<"overview" | "memory">("overview");

  return (
    <div className="layout">
      <ProcessTable selected={selected} onSelect={setSelected} />
      {selected ? (
        <div>
          <div className="tabs">
            <button className={tab === "overview" ? "active" : ""} onClick={() => setTab("overview")}>
              Overview
            </button>
            <button className={tab === "memory" ? "active" : ""} onClick={() => setTab("memory")}>
              Memory
            </button>
          </div>
          {tab === "overview" ? (
            <ProcessDetail key={selected} pid={selected} />
          ) : (
            <MemoryTab key={selected} pid={selected} />
          )}
        </div>
      ) : (
        <p>select a process</p>
      )}
    </div>
  );
}