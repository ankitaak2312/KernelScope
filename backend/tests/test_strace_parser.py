import os

from app.collectors.strace_parser import StraceParser

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def fixture(name):
    with open(os.path.join(FIX, name)) as f:
        return f.read()


def parse_all(text):
    p = StraceParser()
    out = []
    for line in text.splitlines():
        r = p.feed(line)
        if r:
            out.append(r)
    return out


def calls_of(items):
    return sorted([i for i in items if i["kind"] == "call"], key=lambda c: c["ts"])


def by_name(items, name):
    return next(c for c in calls_of(items) if c["name"] == name)


def test_unfinished_resumed_merged():
    items = parse_all(fixture("strace_sample.txt"))
    names = [c["name"] for c in calls_of(items)]
    assert names == ["futex", "write", "openat", "exit_group"]


def test_futex_merged():
    c = by_name(parse_all(fixture("strace_sample.txt")), "futex")
    assert c["ts"] == 1795898422.1
    assert c["duration"] == 0.2
    assert c["ret"] == 0
    assert c["ok"]
    assert "FUTEX_WAIT_PRIVATE" in c["args"]


def test_failed_call():
    c = by_name(parse_all(fixture("strace_sample.txt")), "openat")
    assert c["errno"] == "ENOENT"
    assert c["ret"] == -1
    assert not c["ok"]
    assert "/nonexistent" in c["args"]
    assert c["duration"] == 0.00003


def test_signal_and_exit():
    items = parse_all(fixture("strace_sample.txt"))
    kinds = [i["kind"] for i in items]
    assert kinds.count("signal") == 1
    assert kinds.count("exit") == 1
    sig = next(i for i in items if i["kind"] == "signal")
    assert sig["name"] == "SIGCHLD"


def test_no_return_value():
    c = by_name(parse_all(fixture("strace_sample.txt")), "exit_group")
    assert c["ret"] is None
    assert c["duration"] is None


def test_hex_return():
    p = StraceParser()
    c = p.feed('16691 1795898422.059116 mmap(NULL, 8192, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS, -1, 0) = 0x7f995972e000 <0.000038>')
    assert c["name"] == "mmap"
    assert c["ret"] == 0x7f995972e000


def test_errno_line():
    p = StraceParser()
    c = p.feed('16691 1795898422.059224 access("/etc/ld.so.preload", R_OK) = -1 ENOENT (No such file or directory) <0.000037>')
    assert c["ret"] == -1
    assert c["errno"] == "ENOENT"
    assert c["duration"] == 0.000037


def test_real_trace():
    items = parse_all(fixture("strace_cat_missing.txt"))
    calls = calls_of(items)
    assert calls[0]["name"] == "execve"
    assert any(
        c["name"] == "openat" and c["errno"] == "ENOENT" and "/nonexistent" in c["args"]
        for c in calls
    )
    assert all(c["duration"] is not None for c in calls if c["name"] != "exit_group")