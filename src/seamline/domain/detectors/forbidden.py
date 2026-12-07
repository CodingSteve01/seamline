"""Dependencies the repository's own rules forbid (`[[forbid]]` in seamline.toml)."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass

from seamline.domain.model import Finding, Kind
from seamline.domain.structure import Graph

NAME = "forbidden-dependency"


@dataclass(frozen=True)
class Forbid:
    source: str  # glob of the depending files
    target: str  # glob of the files they must not depend on
    reason: str


def detect(graph: Graph, rules: tuple[Forbid, ...]) -> list[Finding]:
    """One finding per forbidden file edge, so a second violation in the same file is new, not hidden. A fact on a
    verified edge, a signal on an inferred one."""
    findings = []
    for source, targets in sorted(graph.edges.items()):
        for rule in rules:
            if not fnmatch.fnmatchcase(source, rule.source):
                continue
            for target in sorted(t for t in targets if fnmatch.fnmatchcase(t, rule.target)):
                evidence = {"rule": f"{rule.source} must not depend on {rule.target}"}
                kind = Kind.RULE if graph.verified(source, target) else Kind.SMELL
                findings.append(Finding(NAME, (source, target), 1.0, rule.reason, evidence, kind))
    return findings
