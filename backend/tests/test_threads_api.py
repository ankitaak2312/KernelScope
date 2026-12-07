import os
import subprocess
import sys
import time

from fastapi.testclient import TestClient

from app.main import app
from app.services import thread_watch as tw

client = TestClient(app)

CHILD = (
    "import threading, time\n"
    "l1, l2 = threading.Lock(), threading.Lock()\n"
    "l1.acquire(); l2.acquire()\n"
    "tids = []\n"
    "def w(l):\n"
    "    tids.append(threading.get_native_id()); l.acquire()\n"
    "for l in (l1, l2):\n"
    "    threading.Thread(target=w, args=(l,), daemon=True).start()\n"
    "time.sleep(0.5)\n"
    "print(*tids, flush=True)\n"
    "time.sleep(60)\n"
)


def setup_function():
    tw.watches.clear()


def spawn():
    p = subprocess.Popen([sys.executable, "-c", CHILD], stdout=subprocess.PIPE, text=True)
    tids = [int(x) for x in p.stdout.readline().split()]
    return p, tids


def test_watch_flow_and_confirmed_deadlock(tmp_path):
    p, (t1, t2) = spawn()
    log = tmp_path / "locks.log"
    log.write_text(
        f"1.0 {t1} acquire A\n1.0 {t2} acquire B\n2.0 {t1} wait B\n2.0 {t2} wait A\n"
    )
    try:
        r = client.post(f"/api/threads/start?pid={p.pid}&interval=0.3&lock_log={log}")
        assert r.status_code == 200
        wid = r.json()["id"]
        time.sleep(3.5)

        d = client.get(f"/api/threads/{wid}/deadlock").json()
        assert d["status"] == "confirmed"
        assert d["ownership_available"] is True

        t = client.get(f"/api/threads/{wid}/threads").json()
        assert t["running"] is True
        assert t["count"] == 3
        assert t["blocked"]["status"] in ("none", "suspicious_waiting")

        h = client.get(f"/api/threads/{wid}/history").json()
        assert len(h) >= 5
        assert set(h[0]["threads"][0]) == {"tid", "state", "wait_kind", "cpu_percent", "blocked_for"}
        later = client.get(f"/api/threads/{wid}/history?since={h[-3]['ts']}").json()
        assert len(later) == 2

        c = client.get(f"/api/threads/{wid}/compare").json()
        assert c["after_ts"] >= c["before_ts"]
        assert len(c["after"]) == 3

        s = client.post(f"/api/threads/{wid}/stop").json()
        assert s["stopped"] is True
    finally:
        p.kill()
        p.wait()


def test_without_lock_log_only_suspected():
    p, _ = spawn()
    try:
        wid = client.post(f"/api/threads/start?pid={p.pid}&interval=0.3").json()["id"]
        time.sleep(1.0)
        d = client.get(f"/api/threads/{wid}/deadlock").json()
        assert d["status"] == "none"  # not blocked long enough yet
        assert d["ownership_available"] is False
        client.post(f"/api/threads/{wid}/stop")
    finally:
        p.kill()
        p.wait()


def test_process_exit_ends_watch():
    p, _ = spawn()
    wid = client.post(f"/api/threads/start?pid={p.pid}&interval=0.3").json()["id"]
    p.kill()
    p.wait()
    time.sleep(1.0)
    t = client.get(f"/api/threads/{wid}/threads").json()
    assert t["running"] is False
    assert t["error"] == "process exited"


def test_errors():
    assert client.post("/api/threads/start?pid=99999999").status_code == 404
    assert client.post(f"/api/threads/start?pid={os.getpid()}&interval=0.01").status_code == 400
    r = client.post(f"/api/threads/start?pid={os.getpid()}&lock_log=/etc/passwd")
    assert r.status_code == 400
    assert client.get("/api/threads/999/threads").status_code == 404
    assert client.post("/api/threads/999/stop").status_code == 404
    assert client.post("/api/processes/99999999/stacks").status_code == 404


def test_stacks_route_reports_gdb_state():
    r = client.post(f"/api/processes/{os.getpid()}/stacks")
    assert r.status_code == 200
    assert "supported" in r.json()