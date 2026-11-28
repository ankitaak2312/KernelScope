import { useEffect, useState } from "react";
import { listProcesses, formatBytes } from "../services/api";
import type { Proc } from "../services/api";

interface Props {
  selected: number | null;
  onSelect: (pid: number) => void;
}

export default function ProcessTable({ selected, onSelect }: Props) {
  const [search, setSearch] = useState("");
  const [rows, setRows] = useState<Proc[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const data = await listProcesses(search);
        if (alive) {
          setRows(data);
          setError("");
        }
      } catch {
        if (alive) setError("cannot reach backend");
      }
    };
    load();
    const id = setInterval(load, 2000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [search]);

  const sorted = [...rows].sort((a, b) => b.cpu_percent - a.cpu_percent);

  return (
    <div>
      <input
        placeholder="search by PID or name"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      {error && <p className="error">{error}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>PID</th>
              <th>Name</th>
              <th>PPID</th>
              <th>Owner</th>
              <th>State</th>
              <th>CPU %</th>
              <th>Memory</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((p) => (
              <tr
                key={p.pid}
                className={p.pid === selected ? "selected" : ""}
                onClick={() => onSelect(p.pid)}
              >
                <td>{p.pid}</td>
                <td>{p.name}</td>
                <td>{p.ppid}</td>
                <td>{p.owner}</td>
                <td>{p.state_label}</td>
                <td>{p.cpu_percent}</td>
                <td>{formatBytes(p.rss)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}