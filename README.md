# homelab-starter

A self-hosted app stack you can run on a spare machine (or a laptop) in an
afternoon: reverse proxy, database, metrics, a dashboard, and two working
example apps, all wired together so that adding your own app is a single
labelled block — no second config file to remember.

## What this is

This is a genericized version of the author's real self-hosted stack —
the same shape, the same self-registration pattern, with anything
personal (domain, credentials, app names) replaced by placeholders. It's
meant to be forked: clone it, run it locally, then either keep it as a
local dev sandbox or expose it to the internet behind Cloudflare Tunnel
and start adding your own apps.

The design principles behind the choices here (why self-registration,
why validate end-to-end, why idempotency matters) are written up in
[PRINCIPLES.md](PRINCIPLES.md). The "how it fits together" explanation is
in [ARCHITECTURE.md](ARCHITECTURE.md).

## What you get

- **Traefik** — reverse proxy and router. Apps get routed by Docker
  labels; nothing to configure per-app beyond those labels.
- **PostgreSQL** — a shared database on an internal-only network, for any
  app that needs to persist state.
- **Cloudflare Tunnel** — optional path to a public domain with no port
  forwarding and no exposed IP (Phase 2, below).
- **Prometheus + Grafana** — metrics collection and dashboards. Prometheus
  discovers scrape targets from Docker labels, the same way Traefik
  discovers routes.
- **Two example apps** — `arcade` (a number-guessing game with a
  Postgres-backed leaderboard) and `live-board` (a live weather display
  from a free public feed, with caching and graceful fallback). Both are
  small, readable FastAPI services meant to be read, not just run.
- **Self-registration** — every app declares its own routing, metrics,
  and dashboard-tile labels. There is no central registry file to edit.
- **Optional Claude remote-control** — a workflow for driving development
  of each app from its own Claude Code session, including from a phone.
  Entirely optional; see below.

## What it looks like

All four screenshots are from a fresh local run of this repo (Phase 1, no
changes).

| Portal | Arcade (example app) |
|---|---|
| ![Portal page tiling the two example apps](docs/screenshots/portal.png) | ![Arcade number-guessing game with leaderboard](docs/screenshots/arcade.png) |
| **Live Board (example app)** | **Grafana overview dashboard** |
| ![Live Board weather display](docs/screenshots/live-board.png) | ![Grafana homelab overview dashboard](docs/screenshots/grafana-overview.png) |

## Architecture at a glance

A request into this stack flows `browser → Traefik → app`, with Traefik
picking the route based on the hostname and the labels attached to the
app's container. Locally that hostname is `*.localhost`; publicly it's
your own domain, tunneled in through Cloudflare. Metrics flow the same
way in reverse: Prometheus polls each labelled container directly over
the internal Docker network.

The full explanation — the two-network model, the request-flow diagrams,
and how a label turns into both a route and a scrape target — is in
[ARCHITECTURE.md](ARCHITECTURE.md).

## Prerequisites

- Docker Desktop (macOS/Windows) or Docker Engine (Linux)
- Docker Compose (bundled with Docker Desktop; `docker compose` on modern
  Docker Engine installs)

That's everything you need for Phase 1. No cloud account, no domain, no
signup.

## Phase 1 — run it locally

1. Clone this repository and `cd` into it.
2. Copy the environment template:

   ```bash
   cp .env.example .env
   ```

3. Open `.env` and fill in the `POSTGRES_USER` / `POSTGRES_PASSWORD` and
   `GRAFANA_ADMIN_*` values (pick any user/password — this is your local
   instance). `POSTGRES_DB` already has a working default in
   `.env.example`, so you can leave it as-is. Leave `PUBLIC_DOMAIN` and
   `TUNNEL_TOKEN` as their placeholder values for now; they're only used
   in Phase 2.
4. Build and start everything:

   ```bash
   docker compose up -d --build
   ```

5. Visit the stack in a browser:

   | Service          | URL                              |
   |------------------|-----------------------------------|
   | Arcade (example app)   | http://arcade.localhost/         |
   | Live Board (example app) | http://live.localhost/         |
   | Grafana          | http://grafana.localhost/         |
   | Prometheus       | http://prometheus.localhost/      |
   | Traefik dashboard | http://traefik.localhost:8080/   |

   > **Local-only by default.** Traefik's ports are bound to `127.0.0.1`
   > in `docker-compose.yml`, so only this machine can reach the stack —
   > not other devices on your network. That's deliberate: the Traefik
   > dashboard and Prometheus have no login, and Grafana has only its
   > admin password. See the comment on Traefik's `ports:` before
   > changing it.

   > **Note:** `*.localhost` hostnames resolve to `127.0.0.1` automatically
   > on macOS and Linux — no `/etc/hosts` editing required. (Some
   > corporate DNS setups on Windows may need a resolver override; if
   > `*.localhost` doesn't resolve for you, add entries to your hosts
   > file instead.)

