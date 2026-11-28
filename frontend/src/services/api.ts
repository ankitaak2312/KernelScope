import axios from "axios";

const HOST = "localhost:8000";

export interface Proc {
  pid: number;
  ppid: number;
  name: string;
  owner: string;
  state: string;
  state_label: string;
  threads: number;
  rss: number;
  vsz: number;
  cpu_percent: number;
  mem_percent: number;
  cmdline: string;
  ts?: number;
  io?: Record<string, number> | null;
  io_note?: string;
}

export type StreamMsg = Proc | { error: string };

export async function listProcesses(search: string): Promise<Proc[]> {
  const res = await axios.get(`http://${HOST}/api/processes`, {
    params: { search },
  });
  return res.data;
}

export async function getProcess(pid: number): Promise<Proc> {
  const res = await axios.get(`http://${HOST}/api/processes/${pid}`);
  return res.data;
}

export function openProcessStream(
  pid: number,
  onData: (msg: StreamMsg) => void
): WebSocket {
  const ws = new WebSocket(`ws://${HOST}/ws/processes/${pid}`);
  ws.onmessage = (e) => onData(JSON.parse(e.data));
  return ws;
}

export function formatBytes(n: number): string {
  if (n >= 1024 ** 3) return (n / 1024 ** 3).toFixed(1) + " GB";
  if (n >= 1024 ** 2) return (n / 1024 ** 2).toFixed(1) + " MB";
  return (n / 1024).toFixed(0) + " KB";
}