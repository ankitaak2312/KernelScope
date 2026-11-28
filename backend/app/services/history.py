import json

from app.database.db import SampleRow, Session


def memory_points(investigation_id):
    with Session() as s:
        rows = (
            s.query(SampleRow)
            .filter_by(investigation_id=investigation_id, source="memory")
            .order_by(SampleRow.ts)
            .all()
        )
        return [(r.ts, json.loads(r.data_json)["vm_rss"]) for r in rows]


def memory_history(investigation_id, since=0.0):
    with Session() as s:
        rows = (
            s.query(SampleRow)
            .filter(
                SampleRow.investigation_id == investigation_id,
                SampleRow.source == "memory",
                SampleRow.ts > since,
            )
            .order_by(SampleRow.ts)
            .all()
        )
        out = []
        for r in rows:
            d = json.loads(r.data_json)
            out.append({"ts": r.ts, "rss": d["vm_rss"], "vsz": d["vm_size"]})
        return out