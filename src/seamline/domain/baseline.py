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
    stale: bool = False  # written before version 4: a cycle's parts and weight meant something else then


def new_or_worse(
    findings: Iterable[Finding], baseline: Mapping[str, Accepted], accepted_counts: Mapping[str, int] | None = None
) -> list[Finding]:
    """New, a factor clearly higher, more weight, a part the baseline does not know, or a signal that became a fact.

    For a cycle the parts are the dependencies between its modules and the weight is the number of imports its cut
    removes: it is worse when it is harder to break, through a new dependency (also one that closes a new, smaller
    cycle among the same modules) or a costlier cut. More imports along dependencies the cut leaves alone are not
    worse. A cycle the baseline cannot judge is left to `unjudged`, never passed here as known.

    A counted finding the baseline does not know is new only when its detector now has more findings on the same
    files than the baseline accepted: an edit that changes its identity (a renamed method, an edited copy) adds
    nothing, a second one in the same file does."""
    found = list(findings)
    now = counts(found)
    known = accepted_counts or {}
    return [
        f
        for f in found
        if (f.fingerprint not in baseline and not (f.counted and now[group_key(f)] <= known.get(group_key(f), 0)))
        or (f.fingerprint in baseline and not _stale(f, baseline) and _worse(f, baseline[f.fingerprint]))
    ]


def group_key(finding: Finding) -> str:
    key = "\0".join((finding.detector, *sorted(finding.files)))
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def counts(findings: Iterable[Finding]) -> dict[str, int]:
    """How many counted findings each detector has on each set of files, by group_key."""
    result: dict[str, int] = {}
    for f in findings:
        if f.counted:
            result[group_key(f)] = result.get(group_key(f), 0) + 1
    return dict(sorted(result.items()))


def unjudged(findings: Iterable[Finding], baseline: Mapping[str, Accepted]) -> list[Finding]:
    """Findings with parts that a baseline before version 4 accepted. It stored a cycle's file imports and their
    count, neither its dependencies nor the cost of its cut, so it can neither confirm nor rule out that the cycle
    got harder to break. The run is incomplete until the baseline is written again from the reference branch."""
    return [f for f in findings if _stale(f, baseline)]


def _stale(finding: Finding, baseline: Mapping[str, Accepted]) -> bool:
    accepted = baseline.get(finding.fingerprint)
    return bool(finding.parts) and accepted is not None and accepted.stale


def _worse(finding: Finding, accepted: Accepted) -> bool:
    heavier = accepted.weight is not None and finding.weight > accepted.weight
    known = accepted.parts
    new_part = known is not None and any(part_key(p) not in known for p in finding.parts)
    escalated = accepted.kind is Kind.SMELL and finding.kind is Kind.RULE
    return finding.factor >= accepted.factor + WORSENED_BY or heavier or new_part or escalated


def part_key(part: str) -> str:
    """Short and stable: the baseline stores ten characters for each part, e.g. a dependency between two modules."""
    return hashlib.sha256(part.encode()).hexdigest()[:10]


def snapshot(findings: Iterable[Finding]) -> dict[str, Accepted]:
    return {f.fingerprint: _accepted(f) for f in sorted(findings, key=lambda x: x.fingerprint)}


def _accepted(f: Finding) -> Accepted:
    parts = frozenset(map(part_key, f.parts)) if f.parts else None
    return Accepted(f.factor, f.weight, parts, f.kind)
