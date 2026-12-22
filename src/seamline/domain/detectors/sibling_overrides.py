"""The same override, token for token, in two or more classes that derive from one base: it belongs in the base."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from seamline.domain.model import Finding, kind_of
from seamline.domain.outline import Outline, subclasses

NAME = "sibling-override"
PRINCIPLE = "Behaviour shared by sibling classes belongs in their base class (DRY, Pull Up Method)"


@dataclass(frozen=True)
class SiblingOverrideRule:
    severity: str = "signal"
    min_tokens: int = 15  # a shorter body is a one-liner that may well be meant to differ later


def detect(outlines: Mapping[str, Outline], rule: SiblingOverrideRule) -> list[Finding]:
    """One finding per base, method and body; its files are the siblings that carry the copy."""
    findings = []
    for base, siblings in sorted(subclasses(outlines).items()):
        bodies: dict[tuple[str, str], list[tuple[str, str, int]]] = {}
        overrides = (
            (path, declared.name, member)
            for path, declared in siblings
            for member in declared.members
            if "override" in member.modifiers and member.tokens >= rule.min_tokens
        )
        for path, name, member in overrides:
            bodies.setdefault((member.name, member.digest), []).append((path, name, member.line))
        for (method, digest), where in sorted(bodies.items()):
            if len(where) < 2:
                continue
            files = tuple(sorted({path for path, _, _ in where}))
            first = min(where)
            evidence = {"method": f"{base}.{method}", "classes": ", ".join(name for _, name, _ in where)}
            findings.append(Finding(
                NAME, files, min(1.0, len(where) / 4), PRINCIPLE, evidence, kind_of(rule.severity), line=first[2],
                identity=f"{base}.{method}\0{digest}", counted=True,
            ))  # fmt: skip
    return sorted(findings, key=lambda f: f.identity)
