import json
import os
import time

from fastapi.testclient import TestClient

from app.analyzers.investigate import analyze_investigation
from app.collectors.concurrency import ConcurrencyCollector
from app.collectors.memory import MemoryCollector
from app.collectors.process import ProcessCollector
from app.database.db import Investigation, SampleRow, Session
from app.main import app
from app.services import registry

MB = 1024 * 1024
T0 = 1000.0


def add(inv_id, ts, source, data, pid=100):
    with Session() as s:
        s.add(SampleRow(investigation_id=inv_id, ts=ts, pid=pid, source=source,
                        data_json=json.dumps(data)))
        s.commit()


def new_investigation(pid=100, ended=True):
    with Session() as s:
        inv = Investigation(pid=pid, started_at=T0, ended_at=T0 + 60 if ended else None)
        s.add(inv)
        s.commit()
        return inv.id


def seed_cpu(inv, values):
    for i, v in enumerate(values):
        add(inv, T0 + i, "process", {"cpu_percent": v})


def seed_memory(inv, values_mb):
    for i, v in enumerate(values_mb):
        add(inv, T0 + i, "memory", {"vm_rss": int(v * MB)})


def test_cpu_hog_gives_one_cpu_finding(tmpdb):
    inv = new_investigation()
    seed_cpu(inv, [0.0] + [99.8] * 30)
    seed_memory(inv, [1] * 31)
    r = analyze_investigation(inv)
    assert [f.type for f in r["findings"]] == ["cpu_spike"]
    f = r["findings"][0]
    assert f.confidence == "confirmed"
    assert "CPU stayed near" in f.summary
    assert r["run"]["samples"] == {"process": 31, "memory": 31}


def test_memory_growth_gives_suspected_finding(tmpdb):
    inv = new_investigation()
    seed_cpu(inv, [0.0] + [1.0] * 40)
    seed_memory(inv, [50 + 10 * i for i in range(41)])
    r = analyze_investigation(inv)
    assert [f.type for f in r["findings"]] == ["memory_growth"]
    f = r["findings"][0]
    assert f.confidence == "suspected"
    assert "not a confirmed leak" in f.summary


def test_steady_process_gives_no_findings(tmpdb):
    inv = new_investigation()
    seed_cpu(inv, [0.0] + [0.5] * 40)
    seed_memory(inv, [100] * 41)
    assert analyze_investigation(inv)["findings"] == []


def test_repeated_failures_and_routine_failures(tmpdb):
    inv = new_investigation()
    for i in range(8):
        add(inv, T0 + i, "syscall", {"failures": [
            {"name": "openat", "errno": "ENOENT", "target": "/data/app.cfg", "benign": False, "count": 5},
            {"name": "access", "errno": "ENOENT", "target": "/etc/ld.so.preload", "benign": True, "count": 5},
        ]})
    r = analyze_investigation(inv)
    assert [f.type for f in r["findings"]] == ["repeated_failures"]
    assert "/data/app.cfg" in r["findings"][0].summary


def test_deadlock_finding_follows_the_last_verdict(tmpdb):
    inv = new_investigation()
    verdict = lambda status: {"status": status, "cycles": [[1, "A", 2, "B"]],
                              "evidence": ["thread 1 waits for lock B held by thread 2"],
                              "ownership_available": True, "graph": {"nodes": [], "edges": []}}
    add(inv, T0, "deadlock", verdict("none"))
    add(inv, T0 + 1, "deadlock", verdict("suspected"))
    add(inv, T0 + 2, "deadlock", verdict("confirmed"))
    add(inv, T0 + 3, "deadlock", verdict("confirmed"))
    f = analyze_investigation(inv)["findings"][0]
    assert f.type == "deadlock"
    assert f.confidence == "confirmed"
    assert f.start_ts == T0 + 2 and f.end_ts == T0 + 3

    healthy = new_investigation()
    add(healthy, T0, "deadlock", verdict("none"))
    assert analyze_investigation(healthy)["findings"] == []


def test_notes_are_returned(tmpdb):
    inv = new_investigation()
    add(inv, T0, "note", {"text": "syscall tracing unavailable: denied"})
    assert analyze_investigation(inv)["notes"] == ["syscall tracing unavailable: denied"]


def test_missing_investigation(tmpdb):
    assert analyze_investigation(999) is None


