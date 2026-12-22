#!/usr/bin/env bash
# check-seamline.sh - seamline judges its own repository: architecture facts a branch adds, against the committed
# baseline. Unlike a consumer, this repository runs the seamline of its own checkout (uv run), not a pinned release:
# a change to a detector is judged by the changed detector.
#
# Judges every file that differs from the merge base with the base ref. Fails only on a new or worse fact (rule of
# severity error, cycle or forbidden dependency); signals are printed and never fail. A branch that changes
# seamline.toml or .seamline/ is judged over the whole repository. Exit 3 means a check could not run: incomplete is
# never a pass.
#
# Python imports are not read yet, so cycles and forbidden dependencies between modules stay with import-linter; this
# check proves that seamline runs on itself and judges rules, and takes over the import graph once it is read.
#
#   bash scripts/check-seamline.sh                       # against origin/main
#   bash scripts/check-seamline.sh --base-ref origin/x   # against another base
set -uo pipefail

BASE_REF="origin/main"
while [ $# -gt 0 ]; do
    case "$1" in
        --base-ref) BASE_REF="${2:?--base-ref needs a value}"; shift 2 ;;
        -h|--help) sed -n '3,15p' "$0"; exit 0 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done

cd "$(git rev-parse --show-toplevel)"
SCOPE=(--changed-since "$BASE_REF")
if [ -n "$(git diff --name-only "$BASE_REF"...HEAD -- seamline.toml .seamline 2>/dev/null)" ]; then
    echo "seamline configuration or baseline changed: judging the whole repository"
    SCOPE=()
fi

uv run --frozen --quiet python -m seamline ${SCOPE[@]+"${SCOPE[@]}"} \
    --detectors rules,cycle,forbidden-dependency --baseline .seamline/baseline.json --fail-on rule
status=$?
if [ "$status" -ne 0 ]; then
    echo "BLOCK|seamline: the branch adds or worsens an architecture fact, a check could not run (exit 3), or seamline failed (exit $status, see above)"
fi
exit "$status"
