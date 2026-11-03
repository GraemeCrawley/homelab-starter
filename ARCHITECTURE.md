# Architecture

This document explains *why* the stack is shaped the way it is: how an
app becomes reachable and observable by adding labels rather than editing
config files, how the two Docker networks keep the database off the
public path, and how a request actually travels from a browser (or the
internet) down to an app container.

## Self-registration: one labelled block, not three config edits

Without this pattern, adding an app to a stack like this normally means
three separate edits: a Traefik router rule, a Prometheus scrape target,
and a dashboard entry. Miss one and the app is running but invisible to
routing, metrics, or the portal — a class of bug that's easy to introduce
and easy to leave unnoticed, because "the app works" doesn't tell you
whether it's still wired.

This stack collapses all three into labels on the app's own service
block in `docker-compose.yml`. Traefik, Prometheus, and the portal
renderer each watch Docker (via `docker.sock`) for containers carrying
labels they care about, and react automatically. Here is the real
`arcade` service, unedited, from `docker-compose.yml`:

```yaml
  arcade:
    build: ./apps/arcade
    container_name: arcade
    restart: unless-stopped
    environment:
      DATABASE_URL: postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}
      TZ: ${TZ}
    networks:
      - web
      - internal
    depends_on:
      postgres:
        condition: service_healthy
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.arcade.rule=Host(`arcade.localhost`)"
      - "traefik.http.routers.arcade.entrypoints=web"
      - "traefik.http.services.arcade.loadbalancer.server.port=8000"
      - "prometheus.scrape=true"
      - "prometheus.port=8000"
      - "portal.tile=true"
      - "portal.title=Arcade"
      - "portal.description=Number-guessing game with a Postgres leaderboard."
      - "portal.section=apps"
      - "portal.url=http://arcade.localhost/"
```

Three label groups, three consumers:

- **`traefik.*`** — read by Traefik's Docker provider. `traefik.enable=true`
  opts the container in (Traefik's provider has `exposedByDefault: false`,
  so nothing is routed unless it asks to be); the router rule and port
  labels tell Traefik which hostname maps to which container port.
- **`prometheus.*`** — not a Traefik or Prometheus built-in; these are
  plain Docker labels this stack defines by convention, read by
  Prometheus's own `docker_sd_configs` service discovery (see below).
- **`portal.*`** — read by `portal/render-portal.py`, which lists running
  containers via `docker inspect`, keeps the ones with `portal.tile=true`,
  and renders them into `portal/index.html`.

None of these three consumers know about "arcade" specifically. They all
just watch for labels. That's the whole trick: **adding an app is one
labelled service block; there is no second `prometheus.yml` edit, no
second Traefik file, no second dashboard config.** `scripts/audit-registry.sh`
exists specifically to catch the case where someone adds a service block
and forgets a label — see [docs/ADD-AN-APP.md](docs/ADD-AN-APP.md).

## The two-network model

`docker-compose.yml` defines two Docker networks:

```yaml
networks:
  web:
    name: homelab_web
  internal:
    name: homelab_internal
    internal: true      # no outbound route — DB traffic never leaves the host
```

- **`web`** is a normal bridge network. Traefik lives on it, and so does
  every app that needs to be routed to. Traefik's provider is configured
  with `network: web` in `traefik/traefik.yml`, so it always attaches to
  containers through this network even if a container is also on others.
- **`internal`** is marked `internal: true` — Docker refuses it any
  outbound route. `postgres` lives only on this network. Apps that need
  the database (like `arcade`) join both `web` (to be reachable) and
  `internal` (to reach Postgres); apps that don't need the database (like
  `live-board`) only join `web`.

The effect: even if an app container is compromised, traffic to or from
Postgres can't leave the host, because the network it's plumbed through
has no route out. This is enforced by Docker's networking, not by an
application-level firewall rule someone could forget to add.

## Request flow — local path

```
┌──────────┐      Host: arcade.localhost      ┌─────────┐      web network       ┌────────┐
│  Browser │ ───────────────────────────────▶ │ Traefik │ ─────────────────────▶ │ arcade │
│ (host)   │        http://*.localhost         │  :80    │   :8000 (container)    │        │
└──────────┘                                   └─────────┘                       └───┬────┘
                                                                                       │ internal network
                                                                                       ▼
                                                                                  ┌──────────┐
                                                                                  │ postgres │
                                                                                  └──────────┘
```

