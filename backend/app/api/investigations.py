from fastapi import APIRouter, HTTPException
from sqlalchemy import desc

from app.analyzers.investigate import analyze_investigation
from app.database.db import Investigation, Session

router = APIRouter()


@router.get("/api/investigations")
def list_investigations(limit: int = 20):
    with Session() as s:
        rows = s.query(Investigation).order_by(desc(Investigation.id)).limit(limit).all()
        return [
            {"id": r.id, "pid": r.pid, "started_at": r.started_at, "ended_at": r.ended_at}
            for r in rows
        ]


@router.get("/api/investigations/{inv_id}/analysis")
def analysis(inv_id: int):
    result = analyze_investigation(inv_id)
    if result is None:
        raise HTTPException(404, "investigation not found")
    return {
        "run": result["run"],
        "notes": result["notes"],
        "findings": [f.model_dump() for f in result["findings"]],
    }