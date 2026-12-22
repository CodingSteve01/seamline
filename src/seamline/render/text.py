"""The report for people: grouped by smell, strongest first, every number explained once."""

from __future__ import annotations

import posixpath
from collections.abc import Iterable, Mapping
from dataclasses import replace

from seamline.domain.model import EvidenceValue, Finding, Report

TITLES = {
    "rule": "Rule violations (syntax rules)",
    "forbidden-dependency": "Forbidden dependencies (your own rules in seamline.toml)",
    "cycle": "Dependency cycles between modules",
    "god-file": "Many reasons to change in one file (too coarse)",
    "hub": "Hubs: depended on by many, depending on many",
    "co-change": "Separate files that never change independently (too fine, moved is not separated)",
    "clone": "Copied code (one piece of knowledge, several owners)",
    "misplaced": "Files that work mostly with another module (scattered feature)",
    "duplicate": "Copied code blocks, also edited copies (one rule, several owners)",
    "sibling-override": "The same override in sibling classes (belongs in the base class)",
    "sibling-classes": "Near-identical sibling classes (want a shared intermediate base)",
    "static-collaborator": "Static helpers that take a service (a dependency in disguise)",
}
CROSS_FILE = frozenset({"duplicate", "sibling-override", "sibling-classes", "static-collaborator"})


def render(report: Report, findings: Iterable[Finding], top: int, *, brief: bool = False) -> str:
    """`brief` leaves out run statistics and the legend: an agent hook needs the findings only."""
    body = _body(report, list(findings), top)
    if not report.complete:
        body += ["", f"Not checked: {not_checked(report)}. Nothing found there is not a pass."]
    if brief:
        return "\n".join(body).strip("\n")
    return "\n".join([*_header(report), *body, "", FACTOR_LEGEND])


def not_checked(report: Report) -> str:
    return "; ".join(f"{detector} ({reason})" for detector, reason in report.not_checked)


CUT_LINES = 8  # a hook message goes to the model; a long cut would bury the line that matters
FACTOR_LEGEND = "Factor 0..1: how strongly a finding stands out within this repository (docs/method.md)."


def _header(report: Report) -> list[str]:
    h, g = report.history, report.structure
    out = [
        f"seamline · {report.repo}",
        f"{h.commits_read} commits read, {h.commits_used} used ({h.commits_unpaired} large ones without pairs), "
        f"{h.commits_skipped_bulk} mechanical skipped; "
        f"{g.files} source files, {g.edges} dependencies, {g.modules} modules.",
    ]
    if h.commits_read == 0:
        out.append("History not read (no history-based detector enabled).")
    elif h.thin:
        out.append("Note: fewer than 300 usable commits. History-based factors are hints, not verdicts.")
    return out


def _body(report: Report, chosen: list[Finding], top: int) -> list[str]:
    out: list[str] = []
    for detector, title in TITLES.items():
        same = [f for f in chosen if _group(f.detector) == detector]
        if detector == "forbidden-dependency":
            same = _by_source(same)
        current = [f for f in same if not f.legacy][:top]
        legacy = [f for f in same if f.legacy][: min(top, 5)]
        if not same:
            continue
        out += ["", f"{title}: {len([f for f in same if not f.legacy])}"]
        out += [line for f in current for line in _finding(f)] or ["  only in legacy code"]
        if legacy:
            out += ["  in legacy code:"] + [line for f in legacy for line in _finding(f)]
    if report.mirrors:
        out += ["", "Mirrored files (same name, same length, always together), probably generated; add to ignore:"]
        out += [f"  {a}  =  {b}" for a, b in report.mirrors]
    return out


def _by_source(findings: list[Finding]) -> list[Finding]:
    """One entry per depending file in the text report; JSON and SARIF keep one finding per edge."""
    grouped: dict[tuple[str, str], list[Finding]] = {}
    for f in findings:
        grouped.setdefault((f.files[0], f.principle), []).append(f)
    return [
        replace(group[0], files=(source, *(f.files[1] for f in group)), evidence={"targets": len(group)})
        for (source, _), group in grouped.items()
    ]


