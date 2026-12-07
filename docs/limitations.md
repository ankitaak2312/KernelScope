# Limitations

KernelScope reports what fixed rules see in sampled data. This page lists where
that view is incomplete, so the findings are not read as more than they are.

## ptrace restrictions (system-call tracing and stack traces)

- **strace and gdb need ptrace permission.** Without root you can trace only your
  own processes. Other users' processes are denied, and the investigation records
  the note `syscall tracing unavailable: ...` and carries on without syscall data.
- **Yama `ptrace_scope`.** On many Ubuntu installs
  `/proc/sys/kernel/yama/ptrace_scope` is `1`, which allows tracing only your own
  child processes. The API attaches with `strace -p`, and the target is not
  strace's child, so attaching fails even for your own processes. Options: run in
  Docker (compose adds `SYS_PTRACE`), or lower it for a session with
  `sudo sysctl -w kernel.yama.ptrace_scope=0` and set it back to `1` afterwards.
  WSL2 has no Yama file, so only the ownership rule applies there. See `docs/ptrace.md`.
- **Attach only, through the API.** `StraceRunner` can also launch a command under
  strace, but no route offers that yet.
- **One trace at a time, 300 s at most.** A second trace gets "a trace is already
  running" (an investigation records it as a note). Tracing stops after 300 s, and
  the rest of the investigation keeps sampling.
- **strace slows the target.** The slowdown depends on its syscall rate: about 1x
  for pure computation, 45x to 70x for a syscall-heavy loop (`docs/overhead.md`).
  Tracing is off by default for this reason, and syscall rates measured under
  strace are lower than the program's untraced rate.
- **gdb pauses the target** while it collects stacks, so stacks are taken only on
  request. Without gdb or without permission the route answers `unsupported`.
- **Missing strace** gives a note and no syscall data. It does not stop the
  investigation.

## Lock-ownership availability (deadlocks)

- **The kernel does not say who holds a mutex.** `/proc` shows only that a thread
  waits in a futex. Ownership comes from the instrumentation in the experiment
  programs (`experiments/lockwrap.h`, enabled with `KS_LOCKLOG=/tmp/...`). Other
  programs give no ownership data.
- **Without ownership data a deadlock is only ever suspected:** two or more worker
  threads in futex waits for 10 s or more with no CPU progress. A long legitimate
  wait (a worker pool idling on a condition variable, a lock held through slow I/O)
  can match this pattern too. That is why it stays suspected.
- **Confirmed** needs a cycle in the lock log and `/proc` showing every thread in
  the cycle blocked in a futex for 2 s or more.
- **The lock log path must be under `/tmp`** (the API refuses other paths), and it
  must be the same file the program writes to.
- **Futex detection** uses `/proc/PID/task/TID/wchan` and falls back to syscall
  number 202, which is futex on x86_64 only. On other architectures, or kernels
  that hide `wchan`, futex waits can be missed.
- **The main thread is not judged** when worker threads exist, because it usually
  waits in `pthread_join`. A deadlock that involves the main thread only shows up
  with ownership data.
- Only mutex-style locks are modelled. Read-write locks, semaphores, condition
  variables and locks across processes are not.

## Sampling gaps

- **Samples, not a continuous record.** At the default 1 s interval, anything
  shorter than an interval can be missed. A CPU spike must last about 5 samples to
  be reported, and the first CPU or memory finding needs 8 to 10 samples.
- **CPU %** comes from the change in `utime + stime` between two samples, so the
  first sample of a process has no CPU value, and the resolution is one clock tick
  (usually 10 ms).
- **Memory growth is a pattern, never a confirmed leak.** A cache that is still
  filling, or a program that frees later, can look the same for a while. The
  detector needs at least 5 MB and 0.5 MB/s of growth, 95 % of samples not
  decreasing, and a rising floor. These thresholds (`docs/thresholds.md`) were
  set for the experiment programs, not tuned on a broad set of real applications.
- **Repeated-failure rules need syscall data.** A few known harmless failures
  (for example the dynamic loader probing `/etc/ld.so.preload`) are treated as
  routine and not reported.
- **When the process exits** (including as a zombie waiting to be reaped), sampling
  stops and the investigation ends with what it already recorded.
- **Wall-clock timestamps.** `clock.now()` uses `time.time()`, so an NTP step or a
  manual clock change during an investigation shifts the timeline.
- **Correlation is by time window**, not by cause. "RSS grew while mmap/brk calls
  happened" says they coincided, not that those calls caused the growth.

## Scope and deployment

- **Linux only**, one host, one process per investigation (its threads included,
  its child processes not).
- **No authentication.** The API can start strace on any process the backend's user
  may trace, so the backend binds to localhost, and Docker publishes it on
  127.0.0.1 only. Do not expose it to a network.
- **Docker sees its own container.** The backend can only inspect processes in its
  PID namespace, which is why the experiments run inside the backend container.
  Inside the container it runs as root with `SYS_PTRACE`, so that strace can attach
  whatever the host's Yama setting is. Outside Docker it never needs root.
- **The database grows without limit.** Samples are about 4 rows per second at 1 s
  with no retention policy. Delete `kernelscope.db` (or the Docker volume) to reset.
- **The dashboard polls** every 2 s rather than streaming, so it lags the backend by
  up to 2 s.
- **The diagnosis engine is rule-based.** It explains only the patterns its rules
  know (CPU spike, memory growth, repeated failures, deadlock). Anything else needs
  a human, starting from the timeline and the evidence numbers.
