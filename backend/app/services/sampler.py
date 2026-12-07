import json
import threading

from app.collectors.memory import MemoryCollector
from app.collectors.process import AccessDenied, ProcessCollector, ProcessNotFound
from app.database.db import Investigation, SampleRow, Session, init_db
from app.services.clock import now

# Chosen from the measurements in docs/overhead.md: sampling costs under 1 % CPU
# at any tested interval, so the interval is set by detection speed and by the
# detector thresholds, which were tuned at 1 s (docs/thresholds.md).
DEFAULT_INTERVAL = 1.0


class Sampler:
    def __init__(self, pid, interval=DEFAULT_INTERVAL, collectors=None):
        self.pid = pid
        self.interval = interval
        self.collectors = collectors or [ProcessCollector(), MemoryCollector()]
        self.stop_event = threading.Event()
        self.thread = None
        self.investigation_id = None
        self.error = None

    def start(self):
        with Session() as s:
            inv = Investigation(pid=self.pid, started_at=now())
            s.add(inv)
            s.commit()
            self.investigation_id = inv.id
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return self.investigation_id

    def _run(self):
        try:
            while not self.stop_event.is_set():
                try:
                    samples = []
                    for c in self.collectors:
                        samples += c.collect(self.pid)
                except ProcessNotFound:
                    self.error = "process exited"
                    break
                except AccessDenied:
                    self.error = "insufficient permissions"
                    break
                with Session() as s:
                    for smp in samples:
                        s.add(SampleRow(
                            investigation_id=self.investigation_id,
                            ts=smp.timestamp,
                            pid=smp.pid,
                            source=smp.source,
                            data_json=json.dumps(smp.data),
                        ))
                    s.commit()
                self.stop_event.wait(self.interval)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        finally:
            self._finish()

    def _finish(self):
        for c in self.collectors:
            close = getattr(c, "close", None)
            if close:
                try:
                    close()
                except Exception:
                    pass
        with Session() as s:
            inv = s.get(Investigation, self.investigation_id)
            inv.ended_at = now()
            s.commit()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join()


if __name__ == "__main__":
    import sys
    import time

    init_db()
    sampler = Sampler(int(sys.argv[1]))
    print("investigation", sampler.start())
    try:
        while sampler.thread.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    sampler.stop()
    print("stopped", sampler.error or "")