def _group(detector: str) -> str:
    return "rule" if detector.startswith("rule:") else detector


def _finding(finding: Finding) -> list[str]:
    e = finding.evidence
    if finding.detector == "forbidden-dependency":
        targets = ", ".join(posixpath.basename(t) for t in finding.files[1:6]) + (
            " …" if len(finding.files) > 6 else ""
        )
        return [
            f"  {finding.files[0]}",
            f"        depends on {len(finding.files) - 1}: {targets}",
            f"        {finding.principle}",
        ]
    if finding.detector.startswith("rule:"):
        where = f"{finding.files[0]}:{finding.line}" if finding.line else finding.files[0]
        detail = e.get("code")
        return [
            f"  {finding.detector.removeprefix('rule:')}  {where}",
            f"        {detail}",
            f"        {finding.principle}",
        ]
    if finding.detector == "cycle":
        root = posixpath.commonpath(finding.files) if len(finding.files) > 1 else ""
        names = ", ".join(m[len(root) :].lstrip("/") or m for m in finding.files)
        lines = [f"  {len(finding.files)} modules in {root or './'}: {names}"]
        if "edited" in e:
            lines.append(f"        imports of the edited files inside it: {e['edited']}")
        parts = str(e["cut"]).split("; ")
        cut = [f"          {part}" for part in parts[:CUT_LINES]]
        cut += [f"          … {len(parts) - CUT_LINES} more in --json"] if len(parts) > CUT_LINES else []
        return [*lines, f"        cut that removes every cycle ({e['cut_imports']} imports):", *cut]
    if finding.detector in CROSS_FILE:
        return _cross_file(finding)
    if len(finding.files) == 1:
        return [f"  {finding.factor:.2f}  {finding.files[0]}", f"        {_describe(finding.detector, e)}"]
    prefix = posixpath.commonpath(finding.files)
    prefix = f"{prefix}/" if prefix else ""
    lines = [
        f"  {finding.factor:.2f}  {len(finding.files)} files in {prefix or './'}  ({_describe(finding.detector, e)})"
    ]
    return lines + [f"        {f[len(prefix) :]}" for f in finding.files]


def _cross_file(finding: Finding) -> list[str]:
    e, files = finding.evidence, finding.files
    if finding.detector == "duplicate":
        head = f"  {finding.factor:.2f}  {files[0]}:{finding.line}  ~  {files[1]}:{e['other_line']}"
        detail = f"{e['lines']} lines, {e['tokens']} equal tokens"
    elif finding.detector == "static-collaborator":
        head, detail = f"  {e['method']}  {files[0]}:{finding.line}", f"takes {e['parameter']}"
    elif finding.detector == "sibling-override":
        head, detail = f"  {e['method']}  in {e['classes']}", ", ".join(files)
    else:
        head = f"  {finding.factor:.2f}  {e['classes']}  (base {e['base']})"
        detail = f"{e['equal_members']} equal members, {e['tokens']} equal tokens: " + ", ".join(files)
    return [head, f"        {detail}", f"        {finding.principle}"]


def _describe(detector: str, e: Mapping[str, EvidenceValue]) -> str:
    if detector == "god-file":
        degree = f"fan-in {e.get('fan_in', 0)}, fan-out {e.get('fan_out', 0)}"
        return f"{e['lines']} lines, {e['changes']} changes, ~{e['reasons']} areas, {e['tickets']} tickets, {degree}"
    if detector == "hub":
        return f"{e['fan_in']} files depend on it, it depends on {e['fan_out']}, {e['changes']} changes"
    if detector == "misplaced":
        return f"{e['to_that_module']} of {e['links']} links go to {e['belongs_to']}, {e['own_module']} stay home"
    if detector == "co-change":
        similar = f", {e['similarity']:.0%} similar code" if e.get("similarity") else ""
        return f"up to {e['together']}x changed together{similar}"
    together = e.get("changed_together") or 0
    return f"{e['shared_fingerprints']} shared fingerprints" + (f", {together}x changed together" if together else "")
