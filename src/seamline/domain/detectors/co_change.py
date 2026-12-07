"""Separate files that never change independently: too fine a cut, or knowledge copied instead of shared."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from seamline.domain.graph import connected_groups
from seamline.domain.history import HistoryFacts
from seamline.domain.model import Finding
from seamline.domain.paths import basename
from seamline.domain.stats import wilson_lower

NAME = "co-change"
PRINCIPLE = "Moved is not separated: files that only ever change together are one component in two places."
MIN_TOGETHER = 5
THRESHOLD = 0.5


@dataclass(frozen=True)
class Pair:
    a: str
    b: str
    factor: float
    together: int


def coupled_pairs(facts: HistoryFacts, lines: Mapping[str, int]) -> list[Pair]:
    """Pairs where, with 95 % confidence, each file changes with the other at least THRESHOLD of the time.

    The factor is the smaller of the two Wilson lower bounds: coupling must hold in both directions, otherwise it is
    a dependency (a page using a helper), not a split.
    """
    pairs = []
    for (a, b), together in facts.together.items():
        if together < MIN_TOGETHER or a not in lines or b not in lines:
            continue
        # revisions from the same commits as the pairs; large change sets would only lower every share alike
        revisions = facts.paired_revisions
        factor = min(wilson_lower(together, revisions[a]), wilson_lower(together, revisions[b]))
        if factor >= THRESHOLD:
            pairs.append(Pair(a, b, round(factor, 2), together))
    return pairs


def is_mirror(pair: Pair, lines: Mapping[str, int]) -> bool:
    """Same name, same length, always together: generated or vendored, not a cut anyone made."""
    return basename(pair.a) == basename(pair.b) and lines[pair.a] == lines[pair.b]


def detect(facts: HistoryFacts, lines: Mapping[str, int]) -> tuple[list[Finding], list[tuple[str, str]]]:
    """One finding per group of coupled files, plus the mirrors that should be ignored in the configuration."""
    pairs = coupled_pairs(facts, lines)
    mirrors = sorted((p.a, p.b) for p in pairs if is_mirror(p, lines))
    real = [p for p in pairs if not is_mirror(p, lines)]
    findings = []
    for group in connected_groups((p.a, p.b) for p in real):
        members = set(group)
        inside = [p for p in real if p.a in members]
        evidence = {
            "pairs": len(inside),
            "together": max(p.together for p in inside),
            "changes": max(facts.revisions[f] for f in group),
        }
        findings.append(Finding(NAME, tuple(group), max(p.factor for p in inside), PRINCIPLE, evidence))
    return sorted(findings, key=lambda x: (x.factor, len(x.files)), reverse=True), mirrors
