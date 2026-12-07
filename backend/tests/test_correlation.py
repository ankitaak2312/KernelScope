from app.analyzers.correlation import correlate
from app.models.finding import Finding

T0 = 1000.0


def finding(type, confidence="suspected", start=T0, end=T0 + 40, **ev):
    return Finding(type=type, confidence=confidence, start_ts=start, end_ts=end,
                   summary="x", evidence=ev)


def sys_series(per_second, seconds=40, mem=None):
    return [(T0 + i, {"total": per_second, "memory_calls": mem or {}, "failures": []})
            for i in range(seconds)]


def rules(findings, series):
    return [c["rule"] for c in correlate(findings, series)]


def test_memory_growth_with_mmap_fires():
    f = finding("memory_growth", interval_growth_mb=400, slope_mb_s=10)
    c = correlate([f], {"syscall": sys_series(5, mem={"mmap": 1})})[0]
    assert c["rule"] == "memory_mapping_growth"
    assert c["confidence"] == "suspected"
    assert c["evidence"]["memory_calls"] == {"mmap": 40}
    assert "Possible memory growth issue" in c["text"]


def test_memory_growth_without_memory_calls_or_syscalls_stays_quiet():
    f = finding("memory_growth", interval_growth_mb=400, slope_mb_s=10)
    assert rules([f], {"syscall": sys_series(5)}) == []
    assert rules([f], {}) == []
    assert rules([f], {"syscall": sys_series(5, mem={"mmap": 1})[:3]}) == []  # too few calls


def test_cpu_spike_low_and_high_syscall_rate():
    f = finding("cpu_spike", "confirmed", mean_cpu=99)
    assert rules([f], {"syscall": sys_series(2)}) == ["cpu_user_space"]
    assert rules([f], {"syscall": sys_series(5000)}) == ["cpu_syscall_heavy"]
    assert rules([f], {"syscall": sys_series(400)}) == []   # in between: no claim
    assert rules([f], {}) == []                              # no syscall data: no claim


def deadlock_series(cpu, futex_threads=2):
    threads = [{"tid": 10 + i, "wait_kind": "futex", "blocked_for": 5.0} for i in range(futex_threads)]
    return {"process": [(T0 + i, {"cpu_percent": cpu}) for i in range(40)],
            "thread": [(T0 + 39, {"threads": threads})]}


def test_deadlock_needs_idle_cpu_and_futex_blocked_threads():
    f = finding("deadlock", "confirmed", cycles=[[10, "A", 11, "B"]], ownership_available=True)
    c = correlate([f], deadlock_series(0.0))[0]
    assert c["rule"] == "deadlock_futex_idle" and c["confidence"] == "confirmed"
    assert rules([f], deadlock_series(80.0)) == []
    assert rules([f], deadlock_series(0.0, futex_threads=1)) == []


def test_suspected_deadlock_keeps_suspected():
    f = finding("deadlock", "suspected", cycles=[], ownership_available=False)
    c = correlate([f], deadlock_series(0.0))[0]
    assert c["confidence"] == "suspected" and "no cycle" in c["text"]


def test_missing_files_rule():
    enoent = finding("repeated_failures", "confirmed", errno="ENOENT", name="openat",
                     target="/x", total=60, seconds=10)
    other = finding("repeated_failures", "confirmed", errno="EAGAIN", name="read",
                    target="", total=60, seconds=10)
    assert rules([enoent], {}) == ["repeated_missing_or_restricted"]
    assert rules([other], {}) == []
    assert rules([finding("repeated_failures", "confirmed", errno="EACCES", total=1)], {}) == \
        ["repeated_missing_or_restricted"]