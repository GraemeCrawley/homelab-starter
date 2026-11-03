import html
import os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse
from prometheus_client import Gauge, Counter, generate_latest, CONTENT_TYPE_LATEST

try:
    from apps.live_board import sources   # package context: tests / repo root
except ImportError:                       # flat context: uvicorn main:app inside the container
    import sources

LAT = float(os.environ.get("LIVE_BOARD_LATITUDE", "51.5074"))
LON = float(os.environ.get("LIVE_BOARD_LONGITUDE", "-0.1278"))
LOCATION = os.environ.get("LIVE_BOARD_LOCATION_NAME", "London")

app = FastAPI(title="live-board")
UPSTREAM_UP = Gauge("live_board_upstream_up", "1 if last upstream fetch succeeded")
FETCHES = Counter("live_board_fetches_total", "Upstream fetch attempts", ["result"])


class Cache:
    def __init__(self, ttl_seconds: int):
        self.ttl = ttl_seconds
        self._value = None
        self._stored_at = None

    def store(self, value: dict, at: int | None = None):
        import time
        self._value = value
        self._stored_at = at if at is not None else int(time.time())

    def get(self, now: int | None = None):
        import time
        if self._value is None:
            return None, True
        current = now if now is not None else int(time.time())
        stale = (current - self._stored_at) > self.ttl
        return self._value, stale


cache = Cache(ttl_seconds=300)


def refresh():
    try:
        value = sources.DEFAULT_SOURCE(LAT, LON)
        cache.store(value)
        UPSTREAM_UP.set(1)
        FETCHES.labels(result="ok").inc()
    except Exception:
        UPSTREAM_UP.set(0)
        FETCHES.labels(result="error").inc()


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/current")
def current():
    value, stale = cache.get()
    if value is None or stale:
        refresh()
        value, stale = cache.get()
    return {"location": LOCATION, **(value or {}), "stale": stale}


@app.get("/", response_class=HTMLResponse)
def index():
    data = current()
    temp = data.get("temperature_c", "—")
    flag = " (stale)" if data.get("stale") else ""
    with open(os.path.join(os.path.dirname(__file__), "static", "index.html")) as f:
        page = f.read()
    return page.replace("<!--LOCATION-->", html.escape(LOCATION)).replace("<!--TEMP-->", f"{temp}°C{flag}")
