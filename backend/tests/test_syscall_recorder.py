from app.collectors.syscall_recorder import SyscallCollector
from app.collectors.syscalls import TracePermissionError
from app.services import syscall_session as ss
from app.services.syscall_stats import aggregate_interval


def call(name, args="", ok=True, errno=None, ts=1.0):
    return {"kind": "call", "tid": 1, "ts": ts, "name": name, "args": args,
            "ret": 0 if ok else -1, "errno": errno, "duration": 0.001, "ok": ok}


def test_aggregate_interval():
    calls = [
        call("mmap"), call("mmap"), call("brk"), call("read"),
        call("openat", 'AT_FDCWD, "/nonexistent", O_RDONLY', ok=False, errno="ENOENT"),
        call("openat", 'AT_FDCWD, "/nonexistent", O_RDONLY', ok=False, errno="ENOENT"),
        call("access", '"/etc/ld.so.preload", R_OK', ok=False, errno="ENOENT"),
    ]
    d = aggregate_interval(calls)
    assert d["total"] == 7
    assert d["by_category"]["memory"] == 3
    assert d["memory_calls"] == {"mmap": 2, "brk": 1}
    assert d["failed"] == 3
    top = d["failures"][0]
    assert (top["name"], top["target"], top["count"], top["benign"]) == ("openat", "/nonexistent", 2, False)
    assert any(f["benign"] for f in d["failures"])


def test_aggregate_empty():
    d = aggregate_interval([])
    assert d["total"] == 0 and d["failures"] == []


class FakeRunner:
    deny = False
    lines = []

    def __init__(self):
        self.pos = 0
        self.stopped = False

    def start(self, pid=None, command=None):
        if FakeRunner.deny:
            raise TracePermissionError("Operation not permitted")

    def read_new(self):
        new = FakeRunner.lines[self.pos:]
        self.pos = len(FakeRunner.lines)
        return new

    def alive(self):
        return not self.stopped

    def stop(self):
        self.stopped = True

    def cleanup(self):
        pass


def setup_function():
    ss.sessions.clear()
    ss.runner_factory = FakeRunner
    FakeRunner.deny = False
    FakeRunner.lines = []


def wait_for(session, count):
    import time
    for _ in range(50):
        if len(session.snapshot()) >= count:
            return
        time.sleep(0.1)
    raise AssertionError("session did not read the lines")


def collect_until(c, total):
    # collects until `total` calls were handed over (the pump runs in a thread,
    # so they can arrive in one interval or spread over several)
    import time
    seen, mem = 0, {}
    for _ in range(50):
        last = c.collect(1)[-1]
        assert last.source == "syscall"
        seen += last.data["total"]
        for k, v in last.data["memory_calls"].items():
            mem[k] = mem.get(k, 0) + v
        if seen >= total:
            return seen, mem
        time.sleep(0.1)
    raise AssertionError(f"only {seen} of {total} calls arrived")


def test_collector_reports_only_new_calls():
    FakeRunner.lines = [
        '1 1000.000000 mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, 3, 0) = 0x7f00 <0.000010>',
        '1 1000.100000 brk(NULL) = 0x5500 <0.000010>',
    ]
    c = SyscallCollector()
    seen, _ = collect_until(c, 2)
    session = c.session
    assert seen == 2
    FakeRunner.lines.append('1 1001.000000 mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, 3, 0) = 0x7f01 <0.000010>')
    seen, mem = collect_until(c, 1)
    assert seen == 1  # only the new call, the first two are not counted again
    assert mem == {"mmap": 1}
    assert session.snapshot() == []  # handed-over calls are not kept
    c.close()
    assert session.running is False
    assert ss.sessions == {}  # the finished session is released


def test_collector_records_a_note_when_tracing_is_denied():
    FakeRunner.deny = True
    c = SyscallCollector()
    out = c.collect(1)
    assert [s.source for s in out] == ["note"]
    assert "unavailable" in out[0].data["text"]
    assert c.collect(1) == []  # keeps going quietly
    c.close()


def test_collector_notes_when_another_trace_is_running():
    FakeRunner.lines = []
    other = ss.start_session(1, 30)[1]
    try:
        out = SyscallCollector().collect(1)
        assert out[0].source == "note"
        assert "already running" in out[0].data["text"]
    finally:
        other.stop()


def test_missing_strace_becomes_a_note_not_a_crash(monkeypatch, tmp_path):
    # an empty PATH hides strace; the investigation must go on without syscalls
    import pytest
    from app.collectors.syscalls import StraceRunner, TraceError

    monkeypatch.setattr(ss, "runner_factory", StraceRunner)  # the real runner
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(TraceError, match="not installed"):
        StraceRunner().start(pid=1)

    c = SyscallCollector()
    out = c.collect(1)
    assert [s.source for s in out] == ["note"]
    assert "not installed" in out[0].data["text"]
    assert c.collect(1) == []  # later samples just carry no syscall data
    c.close()
