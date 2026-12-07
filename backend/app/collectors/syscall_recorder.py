from app.collectors.base import Collector
from app.collectors.syscalls import TraceError
from app.models.sample import Sample
from app.services import syscall_session
from app.services.syscall_stats import aggregate_interval


class SyscallCollector(Collector):
    # records one summary per interval from a strace session
    source = "syscall"

    def __init__(self, seconds=300.0):
        self.seconds = seconds
        self.session = None
        self.index = 0
        self.started = False

    def collect(self, pid):
        out = []
        if not self.started:
            self.started = True
            try:
                _, self.session = syscall_session.start_session(pid, self.seconds)
            except (syscall_session.Busy, TraceError) as e:
                out.append(Sample(pid=pid, source="note",
                                  data={"text": f"syscall tracing unavailable: {e}"}))
        if self.session is None:
            return out
        new = self.session.calls_from(self.index)
        self.index += len(new)
        data = aggregate_interval(new)
        data["dropped"] = self.session.dropped
        data["tracing"] = self.session.running
        out.append(Sample(pid=pid, source="syscall", data=data))
        return out

    def close(self):
        if self.session is not None and self.session.running:
            self.session.stop()