import os

from fastapi import APIRouter, HTTPException

from app.collectors.process import AccessDenied, ProcessNotFound
from app.services import stacks, thread_watch as tw
from app.services.sampler import DEFAULT_INTERVAL

router = APIRouter()


def find(wid):
    w = tw.get_watch(wid)
    if w is None:
        raise HTTPException(404, "thread watch not found")
    return w


@router.post("/api/threads/start")
def start(pid: int, interval: float = DEFAULT_INTERVAL, lock_log: str | None = None):
    if not 0.2 <= interval <= 10:
        raise HTTPException(400, "interval must be between 0.2 and 10 seconds")
    if lock_log is not None:
        real = os.path.realpath(lock_log)
        if not real.startswith("/tmp/"):
            raise HTTPException(400, "lock_log must be a file under /tmp")
        lock_log = real
    try:
        wid, w = tw.start_watch(pid, interval, lock_log)
    except ProcessNotFound:
        raise HTTPException(404, "process not found")
    except AccessDenied:
        raise HTTPException(403, "insufficient permissions")
    except tw.TooMany as e:
        raise HTTPException(409, str(e))
    return {"id": wid, "pid": pid, "interval": interval}


@router.post("/api/threads/{wid}/stop")
def stop(wid: int):
    w = find(wid)
    w.stop()
    return {"id": wid, "stopped": True, "error": w.error}


@router.get("/api/threads/{wid}/threads")
def threads(wid: int):
    w = find(wid)
    snap = w.latest()
    return {
        "pid": w.pid, "running": w.running, "error": w.error,
        "ts": snap["ts"] if snap else None,
        "count": len(snap["threads"]) if snap else 0,
        "threads": snap["threads"] if snap else [],
        "blocked": w.blocked,
    }


@router.get("/api/threads/{wid}/history")
def history(wid: int, since: float = 0.0):
    w = find(wid)
    keep = ("tid", "state", "wait_kind", "cpu_percent", "blocked_for")
    return [
        {"ts": s["ts"], "threads": [{k: t[k] for k in keep} for t in s["threads"]]}
        for s in w.snapshots(since)
    ]


@router.get("/api/threads/{wid}/deadlock")
def deadlock(wid: int):
    w = find(wid)
    return {"pid": w.pid, "running": w.running, "error": w.error, **(w.analysis or {})}


@router.get("/api/threads/{wid}/compare")
def compare(wid: int, before: float | None = None, after: float | None = None):
    w = find(wid)
    result = tw.compare(w.snapshots(), before, after)
    if result is None:
        raise HTTPException(404, "no snapshots yet")
    return result


@router.post("/api/processes/{pid}/stacks")
def process_stacks(pid: int):
    if not os.path.exists(f"/proc/{pid}"):
        raise HTTPException(404, "process not found")
    return stacks.get_stacks(pid)