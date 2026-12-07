# Demo script

Three experiments, each with its negative control, run from the dashboard. It
takes about 10 minutes. Expected results and timings are for the default 1 s
sampling interval.

Commands are from the repo root. `&` starts a program in the background and its
pid is printed. KernelScope never signals the programs it watches, so you stop
them yourself at the end of each part.

## 0. Before the demo

```bash
bash experiments/build.sh                       # builds experiments/bin/
cat /proc/sys/kernel/yama/ptrace_scope          # 0 or "No such file" is fine; 1 needs docs/ptrace.md
pgrep -a strace                                 # should print nothing
```

Terminal 1, backend:

```bash
cd backend && source .venv/bin/activate && uvicorn app.main:app
```

Terminal 2, dashboard:

```bash
cd frontend && npm run dev                      # open http://localhost:5173
```

Terminal 3 runs the experiments. (With Docker, see "Docker variant" at the end.)

Optional dry run: `cd backend && pytest -m e2e -v` runs this whole script
automatically in about 80 s and should show 17 passed.

## 1. CPU spike: `cpu_hog`

```bash
./experiments/bin/cpu_hog &
```

1. Type `cpu_hog` in the search box and click its row, then open **Investigation**.
2. Tick **Trace system calls** and click **Start investigation**.
3. After about 8 to 10 s:
   - The CPU panel sits near 100 % and is shaded "cpu spike (confirmed)".
   - Finding: **CPU spike**, `confirmed`. It shows MEDIUM at first and HIGH once
     the spike passes 10 s.
   - Explanation: *CPU-bound computation in user space: CPU is high but only 0
     system calls per second* (rule `cpu_user_space`). The syscall panel stays flat.
4. Talking points:
   - This is a measured fact, so it is `confirmed`.
   - The pid in the status line matches the one the shell printed.
   - Nothing else was flagged.
5. Click **Download report (.md)** and open it. It has Summary, Process facts,
   Findings (with evidence and severity), Suggested steps and Limitations.
6. Click **Stop**, then `kill %1`.

## 2. Memory growth: `memory_growth`, with `memory_steady` as the control

```bash
./experiments/bin/memory_growth 10 400 &        # +10 MB per second, stops at 400 MB
```

1. Select `memory_growth`, open **Investigation**, tick **Trace system calls**,
   and click **Start investigation**.
2. After about 10 to 12 s:
   - The RSS panel climbs in a straight line and is shaded "memory growth (suspected)".
   - Finding: **Memory growth**, `suspected` (dashed tag), with a summary like
     *Resident memory grew 95 MB ... Growth pattern only, not a confirmed leak.*
     Severity starts at INFO or LOW (suspected findings lose a point) and reaches
     MEDIUM once growth passes 200 MB.
   - Explanation: *Possible memory growth issue: repeated memory-mapping activity
     coincides with increasing resident memory. Further investigation is
     recommended.* (rule `memory_mapping_growth`).
   - **Evidence numbers** gives the slope in MB/s, start and end RSS, and the
     correlated `mmap`/`brk` counts. The orange line in the syscall panel shows
     those calls.
3. Talking point: one signal never proves a leak, so this stays `suspected` even
   with the correlation. The suggested steps say how to confirm it (valgrind,
   pmap a minute apart).
4. **Stop**, then `kill %1`.
5. Control:

   ```bash
   ./experiments/bin/memory_steady &            # allocates 100 MB once, then idles
   ```

   Investigate it the same way for about 20 s. RSS stays flat at about 100 MB and
   the result is **no findings**. A large process is not a growing one. **Stop**,
   then `kill %1`.

## 3. Deadlock: `deadlock` with and without ownership data, `deadlock_free` as the control

### 3a. With the lock log: confirmed

```bash
rm -f /tmp/dl.log
KS_LOCKLOG=/tmp/dl.log ./experiments/bin/deadlock &
```

