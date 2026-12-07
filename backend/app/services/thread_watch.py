import threading

from app.analyzers.blocked import blocked_report
from app.analyzers.deadlocks import LockTracker, analyze
from app.collectors.process import ProcessNotFound
from app.collectors.threads import ThreadCollector
from app.services.clock import now
from app.services.sampler import DEFAULT_INTERVAL

MAX_SNAPSHOTS = 900
MAX_WATCHES = 3

watches = {}
_next_id = 1
_lock = threading.Lock()


class TooMany(Exception):
    pass


class ThreadWatch:
    def __init__(self, pid, interval=DEFAULT_INTERVAL, lock_log=None):
        self.pid = pid
        self.interval = interval
        self.collector = ThreadCollector()
        self.tracker = LockTracker(lock_log)
        self.history = []
        self.analysis = None
        self.blocked = None
        self.running = False
        self.error = None
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None

    def tick(self):
        data = self.collector.read(self.pid)
        self.tracker.update()
        rows = data["threads"]
        snap = {"ts": now(), "threads": rows}
        analysis = analyze(self.tracker, rows)
        blocked = blocked_report(rows)
        with self.lock:
            self.history.append(snap)
            del self.history[:-MAX_SNAPSHOTS]
            self.analysis = analysis
            self.blocked = blocked

    def start(self):
        self.tick()  # fails early if the process is gone or not readable
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        try:
            while not self.stop_event.wait(self.interval):
                self.tick()
        except ProcessNotFound:
            self.error = "process exited"
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            self.running = False

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)
        self.running = False

    def latest(self):
        with self.lock:
            return self.history[-1] if self.history else None

    def snapshots(self, since=0.0):
        with self.lock:
            return [s for s in self.history if s["ts"] > since]


def start_watch(pid, interval=DEFAULT_INTERVAL, lock_log=None):
    global _next_id
    with _lock:
        if sum(1 for w in watches.values() if w.running) >= MAX_WATCHES:
            raise TooMany("too many active thread watches")
        w = ThreadWatch(pid, interval, lock_log)
        w.start()
        wid = _next_id
        _next_id += 1
        watches[wid] = w
        return wid, w


def get_watch(wid):
    return watches.get(wid)


def stop_all():
    for w in list(watches.values()):
        w.stop()


def worker_futex_blocked(snap, min_blocked=0.0):
    return any(
        t["wait_kind"] == "futex" and not t["is_main"] and t["blocked_for"] >= min_blocked
        for t in snap["threads"]
    )


def first_blocked_ts(history, min_blocked=2.0):
    for snap in history:
        if worker_futex_blocked(snap, min_blocked):
            return snap["ts"]
    return None


def nearest(history, ts):
    return min(history, key=lambda s: abs(s["ts"] - ts))


def label(t):
    if t is None:
        return "absent"
    if t["wait_kind"] in ("none", "other"):
        return t["state_label"]
    return f'{t["state_label"]} ({t["wait_kind"]})'


def compare(history, before=None, after=None):
    # default: the last moment before any worker blocked, versus now
    if not history:
        return None
    after_snap = history[-1] if after is None else nearest(history, after)
    if before is None:
        fb = first_blocked_ts(history)
        if fb is None:
            before_snap = history[0]
        else:
            calm = [s for s in history if s["ts"] < fb and not worker_futex_blocked(s)]
            before_snap = calm[-1] if calm else history[0]
    else:
        before_snap = nearest(history, before)

    old = {t["tid"]: t for t in before_snap["threads"]}
    new = {t["tid"]: t for t in after_snap["threads"]}
    changes = []
    for tid in sorted(set(old) | set(new)):
        x, y = label(old.get(tid)), label(new.get(tid))
        if x != y:
            changes.append({"tid": tid, "before": x, "after": y})
    return {
        "before_ts": before_snap["ts"], "after_ts": after_snap["ts"],
        "before": before_snap["threads"], "after": after_snap["threads"],
        "changes": changes,
        "already_blocked": worker_futex_blocked(before_snap),
    }