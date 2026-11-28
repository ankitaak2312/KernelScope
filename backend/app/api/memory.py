import asyncio

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.analyzers.anomalies import detect_memory_growth
from app.collectors.memory import MemoryCollector, run_pmap
from app.collectors.process import AccessDenied, ProcessNotFound
from app.database.db import Investigation, Session
from app.services import registry
from app.services.clock import now
from app.services.history import memory_history, memory_points

router = APIRouter()
mem = MemoryCollector()


def guard(fn, *args):
    try:
        return fn(*args)
    except ProcessNotFound:
        raise HTTPException(404, "process not found")
    except AccessDenied:
        raise HTTPException(403, "insufficient permissions")


@router.get("/api/processes/{pid}/memory")
def memory_now(pid: int):
    data = guard(mem.read, pid)
    data["pmap"] = run_pmap(pid)
    return data


@router.get("/api/processes/{pid}/memory/maps")
def memory_maps(pid: int):
    return guard(mem.maps, pid)


@router.websocket("/ws/processes/{pid}/memory")
async def memory_stream(ws: WebSocket, pid: int):
    await ws.accept()
    try:
        while True:
            try:
                data = mem.read(pid)
            except ProcessNotFound:
                await ws.send_json({"error": "process not found"})
                break
            except AccessDenied:
                await ws.send_json({"error": "insufficient permissions"})
                break
            data["ts"] = now()
            await ws.send_json(data)
            await asyncio.sleep(1)
        await ws.close()
    except (WebSocketDisconnect, RuntimeError):
        pass


@router.post("/api/investigations/start")
def start_investigation(pid: int):
    guard(mem.read, pid)  # fails early if pid is missing or denied
    return {"id": registry.start(pid), "pid": pid}


@router.post("/api/investigations/{inv_id}/stop")
def stop_investigation(inv_id: int):
    result = registry.stop(inv_id)
    if result is None:
        raise HTTPException(404, "no active investigation with that id")
    return {"id": inv_id, "stopped": True, "error": result or None}


def check_investigation(inv_id):
    with Session() as s:
        if s.get(Investigation, inv_id) is None:
            raise HTTPException(404, "investigation not found")


@router.get("/api/investigations/{inv_id}/memory/history")
def history(inv_id: int, since: float = 0.0):
    check_investigation(inv_id)
    return memory_history(inv_id, since)


@router.get("/api/investigations/{inv_id}/findings")
def findings(inv_id: int):
    check_investigation(inv_id)
    result = detect_memory_growth(memory_points(inv_id))
    return {
        "investigation_id": inv_id,
        "findings": [{"type": "memory_growth", **result}],
    }