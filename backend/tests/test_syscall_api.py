import os
import time

from fastapi.testclient import TestClient

from app.collectors.syscalls import TracePermissionError
from app.main import app
from app.services import syscall_session as ss

client = TestClient(app)

LINES = [
    '100 1795898422.000000 openat(AT_FDCWD, "/etc/hostname", O_RDONLY) = 3 <0.000040>',
    '100 1795898422.100000 read(3, "x", 10) = 1 <0.000010>',
    '100 1795898422.200000 mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, 3, 0) = 0x7f0000000000 <0.000020>',
] + [
    f'100 {1795898423 + i * 0.1:.6f} openat(AT_FDCWD, "/missing", O_RDONLY) = -1 ENOENT (No such file or directory) <0.000030>'
    for i in range(6)
]


class FakeRunner:
    stay_alive = False
    deny = False

    def __init__(self):
        self.sent = False
        self.stopped = False

    def start(self, pid=None, command=None):
        if FakeRunner.deny:
            raise TracePermissionError("Operation not permitted")

    def read_new(self):
        if self.sent:
            return []
        self.sent = True
        return LINES

    def alive(self):
        return FakeRunner.stay_alive and not self.stopped

    def stop(self):
        self.stopped = True

    def cleanup(self):
        pass


def setup_function():
    ss.sessions.clear()
    ss.runner_factory = FakeRunner
    FakeRunner.stay_alive = False
    FakeRunner.deny = False


def wait_done(sid):
    for _ in range(50):
        if not ss.get_session(sid).running:
            return
        time.sleep(0.1)
    raise AssertionError("session did not finish")


def test_full_flow():
    r = client.post(f"/api/syscalls/start?pid={os.getpid()}")
    assert r.status_code == 200
    sid = r.json()["id"]
    wait_done(sid)

    s = client.get(f"/api/syscalls/{sid}/summary").json()
    assert s["total_calls"] == 9
    assert s["running"] is False
    assert s["by_category"]["file_io"]["count"] == 8
    assert s["by_category"]["memory"]["count"] == 1

    f = client.get(f"/api/syscalls/{sid}/failures").json()
    assert f["failures"][0]["errno"] == "ENOENT"
    assert f["repeated"][0]["total"] == 6

    files = {x["path"]: x for x in client.get(f"/api/syscalls/{sid}/files").json()}
    assert files["/etc/hostname"]["ok"] == 1
    assert files["/missing"]["failed"] == 6

    tl = client.get(f"/api/syscalls/{sid}/timeline?bucket=1").json()
    assert sum(sum(v for k, v in row.items() if k != "t") for row in tl) == 9


def test_stop():
    FakeRunner.stay_alive = True
    sid = client.post(f"/api/syscalls/start?pid={os.getpid()}").json()["id"]
    time.sleep(0.5)
    assert ss.get_session(sid).running
    r = client.post(f"/api/syscalls/{sid}/stop")
    assert r.json()["stopped"] is True
    assert r.json()["calls"] == 9
    assert not ss.get_session(sid).running


def test_second_trace_is_refused_while_running():
    FakeRunner.stay_alive = True
    sid = client.post(f"/api/syscalls/start?pid={os.getpid()}").json()["id"]
    r = client.post(f"/api/syscalls/start?pid={os.getpid()}")
    assert r.status_code == 409
    client.post(f"/api/syscalls/{sid}/stop")


def test_permission_denied():
    FakeRunner.deny = True
    r = client.post(f"/api/syscalls/start?pid={os.getpid()}")
    assert r.status_code == 403
    assert "permissions" in r.json()["detail"]
    assert ss.sessions == {}


def test_missing_process_and_trace():
    assert client.post("/api/syscalls/start?pid=99999999").status_code == 404
    assert client.get("/api/syscalls/999/summary").status_code == 404
    assert client.post("/api/syscalls/999/stop").status_code == 404