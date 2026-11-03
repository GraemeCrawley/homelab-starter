from fastapi.testclient import TestClient
from apps.arcade.main import app

client = TestClient(app)

def test_healthz_ok():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_metrics_exposed():
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "arcade_scores_submitted_total" in r.text

def test_submit_score_rejects_invalid_input():
    # Negative score violates the ge=0 constraint → 422 before any DB access.
    r = client.post("/scores", json={"name": "alice", "score": -5})
    assert r.status_code == 422
    # Empty name violates min_length=1 → 422.
    r = client.post("/scores", json={"name": "", "score": 10})
    assert r.status_code == 422


def test_submit_valid_score_degrades_gracefully_without_db():
    # Valid input, but no DATABASE_URL configured in the test env: the app must
    # return 503 (graceful degradation), not crash.
    r = client.post("/scores", json={"name": "alice", "score": 10})
    assert r.status_code == 503


from apps.arcade.main import render_leaderboard


def test_render_leaderboard_lists_and_escapes():
    out = render_leaderboard([("alice", 5), ("<b>bob</b>", 3)])
    assert "alice — 5" in out
    assert "&lt;b&gt;bob&lt;/b&gt;" in out   # name is HTML-escaped (XSS guard)
    assert "<b>bob</b>" not in out


def test_render_leaderboard_empty():
    assert render_leaderboard([]) == "<li>No scores yet</li>"


def test_index_page_renders():
    # GET / must not crash and must substitute the leaderboard marker.
    r = client.get("/")
    assert r.status_code == 200
    assert "<!--LEADERBOARD-->" not in r.text
