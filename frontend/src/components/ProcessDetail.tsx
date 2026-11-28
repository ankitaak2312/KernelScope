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
  if (!info) return <p>connecting...</p>;

  return (
    <div>
      <h2>
        {info.name} ({info.pid})
      </h2>
      <dl>
        <dt>PPID</dt><dd>{info.ppid}</dd>
        <dt>Owner</dt><dd>{info.owner}</dd>
        <dt>State</dt><dd>{info.state_label}</dd>
        <dt>Threads</dt><dd>{info.threads}</dd>
        <dt>CPU</dt><dd>{info.cpu_percent} %</dd>
        <dt>RSS</dt><dd>{formatBytes(info.rss)}</dd>
        <dt>VSZ</dt><dd>{formatBytes(info.vsz)}</dd>
        <dt>Memory</dt><dd>{info.mem_percent} %</dd>
        <dt>Command</dt><dd>{info.cmdline || "-"}</dd>
      </dl>
      <CpuMemChart points={points} />
    </div>
  );
}