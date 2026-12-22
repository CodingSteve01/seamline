"""Command line: parse arguments, collect facts, analyse, render, set the exit code. No rules live here."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from seamline import __version__
from seamline.adapters import baseline_file, config_file, git, history, hook, project, rules, sources
from seamline.domain.analysis import Inputs, analyse
from seamline.domain.baseline import counts, new_or_worse, snapshot, unjudged
from seamline.domain.history import HistoryFacts, aggregate
from seamline.domain.model import Finding, Kind, Report
from seamline.domain.paths import PathPolicy
from seamline.domain.renames import follow_renames
from seamline.domain.settings import ALL_DETECTORS, Settings
from seamline.domain.structure import module_of
from seamline.render import json_report, sarif, text

HISTORY_DETECTORS = {"god-file", "co-change"}
# Deterministic and fast: what an agent hook can act on after every edit. Statistics belong in a report.
HOOK_DETECTORS = (
    "rules", "cycle", "forbidden-dependency", "duplicate", "sibling-override", "sibling-classes", "static-collaborator",
)  # fmt: skip
INCOMPLETE = 3  # an enabled detector could not run: nothing found is not the same as nothing there
HOOK_BLOCKS = 2  # Claude Code shows a PostToolUse hook's stderr to the model when it exits with 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="seamline", description="Architecture smells from git history and code.")
    parser.add_argument("--version", action="version", version=f"seamline {__version__}")
    parser.add_argument(
        "--repo", help="default: the current directory; with --claude-hook the edited file's repository"
    )
    parser.add_argument("--config", help="default: <repo>/seamline.toml if it exists")
    what = parser.add_argument_group("what to judge")
    what.add_argument("--detectors", help=f"comma-separated subset of {','.join(ALL_DETECTORS)}")
    what.add_argument("--since", help="history window, any date git understands (default: 2 years ago)")
    what.add_argument("--min-similarity", type=float, help="Jaccard similarity from which files are clones")
    scope = parser.add_argument_group("only what a change touches").add_mutually_exclusive_group()
    scope.add_argument("--changed-since", metavar="REF", help="files that differ from the merge base with REF")
    scope.add_argument("--staged", action="store_true", help="files staged for commit (pre-commit hook)")
    scope.add_argument("--files", nargs="+", metavar="FILE", help="these files (editor or agent hook)")
    gate = parser.add_argument_group("gate")
    gate.add_argument("--baseline", metavar="FILE", help="report only findings that are new or worse than FILE")
    gate.add_argument("--update-baseline", action="store_true", help="write all current findings to --baseline")
    gate.add_argument("--claude-hook", action="store_true", help="Claude Code PostToolUse hook: judge the file named "
                      f"on stdin with {','.join(HOOK_DETECTORS)}, report to stderr, exit 2 on a finding")  # fmt: skip
    gate.add_argument("--fail-on", choices=("none", "rule", "any"), help="exit 1 when such a finding is reported "
                      "(default: rule with --baseline, otherwise none; any is the strict mode)")  # fmt: skip
    out = parser.add_argument_group("output")
    out.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    out.add_argument("--json", action="store_const", const="json", dest="format", help="same as --format json")
    out.add_argument("--top", type=int, help="findings per smell in the text report (default: 15)")
    return parser


def run(repo: str, settings: Settings, only: set[str] | None = None) -> Report:
    """Collect what the enabled detectors need, then analyse. `only` limits syntax rules to these files."""
    policy = PathPolicy(settings.ignore, settings.legacy)
    on = set(settings.detectors)
    facts = HistoryFacts()
    if on & HISTORY_DETECTORS or "clone" in on or "hub" in on:
        commits = follow_renames(history.load(repo), git.cutoff(repo, settings.since))
        facts = aggregate(commits, policy, settings.area_depth, settings.max_changeset, settings.bulk_changeset)
    files = sources.load(repo, policy)
    matches = []
    not_checked: list[tuple[str, str]] = []
    if "rules" in on and (settings.packs or settings.rules_dir):
        targets = [f.path for f in files if only is None or f.path in only]
        try:
            matches = rules.run(repo, targets, settings.packs, settings.rules_dir)
        except rules.RulesUnavailableError as error:  # the other detectors still judge; the report says what not
            not_checked.append(("rules", str(error)))
    maps = project.load(repo, settings.tsconfig, settings.aliases, settings.nuxt_dir)
    root = str(Path(repo).resolve())
    inputs = Inputs(root, facts, files, matches, maps, frozenset(only or ()), sources.reader(repo))
    return replace(analyse(inputs, settings, policy), not_checked=tuple(not_checked))


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.claude_hook and not _hook_args(args):
        return 0
    args.repo = args.repo or "."
    overrides = {
        "since": args.since, "top": args.top, "min_similarity": args.min_similarity,
        "detectors": args.detectors.split(",") if args.detectors else None,
    }  # fmt: skip
    if args.update_baseline and (args.files or args.staged or args.changed_since):
        print("seamline: --update-baseline needs the whole repository; drop the scope flag", file=sys.stderr)
        return 2
    try:
        settings = config_file.load(args.repo, args.config, overrides)
        only = _scope(args)
        report = run(args.repo, settings, only) if only != set() else None
    except (config_file.ConfigError, git.GitError, rules.RulesError) as error:
        print(f"seamline: {error}", file=sys.stderr)
        return 0 if args.claude_hook else 2  # a broken checker must never stop the agent's work
    return _judge(args, report, settings, only) if report is not None else 0


def _judge(args: argparse.Namespace, report: Report, settings: Settings, only: set[str] | None) -> int:
    """Baseline, verdict and exit code: 0 passed, 1 failed, 2 refused, 3 incomplete (a check could not run)."""
    if args.update_baseline and not report.complete:
        print(
            f"seamline: baseline not written, the analysis is incomplete: {text.not_checked(report)}", file=sys.stderr
        )
        return 2
    findings = [f for f in report.findings if only is None or _touches(f, only, settings)]
    if args.baseline and args.update_baseline:
        baseline_file.write(args.baseline, snapshot(findings), counts(findings))
    elif args.baseline:
        accepted = baseline_file.read(args.baseline)
        if stale := unjudged(findings, accepted):
            reason = f"{len(stale)} cycles accepted by a baseline before version 4; write it again from the base branch"
            report = replace(report, not_checked=(*report.not_checked, ("baseline", reason)))
        findings = new_or_worse(findings, accepted, baseline_file.read_counts(args.baseline))
    failed = _fails(args.fail_on or ("rule" if args.baseline and not args.update_baseline else "none"), findings)
    if args.claude_hook:
        return _hook(report, findings, settings.top, failed)
    status = "failed" if failed else "passed" if report.complete else "incomplete"
    print(_render(args.format, report, findings, settings.top, status))
    return {"failed": 1, "incomplete": INCOMPLETE}.get(status, 0)


def _hook_args(args: argparse.Namespace) -> bool:
    """Fills in what the hook command leaves out, so one command line runs in bash and PowerShell alike: the
    repository is the edited file's, the baseline is `.seamline/baseline.json` in it. False: nothing to judge."""
    args.files = hook.edited_files(sys.stdin.read())
    if not args.files:
        return False
    if args.repo is None:
        try:
            args.repo = git.toplevel(args.files[0])
        except git.GitError:
            return False
    default_baseline = Path(args.repo) / ".seamline" / "baseline.json"
    if args.baseline is None and default_baseline.is_file():
        args.baseline = str(default_baseline)
    args.detectors = args.detectors or ",".join(HOOK_DETECTORS)
    args.fail_on = args.fail_on or "rule"
    return True


