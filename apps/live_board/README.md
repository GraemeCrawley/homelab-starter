# live-board

A tiny dashboard tile that shows the current temperature for a configured
location, pulled from a free, no-API-key public feed (Open-Meteo). It's the
"reach-the-outside-world" example app in the homelab-starter template: a
minimal FastAPI service that shows how an app in this stack can call out to
the internet, cache the result, and keep serving traffic even when the
upstream is unreachable — while still self-registering with Traefik
(routing), Prometheus (metrics), and the portal (dashboard tile) via labels
alone.

## What it is

- A single-page tile (`static/index.html`, no CDN/external assets) served at
  `GET /`. The server injects the configured location and the latest
  temperature reading into the page by replacing the `<!--LOCATION-->` and
  `<!--TEMP-->` markers. The page also polls `GET /api/current` every 60
  seconds client-side to keep the tile fresh without a full reload.
- The upstream fetch is isolated in `sources.py::fetch_open_meteo(lat, lon)`
  so the source is swappable — see the comments at the top of that file for
  free, no-key alternatives (ISS location, Hacker News top stories).

## Endpoints

| Method | Path            | Description                                                                 |
|--------|-----------------|------------------------------------------------------------------------------|
| GET    | `/`             | Rendered tile with the current location and temperature.                     |
| GET    | `/api/current`  | `{"location": str, "temperature_c": float, "stale": bool}` — JSON reading.   |
| GET    | `/healthz`      | `{"status": "ok"}` — always available, no upstream call required.            |
| GET    | `/metrics`      | Prometheus text exposition, including gauge `live_board_upstream_up` and counter `live_board_fetches_total{result=...}`. |

## How it degrades gracefully

An in-process `Cache` (see `main.py`) holds the last successfully fetched
reading with a TTL (default 300s). On each request to `/api/current`:

1. If the cache is empty or past its TTL, the app attempts a fresh fetch from
   `sources.fetch_open_meteo`.
2. On success, the cache is updated and `live_board_upstream_up` is set to 1.
3. On failure (upstream down, timeout, DNS failure, etc.), the exception is
   swallowed, `live_board_upstream_up` is set to 0, and the **last-good
   cached value** is served instead, with `"stale": true` in the response
   and an inline "(stale)" flag on the rendered tile.
4. If the cache has never been populated at all (e.g. cold start with the
   upstream down from the very first request), `temperature_c` is simply
   omitted from the response and the tile shows `—`.

`/healthz` and `/metrics` never touch the upstream, so the container's health
check and Prometheus scrape keep working even during a prolonged outage.

## Configuration

| Env var                     | Default     | Description                          |
|------------------------------|-------------|----------------------------------------|
| `LIVE_BOARD_LATITUDE`        | `51.5074`   | Latitude passed to Open-Meteo.         |
| `LIVE_BOARD_LONGITUDE`       | `-0.1278`   | Longitude passed to Open-Meteo.        |
| `LIVE_BOARD_LOCATION_NAME`   | `London`    | Display name shown on the tile.        |

## Running standalone

```bash
cd apps/live_board
pip install -r requirements.txt
export LIVE_BOARD_LATITUDE=51.5074
export LIVE_BOARD_LONGITUDE=-0.1278
export LIVE_BOARD_LOCATION_NAME=London
uvicorn main:app --reload
```

## Running in the stack

The `live-board` service in the repo-root `docker-compose.yml` builds
`./apps/live_board`, joins the `web` network only (no database, so no
`internal` network needed), and carries the full self-registering label set
(Traefik router, Prometheus scrape target, portal tile).

```bash
docker compose up -d --build live-board
```

Visit `http://live.localhost/`, and check `http://live.localhost/metrics` for
`live_board_upstream_up`.

## Tests

```bash
PYTHONPATH=. pytest apps/live_board/tests/ -v
```

The cache tests (`tests/test_cache.py`) exercise `Cache` directly and never
hit the network — they verify that a stale-but-present value is still
returned once its TTL has elapsed, and that a fresh value is not.
