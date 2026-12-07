from app.analyzers.severity import LEVELS, apply_severity
from app.models.finding import Finding

T0 = 1000.0


def f(type, confidence, dur=44, **ev):
    return Finding(type=type, confidence=confidence, start_ts=T0, end_ts=T0 + dur,
                   summary="s", evidence=ev)


def test_confidence_is_never_changed_and_suspected_never_critical():
    items = [
        f("memory_growth", "suspected", dur=300, interval_growth_mb=5000),
        f("deadlock", "suspected"),
        f("cpu_spike", "confirmed", mean_cpu=99),
    ]
    apply_severity(items, T0 + 44)
    by = {i.type: i for i in items}
    assert by["memory_growth"].confidence == "suspected"
    assert by["deadlock"].confidence == "suspected"
    assert LEVELS.index(by["memory_growth"].severity) <= LEVELS.index("high")
    assert by["deadlock"].severity == "high"


def test_deadlock_confirmed_is_critical_and_cpu_hog_is_high():
    items = [f("deadlock", "confirmed"), f("cpu_spike", "confirmed", mean_cpu=97)]
    apply_severity(items, T0 + 44)
    assert items[0].type == "deadlock" and items[0].severity == "critical"
    assert items[1].severity == "high"


def test_finished_event_scores_lower_than_ongoing():
    a = f("cpu_spike", "confirmed", mean_cpu=90)
    b = f("cpu_spike", "confirmed", mean_cpu=90)
    apply_severity([a], T0 + 44)
    apply_severity([b], T0 + 200)
    assert LEVELS.index(b.severity) < LEVELS.index(a.severity)


def test_every_finding_type_has_two_or_more_suggestions_and_a_reason():
    items = [
        f("cpu_spike", "confirmed", mean_cpu=90),
        f("memory_growth", "suspected", interval_growth_mb=100),
        f("repeated_failures", "confirmed", total=100),
        f("deadlock", "confirmed"),
    ]
    apply_severity(items, T0 + 44)
    for i in items:
        assert len(i.suggestions) >= 2
        assert i.severity_reason


def test_sorted_most_severe_first():
    items = [f("repeated_failures", "confirmed", total=60), f("deadlock", "confirmed")]
    apply_severity(items, T0 + 44)
    assert [i.type for i in items] == ["deadlock", "repeated_failures"]