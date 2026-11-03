import html
import os
from contextlib import asynccontextmanager, contextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

try:
    import psycopg
except ImportError:  # keeps unit tests runnable without the driver installed
    psycopg = None

DATABASE_URL = os.environ.get("DATABASE_URL", "")
MIGRATION = os.path.join(os.path.dirname(__file__), "migrations", "0001_init.sql")

@contextmanager
def db():
    if not psycopg or not DATABASE_URL:
        raise RuntimeError("database not configured")
    with psycopg.connect(DATABASE_URL) as conn:
        yield conn


def run_migration():
    if not psycopg or not DATABASE_URL:
        return  # unit-test / no-DB mode
    with open(MIGRATION) as f:
        sql = f.read()
    with db() as conn:
        conn.execute(sql)
        conn.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migration()
    yield

app = FastAPI(title="arcade", lifespan=lifespan)
SCORES_SUBMITTED = Counter("arcade_scores_submitted_total", "Scores submitted")


class ScoreIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    score: int = Field(ge=0)


def render_leaderboard(rows):
    """Build the leaderboard <li> list, HTML-escaping user-supplied names."""
    items = "".join(f"<li>{html.escape(name)} — {score}</li>" for name, score in rows)
    return items or "<li>No scores yet</li>"


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/scores")
def submit_score(s: ScoreIn):
    try:
        with db() as conn:
            conn.execute(
                "INSERT INTO scores (name, score) VALUES (%s, %s)",
                (s.name, s.score),
            )
            conn.commit()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="database unavailable")
    SCORES_SUBMITTED.inc()
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    rows = []
    try:
        with db() as conn:
            rows = conn.execute(
                "SELECT name, score FROM scores ORDER BY score DESC LIMIT 10"
            ).fetchall()
    except RuntimeError:
        rows = []
    board = render_leaderboard(rows)
    with open(os.path.join(os.path.dirname(__file__), "static", "index.html")) as f:
        page = f.read()
    return page.replace("<!--LEADERBOARD-->", board)
