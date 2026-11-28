import asyncio
import time

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.collectors.process import (
    AccessDenied, ProcessCollector, ProcessNotFound, read_io,
)
from app.services.clock import now

router = APIRouter()
shared = ProcessCollector()


@router.get("/api/processes")
def list_processes(search: str = ""):
    rows = shared.list_all()
    q = search.strip().lower()
    if q:
        rows = [p for p in rows if q in str(p["pid"]) or q in p["name"].lower()]
    return rows


# must come before /{pid}
@router.get("/api/processes/tree")
def process_tree():
    rows = shared.list_all()
    nodes = {
        p["pid"]: {"pid": p["pid"], "name": p["name"], "children": []} for p in rows
    }
    roots = []
    for p in rows:
        parent = nodes.get(p["ppid"])
        if parent and p["ppid"] != p["pid"]:
            parent["children"].append(nodes[p["pid"]])
        else:
            roots.append(nodes[p["pid"]])
    return roots


@router.get("/api/processes/{pid}")
def process_detail(pid: int):
    c = ProcessCollector()
    try:
        c.read(pid)
        time.sleep(0.2)  # second read gives a cpu delta
        info = c.read(pid)
    except ProcessNotFound:
        raise HTTPException(404, "process not found")
    except AccessDenied:
        raise HTTPException(403, "insufficient permissions")
    try:
        info["io"] = read_io(pid)
    except AccessDenied:
        info["io"] = None
        info["io_note"] = "insufficient permissions"
    except ProcessNotFound:
        raise HTTPException(404, "process not found")
    return info


@router.websocket("/ws/processes/{pid}")
async def process_stream(ws: WebSocket, pid: int):
    await ws.accept()
    c = ProcessCollector()
    try:
        while True:
            try:
                data = c.read(pid)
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