#!/usr/bin/env bash
#
# init.sh <Name> - turns the template into a project: renames the package "starter" to the snake_case form of <Name>
# (TripPlanner -> trip_planner), the distribution and command to its kebab-case form (trip-planner), and the title
# "Starter" in texts to <Name>. Run once, right after creating the repository from the template, then `uv sync`.
set -euo pipefail
name=${1:?usage: bash scripts/init.sh <Name in PascalCase>}
[[ "$name" =~ ^[A-Z][A-Za-z0-9]*$ ]] || { echo "init.sh: '$name' is not PascalCase" >&2; exit 2; }
cd "$(git rev-parse --show-toplevel)"
[ -d src/starter ] || { echo "init.sh: src/starter is missing, already initialised?" >&2; exit 1; }
snake=$(printf %s "$name" | sed -E 's/([a-z0-9])([A-Z])/\1_\2/g' | tr '[:upper:]' '[:lower:]')
kebab=${snake//_/-}
git mv src/starter "src/$snake"
export SNAKE="$snake" KEBAB="$kebab" NAME="$name"
git ls-files | grep -v -x -e scripts/init.sh -e uv.lock | xargs grep -l -E 'starter|Starter' | xargs perl -pi -e '
    s/^name = "starter"/name = "$ENV{KEBAB}"/;
    s/^starter = "starter\.cli:main"/$ENV{KEBAB} = "$ENV{SNAKE}.cli:main"/;
    s/prog="starter"/prog="$ENV{KEBAB}"/;
    s/"starter: /"$ENV{KEBAB}: /;
    s/uv run starter /uv run $ENV{KEBAB} /;
    s/\bstarter\b/$ENV{SNAKE}/g;
    s/\bStarter\b/$ENV{NAME}/g;
'
uv lock --quiet
echo "init.sh: package $snake, command $kebab. Next: uv sync && lefthook install && bash scripts/harden-repo.sh"
