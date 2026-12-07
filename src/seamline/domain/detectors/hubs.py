"""Files that many files depend on and that depend on many files: every change ripples in both directions."""

from __future__ import annotations

from seamline.domain.model import Finding
from seamline.domain.stats import geometric_mean, percentile_ranks
from seamline.domain.structure import Graph

NAME = "hub"
PRINCIPLE = "Stable things should not depend on volatile things: a hub is both depended on and dependent."
MIN_DEGREE = 8
THRESHOLD = 0.95


def detect(graph: Graph) -> list[Finding]:
    """Geometric mean of the percentile ranks of fan-in and fan-out among all connected files; from 0.95."""
    incoming = graph.incoming()
    nodes = set(graph.edges) | set(incoming)
    fan_in = {f: len(incoming.get(f, ())) for f in nodes}
    fan_out = {f: len(graph.edges.get(f, ())) for f in nodes}
    rank_in, rank_out = percentile_ranks(fan_in), percentile_ranks(fan_out)
    findings = []
    for f in nodes:
        if fan_in[f] < MIN_DEGREE or fan_out[f] < MIN_DEGREE:
            continue
        factor = geometric_mean((rank_in[f], rank_out[f]))
        if factor >= THRESHOLD:
            evidence = {"fan_in": fan_in[f], "fan_out": fan_out[f]}
            findings.append(Finding(NAME, (f,), round(factor, 2), PRINCIPLE, evidence))
    return sorted(findings, key=lambda x: (x.factor, x.evidence["fan_in"]), reverse=True)