6. Render the portal — a single static page tiling every app that
   registered itself with `portal.tile=true`:

   ```bash
   python3 portal/render-portal.py
   ```

   Then open `portal/index.html` in a browser. Re-run this any time you
   add or remove an app.

At this point you have the full stack running locally: routing, a
database, metrics, dashboards, and two working apps to look at as
examples.

## Phase 2 — go public with Cloudflare Tunnel

Once you're happy running locally, you can expose the same stack to the
internet with no port forwarding, using a Cloudflare Tunnel. The stack
already has a `cloudflared` service defined in `docker-compose.yml`; it
sits idle (retrying and failing to connect, harmlessly) until you give it
a real tunnel token.

1. **Put a Cloudflare Access login in front of your domain first.** A
   public hostname with no auth in front of it is open to the whole
   internet the moment the tunnel connects, so set this up *before* any
   hostname is routed. In the Zero Trust dashboard, go to **Access →
   Applications**, add a self-hosted application covering your domain
   with a wildcard (e.g. `*.apps.example.com`), and attach a policy that
   allows only you (e.g. your own email address). Never route Grafana,
   Prometheus or the Traefik dashboard without this in place.
2. **Create a tunnel and get a token.** In the Cloudflare Zero Trust
   dashboard, go to **Networks → Tunnels** (older dashboards: **Access →
   Tunnels**), create a new tunnel, and copy the token it gives you.
3. **Set the token.** Paste it into `TUNNEL_TOKEN` in your `.env`, then
   set `PUBLIC_DOMAIN` to the domain you want to serve apps under (e.g.
   `apps.example.com`). Bring the stack up (or restart it) so
   `cloudflared` picks up the new token:

   ```bash
   docker compose up -d
   ```

4. **Route public hostnames to Traefik.** Still in the tunnel's
   configuration, under **Public Hostname**, add a route for each
   hostname you want reachable (e.g. `arcade.apps.example.com`) with the
   service origin set to `http://traefik:80`. This works because
   `cloudflared` shares the `web` Docker network with Traefik, so the
   hostname `traefik` resolves inside that network — Cloudflare hands the
   request to `cloudflared`, which forwards it straight to Traefik over
   Docker's internal DNS, no port forwarding involved.
5. **Swap the `Host()` rule for the app you're exposing.** Traefik only
   forwards a request if some router's rule matches the incoming
   hostname. Locally, every app's rule matches its `*.localhost` name —
   for example arcade's label in `docker-compose.yml` reads:

   ```yaml
   - "traefik.http.routers.arcade.rule=Host(`arcade.localhost`)"
   ```

   To make that app reachable on your real domain, change the rule to
   match the public hostname instead, substituting your own domain for
   `apps.example.com`:

   ```yaml
   - "traefik.http.routers.arcade.rule=Host(`arcade.apps.example.com`)"
   ```

   (You can also use `${PUBLIC_DOMAIN}` there once it's set in `.env`,
   or route by path instead of subdomain — whichever matches how you
   configured the public hostname in step 4.) You only need to do this
   for the apps you actually want public; anything left on `*.localhost`
   stays local-only.
6. **Check the login works.** Open one of your public hostnames in a
   private browser window. You should hit the Cloudflare Access login
   page, not the app. If the app loads directly, stop and fix step 1.

During Phase 1, `cloudflared` will sit in the compose stack retrying
against the placeholder `TUNNEL_TOKEN` and failing to connect — that's
expected and harmless; every other service runs fine regardless.

## Add your own app

Adding an app is meant to be a five-minute, five-command loop: scaffold,
edit, paste one labelled block, bring it up, confirm it's wired. Full
walkthrough with expected output at each step:
[docs/ADD-AN-APP.md](docs/ADD-AN-APP.md).

## Optional: drive it from Claude Code

If you use Claude Code, there's an optional workflow for running one
long-lived session per app — including resuming sessions from a phone —
described in [docs/REMOTE-CONTROL.md](docs/REMOTE-CONTROL.md). Nothing
in the core setup above depends on it; skip it entirely if it's not your
workflow.

## Before you publish your fork

If you're forking this to publish your own copy (rather than just running
it privately), work through
[SANITIZATION-CHECKLIST.md](SANITIZATION-CHECKLIST.md) first to make sure
no real domain, credentials, or personal details leak into your fork.

## Credits & license

This template is genericized from the author's real self-hosted stack;
the reasoning behind its design decisions is written up in
[PRINCIPLES.md](PRINCIPLES.md). Licensed under the [MIT License](LICENSE).
