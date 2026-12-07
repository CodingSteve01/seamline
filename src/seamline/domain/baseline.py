"""The ratchet: what a change adds or worsens blocks, what was there before does not."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from seamline.domain.model import Finding, Kind

WORSENED_BY = 0.05  # factors move a little with every commit; only a real step counts as worse


@dataclass(frozen=True)
class Accepted:
    """What the baseline accepted for one finding. None: an older baseline did not store it, so it cannot worsen."""

    factor: float
    weight: int | None = None  # version 1 stored the factor only
    parts: frozenset[str] | None = None  # keys of its parts, see part_key
    kind: Kind | None = None  # version 2 did not store whether it was a fact or a signal


def new_or_worse(findings: Iterable[Finding], baseline: Mapping[str, Accepted]) -> list[Finding]:
    """New, a factor clearly higher, more weight, a part the baseline does not know, or a signal that became a fact:
    a cycle between the same modules with more imports is worse, so is one that swapped an old import for a new one,
    and so is one that now holds on verified edges alone."""
    return [f for f in findings if f.fingerprint not in baseline or _worse(f, baseline[f.fingerprint])]


def _worse(finding: Finding, accepted: Accepted) -> bool:
    heavier = accepted.weight is not None and finding.weight > accepted.weight
    known = accepted.parts
    new_part = known is not None and any(part_key(p) not in known for p in finding.parts)
    escalated = accepted.kind is Kind.SMELL and finding.kind is Kind.RULE
    return finding.factor >= accepted.factor + WORSENED_BY or heavier or new_part or escalated


def part_key(part: str) -> str:
    """Short and stable: a large cycle has thousands of imports, the baseline stores ten characters for each."""
    return hashlib.sha256(part.encode()).hexdigest()[:10]


def snapshot(findings: Iterable[Finding]) -> dict[str, Accepted]:
    return {f.fingerprint: _accepted(f) for f in sorted(findings, key=lambda x: x.fingerprint)}


def _accepted(f: Finding) -> Accepted:
    parts = frozenset(map(part_key, f.parts)) if f.parts else None
    return Accepted(f.factor, f.weight, parts, f.kind)