def _hook(report: Report, findings: list[Finding], top: int, failed: bool) -> int:
    """Facts block: stderr and exit 2, which Claude Code shows to the model. Signals only inform: PostToolUse
    `additionalContext` reaches the model without stopping it, so a judgement call stays the model's."""
    if failed:
        facts = [f for f in findings if _is_fact(f)]
        signals = [f for f in findings if f not in facts]
        message = "seamline: this edit adds an architecture violation.\n" + text.render(report, facts, top, brief=True)
        if signals:
            message += "\n\nSignals, not blocking (judge whether they apply):\n" + text.render(
                report, signals, top, brief=True
            )
        print(message, file=sys.stderr)
        return HOOK_BLOCKS
    if findings or not report.complete:
        context = "seamline signals (not blocking; judge whether they apply):\n" + text.render(
            report, findings, top, brief=True
        )
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}))
    return 0


def _touches(finding: Finding, only: set[str], settings: Settings) -> bool:
    """A finding concerns a file it names, or a module the file belongs to, as cycles name modules."""
    modules = {module_of(path, settings.modules, settings.module_depth) for path in only}
    return any(
        name in only or name in modules or any(path.startswith(name.rstrip("/") + "/") for path in only)
        for name in finding.files
    )


def _scope(args: argparse.Namespace) -> set[str] | None:
    if args.files:
        root = Path(args.repo).resolve()
        absolute = [Path(f).resolve() if Path(f).is_absolute() else root / f for f in args.files]
        return {f.relative_to(root).as_posix() for f in absolute if f.is_relative_to(root)}
    if args.staged or args.changed_since:
        return git.changed_files(args.repo, args.changed_since, args.staged)
    return None


def _render(format_: str, report: Report, findings: list[Finding], top: int, status: str) -> str:
    if format_ == "json":
        return json_report.render(report, findings, status)
    if format_ == "sarif":
        return sarif.render(report, findings)
    return text.render(report, findings, top)


def _fails(fail_on: str, findings: list[Finding]) -> bool:
    if fail_on == "any":
        return bool(findings)
    if fail_on == "rule":
        return any(_is_fact(f) for f in findings)
    return False


def _is_fact(finding: Finding) -> bool:
    """What blocks: a fact outside legacy code."""
    return finding.kind is Kind.RULE and not finding.legacy
