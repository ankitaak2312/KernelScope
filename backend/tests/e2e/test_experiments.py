"""End-to-end check of the investigation engine against the experiment programs.

Each case launches one experiment, starts a real investigation through the
same API routes the dashboard uses, polls the engine until the expected finding
appears (or the observation window ends), stops, and checks the findings.
The negative controls (memory_steady, deadlock_free, threads_busy) run for a
full window and must produce no findings at all.

Every case runs once and is shared by the tests that look at it.

Run from backend/:  pytest -m e2e -v      (about 2 minutes, Linux only, needs gcc)
Syscall checks need strace and ptrace permission; without them they are
skipped with the reason, and every other check still runs.
"""
import os
import platform
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.database import db
from app.main import app
from app.collectors.syscalls import StraceRunner
from app.services import registry, syscall_session

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(platform.system() != "Linux", reason="reads /proc, Linux only"),
]

ROOT = Path(__file__).resolve().parents[3]  # e2e -> tests -> backend -> repo root
EXPERIMENTS = ROOT / "experiments"
BIN = EXPERIMENTS / "bin"
SECTIONS = ["## Summary", "## Process facts", "## Findings", "## Suggested steps", "## Limitations"]


# ---------- fixtures ----------

@pytest.fixture(scope="module")
def binaries():
    if shutil.which("gcc") is None:
        pytest.skip("gcc is needed to build the experiment programs")
    r = subprocess.run(["bash", str(EXPERIMENTS / "build.sh")], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.fail(f"experiments/build.sh failed:\n{r.stdout}\n{r.stderr}")
    return BIN


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    # a throwaway database, so an e2e run never touches kernelscope.db
    path = tmp_path_factory.mktemp("e2e") / "e2e.db"
    eng = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    db.Base.metadata.create_all(eng)
    db.Session.configure(bind=eng)
    syscall_session.runner_factory = StraceRunner  # unit tests swap in a fake runner
    yield TestClient(app)
    registry.stop_all()
    syscall_session.stop_all()
    db.Session.configure(bind=db.engine)
    eng.dispose()


@pytest.fixture(scope="module")
def run(client, binaries):
    cache = {}

    def go(name):
        if name not in cache:
            cache[name] = CASES[name](client)
        return cache[name]

    return go


# ---------- helpers ----------

class Experiment:
    """Starts one experiment program and waits until it prints its pid line."""

    def __init__(self, name, *args, lock_log=None):
        self.out = tempfile.NamedTemporaryFile(prefix=f"ks_e2e_{name}_", suffix=".out", delete=False)
        env = dict(os.environ)
        if lock_log:
            env["KS_LOCKLOG"] = lock_log
        self.proc = subprocess.Popen(
            [str(BIN / name), *map(str, args)],
            stdout=self.out, stderr=subprocess.STDOUT, env=env, start_new_session=True,
        )
        self.pid = self.proc.pid
        deadline = time.time() + 10
        while "pid" not in self.output():  # printed once the program is set up
            if self.proc.poll() is not None or time.time() > deadline:
                self.close()
                raise RuntimeError(f"{name} did not start: {self.output()!r}")
            time.sleep(0.05)

    def output(self):
        return Path(self.out.name).read_text(errors="replace")

    def close(self):
        # The test harness started this program, so the harness also ends it.
        # KernelScope itself never signals the processes it watches.
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
        code = self.proc.wait(timeout=5)
        text = self.output()
        self.out.close()
        os.unlink(self.out.name)
        return code, text

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.result = self.close()


def lock_log_path():
    # the API only accepts lock logs under /tmp
    fd, path = tempfile.mkstemp(prefix="ks_e2e_", suffix=".locks.log", dir="/tmp")
    os.close(fd)
    return path


def investigate(client, pid, seconds, until=None, syscalls=False, lock_log=None):
    """Runs one investigation and returns the final analysis.

    Polls once a second and stops early when until(analysis) is true or the
    process has exited. Without until, it observes for the whole window.
    """
    params = {"pid": pid, "full": True, "syscalls": syscalls}
    if lock_log:
        params["lock_log"] = lock_log
    r = client.post("/api/investigations/start", params=params)
    assert r.status_code == 200, r.text
    inv = r.json()["id"]
    deadline = time.time() + seconds
    try:
        while time.time() < deadline:
            time.sleep(1)
            a = client.get(f"/api/investigations/{inv}/analysis").json()
            if until and until(a):
                break
            if not a["run"]["running"]:
                break
    finally:
        client.post(f"/api/investigations/{inv}/stop")
    a = client.get(f"/api/investigations/{inv}/analysis").json()
    a["id"] = inv
    return a


def types(a):
    return sorted(f["type"] for f in a["findings"])


def one(a, kind):
    found = [f for f in a["findings"] if f["type"] == kind]
    assert len(found) == 1, f"expected one {kind} finding, got {types(a)}"
    return found[0]


def has(kind, confidence=None):
    return lambda a: any(
        f["type"] == kind and (confidence is None or f["confidence"] == confidence)
        for f in a["findings"]
    )


def traced(a):
    return a["run"]["samples"].get("syscall", 0) > 0


def skip_unless_traced(a):
    if not traced(a):
        why = "; ".join(a["notes"]) or "no syscall samples recorded"
        pytest.skip(f"syscall tracing was not possible here ({why}); see docs/ptrace.md")


def lock_log_tids(path):
    tids = set()
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) == 4:
                tids.add(int(parts[1]))
    return tids


