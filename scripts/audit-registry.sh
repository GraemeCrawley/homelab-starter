#!/usr/bin/env bash
# Audit that every app under apps/ is wired into docker-compose.yml with the
# self-registering label set. Exits non-zero if any app is missing a surface.
#
# The service block for a given apps/<name> directory isn't always keyed by
# <name> in docker-compose.yml — a directory can use underscores while its
# compose service name uses hyphens (e.g. apps/live_board -> `live-board:`).
# So a block is matched either by its own key equalling <name>, or by its
# `build: ./apps/<name>` line, and the full block (2-space-indented service
# key down to the next top-level line) is extracted for the label check.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE="$REPO/docker-compose.yml"
drift=0
for dir in "$REPO"/apps/*/; do
  name="$(basename "$dir")"
  # Skip the copy-me skeleton and any non-app cruft (__pycache__, dotdirs, ...)
  [[ "$name" == "_template" || "$name" == __* || "$name" == .* ]] && continue
  block="$(awk -v name="$name" '
    /^[A-Za-z]/ { if (capture && keep) print buf; capture=0; next }
    /^  [A-Za-z0-9_.-]+:[[:space:]]*$/ {
      if (capture && keep) print buf
      svc=$0
      sub(/^  /, "", svc); sub(/:[[:space:]]*$/, "", svc)
      buf=$0"\n"
      capture=1
      keep=(svc==name) ? 1 : 0
      next
    }
    capture {
      buf = buf $0 "\n"
      if ($0 ~ ("build:[[:space:]]*\\./apps/" name "/?[[:space:]]*$")) keep=1
    }
    END { if (capture && keep) print buf }
  ' "$COMPOSE" 2>/dev/null || true)"
  has_tile=$(grep -qF 'portal.tile=true' <<<"$block" && echo yes || echo NO)
  has_scrape=$(grep -qF 'prometheus.scrape=true' <<<"$block" && echo yes || echo NO)
  printf '%-20s portal:%-4s prometheus:%-4s\n' "$name" "$has_tile" "$has_scrape"
  [[ "$has_tile" == yes && "$has_scrape" == yes ]] || drift=1
done
[[ "$drift" -eq 0 ]] && echo "OK — all apps wired." || { echo "DRIFT — fix the NO entries."; exit 1; }
