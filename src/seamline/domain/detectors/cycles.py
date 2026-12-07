"""Modules that depend on each other in a circle: none of them can be understood, tested or cut out alone."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Set
from dataclasses import replace

from seamline.domain.model import EvidenceValue, Finding, Kind
from seamline.domain.structure import Graph, module_edges, strongly_connected

NAME = "cycle"
PRINCIPLE = "Dependencies point one way: a cycle between modules makes them one module with several names."


Pairs = dict[tuple[str, str], list[tuple[str, str]]]  # (module A, module B) -> file edges behind it


def detect(graph: Graph, module: Mapping[str, str], focus: Set[str] = frozenset()) -> list[Finding]:
    """One finding per strongly connected component of the module graph, with the cheapest edge to cut.

    A cycle that holds on verified edges alone is a fact. One that needs an inferred edge (a C# name seen only as
    `Name.Member`) is a signal and names those edges: the compiler may disagree.

    The cheapest cut is the module dependency inside the cycle backed by the fewest file imports: usually the one
    that was added by accident. For files in `focus` (the files a hook was called for) the finding also names their
    own imports inside the cycle: those are the ones the edit can take back.
    """
    between = module_edges(graph, module)
    verified = {pair: kept for pair, edges in between.items() if (kept := [e for e in edges if graph.verified(*e)])}
    facts = _components(verified)
    findings = [_finding(component, verified, focus, Kind.RULE) for component in facts]
    for component in _components(between):
        if component in facts:
            continue
        finding = _finding(component, between, focus, Kind.SMELL)
        unverified = [
            f"{a} -> {b} ({edges[0][0]} -> {edges[0][1]})"
            for (a, b), edges in sorted(between.items())
            if a in component and b in component and (a, b) not in verified
        ]
        findings.append(replace(finding, evidence={**finding.evidence, "unverified": "; ".join(unverified[:3])}))
    return findings


def _components(pairs: Pairs) -> list[list[str]]:
    successors: dict[str, set[str]] = defaultdict(set)
    for a, b in pairs:
        successors[a].add(b)
    return strongly_connected(successors.keys(), successors)


def _finding(component: list[str], pairs: Pairs, focus: Set[str], kind: Kind) -> Finding:
    members = set(component)
    inside = {pair: sorted(edges) for pair, edges in pairs.items() if pair[0] in members and pair[1] in members}
    (a, b), weakest = min(inside.items(), key=lambda item: (len(item[1]), item[0]))
    source, target = weakest[0]
    evidence: dict[str, EvidenceValue] = {
        "modules": len(component),
        "dependencies": len(inside),
        "imports": sum(len(e) for e in inside.values()),
        "cut": f"{a} -> {b} ({len(weakest)} imports, e.g. {source} -> {target})",
    }
    edited = [
        f"{a} -> {b} ({source} -> {target})"
        for (a, b), edges in sorted(inside.items())
        for source, target in edges
        if source in focus
    ]
    if edited:
        evidence["edited"] = "; ".join(edited[:5])
    parts = tuple(f"{s} -> {t}" for edges in inside.values() for s, t in edges)
    return Finding(NAME, tuple(component), 1.0, PRINCIPLE, evidence, kind, weight=len(parts), parts=parts)
