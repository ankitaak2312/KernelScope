import os
import pwd
import threading

from app.collectors.base import Collector
from app.models.sample import Sample
from app.services.clock import now

CLK_TCK = os.sysconf("SC_CLK_TCK")
PAGE_SIZE = os.sysconf("SC_PAGE_SIZE")

STATES = {
    "R": "running", "S": "sleeping", "D": "disk sleep", "Z": "zombie",
    "T": "stopped", "t": "tracing stop", "I": "idle", "X": "dead",
}


class ProcessNotFound(Exception):
    pass


class AccessDenied(Exception):
    pass


def _mem_total():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemTotal"):
                return int(line.split()[1]) * 1024
    return 1


MEM_TOTAL = _mem_total()


def parse_stat(text):
    # name is between the first ( and the last )
    start = text.index("(")
    end = text.rindex(")")
    rest = text[end + 2:].split()
    return {
        "pid": int(text[:start]),
        "name": text[start + 1:end],
        "state": rest[0],
        "ppid": int(rest[1]),
        "utime": int(rest[11]),
        "stime": int(rest[12]),
        "threads": int(rest[17]),
        "vsize": int(rest[20]),
        "rss_pages": int(rest[21]),
    }


def parse_status(text):
    out = {}
    for line in text.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k] = v.strip()
    return out


def pids():
    return [int(n) for n in os.listdir("/proc") if n.isdigit()]


def read_io(pid):
    try:
        with open(f"/proc/{pid}/io") as f:
            return {k: int(v) for k, v in (line.split(":") for line in f)}
    except PermissionError:
        raise AccessDenied(pid)
    except (FileNotFoundError, ProcessLookupError):
        raise ProcessNotFound(pid)


class ProcessCollector(Collector):
    source = "process"

    def __init__(self):
        self._prev = {}
        self._lock = threading.Lock()

    def _cpu(self, pid, ticks):
        t = now()
        with self._lock:
            prev = self._prev.get(pid)
            self._prev[pid] = (ticks, t)
        if prev and t > prev[1]:
            return (ticks - prev[0]) / CLK_TCK / (t - prev[1]) * 100
        return 0.0

    def read(self, pid):
        try:
            with open(f"/proc/{pid}/stat") as f:
                stat = parse_stat(f.read())
            with open(f"/proc/{pid}/status") as f:
                status = parse_status(f.read())
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode(errors="replace").strip()
        except (FileNotFoundError, ProcessLookupError):
            raise ProcessNotFound(pid)
        except PermissionError:
            raise AccessDenied(pid)

        uid = int(status.get("Uid", "0").split()[0])
        try:
            owner = pwd.getpwuid(uid).pw_name
        except KeyError:
            owner = str(uid)

        rss = stat["rss_pages"] * PAGE_SIZE
        cpu = self._cpu(pid, stat["utime"] + stat["stime"])
        return {
            "pid": pid,
            "ppid": stat["ppid"],
            "name": stat["name"],
            "owner": owner,
            "state": stat["state"],
            "state_label": STATES.get(stat["state"], "other"),
            "threads": stat["threads"],
            "rss": rss,
            "vsz": stat["vsize"],
            "cpu_percent": round(cpu, 1),
            "mem_percent": round(rss / MEM_TOTAL * 100, 2),
            "cmdline": cmd,
        }

    def list_all(self):
        rows = []
        live = pids()
        for pid in live:
            try:
                rows.append(self.read(pid))
            except (ProcessNotFound, AccessDenied):
                continue
        # drop cpu history of dead processes
        with self._lock:
            self._prev = {p: v for p, v in self._prev.items() if p in set(live)}
        return rows

    def collect(self, pid):
        return [Sample(pid=pid, source=self.source, data=self.read(pid))]