"""Running ast-grep rule packs over the tracked production files.

Vue single-file components are split first: every <script> block is written to `<file>.vue.ts` in a temporary
mirror of the repository, with blank lines in front so that line numbers stay those of the original file.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterable
from importlib import resources  # nosemgrep: python37-compatibility-importlib2 (requires Python 3.11)
from pathlib import Path

from seamline.domain.model import RuleMatch

SCANNABLE = (".ts", ".tsx", ".js", ".mjs", ".jsx", ".kt", ".kts", ".cs", ".java", ".py", ".go", ".rs")
SCRIPT = re.compile(r"(<script\b[^>]*>)(.*?)</script>", re.S)
CHUNK = 500  # files per ast-grep call, below any command-line length limit


class RulesError(RuntimeError):
    pass


class RulesUnavailableError(RulesError):
    """ast-grep is missing or cannot start, e.g. Windows security refusing an executable: the rules are not checked."""


def available_packs() -> list[str]:
    root = resources.files("seamline") / "packs"
    return sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith("_"))


def run(repo: str, files: Iterable[str], packs: Iterable[str], rules_dir: str = "") -> list[RuleMatch]:
    rule_dirs = [_pack_dir(p) for p in packs]
    if rules_dir:
        rule_dirs.append(str((Path(repo) / rules_dir).resolve()))
    if not rule_dirs:
        return []
    binary = _binary()
    files = sorted(files)
    with tempfile.TemporaryDirectory(prefix="seamline-") as temporary:
        config = Path(temporary) / "sgconfig.yml"
        config.write_text("ruleDirs:\n" + "".join(f"  - {d}\n" for d in rule_dirs), encoding="utf-8")
        plain = [f for f in files if f.endswith(SCANNABLE)]
        matches = _scan(binary, config, repo, plain)
        mirror = Path(temporary) / "vue"
        vue = [_split_vue(repo, f, mirror) for f in files if f.endswith(".vue")]
        matches += [_unmirror(m) for m in _scan(binary, config, str(mirror), [v for v in vue if v])]
    return matches


APPROVED = "SEAMLINE_AST_GREP"  # an ast-grep executable IT allowed, e.g. in an admin-writable folder on Windows
HELP = f"set {APPROVED} to an ast-grep allowed on this machine, see docs/windows.md"


def _binary() -> str:
    """The approved ast-grep if one is named, otherwise the one on PATH. Missing is a check that cannot run."""
    approved = os.environ.get(APPROVED)
    if approved:
        if not Path(approved).is_file():
            raise RulesUnavailableError(f"{APPROVED} names {approved}, which does not exist")
        return approved
    found = shutil.which("ast-grep") or shutil.which("sg")
    if found is None:
        raise RulesUnavailableError(f"ast-grep is not on PATH; install seamline[rules] or {HELP}")
    return found


def _pack_dir(name: str) -> str:
    directory = resources.files("seamline") / "packs" / name
    if not directory.is_dir():
        raise RulesError(f"unknown rule pack {name!r}; available: {', '.join(available_packs())}")
    return str(directory)


def _scan(binary: str, config: Path, cwd: str, files: list[str]) -> list[RuleMatch]:
    matches: list[RuleMatch] = []
    for start in range(0, len(files), CHUNK):
        command = [binary, "scan", "-c", str(config), "--json=stream", *files[start : start + CHUNK]]
        # Fixed argument list, no shell; exit code 1 only means "found error-level matches".
        try:
            result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)  # noqa: S603
        except OSError as error:
            raise RulesUnavailableError(f"ast-grep could not start ({binary}): {error}; {HELP}") from error
        if result.returncode not in (0, 1):
            raise RulesError(f"ast-grep failed: {result.stderr.strip()[:500]}")
        for line in result.stdout.splitlines():
            hit = json.loads(line)
            matches.append(
                RuleMatch(
                    hit["ruleId"],
                    hit["file"],
                    hit["range"]["start"]["line"] + 1,
                    hit["text"],
                    hit["message"],
                    str(hit.get("severity", "error")).lower(),
                )
            )
    return matches


def _split_vue(repo: str, path: str, mirror: Path) -> str | None:
    try:
        text = (Path(repo) / path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    blocks: list[str] = []
    for match in SCRIPT.finditer(text):
        offset = text.count("\n", 0, match.start(2))
        blocks.append("\n" * (offset - sum(b.count("\n") for b in blocks)) + match.group(2))
    if not blocks:
        return None
    target = mirror / f"{path}.ts"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(blocks), encoding="utf-8")
    return f"{path}.ts"


def _unmirror(match: RuleMatch) -> RuleMatch:
    return RuleMatch(match.rule, match.path.removesuffix(".ts"), match.line, match.text, match.message, match.severity)
