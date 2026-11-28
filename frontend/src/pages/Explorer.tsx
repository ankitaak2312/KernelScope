import { useState } from "react";
import ProcessTable from "../components/ProcessTable";
import ProcessDetail from "../components/ProcessDetail";

export default function Explorer() {
  const [selected, setSelected] = useState<number | null>(null);

  return (
    <div className="layout">
      <ProcessTable selected={selected} onSelect={setSelected} />
      {selected ? (
        <ProcessDetail key={selected} pid={selected} />
      ) : (
        <p>select a process</p>
      )}
    </div>
  );
}