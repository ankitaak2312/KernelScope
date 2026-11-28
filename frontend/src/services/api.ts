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
export interface MemNow {
  vm_size: number;
  vm_rss: number;
  rss_anon: number;
  rss_file: number;
  vm_swap: number;
  map_count: number;
  by_kind: Record<string, number>;
  pmap: { kbytes: number; rss: number; dirty: number } | null;
}

export interface Mapping {
  start: number;
  end: number;
  size: number;
  perms: string;
  path: string;
  kind: string;
}

export interface HistPoint {
  ts: number;
  rss: number;
  vsz: number;
}

export interface Finding {
  type: string;
  status: string;
  evidence: Record<string, number | boolean>;
  note?: string;
}

export async function getMemory(pid: number): Promise<MemNow> {
  const res = await axios.get(`http://${HOST}/api/processes/${pid}/memory`);
  return res.data;
}

export async function getMaps(pid: number): Promise<Mapping[]> {
  const res = await axios.get(`http://${HOST}/api/processes/${pid}/memory/maps`);
  return res.data;
}

export async function startInvestigation(pid: number): Promise<number> {
  const res = await axios.post(`http://${HOST}/api/investigations/start`, null, {
    params: { pid },
  });
  return res.data.id;
}

export async function stopInvestigation(id: number): Promise<void> {
  await axios.post(`http://${HOST}/api/investigations/${id}/stop`);
}

export async function getHistory(id: number, since: number): Promise<HistPoint[]> {
  const res = await axios.get(
    `http://${HOST}/api/investigations/${id}/memory/history`,
    { params: { since } }
  );
  return res.data;
}

export async function getFindings(id: number): Promise<{ findings: Finding[] }> {
  const res = await axios.get(`http://${HOST}/api/investigations/${id}/findings`);
  return res.data;
}