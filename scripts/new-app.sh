#!/usr/bin/env bash
# Scaffold a new app from apps/_template/.
# Usage: scripts/new-app.sh <name>   (name: ^[a-z][a-z0-9-]+$)
set -euo pipefail
NAME="${1:-}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
[[ "$NAME" =~ ^[a-z][a-z0-9-]+$ ]] || { echo "usage: new-app.sh <name>  (lowercase, alnum, hyphens)"; exit 1; }
DEST="$REPO/apps/$NAME"
[[ -e "$DEST" ]] && { echo "apps/$NAME already exists"; exit 1; }
cp -r "$REPO/apps/_template" "$DEST"
# Substitute the app name into the scaffolded files. The human-decision
# placeholders (REPLACE_ME_Title / description / section / url) are left for you.
find "$DEST" -type f -exec perl -pi -e "s/REPLACE_ME_name/\Q$NAME\E/g" {} +
echo "Created apps/$NAME from _template."
echo
echo "Next steps:"
echo "  1. Edit apps/$NAME/main.py — add your routes where marked REPLACE_ME."
echo "  2. Paste this into docker-compose.yml (replace REPLACE_ME_name with '$NAME'):"
echo
sed "s/REPLACE_ME_name/$NAME/g" "$DEST/compose-snippet.yml"
echo
echo "  3. docker compose up -d --build $NAME"
echo "  4. python3 portal/render-portal.py   # refresh the portal"
echo "  5. scripts/audit-registry.sh          # confirm it's wired"
