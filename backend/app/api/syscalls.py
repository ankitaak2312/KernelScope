import os

from fastapi import APIRouter, HTTPException

from app.collectors.syscalls import TraceError, TracePermissionError
from app.services import syscall_session as ss
from app.services import syscall_stats as st

router = APIRouter()


def find(sid):
    s = ss.get_session(sid)
    if s is None:
        raise HTTPException(404, "trace not found")
    return s


@router.post("/api/syscalls/start")
def start(pid: int, seconds: float = 30.0):
    if not os.path.exists(f"/proc/{pid}"):
        raise HTTPException(404, "process not found")
    if seconds <= 0:
        raise HTTPException(400, "seconds must be positive")
    try:
        sid, s = ss.start_session(pid, seconds)
    except ss.Busy as e:
        raise HTTPException(409, str(e))
    except TracePermissionError as e:
        raise HTTPException(403, f"insufficient permissions to trace: {e}")
    except TraceError as e:
        raise HTTPException(400, str(e))
    return {"id": sid, "pid": pid, "max_seconds": s.seconds}


@router.post("/api/syscalls/{sid}/stop")
def stop(sid: int):
    s = find(sid)
    s.stop()
    return {"id": sid, "stopped": True, "calls": len(s.snapshot()), "error": s.error}


@router.get("/api/syscalls/{sid}/summary")
def summary(sid: int):
    s = find(sid)
    out = st.summarize(s.snapshot())
    out.update({"id": sid, "pid": s.pid, "running": s.running,
                "dropped": s.dropped, "error": s.error})
    return out


@router.get("/api/syscalls/{sid}/timeline")
def timeline(sid: int, bucket: float = 1.0):
    s = find(sid)
    if bucket <= 0:
        raise HTTPException(400, "bucket must be positive")
    return st.timeline(s.snapshot(), bucket)


@router.get("/api/syscalls/{sid}/failures")
def fail(sid: int):
    calls = find(sid).snapshot()
    return {"failures": st.failures(calls)[:50],
            "repeated": st.repeated_failures(calls)[:50]}


@router.get("/api/syscalls/{sid}/files")
def files(sid: int):
    return st.files_accessed(find(sid).snapshot())