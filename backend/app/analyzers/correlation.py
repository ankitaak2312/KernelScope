
MEM_CALLS = ("mmap", "brk", "mremap")
MIN_MEM_CALL_RATE = 0.5    # mmap/brk/mremap calls per second in the growth window
MIN_MEM_CALLS = 5
LOW_SYSCALL_RATE = 100.0   # calls per second; below this the syscall rate is "low"
HIGH_SYSCALL_RATE = 1000.0  # at or above this it is "high"
LOW_CPU = 10.0             # percent, "low CPU" for the deadlock rule
MISSING_ERRNOS = ("ENOENT", "EACCES")


def in_window(rows, start, end):
    return [(ts, d) for ts, d in rows if start <= ts <= end]


def spacing(rows, default=1.0):
    gaps = sorted(b[0] - a[0] for a, b in zip(rows, rows[1:]) if b[0] > a[0])
    return gaps[len(gaps) // 2] if gaps else default


def syscall_stats(series, start, end):
    # calls and rate for syscall samples inside [start, end]; None if none recorded
    all_rows = series.get("syscall", [])
    rows = in_window(all_rows, start, end)
    if not rows:
        return None
    span = max(len(rows) * spacing(all_rows), 1.0)
    total = sum(d.get("total", 0) for _, d in rows)
    mem = {}
    for _, d in rows:
        for name, n in d.get("memory_calls", {}).items():
            mem[name] = mem.get(name, 0) + n
    return {"samples": len(rows), "seconds": round(span, 1), "total": total,
            "rate": round(total / span, 1), "memory_calls": mem}


def rule_memory_mapping(f, series):
    s = syscall_stats(series, f.start_ts, f.end_ts)
    if s is None:
        return None
    n = sum(s["memory_calls"].get(k, 0) for k in MEM_CALLS)
    rate = n / s["seconds"]
    if n < MIN_MEM_CALLS or rate < MIN_MEM_CALL_RATE:
        return None
    e = f.evidence
    return {
        "rule": "memory_mapping_growth",
        "confidence": "suspected",
        "text": ("Possible memory growth issue: repeated memory-mapping activity "
                 "coincides with increasing resident memory. Further investigation "
                 "is recommended."),
        "evidence": {
            "rss_growth_mb": e.get("interval_growth_mb"),
            "slope_mb_s": e.get("slope_mb_s"),
            "memory_calls": {k: v for k, v in s["memory_calls"].items()},
            "memory_calls_total": n,
            "memory_calls_per_s": round(rate, 2),
            "window_s": s["seconds"],
        },
    }


def rule_cpu_syscalls(f, series):
    s = syscall_stats(series, f.start_ts, f.end_ts)
    if s is None:
        return None
    ev = {"syscalls_per_s": s["rate"], "syscalls_total": s["total"],
          "window_s": s["seconds"], "mean_cpu": f.evidence.get("mean_cpu")}
    if s["rate"] < LOW_SYSCALL_RATE:
        return {"rule": "cpu_user_space", "confidence": "suspected",
                "text": f"CPU-bound computation in user space: CPU is high but only "
                        f"{s['rate']:.0f} system calls per second.",
                "evidence": ev}
    if s["rate"] >= HIGH_SYSCALL_RATE:
        return {"rule": "cpu_syscall_heavy", "confidence": "suspected",
                "text": f"Heavy system-call activity may be driving CPU: "
                        f"{s['rate']:.0f} system calls per second during the spike.",
                "evidence": ev}
    return None


def rule_deadlock(f, series):
    rows = in_window(series.get("process", []), f.start_ts, f.end_ts)
    cpu = [d["cpu_percent"] for _, d in rows]
    threads = series.get("thread", [])
    if not cpu or not threads:
        return None
    mean_cpu = sum(cpu) / len(cpu)
    last = threads[-1][1].get("threads", [])
    stuck = [t["tid"] for t in last if t.get("wait_kind") == "futex" and t.get("blocked_for", 0) >= 2]
    cycles = f.evidence.get("cycles", [])
    if mean_cpu >= LOW_CPU or len(stuck) < 2:
        return None
    cyc = "with a wait-for cycle" if cycles else "but no lock ownership data, so no cycle"
    return {
        "rule": "deadlock_futex_idle",
        "confidence": f.confidence,
        "text": f"Low CPU ({mean_cpu:.1f}%), threads {stuck} blocked in futex waits, {cyc}: "
                f"deadlock {f.confidence}.",
        "evidence": {"mean_cpu": round(mean_cpu, 1), "futex_blocked_threads": stuck,
                     "cycles": cycles, "ownership_available": f.evidence.get("ownership_available")},
    }


def rule_missing_files(f, series):
    e = f.evidence
    if e.get("errno") not in MISSING_ERRNOS:
        return None
    return {
        "rule": "repeated_missing_or_restricted",
        "confidence": "confirmed",
        "text": "The process is repeatedly accessing missing or restricted files.",
        "evidence": {"call": e.get("name"), "errno": e.get("errno"),
                     "target": e.get("target"), "count": e.get("total"),
                     "seconds": e.get("seconds")},
    }


RULES = {
    "memory_growth": rule_memory_mapping,
    "cpu_spike": rule_cpu_syscalls,
    "deadlock": rule_deadlock,
    "repeated_failures": rule_missing_files,
}


def correlate(findings, series):
    # returns one explanation per finding that a rule fires for
    out = []
    for i, f in enumerate(findings):
        rule = RULES.get(f.type)
        r = rule(f, series) if rule else None
        if r:
            r["finding_index"] = i
            out.append(r)
    return out