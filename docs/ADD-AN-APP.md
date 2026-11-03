# Adding an app

This is the end-to-end walkthrough for adding a new app to the stack.
It's a five-step loop — scaffold, edit, paste, bring up, confirm — and
none of the steps involve editing a central registry file. The labels on
your app's compose service block *are* the registration; see
[ARCHITECTURE.md](../ARCHITECTURE.md) for why that's true.

We'll use `myapp` as the example name throughout.

## 1. Scaffold the app

```bash
scripts/new-app.sh myapp
```

This copies `apps/_template/` to `apps/myapp/` and substitutes the app
name into every scaffolded file. You'll see output like:

```
Created apps/myapp from _template.

Next steps:
  1. Edit apps/myapp/main.py — add your routes where marked REPLACE_ME.
  2. Paste this into docker-compose.yml (replace REPLACE_ME_name with 'myapp'):

  myapp:
    build: ./apps/myapp
    container_name: myapp
    restart: unless-stopped
    environment:
      TZ: ${TZ}
    networks:
      - web
      # - internal        # uncomment if this app talks to Postgres
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.myapp.rule=Host(`myapp.localhost`)"
      - "traefik.http.routers.myapp.entrypoints=web"
      - "traefik.http.services.myapp.loadbalancer.server.port=8000"
      - "prometheus.scrape=true"
      - "prometheus.port=8000"
      - "portal.tile=true"
      - "portal.title=REPLACE_ME_Title"
      - "portal.description=REPLACE_ME one-line description"
      - "portal.section=apps"
      - "portal.url=http://myapp.localhost/"

  3. docker compose up -d --build myapp
  4. python3 portal/render-portal.py   # refresh the portal
  5. scripts/audit-registry.sh          # confirm it's wired
```

The script already substituted `myapp` everywhere the app's own name is
needed. What it deliberately leaves for you are the four human-judgment
values in the printed snippet: `portal.title`, `portal.description`, and
whether this app needs the `internal` network — those aren't things a
script should guess.

## 2. Edit the app

Open `apps/myapp/main.py` and add your routes where the template marks
`REPLACE_ME`. The scaffold gives you a minimal FastAPI app with a
`/healthz` endpoint already wired — that's what Traefik and Docker will
use to tell if the container is up. Look at `apps/arcade/main.py` or
`apps/live_board/main.py` for a working example of the same shape.

If your app needs Postgres, uncomment `# - internal` under `networks:` in
the snippet you're about to paste (step 3) — that's what puts the
container on the same network as `postgres`.

## 3. Paste the compose snippet

Copy the block scripts/new-app.sh printed (or re-print it any time with
`sed "s/REPLACE_ME_name/myapp/g" apps/myapp/compose-snippet.yml`) into
`docker-compose.yml` under `services:`, then fill in `portal.title` and
`portal.description` with real values.

This is the one manual step in the whole flow, and it's manual on
purpose — pasting into the compose file is the actual act of
registering the app. There's no script that edits `docker-compose.yml`
for you, because auto-editing the main compose file is exactly the kind
of implicit, easy-to-get-wrong action this stack tries to avoid. Instead,
the next two steps give you fast, unambiguous confirmation that you
pasted it correctly.

## 4. Bring it up and refresh the portal

```bash
docker compose up -d --build myapp
python3 portal/render-portal.py
```

The first command builds and starts just the new service. The second
regenerates `portal/index.html` by asking Docker for every running
container's `portal.*` labels — your new app's tile should now appear
under the `apps` section. Open `portal/index.html` in a browser to
check.

Visit `http://myapp.localhost/` directly too, to confirm Traefik is
routing it.

## 5. Confirm it's wired

```bash
scripts/audit-registry.sh
```

This walks every directory under `apps/`, finds its corresponding
service block in `docker-compose.yml`, and checks that both
`portal.tile=true` and `prometheus.scrape=true` are present. Expected
output once `myapp` is wired correctly:

```
arcade               portal:yes  prometheus:yes
live_board           portal:yes  prometheus:yes
myapp                portal:yes  prometheus:yes
OK — all apps wired.
```

If a label is missing, the script prints `NO` in that column and exits
non-zero with `DRIFT — fix the NO entries.` instead — telling you exactly
which app and which surface (portal or Prometheus) is missing, rather
than you discovering it later as "why isn't this app on the dashboard."

## That's it

No file outside of `docker-compose.yml` needed an edit. Routing,
metrics, and the dashboard tile all came from the labels on the one
service block you pasted in step 3. See
[PRINCIPLES.md](../PRINCIPLES.md#4-self-registering-everything) for why
this stack is built this way, and
[ARCHITECTURE.md](../ARCHITECTURE.md) for the mechanism behind each label
group.
