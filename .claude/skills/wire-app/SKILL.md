---
name: wire-app
description: Use this skill when starting a new app on this stack, or when asked to audit which apps are correctly registered on the portal + Prometheus. Modes are `new <name>` (scaffold + registration walkthrough) and `audit` (check existing apps for drift). Part of the OPTIONAL Claude remote-control module — see docs/REMOTE-CONTROL.md.
---

# /wire-app — App registry wiring

Keep every app wired into the stack's two self-registering surfaces in a single ceremony:

1. **Portal tile** — Docker labels (`portal.tile=true`, `portal.title`, `portal.description`,
   `portal.section`, `portal.url`). Auto-discovered by `portal/render-portal.py` from running
   containers — no central list to maintain.
2. **Prometheus scrape** — Docker labels (`prometheus.scrape=true`, `prometheus.port`). Picked up
   by the compose-file service discovery so the app's `/metrics` shows up in Grafana without any
   `prometheus.yml` edits.

There is no third surface in this lean-core template — no auth probe, no separate docs registry.
`scripts/audit-registry.sh` checks exactly these two labels.

## Argument shape

Read `$ARGUMENTS`. First word is the mode.

| Args | Mode |
|---|---|
| `audit` (or empty) | Run the audit only. |
| `new <name>` | Scaffold a new app named `<name>` and walk through wiring it in. |

If `$ARGUMENTS` is empty, default to `audit` and tell the user.

## Mode: `audit`

Run the audit script from the repo root:

```bash
scripts/audit-registry.sh
```

Surface the output verbatim. It prints one line per app under `apps/` with `portal:`/`prometheus:`
yes/NO, then `OK` or `DRIFT` overall. If it exits non-zero, summarize which app(s) are missing which
label(s) and offer to help fix the compose block. Don't edit `docker-compose.yml` without asking —
it's the user's live infra definition.

## Mode: `new <name>`

Goal: end with a scaffolded app dir, the compose snippet pasted in with real label values, portal
regenerated, and the audit green.

1. **Validate name** — must match `^[a-z][a-z0-9-]+$`. If not, ask the user to pick another.

2. **Ask the questions the user owns** (use AskUserQuestion if available — these aren't technical
   defaults):
   - **Title** for the portal tile (human-readable, e.g. "Arcade").
   - **One-line description** for the portal tile (≤120 chars).
   - **Section** — `apps` (default) or another grouping heading used elsewhere in the compose file.
   - **URL** the tile should link to — for local dev this is typically
     `http://<name>.localhost/`; for a tunneled deployment it might be
     `https://apps.example.com/<name>/`. Ask which applies.

3. **Run the scaffold script:**
   ```bash
   scripts/new-app.sh <name>
   ```
   This copies `apps/_template/` to `apps/<name>/` and prints a compose snippet with
   `REPLACE_ME_*` placeholders already substituted for `<name>` (the human-decision fields —
   title, description, section, url — are still placeholders).

4. **Fill in the compose snippet** the script printed, substituting the answers from step 2 into
   `portal.title`, `portal.description`, `portal.section`, `portal.url`. Leave
   `prometheus.scrape=true` and `prometheus.port` as-is unless the app listens on a different port.

5. **Hand the finished snippet to the user** to paste into `docker-compose.yml` under `services:`.
   Don't edit `docker-compose.yml` or run `docker compose` yourself — those touch live infra and
   are the operator's call. You've prepared the app dir and the snippet; they wire it in and deploy.

6. **Print the remaining checklist** for the user to run themselves:
   - Paste the compose snippet into `docker-compose.yml`.
   - `docker compose up -d --build <name>` to deploy.
   - `python3 portal/render-portal.py` to regenerate the portal tile immediately.
   - `scripts/audit-registry.sh` to confirm green.

See `docs/ADD-AN-APP.md` for the full end-to-end walkthrough with more detail on each step.

## Don't do these

- Don't run `docker compose` on the user's behalf — every invocation restarts or recreates live
  containers, which is the operator's decision.
- Don't edit `docker-compose.yml` directly without the user confirming the values first — hand
  them the filled-in snippet instead.
- Don't invent a third registration surface (no auth probe, no external docs registry) — this
  template keeps the core lean to exactly portal + Prometheus.

## Common pitfalls

- **Docker labels need a container recreate**, not just a restart, to take effect — that's what
  `docker compose up -d --build <name>` is for.
- **`portal.section`** is just a grouping string used by `render-portal.py` for headings; any
  value works, but stay consistent with what's already in `docker-compose.yml`.
- **The portal is a static file** (`portal/index.html`) — it only reflects reality after
  `render-portal.py` runs again, whether by hand or on a cron.
