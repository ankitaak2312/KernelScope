MB = 1024 * 1024


def slope(xs, ys):
    # least squares slope
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def detect_memory_growth(
    points,
    window=30,
    min_samples=10,
    min_slope_mb_s=0.5,
    min_growth_mb=5.0,
    min_nondecreasing=0.95,
):
    # points: list of (timestamp, rss_bytes), oldest first
    pts = points[-window:]
    if len(pts) < min_samples:
        return {"status": "insufficient_data", "evidence": {"samples": len(pts)}}

    t0 = pts[0][0]
    xs = [t - t0 for t, _ in pts]
    ys = [v / MB for _, v in pts]

    s = slope(xs, ys)
    growth = ys[-1] - ys[0]
    ups = sum(1 for a, b in zip(ys, ys[1:]) if b >= a)
    frac = ups / (len(ys) - 1)
    half = len(ys) // 2
    floor_rises = min(ys[half:]) > min(ys[:half]) + 0.5

    suspicious = (
        s >= min_slope_mb_s
        and growth >= min_growth_mb
        and frac >= min_nondecreasing
        and floor_rises
    )
    return {
        "status": "suspicious" if suspicious else "normal",
        "evidence": {
            "samples": len(ys),
            "duration_s": round(xs[-1], 1),
            "slope_mb_s": round(s, 2),
            "start_rss_mb": round(ys[0], 1),
            "end_rss_mb": round(ys[-1], 1),
            "growth_mb": round(growth, 1),
            "nondecreasing": round(frac, 2),
            "floor_rises": floor_rises,
        },
        "note": "growth pattern only, not a confirmed leak",
    }
def median(values):
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def detect_cpu_spike(points, threshold=70.0, min_run=5, min_samples=8):
    # points: list of (timestamp, cpu_percent). Looks for the longest stretch
    # at or above the threshold that lasts at least min_run samples.
    n = len(points)
    if n < min_samples:
        return {"status": "insufficient_data", "evidence": {"samples": n}}
    best = None
    i = 0
    while i < n:
        if points[i][1] >= threshold:
            j = i
            while j + 1 < n and points[j + 1][1] >= threshold:
                j += 1
            if j - i + 1 >= min_run and (best is None or j - i > best[1] - best[0]):
                best = (i, j)
            i = j + 1
        else:
            i += 1

    values = [c for _, c in points]
    if best is None:
        return {"status": "normal", "evidence": {
            "samples": n, "peak_cpu": round(max(values), 1),
            "mean_cpu": round(sum(values) / n, 1),
        }}
    i, j = best
    run = values[i:j + 1]
    before = values[:i]
    baseline = median(before) if len(before) >= 3 else None
    kind = "jump" if baseline is not None and baseline < threshold / 2 else "sustained"
    return {"status": "spike", "evidence": {
        "kind": kind,
        "start_ts": points[i][0],
        "end_ts": points[j][0],
        "duration_s": round(points[j][0] - points[i][0], 1),
        "mean_cpu": round(sum(run) / len(run), 1),
        "peak_cpu": round(max(run), 1),
        "baseline_cpu": None if baseline is None else round(baseline, 1),
        "ongoing": j == n - 1,
        "samples": n,
    }}


def scan_memory_growth(points, window=30, step=5, **kw):
    # slides detect_memory_growth over the whole run, so growth that stopped
    # earlier (a plateau after a climb) is still found
    n = len(points)
    starts = list(range(0, max(1, n - window + 1), step))
    if n > window and (n - window) not in starts:
        starts.append(n - window)
    hits = []
    for s in starts:
        r = detect_memory_growth(points[s:s + window], window=window, **kw)
        if r["status"] == "suspicious":
            hits.append((s, r))
    if not hits:
        return detect_memory_growth(points, window=window, **kw)

    best = max(hits, key=lambda h: h[1]["evidence"]["slope_mb_s"])[1]
    first = points[hits[0][0]]
    last = points[min(hits[-1][0] + window, n) - 1]
    evidence = dict(best["evidence"])
    evidence.update({
        "start_ts": first[0],
        "end_ts": last[0],
        "interval_start_rss_mb": round(first[1] / MB, 1),
        "interval_end_rss_mb": round(last[1] / MB, 1),
        "interval_growth_mb": round((last[1] - first[1]) / MB, 1),
    })
    return {"status": "suspicious", "evidence": evidence, "note": best["note"]}


def detect_repeated_failures(samples, min_total=20, min_seconds=3):
    # samples: list of (timestamp, data) from the syscall recorder
    agg = {}
    for ts, d in samples:
        for f in d.get("failures", []):
            key = (f["name"], f["errno"], f["target"])
            a = agg.setdefault(key, {
                "name": f["name"], "errno": f["errno"], "target": f["target"],
                "benign": f["benign"], "total": 0, "seconds": 0,
                "first_ts": ts, "last_ts": ts,
            })
            a["total"] += f["count"]
            a["seconds"] += 1
            a["last_ts"] = ts
    hits = [a for a in agg.values() if a["total"] >= min_total and a["seconds"] >= min_seconds]
    hits.sort(key=lambda a: a["total"], reverse=True)
    return {
        "repeated": [a for a in hits if not a["benign"]],
        "routine": [a for a in hits if a["benign"]],
    }