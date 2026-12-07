from app.analyzers.deadlocks import LockTracker, analyze
from app.collectors.base import Collector
from app.collectors.threads import ThreadCollector
from app.models.sample import Sample


class ConcurrencyCollector(Collector):
    # threads plus the deadlock verdict, recorded together on one clock
    source = "thread"

    def __init__(self, lock_log=None):
        self.threads = ThreadCollector()
        self.tracker = LockTracker(lock_log)

    def collect(self, pid):
        data = self.threads.read(pid)
        self.tracker.update()
        verdict = analyze(self.tracker, data["threads"])
        return [
            Sample(pid=pid, source="thread", data=data),
            Sample(pid=pid, source="deadlock", data=verdict),
        ]