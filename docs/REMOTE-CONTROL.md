# Remote control — one Claude Code session per app

> **OPTIONAL.** Nothing in this document is required to run the stack. Docker Compose,
> Traefik, Postgres, the example apps, the portal, and observability all work fully without
> any of this. This module exists for one specific workflow: driving app development from
> Claude Code, including from your phone, without keeping a laptop open. Skip this file
> entirely if that's not you.

*Last updated: 2026-11-03.*

## Credit

This module is genericized from the author's real day-to-day workflow for operating a
home-server stack. The rest of this template describes the infrastructure; this page
describes how the author actually works on it.

**What ships here vs. what's described.** Only `scripts/rc` and the `/rc-new` and
`/wire-app` commands ship in this repo. Everything from "Reaching it from your phone"
onward describes how the author's setup runs today — parking, restore, the status page,
messaging between sessions — so you can build the same pieces if you want them. Each
section says what the piece does and the one or two details that make it safe, which are
the parts that took real failures to learn.

## The model

One long-lived `tmux` session per app, each running its own `claude` process, each named
`<app>-claude`. Instead of one Claude Code session juggling every app in the repo, each app
gets a dedicated session with its own context, its own working directory (`apps/<app>/`),
and its own conversation history. Because they're detached tmux sessions on the server,
they keep running when you close your laptop, and you can pick any of them up from a
terminal, from SSH on a phone, or from the Claude Code mobile app.

## Prerequisites

- **Claude Code CLI** (`claude`) installed and authenticated on the machine that hosts
  the sessions (typically the same host running the Docker stack).
- **tmux** on that same machine.
- Claude Code's built-in **`/remote-control`** command, which links a terminal session to
  the Claude mobile and web apps.
- For phone access over SSH: **Tailscale** on the server and the phone, and an SSH client
  on the phone (the author uses **Termius**). Both optional.

Nothing here talks to Docker; it's purely about how you run Claude Code while working on
the apps under `apps/`.

## `scripts/rc <app>` — start a session

```bash
scripts/rc arcade            # create the arcade-claude session if needed, then attach
scripts/rc arcade --detach   # same, but leave it detached and print how to reach it
```

`rc` creates the tmux session, launches `claude` in it, answers the one-time "trust this
folder" prompt, waits for the input box, sends `/remote-control`, and confirms it reports
active — all without you touching it, so a script or another Claude session can run it.

By default `<app>` resolves under `apps/` in this repo. Point it elsewhere with
`RC_PROJECTS_DIR`:

```bash
RC_PROJECTS_DIR=/path/to/other/apps scripts/rc my-app
```

