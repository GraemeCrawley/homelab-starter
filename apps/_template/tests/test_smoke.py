from fastapi.testclient import TestClient
from apps._template.main import app

client = TestClient(app)


def test_healthz_ok():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_metrics_exposed():
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "REPLACE_ME_name_requests_total" in r.text
