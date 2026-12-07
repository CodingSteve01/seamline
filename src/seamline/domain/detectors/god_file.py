"""Many reasons to change in one file: too coarse a cut (god class, god page, god composable)."""

from __future__ import annotations

from collections.abc import Mapping

from seamline.domain.history import HistoryFacts
from seamline.domain.model import Finding
from seamline.domain.stats import geometric_mean, percentile_ranks, perplexity

NAME = "god-file"
PRINCIPLE = "One reason to change: a file that every area has to touch holds more than one responsibility."
MIN_REVISIONS = 8  # below this a file's history says nothing yet
MIN_CANDIDATES = 5  # ranks need something to rank against
THRESHOLD = 0.8


def detect(facts: HistoryFacts, lines: Mapping[str, int]) -> list[Finding]:
    """Rank existing production files by size, effective reasons to change and number of changes.

    `reasons` is the perplexity of the areas a file changes with: the effective number of different places that pull
    it into a commit. The factor is the geometric mean of the three percentile ranks, so a file must be large AND
    pulled by many areas AND change often; any one of them alone is normal.
    """
    candidates = [f for f in lines if facts.revisions[f] >= MIN_REVISIONS]
    if len(candidates) < MIN_CANDIDATES:
        return []
    reasons = {f: perplexity(facts.partner_areas[f].values()) for f in candidates}
    rank_lines = percentile_ranks({f: lines[f] for f in candidates})
    rank_reasons = percentile_ranks(reasons)
    rank_revisions = percentile_ranks({f: facts.revisions[f] for f in candidates})
    findings = []
    for f in candidates:
        factor = geometric_mean((rank_lines[f], rank_reasons[f], rank_revisions[f]))
        if factor >= THRESHOLD:
            evidence = {
                "lines": lines[f],
                "changes": facts.revisions[f],
                "reasons": round(reasons[f], 1),
                "tickets": len(facts.tickets[f]),
                "churn": facts.churn[f],
            }
            findings.append(Finding(NAME, (f,), round(factor, 2), PRINCIPLE, evidence))
    return sorted(findings, key=lambda x: x.factor, reverse=True)
