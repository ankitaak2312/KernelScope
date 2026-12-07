from app.services.thread_watch import compare, first_blocked_ts, label


def row(tid, state="S", kind="sleep", blocked=0.0, main=False):
    labels = {"S": "sleeping", "R": "running"}
    return {"tid": tid, "is_main": main, "state": state,
            "state_label": labels[state], "wait_kind": kind, "blocked_for": blocked}


def snap(ts, *rows):
    return {"ts": ts, "threads": list(rows)}


def deadlock_history():
    main = lambda k="futex", b=0.0: row(1, kind=k, blocked=b, main=True)
    return [
        snap(0.0, main(b=0), row(2, kind="sleep"), row(3, kind="sleep")),
        snap(1.0, main(b=1), row(2, kind="futex", blocked=0.0), row(3, kind="futex", blocked=0.0)),
        snap(2.0, main(b=2), row(2, kind="futex", blocked=1.0), row(3, kind="futex", blocked=1.0)),
        snap(3.0, main(b=3), row(2, kind="futex", blocked=2.0), row(3, kind="futex", blocked=2.0)),
        snap(4.0, main(b=4), row(2, kind="futex", blocked=3.0), row(3, kind="futex", blocked=3.0)),
    ]


def test_first_blocked_ts_ignores_main_thread():
    assert first_blocked_ts(deadlock_history(), min_blocked=2.0) == 3.0
    only_main = [snap(0.0, row(1, kind="futex", blocked=50, main=True))]
    assert first_blocked_ts(only_main) is None


def test_compare_defaults_to_before_blocking_and_now():
    r = compare(deadlock_history())
    assert r["before_ts"] == 0.0
    assert r["after_ts"] == 4.0
    changes = {c["tid"]: c for c in r["changes"]}
    assert changes[2] == {"tid": 2, "before": "sleeping (sleep)", "after": "sleeping (futex)"}
    assert 3 in changes


def test_compare_explicit_times_pick_nearest():
    r = compare(deadlock_history(), before=1.2, after=2.9)
    assert r["before_ts"] == 1.0
    assert r["after_ts"] == 3.0


def test_compare_never_blocked_uses_first_snapshot():
    h = [snap(0.0, row(2)), snap(1.0, row(2))]
    r = compare(h)
    assert r["before_ts"] == 0.0
    assert r["changes"] == []


def test_compare_reports_threads_that_appear_or_vanish():
    h = [snap(0.0, row(2)), snap(1.0, row(2), row(3))]
    r = compare(h)
    assert r["changes"] == [{"tid": 3, "before": "absent", "after": "sleeping (sleep)"}]


def test_compare_empty():
    assert compare([]) is None


def test_label():
    assert label(None) == "absent"
    assert label(row(1, kind="none")) == "sleeping"

def test_already_blocked_when_watching_started():
    h = [
        snap(0.0, row(1, kind="futex", main=True), row(2, kind="futex"), row(3, kind="futex")),
        snap(1.0, row(1, kind="futex", main=True), row(2, kind="futex", blocked=1.0), row(3, kind="futex", blocked=1.0)),
    ]
    r = compare(h)
    assert r["already_blocked"] is True
    assert r["changes"] == []


def test_not_already_blocked_when_transition_was_seen():
    assert compare(deadlock_history())["already_blocked"] is False 