`*.localhost` resolves to `127.0.0.1` on macOS and Linux without any
`/etc/hosts` editing, so the browser reaches Traefik on the host's port
80 directly. Traefik matches the `Host()` rule from the container's
labels, and forwards to the container's declared port (`8000` for
`arcade`) over the `web` network. `arcade` then reaches `postgres` over
the `internal` network, which has no route back out to the internet.

## Request flow — tunnel path

```
┌──────────┐   PUBLIC_DOMAIN    ┌────────────────────┐   web network   ┌─────────┐   web network   ┌────────┐
│ Internet │ ─────────────────▶ │ Cloudflare Tunnel  │ ──────────────▶ │ Traefik │ ──────────────▶ │  app   │
│          │                    │  (cloudflared)     │                 │  :80    │                 │        │
└──────────┘                    └────────────────────┘                 └─────────┘                 └────────┘
```

Cloudflare Tunnel (the `cloudflared` service) establishes an outbound-only
connection to Cloudflare's edge — no inbound port needs to be opened on
the host at all. Requests to `<app>.<PUBLIC_DOMAIN>` arrive at
Cloudflare's edge, ride the tunnel back to `cloudflared`, and get handed
to Traefik on the `web` network exactly the same way the local path does;
from Traefik's perspective, a tunneled request and a `*.localhost` request
are routed identically, just via a different `Host()` value. The
`cloudflared` service itself, plus the exact tunnel-creation and
Cloudflare Access setup steps, are covered where the tunnel is wired into
this stack — see the Phase 2 section of [README.md](README.md).

## Prometheus: from a label to a scrape target

Prometheus never gets a static list of targets for app containers. Its
`docker-labelled-apps` job in `observability/prometheus/prometheus.yml`
uses `docker_sd_configs` to ask Docker directly for every running
container, then relabels the result:

```yaml
  - job_name: 'docker-labelled-apps'
    docker_sd_configs:
      - host: unix:///var/run/docker.sock
        refresh_interval: 30s
    relabel_configs:
      # Only keep containers that opted in with prometheus.scrape=true
      - source_labels: [__meta_docker_container_label_prometheus_scrape]
        regex: "true"
        action: keep
      # Point the scrape at the port the container declared
      - source_labels: [__meta_docker_container_label_prometheus_port,
                        __meta_docker_network_ip]
        regex: "(.+);(.+)"
        replacement: "$2:$1"
        target_label: __address__
      # Friendly instance name = container name
      - source_labels: [__meta_docker_container_name]
        regex: "/(.*)"
        target_label: instance
    metrics_path: /metrics
```

Step by step: `docker_sd_configs` surfaces every container as a
discovery target, with each of its Docker labels exposed as a Prometheus
meta-label (e.g. the `prometheus.scrape` label becomes
`__meta_docker_container_label_prometheus_scrape`). The first
`relabel_configs` rule drops any container that didn't set
`prometheus.scrape=true` — this is the opt-in gate, mirroring
`exposedByDefault: false` on the Traefik side. The second rule combines
the container's declared `prometheus.port` label with its actual Docker
network IP to build the real `__address__` Prometheus will scrape. The
third rule just renames the target for readability in Grafana/Prometheus
UIs. Adding `prometheus.scrape=true` and `prometheus.port=8000` to a new
app's labels is the entire integration — nothing in
`observability/prometheus/prometheus.yml` needs to change.

## Where each piece lives

| Piece                     | Path                                          |
|---------------------------|------------------------------------------------|
| Compose spine (all services, networks, volumes) | `docker-compose.yml`        |
| Traefik static config     | `traefik/traefik.yml`                          |
| Prometheus scrape config  | `observability/prometheus/prometheus.yml`      |
| Grafana provisioning      | `observability/grafana/provisioning/`          |
| Example app: arcade       | `apps/arcade/`                                 |
| Example app: live-board   | `apps/live_board/` (service name `live-board`) |
| App scaffold template     | `apps/_template/`                              |
| Portal renderer           | `portal/render-portal.py` → `portal/index.html`|
| Scaffold script           | `scripts/new-app.sh`                           |
| Registration auditor      | `scripts/audit-registry.sh`                    |
| Environment contract      | `.env.example`                                 |

See [docs/ADD-AN-APP.md](docs/ADD-AN-APP.md) for the walkthrough of using
these pieces to add a new app, and [PRINCIPLES.md](PRINCIPLES.md) for the
reasoning behind this design.
