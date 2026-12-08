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


def detect(
    graph: Graph,
    module: Mapping[str, str],
    focus: Set[str] = frozenset(),
    forbidden: Set[tuple[str, str]] = frozenset(),
) -> list[Finding]:
    """One finding per strongly connected component of the module graph, with a cut that breaks it.

    A cycle that holds on verified edges alone is a fact. One that needs an inferred edge (a C# name seen only as
    `Name.Member`) is a signal and names those edges: the compiler may disagree.

    The cut is a small set of module dependencies whose removal leaves the component without any cycle (see `cut`);
    `forbidden` holds the file edges a `[[forbid]]` rule names, which the cut takes first. For files in `focus` (the
    files a hook was called for) the finding also names their own imports inside the cycle: those are the ones the
    edit can take back.
    """
    between = module_edges(graph, module)
    verified = {pair: kept for pair, edges in between.items() if (kept := [e for e in edges if graph.verified(*e)])}
    facts = _components(verified)
    findings = [_finding(component, verified, focus, forbidden, Kind.RULE) for component in facts]
    for component in _components(between):
        if component in facts:
            continue
        finding = _finding(component, between, focus, forbidden, Kind.SMELL)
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


def cut(inside: Pairs, forbidden: Set[tuple[str, str]] = frozenset()) -> list[tuple[str, str]]:
    """A greedy feedback arc set: module dependencies whose removal leaves no cycle among `inside`.

    While Tarjan still finds a component, remove the cheapest dependency inside one: forbidden ones first, then the
    fewest imports. Then put back every removed dependency, heaviest first, whose return closes no cycle again. The
    loop ends only when Tarjan finds no component, and a dependency comes back only when it still finds none, so the
    result provably cuts every cycle; it is small, not always the smallest.
    """

    def cost(pair: tuple[str, str]) -> tuple[bool, int, tuple[str, str]]:
        return (not any(e in forbidden for e in inside[pair]), len(inside[pair]), pair)

    remaining = dict(inside)
    removed: list[tuple[str, str]] = []
    while components := _components(remaining):
        member = {node: index for index, c in enumerate(components) for node in c}
        cyclic = [(a, b) for a, b in remaining if a in member and member[a] == member.get(b)]
        removed.append(min(cyclic, key=cost))
        del remaining[removed[-1]]
    for pair in sorted(removed, key=cost, reverse=True):
        if not _components({**remaining, pair: inside[pair]}):
            remaining[pair] = inside[pair]
            removed.remove(pair)
    return sorted(removed)


def _finding(
    component: list[str], pairs: Pairs, focus: Set[str], forbidden: Set[tuple[str, str]], kind: Kind
) -> Finding:
    members = set(component)
    inside = {pair: sorted(edges) for pair, edges in pairs.items() if pair[0] in members and pair[1] in members}
    chosen = cut(inside, forbidden)
    evidence: dict[str, EvidenceValue] = {
        "modules": len(component),
        "dependencies": len(inside),
        "imports": sum(len(e) for e in inside.values()),
        "cut": "; ".join(_describe(pair, inside[pair], forbidden) for pair in chosen),
        "cut_imports": sum(len(inside[pair]) for pair in chosen),
    }
    edited = [
        f"{a} -> {b} ({source} -> {target})"
        for (a, b), edges in sorted(inside.items())
        for source, target in edges
        if source in focus
    ]
    if edited:
        evidence["edited"] = "; ".join(edited[:5])
    # Worse means harder to break: a new dependency between its modules, or a cut that costs more imports. Another
    # import along a dependency the cut leaves alone changes neither.
    parts = tuple(f"{a} -> {b}" for a, b in inside)
    return Finding(
        NAME, tuple(component), 1.0, PRINCIPLE, evidence, kind, weight=int(evidence["cut_imports"]), parts=parts
    )


def _describe(pair: tuple[str, str], edges: list[tuple[str, str]], forbidden: Set[tuple[str, str]]) -> str:
    banned = [e for e in edges if e in forbidden]
    source, target = (banned or edges)[0]
    flag = ", forbidden" if banned else ""
    return f"{pair[0]} -> {pair[1]} ({len(edges)} imports{flag}, e.g. {source} -> {target})"
