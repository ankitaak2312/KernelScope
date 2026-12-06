import os
import subprocess
import sys
import time

import pytest

from app.analyzers.blocked import blocked_report
from app.collectors.process import ProcessNotFound
from app.collectors.threads import (
    ThreadCollector, classify_wait, parse_syscall_nr, update_blocked,
)


def test_classify_wait():
    assert classify_wait("futex_wait_queue_me", None) == "futex"
    assert classify_wait("futex_wait_queue", None) == "futex"
    assert classify_wait("", 202) == "futex"
    assert classify_wait("do_epoll_wait", None) == "poll"
    assert classify_wait("hrtimer_nanosleep", None) == "sleep"
    assert classify_wait("pipe_read", None) == "pipe"
    assert classify_wait("", None) == "other"


def test_parse_syscall_nr():
    assert parse_syscall_nr("202 0x7f 0x80 0x0 0x0 0x0 0x0 0x7ffc 0x7f") == 202
    assert parse_syscall_nr("running") is None
    assert parse_syscall_nr("-1 0x7ffc 0x7f") is None
    assert parse_syscall_nr("") is None


def test_update_blocked_keeps_start_while_idle():
    a = update_blocked(None, ("S", "futex"), 10, 100.0)
    b = update_blocked(a, ("S", "futex"), 10, 105.0)
    assert b[2] == 100.0


def test_update_blocked_resets_on_progress_or_new_wait():
    a = update_blocked(None, ("S", "futex"), 10, 100.0)
    used_cpu = update_blocked(a, ("S", "futex"), 11, 105.0)
    assert used_cpu[2] == 105.0
    other_wait = update_blocked(a, ("S", "sleep"), 10, 105.0)
    assert other_wait[2] == 105.0


def thread(tid, kind="futex", blocked=20.0, cpu=0.0, main=False):
    return {"tid": tid, "name": "w", "is_main": main, "state": "S",
            "wait_kind": kind, "wchan": "futex_wait_queue", "cpu_percent": cpu,
            "blocked_for": blocked}


def test_blocked_report_flags_long_futex_waits():
    r = blocked_report([thread(1), thread(2)], min_seconds=10)
    assert r["status"] == "suspicious_waiting"
    assert len(r["threads"]) == 2
    assert "does not prove" in r["note"]


def test_blocked_report_ignores_short_busy_and_other_waits():
    threads = [
        thread(1, blocked=2.0),
        thread(2, cpu=40.0),
        thread(3, kind="sleep"),
    ]
    assert blocked_report(threads, min_seconds=10)["status"] == "none"


def test_read_own_threads():
    import threading
    ev = threading.Event()
    t = threading.Thread(target=ev.wait, daemon=True)
    t.start()
    try:
        data = ThreadCollector().read(os.getpid())
        assert data["count"] >= 2
        assert any(r["is_main"] for r in data["threads"])
        assert all(r["state"] for r in data["threads"])
    finally:
        ev.set()


def test_missing_process():
    with pytest.raises(ProcessNotFound):
        ThreadCollector().read(99999999)


def test_thread_count_matches_proc():
    child = subprocess.Popen([sys.executable, "-c",
        "import threading, time\n"
        "[threading.Thread(target=time.sleep, args=(5,), daemon=True).start() for _ in range(3)]\n"
        "time.sleep(5)"])
    try:
        time.sleep(0.5)
        data = ThreadCollector().read(child.pid)
        assert data["count"] == len(os.listdir(f"/proc/{child.pid}/task"))
        assert data["count"] == 4
    finally:
        child.kill()
        child.wait()


def test_main_thread_join_is_not_suspicious():
    threads = [thread(1, main=True), thread(2, kind="sleep", blocked=20.0)]
    assert blocked_report(threads, min_seconds=10)["status"] == "none"


def test_main_thread_ignored_but_workers_flagged():
    threads = [thread(1, main=True), thread(2), thread(3)]
    r = blocked_report(threads, min_seconds=10)
    assert r["status"] == "suspicious_waiting"
    assert [t["tid"] for t in r["threads"]] == [2, 3]


def test_single_thread_process_is_judged():
    r = blocked_report([thread(1, main=True)], min_seconds=10)
    assert r["status"] == "suspicious_waiting"