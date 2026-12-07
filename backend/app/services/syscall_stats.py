import re

from app.services.syscall_categories import categorize

QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')

# calls whose first quoted argument is a file path
PATH_CALLS = {
    "open", "openat", "openat2", "creat", "stat", "lstat", "newfstatat",
    "statx", "access", "faccessat", "faccessat2", "execve", "unlink",
    "unlinkat", "mkdir", "mkdirat", "rmdir", "readlink", "readlinkat",
    "chdir", "chmod", "truncate", "statfs", "utimensat",
}


def only_calls(items):
    return [i for i in items if i.get("kind") == "call"]


def by_category(calls):
    out = {}
    for c in calls:
        cat = categorize(c["name"])
        row = out.setdefault(cat, {"count": 0, "time": 0.0, "failures": 0})
        row["count"] += 1
        row["time"] += c["duration"] or 0.0
        if not c["ok"]:
            row["failures"] += 1
    return out


def by_syscall(calls):
    out = {}
    for c in calls:
        row = out.setdefault(
            c["name"],
            {"name": c["name"], "category": categorize(c["name"]),
             "count": 0, "total_time": 0.0, "failures": 0},
        )
        row["count"] += 1
        row["total_time"] += c["duration"] or 0.0
        if not c["ok"]:
            row["failures"] += 1
    rows = list(out.values())
    for r in rows:
        r["mean_time"] = r["total_time"] / r["count"]
        r["failure_rate"] = r["failures"] / r["count"]
    return sorted(rows, key=lambda r: r["count"], reverse=True)


def slowest(calls, n=10):
    timed = [c for c in calls if c["duration"] is not None]
    timed.sort(key=lambda c: c["duration"], reverse=True)
    return [
        {"name": c["name"], "duration": c["duration"], "ts": c["ts"],
         "args": c["args"][:80]}
        for c in timed[:n]
    ]


# failures that almost every program triggers on its own
BENIGN = [
    ("access", "ENOENT", "/etc/ld.so.preload"),
    ("openat", "ENOENT", "/usr/lib/locale"),
    ("openat", "ENOENT", "/usr/share/locale"),
    ("wait4", "ECHILD", ""),
    ("ioctl", "ENOTTY", ""),
    ("lseek", "ESPIPE", ""),
]


def fail_target(c):
    # file path for path calls, empty otherwise
    if c["name"] in PATH_CALLS:
        m = QUOTED.search(c["args"])
        if m:
            return m.group(1)
    return ""


def is_benign(name, errno, target):
    return any(name == n and errno == e and sub in target for n, e, sub in BENIGN)


def failures(calls):
    out = {}
    for c in calls:
        if c["ok"]:
            continue
        target = fail_target(c)
        key = (c["name"], c["errno"], target)
        row = out.setdefault(key, {
            "name": c["name"], "errno": c["errno"], "target": target,
            "benign": is_benign(c["name"], c["errno"], target),
            "count": 0, "example": c["args"][:80],
        })
        row["count"] += 1
    return sorted(out.values(), key=lambda r: r["count"], reverse=True)


def repeated_failures(calls, min_count=5, window=10.0):
    # same syscall, errno and target failing at least min_count times inside the window
    groups = {}
    for c in calls:
        if not c["ok"]:
            groups.setdefault((c["name"], c["errno"], fail_target(c)), []).append(c)
    found = []
    for (name, errno, target), items in groups.items():
        items.sort(key=lambda c: c["ts"])
        best, j = 0, 0
        for i in range(len(items)):
            while items[i]["ts"] - items[j]["ts"] > window:
                j += 1
            best = max(best, i - j + 1)
        if best >= min_count:
            found.append({
                "name": name, "errno": errno, "target": target,
                "benign": is_benign(name, errno, target),
                "total": len(items), "max_in_window": best, "window_s": window,
                "first_ts": items[0]["ts"], "last_ts": items[-1]["ts"],
                "example": items[0]["args"][:80],
            })
    return sorted(found, key=lambda r: r["total"], reverse=True)

def files_accessed(calls):
    out = {}
    for c in calls:
        if c["name"] not in PATH_CALLS:
            continue
        m = QUOTED.search(c["args"])
        if not m:
            continue
        row = out.setdefault(m.group(1), {"path": m.group(1), "ok": 0, "failed": 0})
        row["ok" if c["ok"] else "failed"] += 1
    return sorted(out.values(), key=lambda r: r["ok"] + r["failed"], reverse=True)


def timeline(calls, bucket=1.0):
    if not calls:
        return []
    t0 = min(c["ts"] for c in calls)
    out = {}
    for c in calls:
        b = int((c["ts"] - t0) // bucket)
        row = out.setdefault(b, {"t": round(t0 + b * bucket, 3)})
        cat = categorize(c["name"])
        row[cat] = row.get(cat, 0) + 1
    return [out[k] for k in sorted(out)]


def summarize(items, top=10):
    calls = only_calls(items)
    return {
        "total_calls": len(calls),
        "total_time": sum(c["duration"] or 0.0 for c in calls),
        "by_category": by_category(calls),
        "by_syscall": by_syscall(calls)[:top],
        "slowest": slowest(calls, top),
        "failures": failures(calls),
        "repeated_failures": repeated_failures(calls),
        "files": files_accessed(calls),
    }
def aggregate_interval(calls, top=10):
    # small summary of the calls seen in one sampling interval
    cats, memory, fails = {}, {}, {}
    for c in calls:
        cat = categorize(c["name"])
        cats[cat] = cats.get(cat, 0) + 1
        if cat == "memory":
            memory[c["name"]] = memory.get(c["name"], 0) + 1
        if not c["ok"]:
            target = fail_target(c)
            row = fails.setdefault((c["name"], c["errno"], target), {
                "name": c["name"], "errno": c["errno"], "target": target,
                "benign": is_benign(c["name"], c["errno"], target), "count": 0,
            })
            row["count"] += 1
    ranked = sorted(fails.values(), key=lambda r: r["count"], reverse=True)
    return {
        "total": len(calls),
        "by_category": cats,
        "memory_calls": memory,
        "failed": sum(r["count"] for r in fails.values()),
        "failures": ranked[:top],
    }