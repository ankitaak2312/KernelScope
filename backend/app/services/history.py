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