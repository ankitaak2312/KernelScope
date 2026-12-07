from app.analyzers.anomalies import (
    detect_cpu_spike, detect_repeated_failures, scan_memory_growth,
)

MB = 1024 * 1024


def cpu_series(values, t0=1000.0):
    return [(t0 + i, v) for i, v in enumerate(values)]


def test_cpu_sustained_high():
    r = detect_cpu_spike(cpu_series([100.0] * 20))
    assert r["status"] == "spike"
    e = r["evidence"]
    assert e["kind"] == "sustained"
    assert e["baseline_cpu"] is None
    assert e["ongoing"] is True
    assert e["duration_s"] == 19.0


def test_cpu_jump_from_idle():
    r = detect_cpu_spike(cpu_series([1.0] * 10 + [95.0] * 8 + [2.0] * 4))
    e = r["evidence"]
    assert r["status"] == "spike"
    assert e["kind"] == "jump"
    assert e["baseline_cpu"] == 1.0
    assert e["start_ts"] == 1010.0
    assert e["ongoing"] is False


def test_cpu_short_blip_is_ignored():
    assert detect_cpu_spike(cpu_series([1.0] * 10 + [99.0] * 3 + [1.0] * 10))["status"] == "normal"


def test_cpu_idle_is_normal():
    r = detect_cpu_spike(cpu_series([0.0, 1.0, 2.0] * 8))
    assert r["status"] == "normal"
    assert r["evidence"]["peak_cpu"] == 2.0


def test_cpu_needs_enough_samples():
    assert detect_cpu_spike(cpu_series([100.0] * 4))["status"] == "insufficient_data"


def mem_series(values_mb, t0=1000.0):
    return [(t0 + i, v * MB) for i, v in enumerate(values_mb)]


def test_scan_finds_growth_that_later_plateaued():
    # climbs 10 MB/s for 40 s, then stays flat for 60 s
    values = [100 + 10 * i for i in range(40)] + [490] * 60
    r = scan_memory_growth(mem_series(values))
    assert r["status"] == "suspicious"
    e = r["evidence"]
    assert e["interval_growth_mb"] >= 200
    assert e["start_ts"] < 1040
    assert "not a confirmed leak" in r["note"]


def test_scan_flat_and_sawtooth_are_normal():
    assert scan_memory_growth(mem_series([100] * 100))["status"] == "normal"
    saw = [100 + 10 * (i % 10) for i in range(100)]
    assert scan_memory_growth(mem_series(saw))["status"] == "normal"


def test_scan_short_series():
    r = scan_memory_growth(mem_series([100 + 10 * i for i in range(12)]))
    assert r["status"] == "suspicious"
    assert scan_memory_growth(mem_series([100, 110]))["status"] == "insufficient_data"


def fail_sample(ts, count, benign=False, target="/nonexistent", name="openat", errno="ENOENT"):
    return (ts, {"failures": [{"name": name, "errno": errno, "target": target,
                               "benign": benign, "count": count}]})


def test_repeated_failures_split_routine_from_real():
    samples = [fail_sample(i, 5) for i in range(6)]
    samples += [fail_sample(i, 4, benign=True, target="/etc/ld.so.preload", name="access")
                for i in range(6)]
    r = detect_repeated_failures(samples)
    assert [a["target"] for a in r["repeated"]] == ["/nonexistent"]
    assert r["repeated"][0]["total"] == 30
    assert r["repeated"][0]["seconds"] == 6
    assert [a["target"] for a in r["routine"]] == ["/etc/ld.so.preload"]


def test_failures_below_thresholds_are_ignored():
    assert detect_repeated_failures([fail_sample(i, 1) for i in range(5)])["repeated"] == []
    assert detect_repeated_failures([fail_sample(0, 50), fail_sample(1, 50)])["repeated"] == []