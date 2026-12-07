#!/usr/bin/env python3
"""Size, function length, duplicate and test-obligation rules on what a branch changed (a ratchet).

Old code never alarms; only what the branch adds or grows is judged.

  new file            > 600 lines WARN, > 800 BLOCK
  growing file        ends above 800 lines and grew by more than 40: BLOCK
  function            > 60 lines of code and touched by the branch: BLOCK (lizard)
  duplicates          a run of >= 10 added code lines that already exists elsewhere in src/: BLOCK
  test obligation     >= 10 added lines under src/ without a single added line under tests/: BLOCK

Base versions are formatted with ruff first, so formatting alone never counts as added code.
Output `BLOCK|file:line: message` or `WARN|file:line: message`; exit 1 on any BLOCK.

  python3 scripts/check_code_quality.py [--base-ref origin/main]
"""

from __future__ import annotations

import argparse
import csv
import difflib
import io
import re
import shutil
import subprocess
import sys
from pathlib import Path

NEW_WARN, NEW_MAX, GROW_MIN, GROW_LINES = 600, 800, 800, 40
FUNCTION_MAX, DUPLICATE_RUN, TEST_MIN = 60, 10, 10
PRODUCTION = re.compile(r"^src/.*\.py$")
TEST = re.compile(r"^tests/.*\.py$")
TRIVIAL_PREFIXES = ("import ", "from ", "#", '"""', "@", "return", "pass", "else:", "try:", "finally:")


class Report:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.blocked = False

    def emit(self, level: str, where: str, message: str) -> None:
        self.blocked = self.blocked or level == "BLOCK"
        self.lines.append(f"{level}|{where}: {message}")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False).stdout


def exists_at(revision: str, path: str) -> bool:
    command = ["git", "cat-file", "-e", f"{revision}:{path}"]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0


def formatted(text: str, path: str) -> str:
    """The text as ruff formats it; unchanged when ruff is missing or rejects it."""
    ruff = shutil.which("ruff")
    if not ruff:
        return text
    result = subprocess.run(
        [ruff, "format", "--stdin-filename", path, "-"], input=text, capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 and result.stdout.strip() else text


def added_lines(base: str, head: str) -> set[int]:
    """1-based line numbers of head that are not in base."""
    matcher = difflib.SequenceMatcher(None, base.splitlines(), head.splitlines(), autojunk=False)
    return {j + 1 for tag, _, _, j1, j2 in matcher.get_opcodes() if tag in ("replace", "insert") for j in range(j1, j2)}


def changed_files(merge_base: str) -> list[str]:
    names = git("diff", "--name-only", "--diff-filter=d", merge_base).splitlines()
    names += git("ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({n for n in names if (PRODUCTION.match(n) or TEST.match(n)) and Path(n).is_file()})


def read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def check_size(report: Report, path: str, text: str, base: str, existed: bool) -> None:
    lines, base_lines = len(text.splitlines()), len(base.splitlines())
    if not existed and lines > NEW_MAX:
        report.emit("BLOCK", f"{path}:1", f"new file has {lines} lines (max {NEW_MAX}); split it")
    elif not existed and lines > NEW_WARN:
        report.emit("WARN", f"{path}:1", f"new file has {lines} lines (healthy up to {NEW_WARN})")
    elif existed and lines > GROW_MIN and lines - base_lines > GROW_LINES:
        report.emit("BLOCK", f"{path}:1", f"file ends at {lines} lines and grew by {lines - base_lines}; split it")


def check_functions(report: Report, changed: dict[str, set[int]]) -> None:
    lizard = shutil.which("lizard")
    paths = [p for p in changed if PRODUCTION.match(p) or TEST.match(p)]
    if not lizard or not paths:
        return
    output = subprocess.run([lizard, "--csv", *paths], capture_output=True, text=True, check=False).stdout
    for row in csv.reader(io.StringIO(output)):
        if len(row) < 11 or not row[0].isdigit():
            continue
        nloc, path, name, start, end = int(row[0]), row[6], row[7], int(row[9]), int(row[10])
        touched = changed.get(path, set()) & set(range(start, end + 1))
        if nloc > FUNCTION_MAX and touched:
            report.emit("BLOCK", f"{path}:{start}", f"{name} has {nloc} lines of code (max {FUNCTION_MAX})")


def code_windows(path: str) -> list[list[tuple[int, str]]]:
    code = [(i + 1, " ".join(line.split())) for i, line in enumerate(read(path).splitlines())]
    code = [(i, line) for i, line in code if len(line) >= 12 and not line.startswith(TRIVIAL_PREFIXES)]
    return [code[k : k + DUPLICATE_RUN] for k in range(len(code) - DUPLICATE_RUN + 1)]


def check_duplicates(report: Report, changed: dict[str, set[int]]) -> None:
    index: dict[tuple[str, ...], list[tuple[str, int]]] = {}
    for path in git("ls-files", "--cached", "--others", "--exclude-standard").splitlines():
        if PRODUCTION.match(path) and Path(path).is_file():
            for window in code_windows(path):
                index.setdefault(tuple(line for _, line in window), []).append((path, window[0][0]))
    for path, added in changed.items():
        if not PRODUCTION.match(path):
            continue
        skip_until = -1
        for k, window in enumerate(code_windows(path)):
            if k < skip_until or not all(i in added for i, _ in window):
                continue
            key = tuple(line for _, line in window)
            others = [(f, i) for f, i in index.get(key, []) if (f, i) != (path, window[0][0])]
            if others:
                report.emit(
                    "BLOCK", f"{path}:{window[0][0]}", f"{DUPLICATE_RUN}+ lines duplicate {others[0][0]}:{others[0][1]}"
                )
                skip_until = k + DUPLICATE_RUN


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref", default="origin/main")
    args = parser.parse_args()
    merge_base = git("merge-base", args.base_ref, "HEAD").strip() or args.base_ref
    report, changed = Report(), {}
    production_added = test_added = 0
    for path in changed_files(merge_base):
        text, existed = read(path), exists_at(merge_base, path)
        base = formatted(git("show", f"{merge_base}:{path}"), path) if existed else ""
        changed[path] = added_lines(base, text)
        if PRODUCTION.match(path):
            check_size(report, path, text, base, existed)
            production_added += len(changed[path])
        else:
            test_added += len(changed[path])
    check_functions(report, changed)
    check_duplicates(report, changed)
    if production_added >= TEST_MIN and test_added == 0:
        report.emit("BLOCK", "tests", f"{production_added} lines added under src/ but no line under tests/")
    print("\n".join(report.lines) if report.lines else "code-quality: ok")
    return 1 if report.blocked else 0


if __name__ == "__main__":
    sys.exit(main())
