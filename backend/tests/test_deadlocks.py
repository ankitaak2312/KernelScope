import networkx as nx

from app.analyzers.deadlocks import (
    LockTracker, analyze, build_graph, graph_dict, parse_event,
)


def tracker_from(lines):
    t = LockTracker()
    for line in lines:
        e = parse_event(line)
        assert e, line
        t.apply(e)
    return t


def thread(tid, kind="futex", blocked=20.0, cpu=0.0, main=False):
    return {"tid": tid, "name": "w", "is_main": main, "state": "S",
            "wait_kind": kind, "wchan": "futex_wait_queue", "cpu_percent": cpu,
            "blocked_for": blocked}


TWO_THREAD_CYCLE = [
    "1.0 10 wait A", "1.1 10 acquire A",
    "1.2 11 wait B", "1.3 11 acquire B",
    "2.0 10 wait B", "2.1 11 wait A",
]


def test_parse_event():
    e = parse_event("1796578134.134818 120 wait A")
    assert e == {"ts": 1796578134.134818, "tid": 120, "event": "wait", "lock": "A"}
    assert parse_event("garbage") is None
    assert parse_event("1.0 x wait A") is None
    assert parse_event("1.0 5 smell A") is None


def test_tracker_state():
    t = tracker_from(TWO_THREAD_CYCLE)
    assert t.owners == {"A": 10, "B": 11}
    assert t.waiting == {10: "B", 11: "A"}
    t.apply(parse_event("3.0 11 release B"))
    assert "B" not in t.owners


def test_two_thread_cycle_confirmed():
    r = analyze(tracker_from(TWO_THREAD_CYCLE), [thread(1, main=True), thread(10), thread(11)])
    assert r["status"] == "confirmed"
    assert sorted(r["cycles"][0], key=str) == sorted([10, 11, "A", "B"], key=str)
    assert any("thread 10 waits for lock B held by thread 11" in e for e in r["evidence"])
    assert all(e["in_cycle"] for e in r["graph"]["edges"])


def test_three_thread_cycle():
    lines = [
        "1 10 acquire A", "1 11 acquire B", "1 12 acquire C",
        "2 10 wait B", "2 11 wait C", "2 12 wait A",
    ]
    r = analyze(tracker_from(lines), [thread(10), thread(11), thread(12)])
    assert r["status"] == "confirmed"
    assert len(r["graph"]["nodes"]) == 6


def test_chain_without_cycle_is_none():
    lines = ["1 10 acquire A", "1 11 acquire B", "2 10 wait B"]
    r = analyze(tracker_from(lines), [thread(10), thread(11, kind="sleep", blocked=0)])
    assert r["status"] == "none"
    assert "no wait-for cycle" in r["evidence"][0]


def test_waiting_for_lock_held_by_running_thread_is_none():
    lines = ["1 10 acquire A", "2 11 wait A"]
    r = analyze(tracker_from(lines), [thread(10, kind="none", blocked=0, cpu=90), thread(11)])
    assert r["status"] == "none"


def test_cycle_but_not_blocked_yet_is_only_suspected():
    r = analyze(tracker_from(TWO_THREAD_CYCLE), [thread(10, blocked=0.0), thread(11, blocked=0.0)])
    assert r["status"] == "suspected"


def test_no_log_blocked_workers_is_suspected():
    r = analyze(LockTracker(), [thread(1, main=True), thread(10), thread(11)])
    assert r["status"] == "suspected"
    assert r["ownership_available"] is False
    assert any("no lock ownership data" in e for e in r["evidence"])


def test_no_log_single_blocked_worker_is_none():
    r = analyze(LockTracker(), [thread(1, main=True), thread(10)])
    assert r["status"] == "none"


def test_graph_dict_marks_cycle_edges():
    g = build_graph({"A": 1}, {2: "A", 1: "B"})
    cycles = list(nx.simple_cycles(g))
    assert cycles == []
    d = graph_dict(g, cycles)
    assert not any(e["in_cycle"] for e in d["edges"])


def test_tracker_reads_file_incrementally(tmp_path):
    path = tmp_path / "locks.log"
    path.write_text("1.0 10 acquire A\n1.1 11 wa")
    t = LockTracker(str(path))
    t.update()
    assert t.owners == {"A": 10}
    assert t.waiting == {}
    with open(path, "a") as f:
        f.write("it A\n")
    t.update()
    assert t.waiting == {11: "A"}
    assert t.events == 2