# ---------- the cases (each runs once) ----------

def case_cpu_hog(client):
    with Experiment("cpu_hog") as e:
        a = investigate(client, e.pid, 25, until=has("cpu_spike"), syscalls=True)
    return SimpleNamespace(a=a, pid=e.pid)


def case_memory_growth(client):
    def ready(a):
        # wait for the growth finding, and for its correlation when syscalls are traced
        return has("memory_growth")(a) and (not traced(a) or any(f["rule"] for f in a["findings"]))

    with Experiment("memory_growth", 10, 400) as e:  # 10 MB per second, capped at 400 MB
        a = investigate(client, e.pid, 30, until=ready, syscalls=True)
    return SimpleNamespace(a=a, pid=e.pid)


def case_memory_steady(client):
    with Experiment("memory_steady") as e:  # allocates 100 MB once, then idles
        a = investigate(client, e.pid, 16, syscalls=True)
    return SimpleNamespace(a=a, pid=e.pid)


def case_deadlock_logged(client):
    log = lock_log_path()
    try:
        with Experiment("deadlock", lock_log=log) as e:
            a = investigate(client, e.pid, 20, until=has("deadlock", "confirmed"), lock_log=log)
            tids = lock_log_tids(log)
        return SimpleNamespace(a=a, pid=e.pid, log_tids=tids)
    finally:
        os.unlink(log)


def case_deadlock_unlogged(client):
    # same program, no lock log: the threshold for a suspicion is 10 s blocked
    with Experiment("deadlock") as e:
        a = investigate(client, e.pid, 25, until=has("deadlock"))
    return SimpleNamespace(a=a, pid=e.pid)


def case_deadlock_free(client):
    log = lock_log_path()
    try:
        with Experiment("deadlock_free", lock_log=log) as e:
            a = investigate(client, e.pid, 25, lock_log=log)  # ends when the program finishes
            deadline = time.time() + 15
            while e.proc.poll() is None and time.time() < deadline:
                time.sleep(0.2)
        code, output = e.result
        return SimpleNamespace(a=a, pid=e.pid, code=code, output=output)
    finally:
        os.unlink(log)


def case_threads_busy(client):
    log = lock_log_path()
    try:
        with Experiment("threads_busy", lock_log=log) as e:
            a = investigate(client, e.pid, 15, lock_log=log)
            events = len(lock_log_tids(log))
        return SimpleNamespace(a=a, pid=e.pid, log_threads=events)
    finally:
        os.unlink(log)


CASES = {
    "cpu_hog": case_cpu_hog,
    "memory_growth": case_memory_growth,
    "memory_steady": case_memory_steady,
    "deadlock_logged": case_deadlock_logged,
    "deadlock_unlogged": case_deadlock_unlogged,
    "deadlock_free": case_deadlock_free,
    "threads_busy": case_threads_busy,
}


# ---------- positive cases ----------

