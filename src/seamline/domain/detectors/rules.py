"""Syntax rules (ast-grep): deterministic, either present or not."""

from __future__ import annotations

from collections.abc import Iterable

from seamline.domain.model import Finding, Kind, RuleMatch


def detect(matches: Iterable[RuleMatch]) -> list[Finding]:
    """One finding per match. Its identity is the matched code with whitespace collapsed, so moving it does not make
    it new, while a second identical violation in the same file counts once."""
    findings: dict[str, Finding] = {}
    for m in matches:
        code = " ".join(m.text.split())
        finding = Finding(f"rule:{m.rule}", (m.path,), 1.0, m.message, {"code": code[:160]}, Kind.RULE, line=m.line,
                          identity=code)  # fmt: skip
        findings.setdefault(finding.fingerprint, finding)
    return sorted(findings.values(), key=lambda f: (f.detector, f.files, f.line))
