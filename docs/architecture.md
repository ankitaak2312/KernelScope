# Architecture

KernelScope investigates one running Linux process. It reads what the kernel
already exposes (`/proc`, `pmap`, `strace`), stores timestamped samples in
SQLite, and runs fixed rules over them to produce findings with evidence. It
never kills, signals or changes the process it watches.

## Data flow

```
                 target process (read-only: never signalled or modified)
   │/proc/PID/stat     │/proc/PID/status      │/proc/PID/task/TID/   │strace -f -ttt -T -p PID  │lock log
   │/status /cmdline   │/proc/PID/maps        │ stat comm wchan      │(only when tracing is on) │(KS_LOCKLOG,
   ▼                   ▼                      │ syscall              ▼                          ▼ optional)
┌──────────────┐ ┌──────────────┐ ┌───────────▼────────────────┐ ┌─────────────────────────────────┐
│ Process      │ │ Memory       │ │ Concurrency                │ │ Syscall                         │
│ Collector    │ │ Collector    │ │ ThreadCollector+LockTracker│ │ StraceRunner → StraceParser     │
│ cpu %, state │ │ Vm*, mappings│ │ per-thread state, waits,   │ │ → per-interval summary          │
│ threads, rss │ │              │ │ deadlock verdict           │ │ (counts, mmap/brk, failures)    │
└──────┬───────┘ └──────┬───────┘ └─────────────┬──────────────┘ └────────────────┬────────────────┘
       └────────────────┴──── Collector.collect(pid) -> [Sample] ─────────────────┘
                                         │  every Sample stamped by services/clock.now()
                                         ▼
                 services/sampler.py: one thread per investigation, every interval (default 1 s)
                                         │
                                         ▼
                 SQLite kernelscope.db: investigations(id, pid, started_at, ended_at)
                                        samples(investigation_id, ts, source, data_json)
                                         │
                                         ▼
                 analyzers/investigate.py
                   1. detectors   anomalies.py (CPU spike, memory growth, repeated failures)
                                  deadlocks.py (wait-for graph verdict recorded by the collector)
                   2. correlate   correlation.py (one explanation per finding, citing evidence)
                   3. score       severity.py (severity + suggested next steps)
                                         │
                                         ▼
                 api/investigations.py   /analysis  /findings  /timeline  /report (Markdown, JSON)
                                         │  HTTP, polled every 2 s
                                         ▼
                 frontend  pages/Investigation.tsx
                           CombinedTimeline (CPU, RSS, syscall rate, blocked threads on one time axis)
                           FindingsList (sorted by severity)   ReportButton (download)
```

Three design rules hold everywhere:

1. **One clock.** Every timestamp comes from `services/clock.now()`, so samples from
   different collectors line up and can be correlated by time window.
2. **Collectors are independent.** Each one implements `Collector.collect(pid)` and
   returns `Sample` objects with a `source` name. A new collector is added in
   `services/investigation.py` without touching the analyzers or the frontend.
3. **Confirmed is separate from suspected.** A finding is `confirmed` only when it is
   a measured fact (CPU stayed above 70 %, a call failed N times, a lock cycle exists
   in ownership data). Patterns that need follow-up (memory growth, blocked threads
   without ownership data) are `suspected`. Severity scoring never changes confidence.

## How each OS concept maps to a module

