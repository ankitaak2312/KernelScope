# Severity = magnitude + duration + ongoing, minus one if only suspected.
# Criteria are written down in docs/severity.md. Confidence is never changed here.

LEVELS = ["info", "low", "medium", "high", "critical"]
MAX_LEVEL = {"repeated_failures": "high", "memory_growth": "high"}  # type caps
ONGOING_SLACK = 3.0  # seconds


def duration_points(s):
    return 0 if s < 10 else 1 if s < 30 else 2 if s < 120 else 3


def magnitude_points(f):
    e = f.evidence
    if f.type == "cpu_spike":
        m = e.get("mean_cpu", 0)
        return 3 if m >= 95 else 2 if m >= 85 else 1
    if f.type == "memory_growth":
        g = e.get("interval_growth_mb", 0)
        return 3 if g >= 1000 else 2 if g >= 200 else 1 if g >= 50 else 0
    if f.type == "repeated_failures":
        t = e.get("total", 0)
        return 3 if t >= 1000 else 2 if t >= 200 else 1 if t >= 50 else 0
    return 0


def level_for(score):
    return "info" if score <= 1 else "low" if score == 2 else "medium" if score <= 4 \
        else "high" if score <= 6 else "critical"


def score_finding(f, last_sample_at):
    if f.type == "deadlock":
        # a deadlock never clears by itself, so magnitude and duration do not apply
        sev = "critical" if f.confidence == "confirmed" else "high"
        return sev, f"deadlock {f.confidence}: threads stay stuck until restarted"
    dur = max(f.end_ts - f.start_ts, 0.0)
    mag, dp = magnitude_points(f), duration_points(dur)
    ongoing = 1 if f.end_ts >= last_sample_at - ONGOING_SLACK else 0
    penalty = 1 if f.confidence == "suspected" else 0
    score = max(mag + dp + ongoing - penalty, 0)
    sev = level_for(score)
    cap = MAX_LEVEL.get(f.type)
    if cap and LEVELS.index(sev) > LEVELS.index(cap):
        sev = cap
    return sev, (f"magnitude {mag} + duration {dp} ({dur:.0f} s) + ongoing {ongoing}"
                 f" - suspected {penalty} = {score}")


SUGGESTIONS = {
    "memory_growth": [
        "Run the program under valgrind --leak-check=full (or heaptrack) and look for blocks that are never freed",
        "Compare pmap -x <pid> a minute apart to see which mapping (heap or anonymous) is growing",
        "Keep watching: a cache that plateaus is not a leak, steady growth to the end is",
    ],
    "cpu_spike": [
        "Find the hot code with perf top -p <pid> (or perf record -g -p <pid>)",
        "Take a few stack samples with gdb -p <pid> -batch -ex 'thread apply all bt' and look for the same frame",
        "Check for a busy-wait loop that should sleep or block",
    ],
    "cpu_spike:cpu_syscall_heavy": [
        "Count calls with strace -c -f -p <pid> to see which system call dominates",
        "Look for a polling loop (tiny reads, zero-timeout poll) and switch to a blocking wait",
        "Batch small reads and writes into larger ones",
    ],
    "repeated_failures": [
        "Trace just the failing call with strace -f -e trace=openat -p <pid>",
        "Check the path exists and its permissions with ls -l and namei -l",
        "Check the retry loop: add a backoff or stop after a few attempts",
    ],
    "deadlock": [
        "Check lock acquisition order: every thread should take locks in one global order",
        "Get stacks for all threads (gdb thread apply all bt) and see where each is waiting",
        "Use pthread_mutex_trylock with a timeout, or build with -fsanitize=thread to catch lock-order inversions",
    ],
}


def suggestions_for(f):
    return list(SUGGESTIONS.get(f"{f.type}:{f.rule}") or SUGGESTIONS.get(f.type, []))


def apply_severity(findings, last_sample_at):
    for f in findings:
        f.severity, f.severity_reason = score_finding(f, last_sample_at)
        f.suggestions = suggestions_for(f)
    findings.sort(key=lambda f: (-LEVELS.index(f.severity), f.start_ts))
    return findings