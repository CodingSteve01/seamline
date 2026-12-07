"""The ratchet: what a change adds or worsens blocks, what was there before does not."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from seamline.domain.model import Finding

WORSENED_BY = 0.05  # factors move a little with every commit; only a real step counts as worse

# What the baseline accepted: the factor, and the weight since baselines carry it (a bare factor before).
Accepted = float | tuple[float, int]


def new_or_worse(findings: Iterable[Finding], baseline: Mapping[str, Accepted]) -> list[Finding]:
    """New, a factor clearly higher, or more weight: a cycle with the same modules but more imports is worse."""
    return [f for f in findings if f.fingerprint not in baseline or _worse(f, baseline[f.fingerprint])]


def _worse(finding: Finding, accepted: Accepted) -> bool:
    factor, weight = (accepted, None) if isinstance(accepted, float | int) else accepted
    return finding.factor >= factor + WORSENED_BY or (weight is not None and finding.weight > weight)


def snapshot(findings: Iterable[Finding]) -> dict[str, Accepted]:
    return {f.fingerprint: (f.factor, f.weight) for f in sorted(findings, key=lambda x: x.fingerprint)}
