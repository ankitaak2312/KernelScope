import axios from "axios";

export const HOST = "localhost:8000";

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
  const res = await axios.get(`http://${HOST}/api/investigations/${id}/memory/findings`);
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

export interface ThreadRow {
  tid: number;
  name: string;
  is_main: boolean;
  state: string;
  state_label: string;
  wait_kind: string;
  wchan: string;
  cpu_percent: number;
  ticks: number;
  blocked_for: number;
}

export interface BlockedReport {
  status: string;
  threshold_s: number;
  threads: { tid: number; name: string; is_main: boolean; blocked_for: number; wchan: string }[];
  note: string;
}

export interface ThreadsNow {
  pid: number;
  running: boolean;
  error: string | null;
  ts: number | null;
  count: number;
  threads: ThreadRow[];
  blocked: BlockedReport | null;
}

export interface GraphNode {
  id: string;
  kind: string;
  label: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  kind: string;
  in_cycle: boolean;
}

export interface DeadlockResult {
  status: string;
  ownership_available: boolean;
  cycles: (string | number)[][];
  graph: { nodes: GraphNode[]; edges: GraphEdge[] };
  evidence: string[];
  note: string;
}

export interface HistSnap {
  ts: number;
  threads: { tid: number; state: string; wait_kind: string; cpu_percent: number; blocked_for: number }[];
}

export interface CompareResult {
  before_ts: number;
  after_ts: number;
  before: ThreadRow[];
  after: ThreadRow[];
  changes: { tid: number; before: string; after: string }[];
  already_blocked: boolean;
}

export interface StackThread {
  num: number;
  tid: number | null;
  frames: string[];
}

export interface StacksResult {
  supported: boolean;
  reason: string | null;
  threads: StackThread[];
}

export async function startThreadWatch(pid: number, lockLog?: string): Promise<number> {
  const res = await axios.post(`http://${HOST}/api/threads/start`, null, {
    params: { pid, lock_log: lockLog || undefined },
  });
  return res.data.id;
}

export async function stopThreadWatch(id: number): Promise<void> {
  await axios.post(`http://${HOST}/api/threads/${id}/stop`);
}

export async function getThreads(id: number): Promise<ThreadsNow> {
  const res = await axios.get(`http://${HOST}/api/threads/${id}/threads`);
  return res.data;
}

export async function getThreadHistory(id: number, since: number): Promise<HistSnap[]> {
  const res = await axios.get(`http://${HOST}/api/threads/${id}/history`, {
    params: { since },
  });
  return res.data;
}

export async function getDeadlock(id: number): Promise<DeadlockResult> {
  const res = await axios.get(`http://${HOST}/api/threads/${id}/deadlock`);
  return res.data;
}

export async function getCompare(id: number): Promise<CompareResult> {
  const res = await axios.get(`http://${HOST}/api/threads/${id}/compare`);
  return res.data;
}

export async function getStacks(pid: number): Promise<StacksResult> {
  const res = await axios.post(`http://${HOST}/api/processes/${pid}/stacks`);
  return res.data;
}

// ---- investigation engine (stage 5) ----

export interface EngineFinding {
  type: string; // cpu_spike, memory_growth, repeated_failures, deadlock
  confidence: string; // confirmed or suspected
  start_ts: number;
  end_ts: number;
  summary: string;
  evidence: Record<string, unknown>;
  severity: string; // info, low, medium, high, critical
  severity_reason: string;
  suggestions: string[];
  rule: string;
  explanation: string;
}

export interface RunInfo {
  id: number;
  pid: number;
  started_at: number;
  ended_at: number | null;
  last_sample_at: number;
  duration_s: number;
  running: boolean;
  samples: Record<string, number>;
}

export interface Analysis {
  run: RunInfo;
  notes: string[];
  findings: EngineFinding[];
}

export interface InvPoint {
  t: number; // seconds since the investigation started
  cpu: number | null;
  rss_mb: number | null;
  syscalls_per_s: number;
  memory_calls_per_s: number;
  failed_per_s: number;
  blocked_threads: number;
  deadlock: string;
}

export interface FindingMark {
  type: string;
  severity: string;
  confidence: string;
  start: number;
  end: number;
}

export interface InvTimeline {
  bucket: number;
  has_syscalls: boolean;
  points: InvPoint[];
  findings: FindingMark[];
}

export interface InvOptions {
  syscalls: boolean;
  lockLog: string;
  interval: number | null; // null lets the backend pick its default
}

export async function startFullInvestigation(pid: number, opts: InvOptions): Promise<number> {
  const res = await axios.post(`http://${HOST}/api/investigations/start`, null, {
    params: {
      pid,
      full: true,
      syscalls: opts.syscalls,
      lock_log: opts.lockLog || undefined,
      interval: opts.interval ?? undefined,
    },
  });
  return res.data.id;
}

export async function getAnalysis(id: number): Promise<Analysis> {
  const res = await axios.get(`http://${HOST}/api/investigations/${id}/analysis`);
  return res.data;
}

export async function getInvTimeline(id: number): Promise<InvTimeline> {
  const res = await axios.get(`http://${HOST}/api/investigations/${id}/timeline`, {
    params: { bucket: 1 },
  });
  return res.data;
}

export async function getReport(id: number, format: "markdown" | "json"): Promise<string> {
  const res = await axios.get(`http://${HOST}/api/investigations/${id}/report`, {
    params: { format },
    responseType: "text",
    transformResponse: (d) => d, // keep the raw text, even for json
  });
  return res.data;
}