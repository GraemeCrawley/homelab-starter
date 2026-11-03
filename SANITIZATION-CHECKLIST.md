# Sanitization Checklist

Run this before publishing your own fork of `homelab-starter` (and again any time
before you push, if you've pasted in real config). It is the gate that enforces
**zero PII/secrets** in the published repo — no personal identifiers, no real app
names from anyone's private stack, no live credentials, no private keys, no
untracked-but-committed `.env`, and no real domains.

All commands run against **tracked** files only (`git grep` / `git ls-files`), so
your local scratch, `.env`, and ignored directories are automatically excluded —
they don't need to be clean, they need to stay untracked.

## Step 0 — list your own private terms (local file, never committed)

The checklist can't spell out *your* name, city, or private app names — writing
them here would publish them. Instead, the scrub reads them from
`.sanitize-terms` at the repo root. That file is in `.gitignore`, so it stays on
your machine. Create it once, one case-insensitive regex per line (`#` lines and
blank lines are ignored):

```text
# people: your name, usernames, emails, family members' names
yourname
yourgithubuser
you@yourmail\.example
# places: home city, street, workplace
yourcity
# your real domain(s) and private app / session names
yourdomain\.example
my-private-app
```

## Automated scrub — eight checks

Run all eight from the repo root in `bash` or `zsh`. Each has an expected
"CLEAN" result described in its comment. If any command prints `FOUND` /
`REVIEW`, open the listed file(s), replace the real value with a placeholder
(e.g. `REPLACE_ME`, `example.com`, `yourname`), and re-run the full block until
every check is clean.

These commands exclude this checklist file itself (via `-- ':!SANITIZATION-CHECKLIST.md'`) so the documented patterns don't self-match.

```bash
# 1. Your private terms from .sanitize-terms (names, family, city, private app names) — expect ZERO
[ -s .sanitize-terms ] || echo "MISSING .sanitize-terms — create it first (Step 0)"
git grep -niE -f <(grep -vE '^[[:space:]]*(#|$)' .sanitize-terms) -- ':!SANITIZATION-CHECKLIST.md' && echo "FOUND — fix" || echo "CLEAN: private terms"

# 2. This machine's hostname — expect ZERO
git grep -niw "$(hostname -s)" -- ':!SANITIZATION-CHECKLIST.md' && echo "FOUND — fix" || echo "CLEAN: hostname"

# 3. Secret-shaped assignments — expect only REPLACE_ME placeholders
git grep -niE '(TOKEN|SECRET|PASSWORD|API_KEY)=[^R$]' -- ':!SANITIZATION-CHECKLIST.md' | grep -v REPLACE_ME && echo "FOUND — fix" || echo "CLEAN: secrets"

# 4. Private key headers — expect ZERO
git grep -niE 'BEGIN (RSA|OPENSSH|PRIVATE) KEY' -- ':!SANITIZATION-CHECKLIST.md' && echo "FOUND — review" || echo "CLEAN: keys"

# 5. .env and .sanitize-terms must not be tracked — expect ZERO
git ls-files | grep -E '(^|/)\.(env|sanitize-terms)$' && echo "FOUND — remove" || echo "CLEAN: local files untracked"

# 6. No real domain — expect only allowed hosts (example.com, open-meteo.com, hacker-news, open-notify, anthropic.com)
git grep -niE '[a-z0-9-]+\.(com|net|org|io)' -- ':!SANITIZATION-CHECKLIST.md' | grep -vE 'example\.com|open-meteo\.com|hacker-news|firebaseio|open-notify|anthropic\.com|claude\.ai|schema|w3\.org|localhost' && echo "REVIEW hits above" || echo "CLEAN: domains"

# 7. Tailscale and LAN addresses — expect ZERO (Tailscale uses 100.64.0.0/10 and *.ts.net names)
git grep -nE '\b100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.[0-9]{1,3}\.[0-9]{1,3}\b|\.ts\.net\b|\b192\.168\.[0-9]{1,3}\.[0-9]{1,3}\b' -- ':!SANITIZATION-CHECKLIST.md' && echo "FOUND — fix" || echo "CLEAN: addresses"

# 8. Claude session names — expect only the examples (arcade, live-board, <app>, my-app)
git grep -ohE '\b[a-z0-9][a-z0-9-]*-claude\b' -- ':!SANITIZATION-CHECKLIST.md' | sort -u | grep -vxE '(arcade|live-board|my-app|app)-claude' && echo "REVIEW names above" || echo "CLEAN: session names"
```

Notes on interpreting results:

- Checks 1, 2, 4, 5, 7 must report **CLEAN** with no exceptions.
- Check 3 should report **CLEAN**; the only acceptable non-clean lines are ones
  that were already filtered out because they contain `REPLACE_ME`.
- Check 6 may surface *benign* hits that are not real leaks — e.g. the
  `cloudflare/cloudflared` Docker image name, `apps.example.com`, MIT license
  boilerplate, JSON Schema `$schema` URLs. Read each hit; only fix the ones that
  are an actual real domain, not an allowed placeholder or infra reference.
- Check 8 lists every `<name>-claude` tmux session name in the repo. Anything
  other than the example apps is probably one of your real sessions — rename it
  to `<app>-claude` or `arcade-claude`.

## Manual review checklist

Beyond the grep sweep, confirm each of these by hand before publishing:

- [ ] `.env` exists only as `.env.example` in the repo; the real `.env` is listed
      in `.gitignore` and does **not** appear in `git ls-files`.
- [ ] No `data/` or `backups/` directory is committed (`git ls-files | grep -E '^(data|backups)/'` returns nothing but `.gitkeep` files).
- [ ] No screenshots or doc images reference a real domain, hostname, or
      Cloudflare tunnel ID — only `example.com` / `apps.example.com` / `localhost`.
- [ ] Grafana and PostgreSQL credentials in compose files / provisioning configs
      are placeholders (`REPLACE_ME`, `changeme`, or env-var references), not real
      passwords.
- [ ] Cloudflare Tunnel token/ID fields are placeholders, not a live tunnel value.
- [ ] `docs/superpowers/` (the internal spec + implementation-plan process docs)
      is untracked and listed in `.gitignore` — it must not ship in the published
      template, and it contains the very PII terms this checklist scrubs for.

If every automated check is CLEAN (or its only non-clean hits are confirmed
benign) and every manual box above is checked, the repo is safe to publish.
