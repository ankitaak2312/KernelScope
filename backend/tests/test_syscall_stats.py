from app.services.syscall_categories import categorize
from app.services.syscall_stats import (
    by_category, by_syscall, failures, files_accessed, repeated_failures,
    slowest, summarize, timeline,
)


def call(ts, name, args="", ok=True, errno=None, dur=0.001):
    return {"kind": "call", "tid": 1, "ts": ts, "name": name, "args": args,
            "ret": 0 if ok else -1, "errno": errno, "duration": dur, "ok": ok}


def sample():
    return [
        call(100.0, "openat", 'AT_FDCWD, "/etc/hostname", O_RDONLY', dur=0.002),
        call(100.1, "read", "3, ...", dur=0.001),
        call(100.2, "close", "3", dur=0.0001),
        call(100.3, "mmap", "NULL, 4096", dur=0.0005),
        call(100.4, "mmap", "NULL, 8192", dur=0.0005),
        call(100.5, "futex", "0x1, FUTEX_WAIT", dur=0.5),
        call(101.2, "socket", "AF_INET", dur=0.0002),
        call(101.3, "clone", "child_stack=NULL", dur=0.0003),
        call(101.4, "foobar", "", dur=0.0001),
    ] + [
        call(102.0 + i * 0.1, "openat", 'AT_FDCWD, "/nonexistent", O_RDONLY',
             ok=False, errno="ENOENT", dur=0.00003)
        for i in range(6)
    ]


def test_categorize():
    assert categorize("openat") == "file_io"
    assert categorize("socket") == "network"
    assert categorize("clone") == "process"
    assert categorize("mmap") == "memory"
    assert categorize("futex") == "ipc_sync"
    assert categorize("foobar") == "other"


def test_by_category_counts():
    cats = by_category(sample())
    assert cats["file_io"]["count"] == 9
    assert cats["file_io"]["failures"] == 6
    assert cats["memory"]["count"] == 2
    assert cats["network"]["count"] == 1
    assert cats["process"]["count"] == 1
    assert cats["ipc_sync"]["count"] == 1
    assert cats["other"]["count"] == 1


def test_by_syscall():
    rows = by_syscall(sample())
    top = rows[0]
    assert top["name"] == "openat"
    assert top["count"] == 7
    assert top["failures"] == 6
    mm = next(r for r in rows if r["name"] == "mmap")
    assert mm["count"] == 2
    assert abs(mm["mean_time"] - 0.0005) < 1e-9


def test_slowest():
    s = slowest(sample(), 2)
    assert s[0]["name"] == "futex"
    assert s[0]["duration"] == 0.5
    assert len(s) == 2


def test_failures():
    f = failures(sample())
    assert len(f) == 1
    assert f[0]["name"] == "openat"
    assert f[0]["errno"] == "ENOENT"
    assert f[0]["count"] == 6


def test_repeated_failures():
    r = repeated_failures(sample(), min_count=5, window=10)
    assert len(r) == 1
    assert r[0]["total"] == 6
    assert r[0]["max_in_window"] == 6
    assert repeated_failures(sample(), min_count=7) == []


def test_repeated_failures_spread_out():
    spread = [call(i * 100.0, "openat", '"/x"', ok=False, errno="ENOENT") for i in range(6)]
    assert repeated_failures(spread, min_count=5, window=10) == []


def test_files():
    files = {f["path"]: f for f in files_accessed(sample())}
    assert files["/etc/hostname"]["ok"] == 1
    assert files["/etc/hostname"]["failed"] == 0
    assert files["/nonexistent"]["failed"] == 6


def test_timeline():
    tl = timeline(sample(), bucket=1.0)
    assert tl[0]["t"] == 100.0
    assert tl[0]["file_io"] == 3
    assert tl[0]["memory"] == 2
    assert sum(sum(v for k, v in row.items() if k != "t") for row in tl) == 15


def test_summarize_ignores_non_calls():
    items = sample() + [{"kind": "signal", "name": "SIGCHLD", "ts": 1.0, "tid": 1}]
    s = summarize(items)
    assert s["total_calls"] == 15
    assert s["files"][0]["path"] == "/nonexistent"

def test_failures_split_by_path():
    calls = [
        call(1.0, "openat", 'AT_FDCWD, "/a/missing", O_RDONLY', ok=False, errno="ENOENT"),
        call(1.1, "openat", 'AT_FDCWD, "/b/missing", O_RDONLY', ok=False, errno="ENOENT"),
        call(1.2, "openat", 'AT_FDCWD, "/b/missing", O_RDONLY', ok=False, errno="ENOENT"),
    ]
    f = failures(calls)
    assert len(f) == 2
    assert f[0]["target"] == "/b/missing"
    assert f[0]["count"] == 2


def test_benign_failures_flagged():
    calls = [
        call(1.0, "access", '"/etc/ld.so.preload", R_OK', ok=False, errno="ENOENT"),
        call(1.1, "wait4", "-1, NULL, WNOHANG, NULL", ok=False, errno="ECHILD"),
        call(1.2, "openat", 'AT_FDCWD, "/data/config.ini", O_RDONLY', ok=False, errno="ENOENT"),
    ]
    flags = {f["target"] or f["name"]: f["benign"] for f in failures(calls)}
    assert flags["/etc/ld.so.preload"] is True
    assert flags["wait4"] is True
    assert flags["/data/config.ini"] is False


def test_repeated_failures_keep_paths_apart():
    calls = [
        call(i * 0.1, "openat", f'AT_FDCWD, "/p{i % 2}", O_RDONLY', ok=False, errno="ENOENT")
        for i in range(8)
    ]
    r = repeated_failures(calls, min_count=5, window=10)
    assert r == []
    r = repeated_failures(calls, min_count=4, window=10)
    assert len(r) == 2
    assert {x["target"] for x in r} == {"/p0", "/p1"}