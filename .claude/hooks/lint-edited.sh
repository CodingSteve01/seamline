#!/usr/bin/env bash
# PostToolUse hook: format the Python file an agent just edited and lint it. Errors go straight back (exit 2), so an
# undefined name or a too-complex function is fixed in the same turn.
file=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)
case "$file" in *.py) ;; *) exit 0 ;; esac
[ -f "$file" ] || exit 0
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0
uv run --frozen --quiet ruff format --quiet "$file" >/dev/null 2>&1 || true
out=$(uv run --frozen --quiet ruff check --fix --quiet "$file" 2>&1) && exit 0
echo "$out" | tail -40 >&2
exit 2
