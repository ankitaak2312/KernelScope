from app.analyzers.anomalies import detect_memory_growth

MB = 1024 * 1024


def series(values_mb):
    return [(1000.0 + i, v * MB) for i, v in enumerate(values_mb)]


def status(values_mb):
    return detect_memory_growth(series(values_mb))["status"]


def test_rising():
    assert status([100 + 10 * i for i in range(30)]) == "suspicious"


def test_flat():
    assert status([100] * 30) == "normal"


def test_noisy_flat():
    assert status([100 + (i % 3 - 1) * 0.5 for i in range(30)]) == "normal"


def test_sawtooth():
    # allocate then free, repeating
    assert status([100 + 10 * (i % 10) for i in range(30)]) == "normal"


def test_slow_growth():
    assert status([100 + 0.1 * i for i in range(30)]) == "normal"


def test_too_few_samples():
    r = detect_memory_growth(series([100, 110, 120]))
    assert r["status"] == "insufficient_data"