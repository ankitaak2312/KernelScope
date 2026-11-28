import os

import psutil
import pytest

from app.collectors.process import (
    ProcessCollector, ProcessNotFound, parse_stat, parse_status,
)

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def fixture(name):
    with open(os.path.join(FIX, name)) as f:
        return f.read()


def test_parse_stat_weird_name():
    s = parse_stat(fixture("stat_sample.txt"))
    assert s["name"] == "my (weird) proc"
    assert s["state"] == "S"
    assert s["ppid"] == 1
    assert s["utime"] == 50
    assert s["stime"] == 25
    assert s["threads"] == 3
    assert s["vsize"] == 104857600
    assert s["rss_pages"] == 2560


def test_parse_status():
    st = parse_status(fixture("status_sample.txt"))
    assert st["Uid"].split()[0] == "1000"
    assert st["PPid"] == "1"


def test_read_self():
    info = ProcessCollector().read(os.getpid())
    assert info["pid"] == os.getpid()
    assert info["state"] in ("R", "S")
    assert info["rss"] > 0


def test_matches_psutil():
    info = ProcessCollector().read(os.getpid())
    p = psutil.Process()
    assert info["ppid"] == p.ppid()
    assert info["threads"] == p.num_threads()
    assert abs(info["rss"] - p.memory_info().rss) < 5 * 1024 * 1024


def test_missing_process():
    with pytest.raises(ProcessNotFound):
        ProcessCollector().read(99999999)