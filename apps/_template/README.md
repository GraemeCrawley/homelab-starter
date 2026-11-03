# _template

This is the copy-me skeleton for a new app in the homelab-starter stack. It
is **not** a runnable service on its own and is excluded from
`scripts/audit-registry.sh` — don't add it to `docker-compose.yml`.

Don't edit this directory in place. Instead, scaffold a new app from it:

```bash
scripts/new-app.sh <name>
```

That copies this directory to `apps/<name>` and prints a compose snippet
(from `compose-snippet.yml`) with `REPLACE_ME_name` substituted, ready to
paste into the repo-root `docker-compose.yml`.

See `docs/ADD-AN-APP.md` for the full walkthrough (routing, metrics, portal
tiles, and the Postgres/no-database decision), and `apps/arcade/` /
`apps/live_board/` for two worked examples — one that persists state in
Postgres, one that calls out to a public API and degrades gracefully.

## What's here

| File                    | Purpose                                                                 |
|-------------------------|--------------------------------------------------------------------------|
| `main.py`                | Minimal FastAPI app: `/healthz`, `/metrics`, and a `# REPLACE_ME:` marker for your routes. |
| `Dockerfile`             | Same shape as every other app in the stack — `python:3.12-slim`, installs `requirements.txt`, runs `uvicorn` on port 8000. |
| `requirements.txt`       | `fastapi`, `uvicorn`, `prometheus-client`, `pytest`, `httpx`.            |
| `compose-snippet.yml`    | The full self-registering label set (Traefik, Prometheus, portal) with `REPLACE_ME_*` placeholders. |
| `tests/test_smoke.py`    | Asserts `/healthz` returns 200 with no live dependencies — keep this pattern so your app's tests run without a database or network access. |

## After scaffolding

1. Edit `apps/<name>/main.py` — add routes where marked `REPLACE_ME`, and
   your own Prometheus metrics.
2. Paste the printed compose snippet into `docker-compose.yml` under
   `services:`.
3. `docker compose up -d --build <name>`
4. `python3 portal/render-portal.py` to refresh the portal tile.
5. `scripts/audit-registry.sh` to confirm it's wired.
