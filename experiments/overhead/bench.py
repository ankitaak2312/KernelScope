"""Measures what monitoring costs.

Part 1: strace slowdown on two loop workloads (no KernelScope involved).
Part 2: KernelScope overhead. Starts a private backend, then for each sampling
interval, with and without strace, investigates a target and measures:
  - backend CPU % and the strace child's CPU % during the investigation
  - backend resident memory (RSS) at the end of the window
  - sample rows written to SQLite per second
  - the target's slowdown against an unmonitored run of the same workload

Run from the repo root with the backend virtualenv active:
    python experiments/overhead/bench.py            (about 4 minutes)
    python experiments/overhead/bench.py --seconds 5 --intervals 1 2
It prints Markdown tables to paste into docs/overhead.md.
"""
import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
CLK_TCK = os.sysconf("SC_CLK_TCK")

# compute-only runs first: backend RSS only grows after heavy strace parsing
WORKERS = {
    "compute-only": (
        "import time\n"
        "n = 0\n"
        "end = time.time() + {d}\n"
        "while time.time() < end:\n"
        "    sum(range(1000))\n"
        "    n += 1\n"
        "print(n)\n"
    ),
    "syscall-heavy": (
        "import os, time\n"
        "n = 0\n"
        "end = time.time() + {d}\n"
        "while time.time() < end:\n"
        "    os.stat('/etc/hostname')\n"
        "    n += 1\n"
        "print(n)\n"
    ),
}

STRACE = ["strace", "-f", "-ttt", "-T", "-o", "/dev/null"]


# ---------- /proc helpers (our own parsing, same as the collectors) ----------

def stat_fields(pid):
    with open(f"/proc/{pid}/stat") as f:
        text = f.read()
    return text[text.rindex(")") + 2:].split()  # fields from state onwards


def cpu_ticks(pid):
    try:
        f = stat_fields(pid)
        return int(f[11]) + int(f[12])  # utime + stime
    except (FileNotFoundError, ProcessLookupError):
        return 0


def rss_mb(pid):
    with open(f"/proc/{pid}/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    return 0.0


def children(pid):
    out = []
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                if int(stat_fields(int(name))[1]) == pid:
                    out.append(int(name))
            except (FileNotFoundError, ProcessLookupError, IndexError, ValueError):
                pass
    return out


# ---------- part 1: strace on its own ----------

def loop_rate(prefix, code, seconds):
    out = subprocess.run(
        prefix + [sys.executable, "-c", code], capture_output=True, text=True,
    ).stdout.strip().splitlines()
    return int(out[-1]) / seconds


def strace_only(seconds):
    print("## Part 1: strace slowdown\n")
    print("| workload | without strace (loops/s) | with strace (loops/s) | slowdown |")
    print("| --- | --- | --- | --- |")
    for name, template in WORKERS.items():
        code = template.format(d=seconds)
        plain = loop_rate([], code, seconds)
        traced = loop_rate(STRACE, code, seconds)
        print(f"| {name} | {plain:,.0f} | {traced:,.0f} | {plain / traced:.1f}x |")
    print()


# ---------- part 2: KernelScope overhead ----------

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Backend:
    """A private backend on a free port with its own database in a temp dir."""

    def __init__(self):
        self.dir = tempfile.TemporaryDirectory(prefix="ks_bench_")
        self.port = free_port()
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", str(BACKEND),
             "--port", str(self.port), "--log-level", "warning"],
            cwd=self.dir.name, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.pid = self.proc.pid
        deadline = time.time() + 20
        while True:
            try:
                self.call("GET", "/api/health")
                return
            except OSError:
                if self.proc.poll() is not None or time.time() > deadline:
                    raise SystemExit("backend did not start; is backend/.venv active?")
                time.sleep(0.2)

    def call(self, method, path):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method)
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    def close(self):
        self.proc.send_signal(signal.SIGINT)  # graceful: stops samplers and strace
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.dir.cleanup()


def monitored_run(be, workload, seconds, interval=None, syscalls=False):
    """Runs the workload once, investigated if interval is given. Returns a dict."""
    code = WORKERS[workload].format(d=seconds)
    target = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    inv = None
    t0, b0 = time.time(), cpu_ticks(be.pid)
    if interval is not None:
        inv = be.call("POST", f"/api/investigations/start?pid={target.pid}&full=true"
                              f"&syscalls={str(syscalls).lower()}&interval={interval}")["id"]
    # measure just before the target finishes, while strace is still attached
    time.sleep(max(seconds - 0.3, 0.5))
    wall = time.time() - t0
    backend_cpu = (cpu_ticks(be.pid) - b0) / CLK_TCK / wall * 100
    strace_cpu = sum(cpu_ticks(c) for c in children(be.pid)) / CLK_TCK / wall * 100
    rss = rss_mb(be.pid)
    loops = int(target.communicate()[0].strip().splitlines()[-1])
    samples = 0
    if inv is not None:
        run = be.call("GET", f"/api/investigations/{inv}/analysis")["run"]
        # n samples per source span (n - 1) intervals
        samples = sum(run["samples"].values()) / (run["duration_s"] + interval)
        be.call("POST", f"/api/investigations/{inv}/stop")
    return {"rate": loops / seconds, "backend_cpu": backend_cpu, "strace_cpu": strace_cpu,
            "rss": rss, "samples_per_s": samples}


def kernelscope_overhead(seconds, intervals):
    be = Backend()
    try:
        time.sleep(2)  # let start-up settle
        t0, b0 = time.time(), cpu_ticks(be.pid)
        time.sleep(seconds)
        idle_cpu = (cpu_ticks(be.pid) - b0) / CLK_TCK / (time.time() - t0) * 100
        print("## Part 2: KernelScope overhead\n")
        print(f"Backend idle (no investigation, no dashboard open): "
              f"{idle_cpu:.1f} % CPU, {rss_mb(be.pid):.0f} MB RSS. "
              f"Window {seconds} s per run, {os.cpu_count()} CPUs.\n")
        print("| target | interval | strace | backend CPU % | strace CPU % | backend RSS MB "
              "| DB rows/s | target loops/s | target slowdown |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for workload in WORKERS:
            base = monitored_run(be, workload, seconds)
            print(f"| {workload} | not monitored | - | - | - | - | - "
                  f"| {base['rate']:,.0f} | 1.0x |")
            for syscalls in (False, True):
                for iv in intervals:
                    r = monitored_run(be, workload, seconds, iv, syscalls)
                    print(f"| {workload} | {iv} s | {'on' if syscalls else 'off'} "
                          f"| {r['backend_cpu']:.1f} | {r['strace_cpu']:.1f} | {r['rss']:.0f} "
                          f"| {r['samples_per_s']:.1f} | {r['rate']:,.0f} "
                          f"| {base['rate'] / r['rate']:.2f}x |", flush=True)
        print()
    finally:
        be.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seconds", type=float, default=10, help="window per run (default 10)")
    ap.add_argument("--intervals", type=float, nargs="+", default=[0.5, 1, 2])
    ap.add_argument("--skip-part1", action="store_true", help="only measure KernelScope")
    args = ap.parse_args()
    try:
        import uvicorn  # noqa: F401  (the backend runs under this interpreter)
    except ImportError:
        raise SystemExit("activate backend/.venv first (uvicorn not found)")
    if not args.skip_part1:
        strace_only(int(args.seconds) if args.seconds >= 1 else 1)
    kernelscope_overhead(args.seconds, args.intervals)


if __name__ == "__main__":
    main()
