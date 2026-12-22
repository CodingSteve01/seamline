#!/usr/bin/env bash
#
# quality-gate.sh - one command for every deterministic check a branch needs. The same script runs in hooks and CI.
#
# Each check writes to its own log file (never through a pipe, so the exit code is the check's own). One summary line
# per check: PASS|name, FAIL|name|<first BLOCK or error line>, SKIP|name|reason, then GATE|PASS or GATE|FAIL.
# Exit 0 only when the gate passes.
#
#   bash scripts/quality-gate.sh                       # against origin/main
#   bash scripts/quality-gate.sh --base-ref origin/x   # against another base
#   bash scripts/quality-gate.sh --json                # the summary as one JSON object
#   bash scripts/quality-gate.sh --fast                # skip the test suite (pre-push)
#   bash scripts/quality-gate.sh --strict              # a missing optional tool fails instead of SKIP (CI)
#
# Agents: run this before handing work back, require exit 0, and paste the --json output verbatim.

set -uo pipefail

BASE_REF="origin/main"
JSON=0
FAST=0
STRICT=0
while [ $# -gt 0 ]; do
    case "$1" in
        --base-ref) BASE_REF="${2:?--base-ref needs a value}"; shift 2 ;;
        --json) JSON=1; shift ;;
        --fast) FAST=1; shift ;;
        --strict) STRICT=1; shift ;;
        -h | --help) sed -n '3,15p' "$0"; exit 0 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
git rev-parse -q --verify "$BASE_REF" >/dev/null || BASE_REF=HEAD # a repo without the remote yet: empty diff
MERGE_BASE="$(git merge-base "$BASE_REF" HEAD 2>/dev/null)" || MERGE_BASE="$(git rev-parse HEAD 2>/dev/null || echo HEAD)"
LOGDIR="$(mktemp -d "${TMPDIR:-/tmp}/quality-gate.XXXXXX")"
RUN=(uv run --frozen --quiet)

RESULTS=()
GATE_OK=1

json_escape() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | tr -d '\n\r\t'; }

record() { # <status> <name> <detail>
    RESULTS+=("$1|$2|$3")
    [ "$1" = "FAIL" ] && GATE_OK=0
    return 0
}

run_check() { # <name> <needed tool or -> <command...>
    local name="$1" tool="$2"; shift 2
    local log="$LOGDIR/$name.log" status first
    if [ "$tool" != "-" ] && ! command -v "$tool" >/dev/null 2>&1; then
        if [ "$STRICT" = 1 ]; then record FAIL "$name" "$tool not installed (--strict)"; else record SKIP "$name" "$tool not installed"; fi
        return 0
    fi
    "$@" > "$log" 2>&1
    status=$?
    if [ "$status" -eq 0 ]; then record PASS "$name" "$log"; return 0; fi
    first="$(grep -m1 '^BLOCK|' "$log" || true)"
    [ -n "$first" ] || first="$(grep -m1 -i -E 'error|fail|broken|would reformat' "$log" || true)"
    [ -n "$first" ] || first="exit $status"
    record FAIL "$name" "$first (log: $LOGDIR/$name.log)"
}

changed() { # <ext regex> -> changed files (committed, staged, unstaged, untracked)
    { git diff --name-only --diff-filter=d "$MERGE_BASE" 2>/dev/null; git ls-files --others --exclude-standard; } | grep -E "\\.($1)\$" | sort -u
}

sh_syntax() { local f; for f in $(changed sh); do bash -n "$f" || return 1; done; }
semgrep_check() { local f; f="$(changed 'py|sh')"; [ -z "$f" ] || semgrep scan --config p/default --metrics off --error --quiet $f; }
actionlint_check() { local f; f="$(changed 'yml|yaml' | grep '^.github/workflows/')"; [ -z "$f" ] || actionlint $f; }
commit_titles() { [ "$MERGE_BASE" = "$(git rev-parse HEAD 2>/dev/null)" ] || python3 scripts/check_commits.py --range "$MERGE_BASE..HEAD"; }

if ! command -v uv >/dev/null 2>&1; then
    record FAIL setup "uv missing: https://docs.astral.sh/uv/getting-started/installation/"
elif ! uv sync --frozen --quiet > "$LOGDIR/setup.log" 2>&1; then
    record FAIL setup "uv sync failed (log: $LOGDIR/setup.log)"
else
    run_check format - "${RUN[@]}" ruff format --check .
    run_check lint - "${RUN[@]}" ruff check .
    run_check types - "${RUN[@]}" mypy
    run_check architecture - "${RUN[@]}" lint-imports
    run_check seamline - bash scripts/check-seamline.sh --base-ref "$BASE_REF"
    run_check code-quality - "${RUN[@]}" python scripts/check_code_quality.py --base-ref "$MERGE_BASE"
    run_check deadcode - "${RUN[@]}" vulture
    run_check sh-syntax - sh_syntax
    run_check actionlint actionlint actionlint_check
    run_check semgrep semgrep semgrep_check
    run_check commit-titles - commit_titles
    if [ "$FAST" = 1 ]; then
        record SKIP test "--fast"
    else
        run_check test - "${RUN[@]}" pytest --cov --cov-report=term
    fi
fi

if [ "$JSON" = 1 ]; then
    printf '{"gate":"%s","base":"%s","logs":"%s","checks":[' "$([ "$GATE_OK" = 1 ] && echo PASS || echo FAIL)" "$(json_escape "$BASE_REF")" "$(json_escape "$LOGDIR")"
    sep=""
    for r in "${RESULTS[@]}"; do
        st="${r%%|*}"; rest="${r#*|}"; nm="${rest%%|*}"; detail="${rest#*|}"
        [ "$st" = "PASS" ] && detail=""
        printf '%s{"name":"%s","status":"%s","detail":"%s"}' "$sep" "$nm" "$st" "$(json_escape "$detail")"
        sep=","
    done
    printf ']}\n'
else
    for r in "${RESULTS[@]}"; do
        st="${r%%|*}"; rest="${r#*|}"; nm="${rest%%|*}"; detail="${rest#*|}"
        if [ "$st" = "PASS" ]; then echo "PASS|$nm"; else echo "$st|$nm|$detail"; fi
    done
    echo "GATE|$([ "$GATE_OK" = 1 ] && echo PASS || echo FAIL)"
fi
[ "$GATE_OK" = 1 ]