| OS concept | Where the kernel exposes it | Module |
| --- | --- | --- |
| Process identity and state (R, S, D, Z...) | `/proc/PID/stat`, `/proc/PID/status` | `collectors/process.py` |
| CPU time and CPU % | `utime + stime` in `/proc/PID/stat`, in clock ticks; the change between two samples gives the percentage | `collectors/process.py`, `collectors/threads.py` |
| Process tree | `PPID` in `/proc/PID/stat` | `api/processes.py` (`/api/processes/tree`) |
| Virtual vs resident memory | `VmSize`, `VmRSS`, `RssAnon`, `RssFile` in `/proc/PID/status` | `collectors/memory.py` |
| Address-space layout | `/proc/PID/maps` (heap, stack, shared libraries, anonymous, file-mapped) | `collectors/memory.py` |
| Cross-check of memory totals | `pmap -x PID` | `collectors/memory.py` (`run_pmap`) |
| Zombie processes | `State: Z` in `/proc/PID/status` (exited, not yet reaped) | `collectors/memory.py` treats it as exited |
| System calls, errno, durations | `ptrace` through `strace -f -ttt -T` | `collectors/syscalls.py`, `collectors/strace_parser.py` |
| Syscall categories (file I/O, network, memory...) | the syscall name | `services/syscall_categories.py`, `services/syscall_stats.py` |
| Heap growth through the kernel | `brk`, `mmap`, `mremap` calls | `analyzers/correlation.py` (`memory_mapping_growth`) |
| Threads | `/proc/PID/task/TID/` | `collectors/threads.py` |
| Why a thread sleeps | `/proc/PID/task/TID/wchan` and `/syscall` (futex is syscall 202 on x86_64) | `collectors/threads.py` (`classify_wait`) |
| Mutex waits | futex waits with no CPU progress over time | `analyzers/blocked.py` |
| Lock ownership | not exposed by the kernel; comes from the instrumented experiments (`experiments/lockwrap.h` writes `KS_LOCKLOG`) | `analyzers/deadlocks.py` (`LockTracker`) |
| Deadlock (circular wait) | a cycle in the wait-for graph: thread → lock it waits for → thread holding it | `analyzers/deadlocks.py` (networkx `simple_cycles`) |
| Stack traces | `gdb -p PID -batch -ex 'thread apply all bt'` (pauses the target, on request only) | `services/stacks.py` |
| ptrace permission | `/proc/sys/kernel/yama/ptrace_scope`, process ownership, `CAP_SYS_PTRACE` | `collectors/syscalls.py` (`TracePermissionError`), `docs/ptrace.md` |

## Backend layout

```
backend/app/
  main.py               FastAPI app, CORS, routers, start-up and shutdown
  services/clock.py     now(): the single timestamp source
  models/               Sample (one reading) and Finding (type, confidence, evidence...)
  collectors/           one module per data source, all behind Collector
  services/
    sampler.py          the sampling thread; DEFAULT_INTERVAL (see docs/overhead.md)
    registry.py         running investigations
    investigation.py    which collectors an investigation uses
    history.py          loads stored samples back as time series
    timeline.py         buckets every source onto one time axis
    report.py           Markdown report
    syscall_session.py  one strace at a time, parsed in a background thread
    thread_watch.py     the Threads tab's lighter, in-memory watch
    stacks.py           optional gdb stack traces
  analyzers/            detectors, correlation and severity (rule-based, no AI)
  api/                  HTTP and WebSocket routes
  database/db.py        SQLAlchemy models for SQLite
```

## Frontend layout

```
frontend/src/
  services/api.ts       typed client for every route
  pages/Explorer.tsx    process list and the tabs for the selected process
  pages/MemoryTab.tsx, SyscallTab.tsx, ConcurrencyTab.tsx, Investigation.tsx
  charts/               ECharts components (CombinedTimeline, MemoryChart, WaitForGraph...)
  components/           tables, badges, FindingsList, ReportButton...
```

## Tests

| Layer | Where | What it proves |
| --- | --- | --- |
| Parsers | `tests/test_process.py`, `test_memory.py`, `test_strace_parser.py`, `test_threads.py` | `/proc`, pmap and strace text is parsed correctly, including odd names and unfinished/resumed lines (fixtures in `tests/fixtures/`) |
| Detectors and rules | `test_growth.py`, `test_detectors.py`, `test_deadlocks.py`, `test_correlation.py`, `test_severity.py` | synthetic series and graphs: only the true pattern is flagged |
| API and engine | `test_syscall_api.py`, `test_threads_api.py`, `test_investigation_analysis.py` | routes, errors, permission paths, and findings built from stored samples |
| End to end | `tests/e2e/test_experiments.py` (`pytest -m e2e`) | real experiment programs produce the expected findings, and the negative controls produce none |
