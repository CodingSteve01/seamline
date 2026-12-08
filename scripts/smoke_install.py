"""Smoke test of the documented installation path (docs/windows.md), on any OS, CI runs it on Windows.

seamline without the `rules` extra, started as `uvx --from <source> python -m seamline`, so no launcher executable
from the uv cache starts; ast-grep is the one named by SEAMLINE_AST_GREP, as IT would provide it. Checks the gate
(a rule violation fails), the Claude hook (it blocks) and a missing ast-grep (incomplete, not passed).

    SEAMLINE_AST_GREP=/approved/ast-grep python scripts/smoke_install.py [--source .]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

STATE = "const cache = ref({})\nexport const useCache = () => cache\n"  # module-scope-state, an error rule


def seamline(
    source: str, *args: str, stdin: str = "", env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    command = ["uvx", "--quiet", "--from", source, "python", "-m", "seamline", *args]
    return subprocess.run(command, input=stdin, capture_output=True, text=True, check=False, env=env)


def fixture(root: Path) -> Path:
    (root / "app" / "composables").mkdir(parents=True)
    (root / "seamline.toml").write_text('packs = ["vue-nuxt"]\n', encoding="utf-8")
    (root / "app" / "composables" / "useCache.ts").write_text(STATE, encoding="utf-8")
    for command in (
        ["init", "-q"],
        ["add", "-A"],
        ["-c", "user.name=s", "-c", "user.email=s@example.com", "commit", "-qm", "init"],
    ):
        subprocess.run(["git", "-C", str(root), *command], check=True)
    return root / "app" / "composables" / "useCache.ts"


def expect(name: str, result: subprocess.CompletedProcess[str], code: int, text: str) -> bool:
    ok = result.returncode == code and text in result.stdout + result.stderr
    print(f"{'ok  ' if ok else 'FAIL'} {name}: exit {result.returncode} (want {code}), {text!r}")
    if not ok:
        print(result.stdout[-2000:], result.stderr[-2000:], sep="\n")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--source", default=".", help="what uvx installs: a path or 'seamline @ git+…@<commit>'")
    args = parser.parse_args()
    if not os.environ.get("SEAMLINE_AST_GREP"):
        print("set SEAMLINE_AST_GREP to the approved ast-grep executable", file=sys.stderr)
        return 2
    source = str(Path(args.source).resolve()) if Path(args.source).exists() else args.source
    with tempfile.TemporaryDirectory(prefix="seamline-smoke-") as temporary:
        edited = fixture(Path(temporary))
        repo = ["--repo", temporary]
        gate = seamline(source, *repo, "--detectors", "rules,cycle", "--fail-on", "rule", "--format", "json")
        payload = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(edited)}})
        hook = seamline(source, "--claude-hook", stdin=payload)
        missing = {**os.environ, "SEAMLINE_AST_GREP": str(Path(temporary) / "missing.exe")}
        incomplete = seamline(source, *repo, "--detectors", "rules", "--format", "json", env=missing)
        results = [
            expect("version", seamline(source, "--version"), 0, "seamline "),
            expect("gate fails on a rule", gate, 1, '"status": "failed"'),
            expect("hook blocks", hook, 2, "module-scope-state"),
            expect("missing ast-grep is incomplete", incomplete, 3, '"status": "incomplete"'),
        ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
