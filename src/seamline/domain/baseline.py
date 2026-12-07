"""The ratchet: what a change adds or worsens blocks, what was there before does not."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping

from seamline.domain.model import Finding

WORSENED_BY = 0.05  # factors move a little with every commit; only a real step counts as worse

# What the baseline accepted: the factor (a bare factor in version 1), the weight, and the keys of its parts.
Accepted = float | tuple[float, int] | tuple[float, int, frozenset[str]]


def new_or_worse(findings: Iterable[Finding], baseline: Mapping[str, Accepted]) -> list[Finding]:
    """New, a factor clearly higher, more weight, or a part the baseline does not know: a cycle between the same
    modules with more imports is worse, and so is one that swapped an old import for a new one."""
    return [f for f in findings if f.fingerprint not in baseline or _worse(f, baseline[f.fingerprint])]


def _worse(finding: Finding, accepted: Accepted) -> bool:
    if isinstance(accepted, float | int):
        return finding.factor >= accepted + WORSENED_BY
    factor, weight = accepted[0], accepted[1]
    known = accepted[2] if len(accepted) == 3 else None
    new_part = known is not None and any(part_key(p) not in known for p in finding.parts)
    return finding.factor >= factor + WORSENED_BY or finding.weight > weight or new_part


def part_key(part: str) -> str:
    """Short and stable: a large cycle has thousands of imports, the baseline stores ten characters for each."""
    return hashlib.sha256(part.encode()).hexdigest()[:10]


def snapshot(findings: Iterable[Finding]) -> dict[str, Accepted]:
    return {f.fingerprint: _accepted(f) for f in sorted(findings, key=lambda x: x.fingerprint)}


def _accepted(f: Finding) -> Accepted:
    return (f.factor, f.weight, frozenset(map(part_key, f.parts))) if f.parts else (f.factor, f.weight)
