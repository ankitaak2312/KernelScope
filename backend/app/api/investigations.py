from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc

from app.analyzers.investigate import analyze_investigation
from app.database.db import Investigation, Session
from app.services.report import build_markdown
from app.services.timeline import build_timeline

router = APIRouter()


def load(inv_id):
    result = analyze_investigation(inv_id)
    if result is None:
        raise HTTPException(404, "investigation not found")
    return result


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
    result = load(inv_id)
    return {
        "run": result["run"],
        "notes": result["notes"],
        "findings": [f.model_dump() for f in result["findings"]],
    }


@router.get("/api/investigations/{inv_id}/findings")
def engine_findings(inv_id: int):
    result = load(inv_id)
    return {"investigation_id": inv_id,
            "findings": [f.model_dump() for f in result["findings"]]}


@router.get("/api/investigations/{inv_id}/timeline")
def timeline(inv_id: int, bucket: float = 1.0):
    if not 0.5 <= bucket <= 60:
        raise HTTPException(400, "bucket must be between 0.5 and 60 seconds")
    result = load(inv_id)
    return build_timeline(result["run"], result["series"], result["findings"], bucket)


@router.get("/api/investigations/{inv_id}/report")
def report(inv_id: int, format: str = "markdown"):
    result = load(inv_id)
    if format == "markdown":
        return PlainTextResponse(
            build_markdown(result), media_type="text/markdown",
            headers={"Content-Disposition": f'inline; filename="investigation-{inv_id}.md"'},
        )
    if format == "json":
        return {
            "run": result["run"], "notes": result["notes"],
            "findings": [f.model_dump() for f in result["findings"]],
        }
    raise HTTPException(400, "format must be markdown or json")