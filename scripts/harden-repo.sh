#!/usr/bin/env bash
#
# harden-repo.sh [owner/repo] - applies the repository settings every project of this template should have.
# Idempotent: run it again after changing visibility, it then switches on what the plan did not allow before.
#
#   merge          squash only, PR title as commit title, branches deleted after merge, no auto-merge
#   security       Dependabot alerts and security updates, secret scanning with push protection,
#                  private vulnerability reporting
#   actions        read-only GITHUB_TOKEN, workflows may not approve PRs, actions must be pinned to a full SHA
#   ruleset main   PR required, CI green ("Quality gate", "PR title"), linear history, no force push or deletion;
#                  admins may bypass
#
# Some of these need a public repository or a paid plan (rulesets on private repositories, secret scanning on
# private repositories). Those print SKIP with the reason instead of failing.
set -uo pipefail
repo=${1:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}
failed=0

step() { # <name> <gh api args...>
    local name="$1" out; shift
    if out=$(gh api "$@" 2>&1); then
        echo "PASS|$name"
    elif grep -qiE 'upgrade|not available|advanced security|must be public|not found|422' <<<"$out"; then
        echo "SKIP|$name|$(sed -n 's/.*"message":"\([^"]*\)".*/\1/p' <<<"$out" | head -1)"
    else
        echo "FAIL|$name|$(head -c 300 <<<"$out")"; failed=1
    fi
}

step merge -X PATCH "repos/$repo" \
    -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false \
    -F delete_branch_on_merge=true -F allow_auto_merge=false -F allow_update_branch=true \
    -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY \
    -F has_wiki=false -F has_projects=false
step dependabot-alerts -X PUT "repos/$repo/vulnerability-alerts"
step dependabot-security-updates -X PUT "repos/$repo/automated-security-fixes"
step secret-scanning -X PATCH "repos/$repo" --input - <<'JSON'
{"security_and_analysis": {"secret_scanning": {"status": "enabled"},
                           "secret_scanning_push_protection": {"status": "enabled"}}}
JSON
step private-vulnerability-reporting -X PUT "repos/$repo/private-vulnerability-reporting"
step actions-token -X PUT "repos/$repo/actions/permissions/workflow" \
    -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false
step actions-pinning -X PUT "repos/$repo/actions/permissions" \
    -F enabled=true -f allowed_actions=all -F sha_pinning_required=true

ruleset=$(cat <<'JSON'
{"name": "main", "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
 "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}],
 "rules": [
   {"type": "deletion"}, {"type": "non_fast_forward"}, {"type": "required_linear_history"},
   {"type": "pull_request", "parameters": {"required_approving_review_count": 0, "dismiss_stale_reviews_on_push": true,
     "require_code_owner_review": false, "require_last_push_approval": false,
     "required_review_thread_resolution": true, "allowed_merge_methods": ["squash"]}},
   {"type": "required_status_checks", "parameters": {"strict_required_status_checks_policy": false,
     "required_status_checks": [{"context": "Quality gate"}, {"context": "PR title"}]}}
 ]}
JSON
)
existing=$(gh api "repos/$repo/rulesets" --jq '.[] | select(.name == "main") | .id' 2>/dev/null | grep -E '^[0-9]+$' || true)
if [ -n "$existing" ]; then
    step ruleset-main -X PUT "repos/$repo/rulesets/$existing" --input - <<<"$ruleset"
else
    step ruleset-main -X POST "repos/$repo/rulesets" --input - <<<"$ruleset"
fi
exit "$failed"
