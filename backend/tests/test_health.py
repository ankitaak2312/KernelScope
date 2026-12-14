import os
import pwd

from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_the_backend_user():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["user"] == pwd.getpwuid(os.getuid()).pw_name
