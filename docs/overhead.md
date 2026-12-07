# Monitoring overhead

All Stage 5 numbers come from `experiments/overhead/bench.py`. They were measured
on a Linux 6.18 x86_64 cloud VM with 2 vCPUs and Python 3.13, running as root (so
strace could always attach), on 2026-12-07. To measure your own machine, run the
script and replace the tables:

```bash
source backend/.venv/bin/activate
python experiments/overhead/bench.py        # about 4 minutes, prints Markdown tables
```

## Stage 1 idle figure, compared

| When | Setup | Backend CPU | Backend RSS |
| --- | --- | --- | --- |
| Stage 1 | WSL laptop, `uvicorn --reload`, dashboard open, process list polling every 2 s | about 13 % | about 30 MB |
| Stage 5 | cloud VM, no `--reload`, no browser | 0.2 % | 81 MB |
| Stage 5 | same, Explorer open (process list every 2 s) | 0.6 % | 82 MB |
| Stage 5 | same, investigation running and the dashboard polling every 2 s | 1.0 % | 85 MB |

RSS grew from about 30 MB to about 82 MB because the backend now loads networkx,
the analyzers and the full API. The CPU figures come from different machines, so
they are not directly comparable. One likely contributor to the Stage 1 figure is
`--reload`: its file watcher polls when the code is on a WSL `/mnt/c` drive. To
check, run the backend without `--reload` and measure again on the same machine.

## strace on its own (Stage 3, measured again)

| workload | without strace (loops/s) | with strace (loops/s) | slowdown |
| --- | --- | --- | --- |
| compute-only | 73,648 | 73,000 | 1.0x |
| syscall-heavy | 1,064,360 | 15,151 | 70.3x |

strace stops the traced program at every system call entry and exit, so the
cost depends on the target's syscall rate, not on its CPU use.

## KernelScope overhead by sampling interval

Each row investigates a 10 s target run with the process, memory and thread
collectors, plus strace where marked. Backend idle: 0.2 % CPU, 82 MB RSS.

| target | interval | strace | backend CPU % | strace CPU % | backend RSS MB | DB rows/s | target loops/s | target slowdown |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| compute-only | not monitored | - | - | - | - | - | 91,923 | 1.0x |
| compute-only | 0.5 s | off | 0.9 | 0.0 | 83 | 7.9 | 83,240 | 1.10x |
| compute-only | 1 s | off | 0.5 | 0.0 | 84 | 4.0 | 83,906 | 1.10x |
| compute-only | 2 s | off | 0.3 | 0.0 | 84 | 2.0 | 80,864 | 1.14x |
| compute-only | 0.5 s | on | 0.8 | 0.0 | 84 | 9.6 | 79,635 | 1.15x |
| compute-only | 1 s | on | 0.5 | 0.1 | 84 | 4.9 | 80,340 | 1.14x |
| compute-only | 2 s | on | 0.4 | 0.0 | 84 | 2.4 | 78,418 | 1.17x |
| syscall-heavy | not monitored | - | - | - | - | - | 1,130,955 | 1.0x |
| syscall-heavy | 0.5 s | off | 0.7 | 0.0 | 84 | 7.9 | 1,152,714 | 0.98x |
| syscall-heavy | 1 s | off | 0.6 | 0.0 | 84 | 4.0 | 1,082,419 | 1.04x |
| syscall-heavy | 2 s | off | 0.4 | 0.0 | 84 | 2.0 | 1,048,405 | 1.08x |
| syscall-heavy | 0.5 s | on | 11.7 | 47.8 | 95 | 9.4 | 23,646 | 47.8x |
| syscall-heavy | 1 s | on | 10.8 | 48.0 | 101 | 4.8 | 23,488 | 48.2x |
| syscall-heavy | 2 s | on | 8.0 | 46.9 | 106 | 2.4 | 17,469 | 64.7x |

What the numbers say:

- **Sampling without strace is cheap at every interval.** The backend used
  0.3 to 0.9 % of one CPU, roughly in proportion to the sampling rate.
- **No measurable slowdown of the target without strace.** Across two full
  runs, compute-only ratios ranged from 0.91x to 1.17x. The unmonitored baseline
  itself moved between 77k and 92k loops/s between runs on this shared VM, so
  any real effect is smaller than this noise.
- **strace dominates when it is on, whatever the interval.** A compute-only
  target is unaffected. A syscall-heavy one ran 45x to 65x slower across runs.
  strace itself used about 48 % of a CPU, and the backend used another 8 to 12 %
  parsing its output.
- **Backend memory stays flat.** The first run found a leak: each traced,
  syscall-heavy investigation left about 100 MB behind (RSS 188, then 287, then
  388 MB). The finished strace session and every parsed call were kept for good.
  The fix drains parsed calls every interval (only per-interval summaries go to
  SQLite) and releases the session when the investigation stops. RSS now stays at
  95 to 106 MB. Draining also removes the 200,000-call cap that used to blind a
  long investigation of a busy target after about 9 s.
- **Database growth** is about 4 rows/s at 1 s (5 with strace), which is about
  14,000 rows per hour of investigation.

## Default sampling interval: 1 s

Cost does not decide the interval, since every tested interval stays under 1 %
CPU and strace's cost does not depend on it. What changes with the interval is how
quickly the detectors can speak. They count samples, so these follow from the
thresholds in `app/analyzers/anomalies.py`:

| interval | first possible CPU-spike finding (8 samples) | first possible memory-growth finding (10 samples) | shortest CPU spike reported (5 samples in a row) | memory-growth window (30 samples) |
| --- | --- | --- | --- | --- |
| 0.5 s | about 4 s | about 5 s | about 2.5 s | 15 s |
| 1 s | about 8 s | about 10 s | about 5 s | 30 s |
| 2 s | about 16 s | about 20 s | about 10 s | 60 s |

Deadlock detection does not change with the interval, because its limits are in
seconds (2 s blocked for confirmed, 10 s for suspected).

Decision: **1 s** (`DEFAULT_INTERVAL` in `backend/app/services/sampler.py`, used
by the investigation and thread-watch APIs).

- 2 s halves an already tiny cost, but doubles the time to the first finding and
  misses CPU spikes shorter than about 10 s.
- 0.5 s gains a few seconds, doubles the database rows, and shrinks the memory
  window to 15 s. The memory thresholds in `docs/thresholds.md` were tuned on a
  30 s window, so a short burst in a normal app would be more likely to be flagged.
- 1 s is where the thresholds were tuned, gives a first finding within about 10 s,
  and costs about 0.5 % CPU.

The dashboard still offers 0.5 s and 2 s per investigation.