1. Select `deadlock`, open **Investigation**, type `/tmp/dl.log` in the lock log
   box (leave tracing off), and click **Start investigation**.
2. After about 3 to 4 s:
   - Finding: **Deadlock**, `confirmed`, CRITICAL.
   - Evidence lines: *thread X waits for lock B held by thread Y* and *thread Y
     waits for lock A held by thread X*.
   - The wait-for graph shows the cycle in red.
   - The blocked-threads panel steps up, CPU stays at 0.
3. Talking point: confirmed needs both lock ownership (the log) and `/proc`
   showing the threads stuck in futex waits.
4. Optional: in the **Threads** tab, **Capture stack traces** (needs gdb) shows both
   threads inside `pthread_mutex_lock`.
5. **Stop**, then `kill %1`.

### 3b. Same program, no lock log: only suspected

```bash
./experiments/bin/deadlock &
```

Investigate it with the lock log box empty. After about 12 s (the threshold is
10 s blocked):

- Finding: **Deadlock**, `suspected`, HIGH.
- Evidence: threads blocked in futex waits for 10+ s with no CPU progress, and no
  lock ownership data, so no wait-for graph.

Talking point: the same program with less evidence gives lower confidence.
Waiting alone does not prove a deadlock. **Stop**, then `kill %1`.

### 3c. Control: `deadlock_free`

```bash
rm -f /tmp/dlf.log
KS_LOCKLOG=/tmp/dlf.log ./experiments/bin/deadlock_free &
```

Investigate it with `/tmp/dlf.log` as the lock log. The program takes both locks
in the same order, prints `finished` after about 10 s and exits. The status line
turns **finished** and there are **no findings**, even with ownership data.

Optional extra control: `./experiments/bin/threads_busy &` (4 threads, consistent
lock order, runs forever). Investigate it for 15 s: no findings. Stop it with
`kill %1`.

## 4. Wrap-up (1 minute)

- `docs/overhead.md`: sampling costs about 0.5 % CPU at 1 s and strace is the
  expensive part, which is why tracing is opt-in and 1 s is the default.
- `docs/limitations.md`: ptrace rules, lock ownership only from instrumented
  programs, and sampling gaps.
- Every finding carries evidence numbers, a confidence, a severity with its
  reason, and suggested next steps. The engine is rule-based, not AI.

## Docker variant

```bash
docker compose up --build -d                    # dashboard on http://localhost:5173
docker compose exec -d backend cpu_hog          # part 1
docker compose exec -d backend memory_growth 10 400
docker compose exec -d backend memory_steady
docker compose exec -d -e KS_LOCKLOG=/tmp/dl.log backend deadlock
docker compose exec -d backend deadlock
docker compose exec -d -e KS_LOCKLOG=/tmp/dlf.log backend deadlock_free
```

Find each one by name in the dashboard. Lock log paths are inside the container,
which is where the backend reads them. Stop the programs with:

```bash
docker compose exec backend pkill -f -e 'cpu_hog|memory_growth|memory_steady|deadlock|threads_busy'
```

## If something goes wrong

| Symptom | Cause and fix |
| --- | --- |
| Note: `syscall tracing unavailable: ... Operation not permitted` | ptrace is blocked (`ptrace_scope` = 1, or another user's process). Use Docker, or see `docs/ptrace.md`. Everything except the syscall panel and its explanations still works. |
| Note: `a trace is already running` | A trace from the System calls tab or another investigation is still running. Stop it and start again. |
| Deadlock stays `suspected` although a log path was given | The program was started without `KS_LOCKLOG`, or with a different path. Check with `cat /tmp/dl.log`. |
| "cannot reach backend" in the process list | The backend is not running on port 8000. |
| No finding yet after 5 s | Normal: CPU and memory detectors need 8 to 10 samples. |
| An old program is still running | `pkill -f -e 'cpu_hog\|memory_growth\|memory_steady\|deadlock\|threads_busy'` |
