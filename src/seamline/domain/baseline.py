"""The ratchet: what a change adds or worsens blocks, what was there before does not."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from seamline.domain.model import Finding

WORSENED_BY = 0.05  # factors move a little with every commit; only a real step counts as worse


def new_or_worse(findings: Iterable[Finding], baseline: Mapping[str, float]) -> list[Finding]:
    return [f for f in findings if f.fingerprint not in baseline or f.factor >= baseline[f.fingerprint] + WORSENED_BY]


def snapshot(findings: Iterable[Finding]) -> dict[str, float]:
    return {f.fingerprint: f.factor for f in sorted(findings, key=lambda x: x.fingerprint)}
