"""The statistics every detector shares. Each one is chosen so that little evidence cannot look like much."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping

Z_ONE_SIDED_95 = 1.645


def wilson_lower(successes: int, trials: int, z: float = Z_ONE_SIDED_95) -> float:
    """Lower bound of the Wilson score interval: the ratio is at least this high, given how often it was observed.

    3 of 3 scores far lower than 30 of 30, so a pair seen three times cannot outrank a pair seen thirty times.
    """
    if trials == 0:
        return 0.0
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = p + z * z / (2 * trials)
    spread = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials))
    return max(0.0, (centre - spread) / denominator)


def percentile_ranks(values: Mapping[str, float]) -> dict[str, float]:
    """0..1 relative to the other values; ties share their mean rank. Makes factors comparable across repositories."""
    ordered = sorted(values.values())
    n = len(ordered)
    if n < 2:
        return dict.fromkeys(values, 0.5)
    first: dict[float, int] = {}
    last: dict[float, int] = {}
    for index, value in enumerate(ordered):
        first.setdefault(value, index)
        last[value] = index
    return {key: ((first[v] + last[v]) / 2) / (n - 1) for key, v in values.items()}


def perplexity(weights: Iterable[float]) -> float:
    """exp(entropy): the effective number of categories. 1.0 = always the same one, 4.0 = four, evenly."""
    items = [w for w in weights if w > 0]
    total = sum(items)
    if total == 0:
        return 1.0
    return math.exp(-sum((w / total) * math.log(w / total) for w in items))


def geometric_mean(values: Iterable[float], floor: float = 0.01) -> float:
    """High only when every value is high: one extreme dimension alone does not make a finding."""
    items = [max(v, floor) for v in values]
    return math.prod(items) ** (1 / len(items)) if items else 0.0


def jaccard(shared: int, size_a: int, size_b: int) -> float:
    union = size_a + size_b - shared
    return shared / union if union else 0.0
