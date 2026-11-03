# arcade

A tiny number-guessing browser game with a Postgres-backed leaderboard. It's
the "persist-state" example app in the homelab-starter template: a minimal
FastAPI service that shows how an app in this stack can read/write its own
table in the shared Postgres instance, while still self-registering with
Traefik (routing), Prometheus (metrics), and the portal (dashboard tile) via
labels alone.

## What it is

- A single-page vanilla-JS game (`static/index.html`, no CDN/external assets)
  served at `GET /`. The server injects the current top-10 leaderboard into
  the page by replacing the `<!--LEADERBOARD-->` marker with `<li>` rows read
  from Postgres.
- Guess a number between 1 and 100; fewer guesses earns a higher score. On a
  win, the page prompts for a name and posts the result to the leaderboard.

## Endpoints

| Method | Path        | Description                                         |
|--------|-------------|------------------------------------------------------|
| GET    | `/`         | Game page with the leaderboard rendered server-side.  |
| POST   | `/scores`   | `{"name": str, "score": int}` → inserts a row. `503` if the database is unavailable. |
| GET    | `/healthz`  | `{"status": "ok"}` — always available, no DB required. |
| GET    | `/metrics`  | Prometheus text exposition, including `arcade_scores_submitted_total`. |

## Running standalone

```bash
cd apps/arcade
pip install -r requirements.txt
export DATABASE_URL=postgresql://user:pass@localhost:5432/homelab   # optional
uvicorn main:app --reload
```

Without `DATABASE_URL` set, `/healthz` and `/metrics` still work; `/` renders
with an empty leaderboard and `POST /scores` returns `503`. This is what lets
unit tests run without a live database.

## How the leaderboard demonstrates persistence

On startup, if `DATABASE_URL` is configured, the app runs
`migrations/0001_init.sql` (idempotent `CREATE TABLE IF NOT EXISTS`) against
the shared `postgres` service before serving traffic. Every submitted score is
`INSERT`ed into that table, and the top 10 by score are read back on each page
load — proving that state written by one request is durable and visible to
later ones, across container restarts (the `postgres` service's volume is
gitignored but persists on disk).

## Running in the stack

The `arcade` service in the repo-root `docker-compose.yml` builds this
directory, joins the `web` and `internal` networks, waits for `postgres` to
be healthy, and carries the full self-registering label set (Traefik router,
Prometheus scrape target, portal tile). Once the stack is up:

```bash
docker compose up -d --build arcade
```

Visit `http://arcade.localhost/`, play a round, and check
`http://arcade.localhost/metrics` for `arcade_scores_submitted_total`.
