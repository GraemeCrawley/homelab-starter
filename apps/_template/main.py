from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

app = FastAPI(title="REPLACE_ME_name")

# A single example counter so /metrics has something to show. Rename/extend
# as needed — every REPLACE_ME_name-prefixed metric name keeps apps distinct
# in a shared Prometheus instance.
REQUESTS = Counter("REPLACE_ME_name_requests_total", "Requests handled")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# REPLACE_ME: add your app's routes below. Increment REQUESTS (or your own
# counters) where it makes sense, and keep /healthz and /metrics dependency-free
# so the container's health check and Prometheus scrape work even if a
# downstream dependency (DB, upstream API, ...) is unavailable.
