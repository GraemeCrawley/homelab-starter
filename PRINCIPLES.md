# Principles

These are the working rules this template was built with — adapted in
spirit from the author's stack, genericized so nothing personal survives
the translation. Each one is a rule, why it matters, and how to see it
applied (or apply it yourself) in this repo.

## 1. Requirements before architecture

**Rule:** Write down what the thing needs to do before deciding how it
will be built. Architecture decisions made before requirements are
guesses wearing a diagram.

**Why:** It's tempting to reach for the interesting technical shape
first (a message queue, a plugin system, a generic abstraction) and
retrofit requirements to justify it. That produces infrastructure that's
solving a problem nobody described. Requirements first means every
architectural choice can be traced back to something the system actually
needs to do.

**How to apply it here:** Before adding a new app to this stack, write
one or two sentences on what it needs to do (serve a page, persist
something, call an external API) before touching `docker-compose.yml`.
That's usually enough to tell you whether it needs the `internal`
network (does it talk to Postgres?) or just `web`.

## 2. Extract abstractions from working code, not before it

**Rule:** Don't build the general version of something until you have at
least one concrete version working. Abstractions extracted from a single
real example are grounded; abstractions designed up front are usually
wrong in some detail you haven't hit yet.

**Why:** A template or framework built before any real usage tends to
encode assumptions that seemed reasonable but don't survive contact with
an actual use case. Building the concrete thing first, then noticing
what's actually shared, produces an abstraction shaped by evidence
instead of guesswork.

**How to apply it here:** `apps/_template/` — the scaffold every new app
starts from — wasn't designed in the abstract. It's what was left over
after building `arcade` (a stateful app, using Postgres) and `live-board`
(a stateless app, calling an external feed) and noticing what both of
them needed regardless of their differences: a `Dockerfile`, a
`compose-snippet.yml` with the label set, a `main.py` stub, tests. Two
concrete apps first, template second.

## 3. Build the feedback loop first

**Rule:** Before building the feature, build the thing that tells you
whether the feature works. A fast, trustworthy feedback loop is worth
more up front than the feature itself, because everything after it
depends on being able to tell success from failure quickly.

**Why:** Without a feedback loop, you find out a change is broken only
when someone else does, later, in circumstances that make it harder to
diagnose. With one, you find out in seconds, while the change is still
in your head.

**How to apply it here:** `scripts/audit-registry.sh` is the feedback
loop for the self-registration pattern in this stack (see principle 4).
It exists so that "is my new app actually wired up" is a single command
with an unambiguous answer (`OK — all apps wired.` or a `DRIFT` line
naming the gap), instead of something you find out by noticing the
portal tile is missing three days later.

## 4. Self-registering everything

**Rule:** If a system has N places that need to agree about a component
existing, that's N places for them to drift out of agreement. Prefer a
design where a component declares itself once and every consumer
discovers it from that single declaration.

**Why:** A central registry file (a list of apps, a list of routes, a
list of scrape targets) is a second source of truth that has to be kept
in sync with the first (the app actually existing and running). Every
manual sync point is a chance to forget, and "forgot to update the
registry" bugs are invisible until someone notices the symptom, which
might be routing, might be missing metrics, might be a missing dashboard
tile — three different failure modes for the same root cause.

**How to apply it here:** This is the core pattern of the whole stack.
Adding an app is one labelled service block in `docker-compose.yml` —
`traefik.*` labels for routing, `prometheus.*` labels for metrics,
`portal.*` labels for the dashboard tile. There is no second
`prometheus.yml` edit, no second Traefik config, no separate portal
list. See [ARCHITECTURE.md](ARCHITECTURE.md) for the full mechanism, and
[docs/ADD-AN-APP.md](docs/ADD-AN-APP.md) for the walkthrough of adding
one.

## 5. No hacky flows

**Rule:** If a step in a process only works when done by hand, in a
specific order, remembered correctly — that's a hacky flow, and it will
eventually be done wrong. Prefer a script or an automated check over a
paragraph of instructions that has to be followed perfectly every time.

**Why:** Documentation describing a manual multi-step process is a
promise that someone will eventually skip step 3. The fix isn't better
documentation, it's removing the manual steps: either automate them or
make the missing step detectable.

**How to apply it here:** `scripts/new-app.sh <name>` doesn't just
explain how to scaffold an app — it does it, substituting the app name
into every file and printing the exact compose snippet to paste, rather
than describing the substitution in prose and trusting you to do it by
hand. `scripts/audit-registry.sh` exists for the one step that genuinely
can't be automated away (pasting the snippet into `docker-compose.yml`
is a deliberate human decision point) by making the "did I do it right"
question a single command instead of a manual double-check.

## 6. Validate end-to-end

**Rule:** A component working in isolation is not the same claim as the
system working. Test the actual path a real request takes, through every
layer it actually passes through, before calling something done.

**Why:** It's possible for every individual piece to be correct in
isolation — the app runs, Traefik has a router rule, Prometheus has a
target — and the end-to-end path to still be broken, because the pieces
don't agree with each other (wrong port, wrong network, a label typo).
Only exercising the full path catches that class of bug.

**How to apply it here:** After bringing up a new app
(`docker compose up -d --build <name>`), the validation isn't "the
container is running" — it's opening `http://<name>.localhost/` in a
browser (does Traefik route it correctly?), checking
`scripts/audit-registry.sh` (is it wired for metrics and the portal?),
and regenerating the portal (does the tile appear?). All three, not just
one.

## 7. Lock regressions with tests

**Rule:** When you find and fix a bug, write a test that fails without
the fix and passes with it, before moving on. Otherwise the same bug can
come back silently on the next change.

**Why:** A bug fixed without a regression test is a bug that's one
refactor away from returning. The test is what turns "we fixed this
once" into "this can't happen again without a test failure telling us."

**How to apply it here:** Both example apps carry tests under
`apps/arcade/tests/` and `apps/live_board/tests/` that exercise real
behavior, not just smoke tests that the server starts:
`apps/arcade/tests/test_smoke.py` covers the health and metrics
endpoints, input validation (rejecting bad scores/names with 422), and
graceful degradation (returning 503 rather than crashing when the
database is unavailable); `apps/live_board/tests/test_cache.py` covers
the cache's TTL/staleness behavior and its last-good fallback path.
Neither suite unit-tests leaderboard persistence itself — that path
needs a live database and is verified by the operator's end-to-end
smoke check instead. When you add behavior to your own app, or fix
something that broke, add the test alongside the fix in the same
commit, in that app's `tests/` directory.

## 8. Idempotency

**Rule:** Prefer operations that produce the same result no matter how
many times they run, or whether they're interrupted partway through.
Idempotent operations are safe to retry, safe to re-run after a crash,
and safe to run defensively "just in case."

**Why:** Non-idempotent setup steps (an `INSERT` that fails the second
time, a script that errors if a directory already exists) turn every
re-run into a judgment call about whether it's safe. Idempotent ones turn
re-running into a non-event.

**How to apply it here:** `arcade`'s startup migration
(`migrations/0001_init.sql`) uses `CREATE TABLE IF NOT EXISTS`, so it's
safe to run on every container start, including restarts, without
tracking whether it already ran. `docker compose up -d --build` itself
is idempotent — running it again after a code change rebuilds and
replaces only what changed, rather than requiring a teardown first.

## Credit

Adapted in spirit from the author's stack — the specific incidents that
originally motivated each of these are not reproduced here; the rules and
the reasoning are what generalize.
