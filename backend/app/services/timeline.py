# One row per time bucket with every source on the shared clock.


def build_timeline(run, series, findings, bucket=1.0):
    t0 = run["started_at"]
    rows = {}

    def row(ts):
        i = int(max(ts - t0, 0) // bucket)
        return rows.setdefault(i, {
            "t": round(i * bucket, 2), "cpu": [], "rss": [], "calls": 0,
            "memory_calls": 0, "failed": 0, "blocked": 0, "deadlock": "none",
        })

    for ts, d in series.get("process", []):
        row(ts)["cpu"].append(d["cpu_percent"])
    for ts, d in series.get("memory", []):
        row(ts)["rss"].append(d["vm_rss"])
    for ts, d in series.get("syscall", []):
        r = row(ts)
        r["calls"] += d.get("total", 0)
        r["memory_calls"] += sum(d.get("memory_calls", {}).values())
        r["failed"] += d.get("failed", 0)
    for ts, d in series.get("thread", []):
        row(ts)["blocked"] = sum(
            1 for t in d["threads"] if t["wait_kind"] != "none" and t["blocked_for"] >= 2
        )
    for ts, d in series.get("deadlock", []):
        row(ts)["deadlock"] = d["status"]

    points = []
    for i in sorted(rows):
        r = rows[i]
        points.append({
            "t": r["t"],
            "cpu": round(sum(r["cpu"]) / len(r["cpu"]), 1) if r["cpu"] else None,
            "rss_mb": round(max(r["rss"]) / 1048576, 1) if r["rss"] else None,
            "syscalls_per_s": round(r["calls"] / bucket, 1),
            "memory_calls_per_s": round(r["memory_calls"] / bucket, 1),
            "failed_per_s": round(r["failed"] / bucket, 1),
            "blocked_threads": r["blocked"],
            "deadlock": r["deadlock"],
        })
    marks = [{"type": f.type, "severity": f.severity, "confidence": f.confidence,
              "start": round(f.start_ts - t0, 1), "end": round(f.end_ts - t0, 1)}
             for f in findings]
    return {"bucket": bucket, "has_syscalls": "syscall" in series,
            "points": points, "findings": marks}