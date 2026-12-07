from app.analyzers import anomalies as an
from app.analyzers.correlation import correlate
from app.analyzers.severity import apply_severity
from app.database.db import Investigation, Session
from app.models.finding import Finding
from app.services.history import load_series


def run_info(inv_id, series):
    with Session() as s:
        inv = s.get(Investigation, inv_id)
        if inv is None:
            return None
        pid, started, ended = inv.pid, inv.started_at, inv.ended_at
    stamps = [ts for rows in series.values() for ts, _ in rows]
    last = max(stamps) if stamps else started
    return {
        "id": inv_id, "pid": pid, "started_at": started, "ended_at": ended,
        "last_sample_at": last,
        "duration_s": round((ended or last) - started, 1),
        "running": ended is None,
        "samples": {k: len(v) for k, v in series.items()},
    }


def cpu_findings(series):
    rows = series.get("process", [])[1:]  # the first cpu value has no delta
    points = [(ts, d["cpu_percent"]) for ts, d in rows]
    r = an.detect_cpu_spike(points)
    if r["status"] != "spike":
        return []
    e = r["evidence"]
    tail = " and is still high" if e["ongoing"] else ""
    return [Finding(
        type="cpu_spike", confidence="confirmed",
        start_ts=e["start_ts"], end_ts=e["end_ts"],
        summary=f"CPU stayed near {e['mean_cpu']:.0f}% (peak {e['peak_cpu']:.0f}%) "
                f"for {e['duration_s']:.0f} s{tail}",
        evidence=e,
    )]


def memory_findings(series):
    points = [(ts, d["vm_rss"]) for ts, d in series.get("memory", [])]
    r = an.scan_memory_growth(points)
    if r["status"] != "suspicious":
        return []
    e = r["evidence"]
    return [Finding(
        type="memory_growth", confidence="suspected",
        start_ts=e["start_ts"], end_ts=e["end_ts"],
        summary=f"Resident memory grew {e['interval_growth_mb']:.0f} MB "
                f"({e['interval_start_rss_mb']:.0f} to {e['interval_end_rss_mb']:.0f} MB, "
                f"{e['slope_mb_s']:.1f} MB/s). Growth pattern only, not a confirmed leak.",
        evidence=e,
    )]


def failure_findings(series):
    r = an.detect_repeated_failures(series.get("syscall", []))
    out = []
    for a in r["repeated"]:
        where = f" on {a['target']}" if a["target"] else ""
        out.append(Finding(
            type="repeated_failures", confidence="confirmed",
            start_ts=a["first_ts"], end_ts=a["last_ts"],
            summary=f"{a['name']} failed with {a['errno']}{where} {a['total']} times "
                    f"over {a['seconds']} s",
            evidence=a,
        ))
    return out


def deadlock_findings(series):
    rows = series.get("deadlock", [])
    if not rows:
        return []
    last_ts, last = rows[-1]
    if last["status"] == "none":
        return []
    start = last_ts
    for ts, d in reversed(rows):
        if d["status"] != last["status"]:
            break
        start = ts
    first_line = last["evidence"][0] if last["evidence"] else "threads are blocked"
    return [Finding(
        type="deadlock", confidence=last["status"],
        start_ts=start, end_ts=last_ts,
        summary=f"Deadlock {last['status']}: {first_line}",
        evidence={"status": last["status"], "cycles": last["cycles"],
                  "evidence": last["evidence"],
                  "ownership_available": last["ownership_available"],
                  "graph": last["graph"]},
    )]


def analyze_investigation(inv_id):
    series = load_series(inv_id)
    info = run_info(inv_id, series)
    if info is None:
        return None
    findings = (
        cpu_findings(series) + memory_findings(series)
        + failure_findings(series) + deadlock_findings(series)
    )
    findings.sort(key=lambda f: f.start_ts)
    correlations = correlate(findings, series)
    for c in correlations:
        f = findings[c["finding_index"]]
        f.rule, f.explanation = c["rule"], c["text"]
        f.evidence = {**f.evidence, "correlation": c["evidence"]}
    apply_severity(findings, info["last_sample_at"])
    notes = [d["text"] for _, d in series.get("note", [])]
    return {"run": info, "findings": findings, "notes": notes,
            "correlations": correlations, "series": series}