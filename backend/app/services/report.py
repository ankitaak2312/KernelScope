from datetime import datetime, timezone

LIMITS = [
    "Findings come from fixed rules over sampled data, not from a proof of the cause.",
    "Samples are taken about once per interval, so events shorter than the interval can be missed.",
    "Suspected findings are patterns that need follow-up. Only confirmed ones are measured facts.",
    "System-call data exists only if strace tracing was allowed (ptrace rules) and no other trace was running.",
    "Deadlock is confirmed only with lock-ownership data from the instrumentation log.",
]


def stamp(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def process_facts(series):
    rows = series.get("process", [])
    if not rows:
        return {}
    last = rows[-1][1]
    cpu = [d["cpu_percent"] for _, d in rows[1:]] or [0.0]
    out = {"name": last.get("name", "?"), "owner": last.get("owner", "?"),
           "ppid": last.get("ppid", "?"), "threads": last.get("threads", "?"),
           "peak_cpu": max(cpu),
           "mean_cpu": round(sum(cpu) / len(cpu), 1)}
    mem = series.get("memory", [])
    if mem:
        out["rss_start_mb"] = round(mem[0][1]["vm_rss"] / 1048576, 1)
        out["rss_end_mb"] = round(mem[-1][1]["vm_rss"] / 1048576, 1)
        out["rss_peak_mb"] = round(max(d["vm_rss"] for _, d in mem) / 1048576, 1)
    return out


def flat(d, skip=("graph", "correlation")):
    return ", ".join(f"{k}={v}" for k, v in d.items() if k not in skip and not isinstance(v, (dict, list)))


def build_markdown(result):
    run, findings, notes = result["run"], result["findings"], result["notes"]
    facts = process_facts(result["series"])
    L = [f"# KernelScope report: investigation {run['id']} (pid {run['pid']})", ""]

    L += ["## Summary", ""]
    if not findings:
        L.append(f"No findings in {run['duration_s']} s of sampling. Nothing suspicious was seen by the rules in use.")
    else:
        top = findings[0]
        L.append(f"{len(findings)} finding(s) in {run['duration_s']} s of sampling. "
                 f"Most severe: **{top.type}** ({top.severity}, {top.confidence}).")
        L.append("")
        for f in findings:
            L.append(f"- [{f.severity}] {f.type} ({f.confidence}): {f.summary}")
    L.append("")

    L += ["## Process facts", "", f"- pid: {run['pid']}"]
    if facts:
        L += [f"- name: {facts['name']}, owner: {facts['owner']}, ppid: {facts['ppid']}, threads: {facts['threads']}",
              f"- cpu: mean {facts['mean_cpu']}%, peak {facts['peak_cpu']}%"]
        if "rss_start_mb" in facts:
            L.append(f"- resident memory: {facts['rss_start_mb']} MB at start, "
                     f"{facts['rss_end_mb']} MB at end, peak {facts['rss_peak_mb']} MB")
    L += [f"- recorded: {stamp(run['started_at'])}, {run['duration_s']} s, "
          f"{'still running' if run['running'] else 'finished'}",
          "- samples: " + ", ".join(f"{k} {v}" for k, v in run["samples"].items()), ""]

    L += ["## Findings", ""]
    if not findings:
        L += ["None.", ""]
    for i, f in enumerate(findings, 1):
        L += [f"### {i}. {f.type}: {f.severity} severity, {f.confidence}", "",
              f.summary, "",
              f"- window: {stamp(f.start_ts)} to {stamp(f.end_ts)}",
              f"- severity: {f.severity} ({f.severity_reason})"]
        if f.explanation:
            L.append(f"- explanation (rule `{f.rule}`): {f.explanation}")
        L.append(f"- evidence: {flat(f.evidence)}")
        corr = f.evidence.get("correlation")
        if corr:
            L.append(f"- correlated evidence: {flat(corr)}")
            if corr.get("memory_calls"):
                L.append(f"- memory calls in window: {corr['memory_calls']}")
        for line in f.evidence.get("evidence", []) if f.type == "deadlock" else []:
            L.append(f"  - {line}")
        L.append("")

    L += ["## Suggested steps", ""]
    if not findings:
        L += ["None needed.", ""]
    for f in findings:
        L.append(f"**{f.type}**")
        L += [f"- {s}" for s in f.suggestions]
        L.append("")

    L += ["## Limitations", ""]
    L += [f"- {x}" for x in LIMITS]
    L += [f"- note from the run: {n}" for n in notes]
    if "syscall" not in result["series"]:
        L.append("- no system-call samples were recorded, so rules that need them did not run")
    return "\n".join(L) + "\n"