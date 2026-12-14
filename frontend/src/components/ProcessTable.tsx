import { useMemo, useState } from "react";
import { formatBytes } from "../services/api";
import type { Proc } from "../services/api";

// The process rail: search, two filters and a sortable list. Kernel threads
// (no virtual memory) and other users' processes are hidden by default, because
// on a real machine they bury the process you are looking for.

type SortKey = "name" | "cpu" | "mem";

interface Props {
  rows: Proc[];
  selected: number | null;
  onSelect: (pid: number) => void;
  user: string | null;
  error: string;
}

export default function ProcessTable({ rows, selected, onSelect, user, error }: Props) {
  const [search, setSearch] = useState("");
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const [hideKernel, setHideKernel] = useState(true);
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "cpu", dir: -1 });

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = rows.filter((p) => {
      if (scope === "mine" && user && p.owner !== user) return false;
      if (hideKernel && p.vsz === 0) return false;
      if (q && !(String(p.pid).includes(q) || p.name.toLowerCase().includes(q))) return false;
      return true;
    });
    const value = (p: Proc) => (sort.key === "name" ? p.name.toLowerCase() : sort.key === "cpu" ? p.cpu_percent : p.rss);
    return list.sort((a, b) => {
      const x = value(a);
      const y = value(b);
      return (x < y ? -1 : x > y ? 1 : 0) * sort.dir || a.pid - b.pid;
    });
  }, [rows, search, scope, hideKernel, sort, user]);

  const sortBy = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, dir: (s.dir * -1) as 1 | -1 } : { key, dir: key === "name" ? 1 : -1 }));
  const ariaSort = (key: SortKey) =>
    sort.key === key ? (sort.dir === 1 ? "ascending" : "descending") : "none";

  return (
    <>
      <div className="rail-head">
        <div className="rail-title">
          <h2>Processes</h2>
          <span className="small">
            {visible.length} of {rows.length}
          </span>
        </div>
        <input
          type="search"
          aria-label="Search processes by PID or name"
          placeholder="Search by PID or name"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <div className="filters">
          <div className="segmented" role="group" aria-label="Which processes">
            <button aria-pressed={scope === "mine"} onClick={() => setScope("mine")}>
              {user ? `Mine (${user})` : "Mine"}
            </button>
            <button aria-pressed={scope === "all"} onClick={() => setScope("all")}>
              All
            </button>
          </div>
          <label className="check">
            <input type="checkbox" checked={hideKernel} onChange={(e) => setHideKernel(e.target.checked)} />
            Hide kernel threads
          </label>
        </div>
      </div>

      <div className="rail-list">
        {error ? (
          <div className="rail-note">
            {error} Start it from the backend folder:
            <code>uvicorn app.main:app --reload</code>
          </div>
        ) : visible.length === 0 ? (
          <div className="rail-note">
            No process matches. Try All, or show kernel threads.
          </div>
        ) : (
          <table className="proc">
            <thead>
              <tr>
                <th aria-sort={ariaSort("name")}>
                  <button className="sort" onClick={() => sortBy("name")}>Process</button>
                </th>
                <th className="num" aria-sort={ariaSort("cpu")}>
                  <button className="sort" onClick={() => sortBy("cpu")}>CPU %</button>
                </th>
                <th className="num" aria-sort={ariaSort("mem")}>
                  <button className="sort" onClick={() => sortBy("mem")}>Memory</button>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((p) => (
                <tr
                  key={p.pid}
                  className={p.pid === selected ? "selected" : ""}
                  onClick={() => onSelect(p.pid)}
                >
                  <td>
                    <button
                      className="link"
                      aria-current={p.pid === selected}
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelect(p.pid);
                      }}
                    >
                      {p.name}
                    </button>
                    <span className="pid">pid {p.pid}</span>
                  </td>
                  <td className="num">{p.cpu_percent.toFixed(1)}</td>
                  <td className="num">{formatBytes(p.rss)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
