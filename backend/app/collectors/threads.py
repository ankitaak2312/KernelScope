import os

from app.collectors.base import Collector
from app.collectors.process import (
    CLK_TCK, STATES, AccessDenied, ProcessNotFound, parse_stat,
)
from app.models.sample import Sample
from app.services.clock import now

FUTEX_NR = 202  # futex on x86_64


def read_small(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
        return ""


def classify_wait(wchan, syscall_nr):
    # what kind of wait a sleeping thread is in
    w = wchan.lower()
    if w.startswith("futex") or syscall_nr == FUTEX_NR:
        return "futex"
    if any(k in w for k in ("poll", "select", "epoll")):
        return "poll"
    if any(k in w for k in ("sleep", "hrtimer", "nanosleep")):
        return "sleep"
    if "pipe" in w or "wait_event" in w:
        return "pipe"
    return "other"


def parse_syscall_nr(text):
    # /proc/TID/syscall starts with the number, or "running", or "-1"
    first = text.split()[0] if text.split() else ""
    try:
        n = int(first)
    except ValueError:
        return None
    return n if n >= 0 else None


def update_blocked(prev, key, ticks, t):
    # prev: (key, ticks, since) or None. The timer restarts when the wait
    # changes or the thread used cpu, so only a thread making no progress adds up.
    if prev and prev[0] == key and prev[1] == ticks:
        return (key, ticks, prev[2])
    return (key, ticks, t)


class ThreadCollector(Collector):
    source = "thread"

    def __init__(self):
        self._cpu = {}      # tid -> (ticks, time)
        self._blocked = {}  # tid -> (key, ticks, since)

    def read(self, pid):
        task_dir = f"/proc/{pid}/task"
        try:
            tids = [int(n) for n in os.listdir(task_dir)]
        except FileNotFoundError:
            raise ProcessNotFound(pid)
        except PermissionError:
            raise AccessDenied(pid)

        t = now()
        rows = []
        for tid in sorted(tids):
            base = f"{task_dir}/{tid}"
            try:
                with open(f"{base}/stat") as f:
                    stat = parse_stat(f.read())
            except (FileNotFoundError, ProcessLookupError):
                continue  # thread exited while reading
            except PermissionError:
                raise AccessDenied(pid)

            ticks = stat["utime"] + stat["stime"]
            prev = self._cpu.get(tid)
            cpu = 0.0
            if prev and t > prev[1]:
                cpu = (ticks - prev[0]) / CLK_TCK / (t - prev[1]) * 100
            self._cpu[tid] = (ticks, t)

            wchan = read_small(f"{base}/wchan")
            if wchan == "0":
                wchan = ""
            nr = parse_syscall_nr(read_small(f"{base}/syscall"))
            state = stat["state"]
            waiting = state in ("S", "D")
            kind = classify_wait(wchan, nr) if waiting else "none"

            blocked_for = 0.0
            if waiting:
                new = update_blocked(self._blocked.get(tid), (state, kind), ticks, t)
                self._blocked[tid] = new
                blocked_for = t - new[2]
            else:
                self._blocked.pop(tid, None)

            rows.append({
                "tid": tid,
                "name": stat["name"],
                "is_main": tid == pid,
                "state": state,
                "state_label": STATES.get(state, "other"),
                "wait_kind": kind,
                "wchan": wchan,
                "cpu_percent": round(cpu, 1),
                "ticks": ticks,
                "blocked_for": round(blocked_for, 1),
            })

        alive = {r["tid"] for r in rows}
        for d in (self._cpu, self._blocked):
            for gone in [k for k in d if k not in alive]:
                del d[gone]
        return {"pid": pid, "count": len(rows), "threads": rows}

    def collect(self, pid):
        return [Sample(pid=pid, source=self.source, data=self.read(pid))]