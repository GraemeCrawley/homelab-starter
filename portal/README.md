# portal

A single-file static dashboard that lists every self-registered app in the stack.

## How it works

`render-portal.py` shells out to `docker ps -q` + `docker inspect` (stdlib
`subprocess`/`json` only — no pip deps) and reads the labels of every running
container. Any container carrying `portal.tile=true` is picked up automatically —
there's no central list of apps to maintain (see `PRINCIPLES.md` §4:
self-registration via labels). Tiles are grouped by `portal.section` and sorted
by `portal.title` within each section.

Labels a service can set:

| Label                 | Meaning                                   | Default      |
|-----------------------|--------------------------------------------|--------------|
| `portal.tile`         | `true` to appear on the portal (required)  | —            |
| `portal.title`        | Card heading                               | `Untitled`   |
| `portal.description`  | One-line blurb under the title             | *(empty)*    |
| `portal.section`      | Grouping heading (e.g. `apps`, `infra`)    | `apps`       |
| `portal.url`          | Link the card points at                    | `#`          |

## Running it

From the repo root, with the stack up:

```bash
python3 portal/render-portal.py
```

This writes `portal/index.html`. Open it directly in a browser, or serve it
through your reverse proxy / a static file server — it's just HTML.

`portal/index.html` is a generated artifact (regenerated on every run) and is
gitignored — don't commit it.

## Running it on a cron

To keep the portal fresh as containers come and go, run it on a schedule:

```cron
*/5 * * * * cd /path/to/homelab-starter && /usr/bin/python3 portal/render-portal.py >> /var/log/portal-render.log 2>&1
```

Every 5 minutes is enough to reflect newly started/stopped containers without
hammering the Docker socket.
