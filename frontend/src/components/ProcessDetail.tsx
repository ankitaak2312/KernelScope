import { useEffect, useState } from "react";
import { openProcessStream, formatBytes } from "../services/api";
import type { Proc } from "../services/api";
import CpuMemChart from "../charts/CpuMemChart";
import type { Point } from "../charts/CpuMemChart";

export default function ProcessDetail({ pid }: { pid: number }) {
  const [info, setInfo] = useState<Proc | null>(null);
  const [points, setPoints] = useState<Point[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const ws = openProcessStream(pid, (msg) => {
      if ("error" in msg) {
        setError(msg.error);
        return;
      }
      setInfo(msg);
      const p = {
        t: msg.ts ?? Date.now() / 1000,
        cpu: msg.cpu_percent,
        rss: Math.round((msg.rss / 1048576) * 10) / 10,
      };
      setPoints((prev) => [...prev, p].slice(-60));
    });
    return () => ws.close();
  }, [pid]);

  if (error) return <p className="error">{error}</p>;
  if (!info) return <p className="dim">Connecting to the live feed...</p>;

  return (
    <div className="grid2">
      <dl className="kv">
        <dt>Parent PID</dt><dd>{info.ppid}</dd>
        <dt>Resident memory</dt><dd>{formatBytes(info.rss)} ({info.mem_percent}% of RAM)</dd>
        <dt>Virtual memory</dt><dd>{formatBytes(info.vsz)}</dd>
        <dt>Threads</dt><dd>{info.threads}</dd>
        <dt>Command</dt><dd>{info.cmdline || "-"}</dd>
      </dl>
      <CpuMemChart points={points} />
    </div>
  );
}