If the session already exists, `rc` attaches to it (or, in `--detach` mode, reports that
it's already up rather than relaunching). If stdout isn't a terminal — e.g. invoked from
another tool — it detaches automatically. Reattach any time with `tmux attach -t <app>-claude`.

### The trust-prompt fix

Claude Code's "Do you trust this folder?" prompt now has **"No, exit"** highlighted by
default. The original `rc` just pressed Enter, which picked "No, exit": Claude quit, and
the `/remote-control` that `rc` typed next landed in a plain shell instead. `rc` now:

1. presses Down until the highlighted option is **Yes**, checking the screen after each
   press (a key sent before the menu is ready gets dropped), and only then presses Enter;
2. gives up without pressing Enter if it never sees **Yes** highlighted, and tells you to
   attach;
3. refuses to type anything if Claude isn't running in the pane — so nothing it sends can
   ever run as a shell command.

Only auto-accept trust for folders you created yourself.

## Reaching it from your phone

Two routes, for different jobs:

- **Claude mobile app** — any session that ran `/remote-control` shows up in the app. Best
  for chatting with a session.
- **SSH over Tailscale** — install Tailscale on the server and the phone so they share a
  private network (a "tailnet"), then point an SSH client such as Termius at the server's
  Tailscale name. Run `tmux ls` to see sessions and `tmux attach -t arcade-claude` to sit
  in one, or run `rc`, `rc-wake` and the other commands below. Best for anything the app
  can't do: starting, waking or restarting sessions.

Nothing is opened to the internet for either route: Tailscale is a private network
between your own devices, and `/remote-control` connects out from the server.

## Keeping memory in check: parking

Each live `claude` process holds a few hundred MB. With many apps that adds up, so idle
sessions get **parked**: the tmux session is killed but the conversation stays on disk,
ready to resume exactly where it stopped.

The pieces share one manifest file, `~/.config/rc/sessions.tsv`, one line per session:
app name, working directory, conversation id, and `active` or `parked`.

| Command | What it does |
|---|---|
| `rc-snapshot` | Records every running `<app>-claude` session and its newest conversation id into the manifest. Merges: sessions that are down keep their line, so a parked session never loses its id. |
| `rc-park <app>` | Snapshots, marks the app `parked`, kills its tmux session. Frees the memory. |
| `rc-wake <app>` | Marks the app `active` again and runs `rc-restore`, which resumes it with `claude --resume <id>`. |

**Auto-parking.** A cron job (hourly) parks any session idle for more than 12 hours.
Two details make it safe:

- "Idle" means time since the last real model reply in the conversation file — not the
  file's modified time, which background bookkeeping bumps even in a dead-idle session.
- A session that was just started or woken counts its start time as activity, so it isn't
  parked the moment it comes up.

A short protect list of sessions (e.g. one that coordinates the others) is never parked.
Scheduled jobs that message a session use `notify-session send --wake` (below), so a
parked target is woken first instead of the job silently doing nothing.

## After a reboot: `rc-restore`

`rc-restore` brings every `active` session in the manifest back, each resuming its saved
conversation. It runs at boot from a systemd **user** service (`rc-restore.service`) whose
stop step runs `rc-snapshot`, so the manifest is refreshed on every clean shutdown.

For each session it waits for the network, starts `claude --resume <id>`, handles the
trust prompt (moving to **Yes** first, as above), picks "Resume from summary" when a
large conversation offers it, confirms the `/remote-control` dialog, and then sends one
line asking the session to restate its task and carry on — or to stop and say what it
needs if it was waiting on you.

It skips anything already running and leaves `parked` sessions down. It's safe to run by
hand any time. Give the service no start timeout: restore is serial and bounded per
session, and a fixed cap kills it partway once you have a dozen sessions.

## The Sessions page

A small status page lists every session in the manifest as up, down or parked, with a
**Start** button on each. It's reachable **only over Tailscale**:

- It listens on the server's Tailscale address only, not `0.0.0.0`, and is deliberately
  **not** routed through Traefik or Cloudflare. Only your own devices can load it.
- **Start** runs `rc-wake <app>`, and only for a name already in the manifest. No other
  command, argument or path is accepted.
- **Start all** wakes only sessions marked `active` whose Claude isn't running (crashed),
  never parked ones.
- Wakes run one at a time and are refused when the server is low on memory.
- POST requests must come from the page itself (checked with the `Origin` header plus a
  custom header), so another website can't press the buttons for you.

It's a single-file Python standard-library server plus one HTML page, run as a systemd
user service with `Restart=always` (the Tailscale address may not exist yet at boot).

## Messages between sessions: `notify-session`

Sessions sometimes need to hand work to each other. `notify-session` is the one script
they use instead of raw `tmux send-keys` / `capture-pane`:

```bash
notify-session send arcade 'Schema changed: leaderboard.score is now an integer.'
notify-session send --wake arcade 'Nightly job: check the leaderboard.'   # wake it first if parked
notify-session read arcade 40                                              # last 40 lines, read-only
```

- Every message is prefixed `From <sender>: `, so the receiver knows who sent it and a
  message can never start with `/` (a slash command) or `!` (a shell command). Scheduled
  jobs set `NOTIFY_SENDER` so they aren't mislabelled as whichever session was last active.
- It refuses to send if the target pane is a bare shell rather than Claude.
- It closes an open menu before typing, but never interrupts a reply in progress.
- `read` only captures the screen; it never sends a key, so checking on a busy session
  can't disturb it.
- Callers single-quote the message: in double quotes, backticks and `$(...)` are run by
  the *sender's* shell before the script sees them.

One script also means one permission rule to allow in Claude Code, instead of approving
raw tmux commands one by one.

## `/rc-new <app>` and `/wire-app`

`/rc-new` (`.claude/commands/rc-new.md`) runs `scripts/rc <app> --detach` from inside a
Claude Code session and reports whether remote-control came up **ACTIVE**, or what to
check if it didn't.

`/wire-app` (`.claude/skills/wire-app/SKILL.md`) drives the app-registration steps from
`docs/ADD-AN-APP.md` — scaffold, compose labels, portal regen, audit — as
`/wire-app new <name>` or `/wire-app audit`.

## What this is not

- Not a deployment tool — none of this runs `docker compose`; it only manages tmux and
  `claude` processes.
- Not required for local dev, the tunnel, or any app functionality — every other document
  in this repo assumes you don't have this module at all.
- Not a multi-user or security boundary — it's a convenience layer for one operator
  running their own stack. The Sessions page relies on Tailscale for access control; don't
  expose it any other way.
