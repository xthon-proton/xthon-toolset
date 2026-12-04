#!/usr/bin/env bash
set -euo pipefail
umask 077

readonly REVISION="49ca7d7d7d0dd6e0ad6d3f8ce4b73cb3369df40b"
readonly TOOL_DIR="${SQL_TO_ER_TOOL_DIR:-$HOME/.local/share/sql-to-er-diagram/renderer}"
readonly TOOL_BIN="$TOOL_DIR/node_modules/.bin/sql-to-er-diagram"

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <schema-file> [sql-to-er-diagram options]" >&2
  exit 2
fi

input="$1"
shift

if [[ ! -f "$input" ]]; then
  echo "Schema file not found: $input" >&2
  exit 1
fi

filename="$(basename "$input")"
stem="${filename%.*}"
output="${ERD_OUTPUT:-diagrams/${stem}.erd.svg}"

mkdir -p "$(dirname "$output")"

# Run the installed renderer directly: rendering never invokes npm/npx and cannot
# fetch packages. Run install-renderer.sh separately with no schema arguments.
if [[ ! -x "$TOOL_BIN" ]]; then
  echo "Renderer is not installed. Run install-renderer.sh before rendering." >&2
  exit 1
fi

"$TOOL_BIN" \
  "$input" \
  --output "$output" \
  "$@"

chmod 600 "$output"
printf '%s\n' "$output"
