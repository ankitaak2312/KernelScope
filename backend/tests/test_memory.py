import os

from app.collectors.memory import (
    MemoryCollector, classify, parse_maps, parse_mem_status,
    parse_pmap_total, summarize_maps,
)

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def fixture(name):
    with open(os.path.join(FIX, name)) as f:
        return f.read()


def test_status():
    s = parse_mem_status(fixture("status_mem_sample.txt"))
    assert s["vm_rss"] == 956 * 1024
    assert s["vm_size"] == 8856 * 1024
    assert s["rss_anon"] == 200 * 1024
    assert s["vm_swap"] == 0


def test_maps_count_and_kinds():
    rows = parse_maps(fixture("maps_sample.txt"))
    assert len(rows) == 8
    kinds = [r["kind"] for r in rows]
    assert kinds.count("heap") == 1
    assert kinds.count("stack") == 1
    assert kinds.count("library") == 1
    assert kinds.count("anonymous") == 1
    assert kinds.count("other") == 2
    assert kinds.count("file") == 2


def test_maps_sizes():
    totals = summarize_maps(parse_maps(fixture("maps_sample.txt")))
    assert totals["heap"] == 0x21000
    assert totals["stack"] == 0x21000
    assert totals["library"] == 0x28000


def test_classify():
    assert classify("[heap]") == "heap"
    assert classify("") == "anonymous"
    assert classify("/usr/lib/libm.so.6") == "library"
    assert classify("/home/a/prog") == "file"


def test_pmap_total():
    t = parse_pmap_total(fixture("pmap_sample.txt"))
    assert t == {"kbytes": 8856, "rss": 956, "dirty": 28}


def test_read_self():
    d = MemoryCollector().read(os.getpid())
    assert d["vm_rss"] > 0
    assert d["map_count"] > 0
    assert "heap" in d["by_kind"] or "anonymous" in d["by_kind"]