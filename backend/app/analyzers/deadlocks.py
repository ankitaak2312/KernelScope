import os

import networkx as nx

from app.analyzers.blocked import blocked_report

NOTE = "confirmed needs lock ownership data; without it a deadlock is only suspected"


def parse_event(line):
    parts = line.split()
    if len(parts) != 4:
        return None
    ts, tid, event, lock = parts
    if event not in ("wait", "acquire", "release"):
        return None
    try:
        return {"ts": float(ts), "tid": int(tid), "event": event, "lock": lock}
    except ValueError:
        return None


class LockTracker:
    # follows a lock log and keeps who holds and who waits for each lock
    def __init__(self, path=None):
        self.path = path
        self.offset = 0
        self.partial = b""
        self.owners = {}   # lock -> tid holding it
        self.waiting = {}  # tid -> lock it waits for
        self.events = 0

    @property
    def available(self):
        return self.events > 0

    def apply(self, e):
        self.events += 1
        if e["event"] == "wait":
            self.waiting[e["tid"]] = e["lock"]
        elif e["event"] == "acquire":
            self.waiting.pop(e["tid"], None)
            self.owners[e["lock"]] = e["tid"]
        elif self.owners.get(e["lock"]) == e["tid"]:
            del self.owners[e["lock"]]

    def update(self):
        if not self.path or not os.path.exists(self.path):
            return
        size = os.path.getsize(self.path)
        if size < self.offset:  # file was recreated
            self.__init__(self.path)
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            data = self.partial + f.read()
            self.offset = f.tell()
        parts = data.split(b"\n")
        self.partial = parts.pop()  # last piece may be half written
        for line in parts:
            e = parse_event(line.decode(errors="replace"))
            if e:
                self.apply(e)


def build_graph(owners, waiting):
    g = nx.DiGraph()
    for tid, lock in waiting.items():
        g.add_edge(f"T{tid}", f"L:{lock}", kind="waits_for")
    for lock, tid in owners.items():
        g.add_edge(f"L:{lock}", f"T{tid}", kind="held_by")
    return g


def graph_dict(g, cycles):
    in_cycle = set()
    for cyc in cycles:
        for i, n in enumerate(cyc):
            in_cycle.add((n, cyc[(i + 1) % len(cyc)]))
    nodes = [
        {"id": n, "kind": "thread" if n.startswith("T") else "lock",
         "label": n[1:] if n.startswith("T") else n[2:]}
        for n in g.nodes
    ]
    edges = [
        {"source": a, "target": b, "kind": d["kind"], "in_cycle": (a, b) in in_cycle}
        for a, b, d in g.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges}


def describe(tid, owners, waiting):
    lock = waiting[tid]
    holder = owners.get(lock)
    return f"thread {tid} waits for lock {lock} held by thread {holder}"


def analyze(tracker, threads, min_blocked=2.0, min_seconds=10.0):
    by_tid = {t["tid"]: t for t in threads}
    result = {
        "status": "none",
        "ownership_available": tracker.available,
        "cycles": [],
        "graph": {"nodes": [], "edges": []},
        "evidence": [],
        "note": NOTE,
    }

    if tracker.available:
        g = build_graph(tracker.owners, tracker.waiting)
        cycles = list(nx.simple_cycles(g))
        result["graph"] = graph_dict(g, cycles)
        if not cycles:
            result["evidence"].append("lock log shows no wait-for cycle")
            return result

        tids = sorted({int(n[1:]) for cyc in cycles for n in cyc if n.startswith("T")})
        result["cycles"] = [[int(n[1:]) if n.startswith("T") else n[2:] for n in c]
                            for c in cycles]
        result["evidence"] += [describe(t, tracker.owners, tracker.waiting) for t in tids]
        stuck = all(
            t in by_tid and by_tid[t]["wait_kind"] == "futex"
            and by_tid[t]["blocked_for"] >= min_blocked
            for t in tids
        )
        if stuck:
            result["status"] = "confirmed"
            result["evidence"].append(
                f"/proc shows threads {tids} blocked in futex waits with no cpu progress"
            )
        else:
            result["status"] = "suspected"
            result["evidence"].append(
                "cycle in the lock log, but /proc does not yet show every thread blocked"
            )
        return result

    report = blocked_report(threads, min_seconds=min_seconds)
    if report["status"] == "suspicious_waiting" and len(report["threads"]) >= 2:
        result["status"] = "suspected"
        ids = [t["tid"] for t in report["threads"]]
        result["evidence"].append(
            f"threads {ids} blocked in futex waits for {min_seconds:.0f}+ s with no cpu progress"
        )
        result["evidence"].append("no lock ownership data, so no wait-for graph")
    return result