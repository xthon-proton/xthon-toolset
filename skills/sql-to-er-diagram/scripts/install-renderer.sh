#!/usr/bin/env bash
set -euo pipefail

readonly REVISION="49ca7d7d7d0dd6e0ad6d3f8ce4b73cb3369df40b"
readonly TOOL_DIR="${SQL_TO_ER_TOOL_DIR:-$HOME/.local/share/sql-to-er-diagram/renderer}"

# This command receives no schema path or diagram data. It only populates npm's
# private renderer directory. Rendering itself uses that installed binary
# directly and never invokes npm or npx.
mkdir -p "$TOOL_DIR"
NPM_CONFIG_AUDIT=false \
NPM_CONFIG_FUND=false \
NPM_CONFIG_UPDATE_NOTIFIER=false \
npm install \
  --prefix "$TOOL_DIR" \
  --no-save \
  --no-package-lock \
  "github:royalbhati/sqltoerdiagram#${REVISION}" >/dev/null

"$TOOL_DIR/node_modules/.bin/sql-to-er-diagram" --help >/dev/null

printf 'Renderer %s is installed locally. ERD rendering does not use the network.\n' "$REVISION"
