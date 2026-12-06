NOTE = "waiting alone does not prove a deadlock"


def blocked_report(threads, min_seconds=10.0, max_cpu=1.0):
    # the main thread usually waits for the workers (pthread_join), so it is
    # only judged when there are no other threads
    workers = [t for t in threads if not t["is_main"]]
    candidates = workers if workers else threads
    found = [
        t for t in candidates
        if t["wait_kind"] == "futex"
        and t["blocked_for"] >= min_seconds
        and t["cpu_percent"] <= max_cpu
    ]
    return {
        "status": "suspicious_waiting" if found else "none",
        "threshold_s": min_seconds,
        "threads": [
            {"tid": t["tid"], "name": t["name"], "is_main": t["is_main"],
             "blocked_for": t["blocked_for"], "wchan": t["wchan"]}
            for t in found
        ],
        "note": NOTE,
    }