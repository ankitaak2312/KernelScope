import { useEffect, useState } from "react";
import {
  getFindings, getHistory, getMaps, getMemory,
  startInvestigation, stopInvestigation, formatBytes,
} from "../services/api";
import type { Finding, HistPoint, Mapping, MemNow } from "../services/api";
import MemoryChart from "../charts/MemoryChart";
import MappingBreakdown from "../charts/MappingBreakdown";
import MappingsTable from "../components/MappingsTable";
import FindingBanner from "../components/FindingBanner";

export default function MemoryTab({ pid }: { pid: number }) {
  const [now, setNow] = useState<MemNow | null>(null);
  const [maps, setMaps] = useState<Mapping[]>([]);
  const [points, setPoints] = useState<HistPoint[]>([]);
  const [finding, setFinding] = useState<Finding | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    let invId: number | null = null;
    let last = 0;

    // each open tab records an investigation so history is stored
    startInvestigation(pid)
      .then((id) => {
        if (!alive) {
          stopInvestigation(id).catch(() => {});
          return;
        }
        invId = id;
      })
      .catch(() => alive && setError("cannot start investigation"));

    const tick = async () => {
      try {
        const [m, mp] = await Promise.all([getMemory(pid), getMaps(pid)]);
        if (!alive) return;
        setNow(m);
        setMaps(mp);
        setError("");
        if (invId !== null) {
          const h = await getHistory(invId, last);
          if (h.length) {
            last = h[h.length - 1].ts;
            setPoints((prev) => [...prev, ...h].slice(-120));
          }
          const f = await getFindings(invId);
          setFinding(f.findings[0] ?? null);
        }
      } catch {
        if (alive) setError("process gone or no permission");
      }
    };

    tick();
    const timer = window.setInterval(tick, 2000);
    return () => {
      alive = false;
      clearInterval(timer);
      if (invId !== null) stopInvestigation(invId).catch(() => {});
    };
  }, [pid]);

  if (error) return <p className="error">{error}</p>;
  if (!now) return <p>loading...</p>;

  return (
    <div>
      <FindingBanner finding={finding} />
      <dl className="kv">
        <dt>RSS</dt><dd>{formatBytes(now.vm_rss)}</dd>
        <dt>VSZ</dt><dd>{formatBytes(now.vm_size)}</dd>
        <dt>Anon</dt><dd>{formatBytes(now.rss_anon)}</dd>
        <dt>File</dt><dd>{formatBytes(now.rss_file)}</dd>
        <dt>Swap</dt><dd>{formatBytes(now.vm_swap)}</dd>
        <dt>Mappings</dt><dd>{now.map_count}</dd>
      </dl>
      <MemoryChart points={points} />
      <MappingBreakdown byKind={now.by_kind} />
      <MappingsTable maps={maps} />
    </div>
  );
}