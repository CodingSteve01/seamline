"""Syntax rules (ast-grep): deterministic, either present or not. A rule of severity error is a fact that may block;
warning and hint are signals, for rules that are right most of the time but not always (a component may own its
data)."""

from __future__ import annotations

from collections.abc import Iterable

from seamline.domain.model import Finding, Kind, RuleMatch


def detect(matches: Iterable[RuleMatch]) -> list[Finding]:
    """One finding per match. Its identity is the matched code with whitespace collapsed, so moving it does not make
    it new; a second identical violation in the same file is told apart by its count, so adding one is new."""
    findings: dict[str, Finding] = {}
    seen: dict[tuple[str, str, str], int] = {}
    for m in _outermost(list(matches)):
        code = " ".join(m.text.split())
        n = seen[(m.rule, m.path, code)] = seen.get((m.rule, m.path, code), 0) + 1
        kind = Kind.RULE if m.severity == "error" else Kind.SMELL
        finding = Finding(f"rule:{m.rule}", (m.path,), 1.0, m.message, {"code": code[:160]}, kind, line=m.line,
                          identity=code if n == 1 else f"{code}\0{n}")  # fmt: skip
        findings.setdefault(finding.fingerprint, finding)
    return sorted(findings.values(), key=lambda f: (f.detector, f.files, f.line))


def _outermost(matches: list[RuleMatch]) -> list[RuleMatch]:
    """One call, one finding: a match whose code lies inside another match of the same rule in the same place
    (`h.writableDatabase` inside `h.writableDatabase.execSQL(...)`) is the same violation seen by a second pattern."""

    def inside(inner: RuleMatch, outer: RuleMatch) -> bool:
        last = outer.line + outer.text.count("\n")
        return (
            inner is not outer
            and (inner.rule, inner.path) == (outer.rule, outer.path)
            and outer.line <= inner.line <= last
            and len(inner.text) < len(outer.text)
            and inner.text in outer.text
        )

    kept = [m for m in matches if not any(inside(m, other) for other in matches)]
    return sorted(kept, key=lambda m: (m.path, m.line))
