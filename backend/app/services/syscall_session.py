import threading
import time

from app.collectors.strace_parser import StraceParser
from app.collectors.syscalls import StraceRunner

MAX_ITEMS = 200000
MAX_SECONDS = 300

runner_factory = StraceRunner  # tests replace this
sessions = {}
_next_id = 1
_lock = threading.Lock()


class Busy(Exception):
    pass


class SyscallSession:
    def __init__(self, pid, seconds):
        self.pid = pid
        self.seconds = min(seconds, MAX_SECONDS)
        self.runner = runner_factory()
        self.parser = StraceParser()
        self.calls = []
        self.dropped = 0
        self.running = False
        self.error = None
        self.started_at = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.thread = None

    def start(self):
        self.runner.start(pid=self.pid)
        self.running = True
        self.started_at = time.time()
        self.thread = threading.Thread(target=self._pump, daemon=True)
        self.thread.start()

    def _ingest(self, lines):
        with self.lock:
            for line in lines:
                item = self.parser.feed(line)
                if not item or item["kind"] != "call":
                    continue
                if len(self.calls) >= MAX_ITEMS:
                    self.dropped += 1
                else:
                    self.calls.append(item)

    def _pump(self):
        deadline = time.time() + self.seconds
        try:
            while not self.stop_event.is_set():
                self._ingest(self.runner.read_new())
                if not self.runner.alive() or time.time() > deadline:
                    break
                self.stop_event.wait(0.2)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            try:
                self.runner.stop()
                self._ingest(self.runner.read_new())
            except Exception as e:
                self.error = self.error or f"{type(e).__name__}: {e}"
            self.runner.cleanup()
            self.running = False

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=10)

    def snapshot(self):
        with self.lock:
            return list(self.calls)
            
    def calls_from(self, index):
        with self.lock:
            return self.calls[index:]

    def drain(self):
        # hands over the calls parsed so far and forgets them. Investigations
        # store only per-interval summaries, so keeping every raw call would
        # just grow memory and hit MAX_ITEMS on a busy target.
        with self.lock:
            out, self.calls = self.calls, []
            return out

def start_session(pid, seconds=30.0):
    global _next_id
    with _lock:
        if any(s.running for s in sessions.values()):
            raise Busy("a trace is already running")
        s = SyscallSession(pid, seconds)
        s.start()  # may raise a trace error, nothing is stored then
        sid = _next_id
        _next_id += 1
        sessions[sid] = s
        return sid, s


def get_session(sid):
    return sessions.get(sid)


def forget(sid):
    sessions.pop(sid, None)


def stop_all():
    for s in list(sessions.values()):
        s.stop()