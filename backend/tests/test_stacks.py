import os

from app.services import stacks

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def test_parse_gdb_backtrace():
    with open(os.path.join(FIX, "gdb_sample.txt")) as f:
        threads = stacks.parse_gdb_backtrace(f.read())
    assert [t["num"] for t in threads] == [3, 2, 1]
    assert [t["tid"] for t in threads] == [316571, 316570, 316569]
    assert len(threads[0]["frames"]) == 5
    assert "t2" in threads[0]["frames"][-1]
    assert threads[2]["frames"][-1].endswith("deadlock.c:47")


def test_parse_single_thread_header():
    text = "Thread 1 (process 4242):\n#0  0x1 in main ()\n"
    t = stacks.parse_gdb_backtrace(text)
    assert t == [{"num": 1, "tid": 4242, "frames": ["#0  0x1 in main ()"]}]


def test_parse_ignores_noise():
    assert stacks.parse_gdb_backtrace("nothing useful here\n") == []


def test_gdb_missing(monkeypatch):
    monkeypatch.setattr(stacks.shutil, "which", lambda name: None)
    r = stacks.get_stacks(1)
    assert r["supported"] is False
    assert "not installed" in r["reason"]