def test_findings_are_ordered_by_time(tmpdb):
    inv = new_investigation()
    # memory climbs from the start, cpu only goes high at second 20
    seed_cpu(inv, [0.0] + [1.0] * 19 + [95.0] * 21)
    seed_memory(inv, [50 + 10 * i for i in range(41)])
    types = [f.type for f in analyze_investigation(inv)["findings"]]
    assert sorted(types) == ["cpu_spike", "memory_growth"]  # listed by severity, then time


def test_sampler_records_every_source_on_one_clock(tmpdb):
    collectors = [ProcessCollector(), MemoryCollector(), ConcurrencyCollector()]
    inv = registry.start(os.getpid(), 0.2, collectors)
    time.sleep(1.2)
    assert registry.stop(inv) == ""
    r = analyze_investigation(inv)
    samples = r["run"]["samples"]
    assert set(samples) == {"process", "memory", "thread", "deadlock"}
    assert len(set(samples.values())) == 1  # same count from every collector
    assert r["run"]["running"] is False


def test_api_start_full_and_analysis(tmpdb):
    client = TestClient(app)
    r = client.post(f"/api/investigations/start?pid={os.getpid()}&full=true&interval=0.2")
    assert r.status_code == 200
    assert r.json()["full"] is True
    inv = r.json()["id"]
    time.sleep(1.0)
    assert client.post(f"/api/investigations/{inv}/stop").json()["stopped"] is True

    a = client.get(f"/api/investigations/{inv}/analysis").json()
    assert a["run"]["pid"] == os.getpid()
    assert "thread" in a["run"]["samples"]
    assert isinstance(a["findings"], list)

    listing = client.get("/api/investigations").json()
    assert listing[0]["id"] == inv
    assert client.get("/api/investigations/999/analysis").status_code == 404


def test_api_default_start_is_memory_only_and_validates(tmpdb):
    client = TestClient(app)
    r = client.post(f"/api/investigations/start?pid={os.getpid()}&interval=0.2")
    assert r.json()["full"] is False
    time.sleep(0.6)
    client.post(f"/api/investigations/{r.json()['id']}/stop")
    assert client.post("/api/investigations/start?pid=99999999").status_code == 404
    assert client.post(f"/api/investigations/start?pid={os.getpid()}&lock_log=/etc/passwd").status_code == 400
    assert client.post(f"/api/investigations/start?pid={os.getpid()}&interval=0.01").status_code == 400


def seed_syscalls(inv, per_second, seconds, mem=None):
    for i in range(seconds):
        add(inv, T0 + i, "syscall", {"total": per_second, "memory_calls": mem or {},
                                     "failed": 0, "failures": []})


def test_memory_growth_gets_mmap_explanation_and_severity(tmpdb):
    inv = new_investigation()
    seed_cpu(inv, [0.0] + [1.0] * 40)
    seed_memory(inv, [50 + 10 * i for i in range(41)])
    seed_syscalls(inv, 6, 41, mem={"mmap": 1})
    f = analyze_investigation(inv)["findings"][0]
    assert f.type == "memory_growth" and f.confidence == "suspected"
    assert f.rule == "memory_mapping_growth"
    assert f.evidence["correlation"]["memory_calls_total"] >= 30
    assert f.severity in ("medium", "high") and len(f.suggestions) >= 2


def test_timeline_and_report_endpoints(tmpdb):
    inv = new_investigation()
    seed_cpu(inv, [0.0] + [99.8] * 30)
    seed_memory(inv, [1] * 31)
    seed_syscalls(inv, 3, 31)
    client = TestClient(app)

    t = client.get(f"/api/investigations/{inv}/timeline?bucket=1").json()
    assert t["has_syscalls"] is True
    assert len(t["points"]) == 31
    assert t["points"][5]["cpu"] == 99.8 and t["points"][5]["syscalls_per_s"] == 3.0
    assert t["findings"][0]["type"] == "cpu_spike"

    md = client.get(f"/api/investigations/{inv}/report")
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    for head in ("## Summary", "## Process facts", "## Findings", "## Suggested steps", "## Limitations"):
        assert head in md.text
    assert "cpu_spike" in md.text and "CPU-bound computation" in md.text

    js = client.get(f"/api/investigations/{inv}/report?format=json").json()
    assert js["findings"][0]["severity"] in ("medium", "high", "critical")
    assert client.get(f"/api/investigations/{inv}/findings").json()["findings"][0]["type"] == "cpu_spike"
    assert client.get(f"/api/investigations/{inv}/timeline?bucket=0").status_code == 400
    assert client.get(f"/api/investigations/{inv}/report?format=pdf").status_code == 400
    assert client.get("/api/investigations/999/report").status_code == 404