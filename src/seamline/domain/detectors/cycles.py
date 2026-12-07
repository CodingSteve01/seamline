"""Modules that depend on each other in a circle: none of them can be understood, tested or cut out alone."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Set

from seamline.domain.model import EvidenceValue, Finding, Kind
from seamline.domain.structure import Graph, module_edges, strongly_connected

NAME = "cycle"
PRINCIPLE = "Dependencies point one way: a cycle between modules makes them one module with several names."


def detect(graph: Graph, module: Mapping[str, str], focus: Set[str] = frozenset()) -> list[Finding]:
    """One finding per strongly connected component of the module graph, with the cheapest edge to cut.

    The cheapest cut is the module dependency inside the cycle backed by the fewest file imports: usually the one
    that was added by accident. For files in `focus` (the files a hook was called for) the finding also names their
    own imports inside the cycle: those are the ones the edit can take back.
    """
    between = module_edges(graph, module)
    successors: dict[str, set[str]] = defaultdict(set)
    for a, b in between:
        successors[a].add(b)
    findings = []
    for component in strongly_connected(successors.keys(), successors):
        members = set(component)
        inside = {pair: edges for pair, edges in between.items() if pair[0] in members and pair[1] in members}
        (a, b), weakest = min(inside.items(), key=lambda item: (len(item[1]), item[0]))
        source, target = sorted(weakest)[0]
        evidence: dict[str, EvidenceValue] = {
            "modules": len(component),
            "dependencies": len(inside),
            "imports": sum(len(e) for e in inside.values()),
            "cut": f"{a} -> {b} ({len(weakest)} imports, e.g. {source} -> {target})",
        }
        edited = [
            f"{a} -> {b} ({source} -> {target})"
            for (a, b), edges in sorted(inside.items())
            for source, target in sorted(edges)
            if source in focus
        ]
        if edited:
            evidence["edited"] = "; ".join(edited[:5])
        weight = int(evidence["imports"])
        findings.append(Finding(NAME, tuple(component), 1.0, PRINCIPLE, evidence, Kind.RULE, weight=weight))
    return findings
