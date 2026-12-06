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
export function errorText(e: unknown): string {
  if (axios.isAxiosError(e)) {
    return e.response?.data?.detail ?? e.message;
  }
  return String(e);
}

export interface CategoryRow {
  count: number;
  time: number;
  failures: number;
}

export interface SyscallRow {
  name: string;
  category: string;
  count: number;
  total_time: number;
  mean_time: number;
  failures: number;
  failure_rate: number;
}

export interface TraceSummary {
  id: number;
  pid: number;
  running: boolean;
  dropped: number;
  error: string | null;
  total_calls: number;
  total_time: number;
  by_category: Record<string, CategoryRow>;
  by_syscall: SyscallRow[];
}

export interface FailureRow {
  name: string;
  errno: string;
  target: string;
  benign: boolean;
  count: number;
  example: string;
}

export interface RepeatedRow extends FailureRow {
  total: number;
  max_in_window: number;
  window_s: number;
}

export interface TraceFailures {
  failures: FailureRow[];
  repeated: RepeatedRow[];
}

export interface TraceFile {
  path: string;
  ok: number;
  failed: number;
}

export type TimelineRow = Record<string, number>;

export async function startTrace(pid: number, seconds: number): Promise<number> {
  const res = await axios.post(`http://${HOST}/api/syscalls/start`, null, {
    params: { pid, seconds },
  });
  return res.data.id;
}

export async function stopTrace(id: number): Promise<void> {
  await axios.post(`http://${HOST}/api/syscalls/${id}/stop`);
}

export async function getTraceSummary(id: number): Promise<TraceSummary> {
  const res = await axios.get(`http://${HOST}/api/syscalls/${id}/summary`);
  return res.data;
}

export async function getTraceTimeline(id: number): Promise<TimelineRow[]> {
  const res = await axios.get(`http://${HOST}/api/syscalls/${id}/timeline`, {
    params: { bucket: 1 },
  });
  return res.data;
}

export async function getTraceFailures(id: number): Promise<TraceFailures> {
  const res = await axios.get(`http://${HOST}/api/syscalls/${id}/failures`);
  return res.data;
}

export async function getTraceFiles(id: number): Promise<TraceFile[]> {
  const res = await axios.get(`http://${HOST}/api/syscalls/${id}/files`);
  return res.data;
}