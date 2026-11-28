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