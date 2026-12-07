"""Syntax rules (ast-grep): deterministic, either present or not. A rule of severity error is a fact that may block;
warning and hint are signals, for rules that are right most of the time but not always (a component may own its
data)."""

from __future__ import annotations

from collections.abc import Iterable

from seamline.domain.model import Finding, Kind, RuleMatch


def detect(matches: Iterable[RuleMatch]) -> list[Finding]:
    """One finding per match. Its identity is the matched code with whitespace collapsed, so moving it does not make
    it new, while a second identical violation in the same file counts once."""
    findings: dict[str, Finding] = {}
    for m in matches:
        code = " ".join(m.text.split())
        kind = Kind.RULE if m.severity == "error" else Kind.SMELL
        finding = Finding(f"rule:{m.rule}", (m.path,), 1.0, m.message, {"code": code[:160]}, kind, line=m.line,
                          identity=code)  # fmt: skip
        findings.setdefault(finding.fingerprint, finding)
    return sorted(findings.values(), key=lambda f: (f.detector, f.files, f.line))
