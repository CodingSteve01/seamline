"""Files that live in one module but work almost only with another: the feature is scattered."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping

from seamline.domain.model import EvidenceValue, Finding
from seamline.domain.stats import wilson_lower
from seamline.domain.structure import Graph

NAME = "misplaced"
PRINCIPLE = "Feature first: code belongs where the things it works with live."
MIN_LINKS = 8
MAX_OWN_SHARE = 0.2
THRESHOLD = 0.5


def detect(graph: Graph, module: Mapping[str, str]) -> list[Finding]:
    """Links are imports in both directions. A file is misplaced when most of its links go to one other module AND
    that module both uses it and is used by it: a mutual relationship, not just a layer above or below.

    The factor is the Wilson lower bound of the share of links to that module; at most 20 % may stay home.
    """
    incoming = graph.incoming()
    findings = []
    for f in sorted(set(graph.edges) | set(incoming)):
        uses = Counter(module[g] for g in graph.edges.get(f, ()))
        used_by = Counter(module[g] for g in incoming.get(f, ()))
        links = uses + used_by
        total, own = sum(links.values()), module[f]
        mutual = [(links[m], m) for m in links if m != own and uses[m] and used_by[m]]
        if total < MIN_LINKS or not mutual or links[own] / total > MAX_OWN_SHARE:
            continue
        count, target = max(mutual)
        factor = wilson_lower(count, total)
        if factor >= THRESHOLD:
            evidence: dict[str, EvidenceValue] = {
                "belongs_to": target, "links": total, "to_that_module": count, "own_module": links[own],
            }  # fmt: skip
            findings.append(Finding(NAME, (f,), round(factor, 2), PRINCIPLE, evidence))
    return sorted(findings, key=lambda x: x.factor, reverse=True)
