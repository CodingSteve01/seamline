#!/usr/bin/env python3
"""Conventional Commits for commit subjects and PR titles, without Node.

python3 scripts/check_commits.py --range origin/main..HEAD   # every commit of a branch
python3 scripts/check_commits.py --file .git/COMMIT_EDITMSG  # commit-msg hook
echo "feat: x" | python3 scripts/check_commits.py --stdin    # a PR title
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

TYPES = ("build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
SUBJECT = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([a-z0-9][a-z0-9-]*\))?!?: \S.{{0,98}}$")
SKIP = re.compile(r"^(Merge |Revert \"|fixup! |squash! )")


def problem(subject: str) -> str | None:
    if SKIP.match(subject) or SUBJECT.match(subject):
        return None
    if len(subject) > 100:
        return "longer than 100 characters"
    return f"not a Conventional Commit, expected '<{'|'.join(TYPES)}>(scope)?: subject'"


def subjects(args: argparse.Namespace) -> list[str]:
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
        return [next((line for line in text.splitlines() if line and not line.startswith("#")), "")]
    if args.stdin:
        return [sys.stdin.readline().rstrip("\n")]
    output = subprocess.run(["git", "log", "--format=%s", args.range], capture_output=True, text=True, check=True)
    return output.stdout.splitlines()


def main() -> int:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--range")
    source.add_argument("--file")
    source.add_argument("--stdin", action="store_true")
    failures = [(s, p) for s in subjects(parser.parse_args()) if (p := problem(s))]
    for subject, reason in failures:
        print(f"BLOCK|{subject!r}: {reason}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