def test_cpu_hog_gives_a_cpu_spike_for_the_right_pid_and_nothing_else(run):
    r = run("cpu_hog")
    assert r.a["run"]["pid"] == r.pid
    assert types(r.a) == ["cpu_spike"]
    f = one(r.a, "cpu_spike")
    assert f["confidence"] == "confirmed"
    assert f["evidence"]["mean_cpu"] >= 70


def test_cpu_hog_is_explained_as_user_space_computation(run):
    r = run("cpu_hog")
    skip_unless_traced(r.a)
    f = one(r.a, "cpu_spike")
    assert f["rule"] == "cpu_user_space"
    assert f["evidence"]["correlation"]["syscalls_per_s"] < 100


def test_memory_growth_is_suspected_never_confirmed(run):
    r = run("memory_growth")
    assert r.a["run"]["pid"] == r.pid
    assert types(r.a) == ["memory_growth"]
    f = one(r.a, "memory_growth")
    assert f["confidence"] == "suspected"
    assert f["evidence"]["slope_mb_s"] > 0
    assert f["evidence"]["interval_growth_mb"] >= 50
    assert "not a confirmed leak" in f["summary"]


def test_memory_growth_is_correlated_with_memory_mapping_calls(run):
    r = run("memory_growth")
    skip_unless_traced(r.a)
    f = one(r.a, "memory_growth")
    assert f["rule"] == "memory_mapping_growth"
    assert f["confidence"] == "suspected"
    corr = f["evidence"]["correlation"]
    assert corr["memory_calls_total"] >= 5
    assert corr["rss_growth_mb"] > 0


def test_deadlock_with_lock_log_is_confirmed_with_the_cycle(run):
    r = run("deadlock_logged")
    assert types(r.a) == ["deadlock"]
    f = one(r.a, "deadlock")
    assert f["confidence"] == "confirmed"
    assert f["severity"] == "critical"
    assert f["evidence"]["ownership_available"] is True
    cycles = f["evidence"]["cycles"]
    assert cycles, "a confirmed deadlock must carry its wait-for cycle"
    in_cycle = {n for c in cycles for n in c if isinstance(n, int)}
    assert in_cycle == r.log_tids  # exactly the two threads from the lock log
    assert {n for c in cycles for n in c if isinstance(n, str)} == {"A", "B"}


def test_deadlock_without_lock_log_is_only_suspected(run):
    r = run("deadlock_unlogged")
    assert types(r.a) == ["deadlock"]
    f = one(r.a, "deadlock")
    assert f["confidence"] == "suspected"
    assert f["evidence"]["ownership_available"] is False
    assert f["evidence"]["cycles"] == []


# ---------- negative controls ----------

def test_memory_steady_control_has_no_findings(run):
    r = run("memory_steady")
    assert r.a["run"]["samples"].get("memory", 0) >= 10, "window too short to be a fair control"
    assert types(r.a) == []


def test_deadlock_free_control_finishes_with_no_findings(run):
    r = run("deadlock_free")
    assert r.code == 0 and "finished" in r.output, "deadlock_free must run to completion"
    assert types(r.a) == []


def test_threads_busy_control_has_no_findings(run):
    r = run("threads_busy")
    assert r.log_threads >= 2, "instrumentation should have logged the worker threads"
    assert r.a["run"]["samples"].get("thread", 0) >= 10
    assert types(r.a) == []


# ---------- rules that hold for every finding ----------

POSITIVE = ["cpu_hog", "memory_growth", "deadlock_logged", "deadlock_unlogged"]


@pytest.mark.parametrize("name", POSITIVE)
def test_every_finding_has_evidence_severity_and_suggestions(run, name):
    a = run(name).a
    assert a["findings"]
    for f in a["findings"]:
        assert f["confidence"] in ("confirmed", "suspected")
        assert f["severity"] in ("info", "low", "medium", "high", "critical")
        assert f["evidence"], f"{f['type']} has no evidence"
        assert len(f["suggestions"]) >= 2
        assert f["start_ts"] <= f["end_ts"]


@pytest.mark.parametrize("name", POSITIVE)
def test_report_has_every_section_and_names_the_finding(run, client, name):
    a = run(name).a
    md = client.get(f"/api/investigations/{a['id']}/report", params={"format": "markdown"}).text
    for s in SECTIONS:
        assert s in md
    for f in a["findings"]:
        assert f["type"] in md
