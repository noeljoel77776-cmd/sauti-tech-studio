#!/bin/bash
# Rebuilds app/static/index.html from app/static/src/{template.html,app.js,input.css,tailwind.config.js}.
# Tailwind CSS is compiled with the pinned CLI and inlined, so the page works fully offline.
# Usage:  ./app/static/build.sh        (needs node/npx; first run downloads tailwindcss@3.4.17 into the npm cache)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
SRC="$DIR/src"
OUT_CSS="$(mktemp -t sauti-tw).css"
trap 'rm -f "$OUT_CSS"' EXIT

echo "→ compiling Tailwind (3.4.17)…"
(cd "$SRC" && npx -y tailwindcss@3.4.17 -c "$SRC/tailwind.config.js" -i "$SRC/input.css" -o "$OUT_CSS" --minify)

echo "→ inlining CSS + JS into index.html…"
node "$SRC/inline.js" "$SRC/template.html" "$SRC/app.js" "$OUT_CSS" "$DIR/index.html"
echo "✓ wrote $DIR/index.html ($(wc -c < "$DIR/index.html" | tr -d ' ') bytes)"
