"""One run: facts in, report out. Detectors run independently; where two of them agree, both findings say so."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from itertools import combinations

from seamline.domain import structure
from seamline.domain.detectors import (
    clones,
    co_change,
    cycles,
    duplicates,
    forbidden,
    god_file,
    hubs,
    misplaced,
    rules,
    sibling_classes,
    sibling_overrides,
    static_collaborator,
)  # fmt: skip
from seamline.domain.history import HistoryFacts
from seamline.domain.model import Finding, HistorySummary, Report, RuleMatch, SourceFile, StructureSummary
from seamline.domain.paths import PathPolicy
from seamline.domain.settings import Settings

NO_MAPS = structure.ProjectMaps()


def _unread(path: str) -> str:
    return ""


@dataclass(frozen=True)
class Inputs:
    repo: str
    facts: HistoryFacts
    sources: Iterable[SourceFile]
    matches: Iterable[RuleMatch] = ()
    maps: structure.ProjectMaps = NO_MAPS
    focus: frozenset[str] = frozenset()  # files a change or hook is about; detectors may say more about them
    read: Callable[[str], str] = _unread  # a file's text, for the few detectors that compare code itself


def analyse(inputs: Inputs, settings: Settings, policy: PathPolicy) -> Report:
    on = set(settings.detectors)
    facts = inputs.facts
    production = {s.path: s for s in inputs.sources if policy.is_production(s.path)}
    lines = {path: s.lines for path, s in production.items()}
    prints = {path: s.fingerprints for path, s in production.items()}
    graph = structure.build({p: s.symbols for p, s in production.items()}, inputs.maps)
    module = {p: structure.module_of(p, settings.modules, settings.module_depth) for p in production}
    incoming = graph.incoming()

    found: list[Finding] = []
    mirrors: list[tuple[str, str]] = []
    if "god-file" in on:
        found += [_with_degree(f, graph.edges, incoming) for f in god_file.detect(facts, lines)]
    if "co-change" in on:
        coupled, mirrors = co_change.detect(facts, lines)
        found += [_with_similarity(f, prints) for f in coupled]
    if "clone" in on:
        found += [_with_co_changes(f, facts) for f in clones.detect(prints, settings.min_similarity)]
    banned = forbidden.detect(graph, settings.forbid)
    if "cycle" in on:  # a cut takes a forbidden import first: removing it fixes two findings at once
        found += cycles.detect(graph, module, inputs.focus, {(f.files[0], f.files[1]) for f in banned})
    if "forbidden-dependency" in on:
        found += banned
    if "hub" in on:
        # a hub that changes often hurts most: every change ripples into everything that depends on it
        hub_findings = [_with_history(f, facts) for f in hubs.detect(graph)]
        found += sorted(hub_findings, key=lambda f: (int(f.evidence["changes"]), f.factor), reverse=True)
    if "misplaced" in on:
        found += misplaced.detect(graph, module)
    if "rules" in on:
        found += rules.detect(m for m in inputs.matches if m.path in production)
    found += _cross_file(inputs, settings, production, module)

    # legacy only when every file is: a copy from legacy into new code is a finding about the new code
    findings = tuple(replace(f, legacy=all(policy.is_legacy(p) for p in f.files)) for f in found)
    history = HistorySummary(
        commits_read=facts.commits_read,
        commits_used=facts.commits_used,
        commits_skipped_bulk=facts.commits_skipped_bulk,
        commits_unpaired=facts.commits_unpaired,
        files_judged=sum(1 for f in lines if facts.revisions[f] >= god_file.MIN_REVISIONS),
        thin=facts.thin,
    )
    shape = StructureSummary(files=len(production), edges=graph.edge_count(), modules=len(set(module.values())))
    return Report(inputs.repo, history, shape, findings, tuple(mirrors))


def _cross_file(
    inputs: Inputs, settings: Settings, production: Mapping[str, SourceFile], module: Mapping[str, str]
) -> list[Finding]:
    """The rules that compare declarations and code across files; each runs only when enabled."""
    on = set(settings.detectors)
    outlines = {p: s.outline for p, s in production.items() if s.outline.types}
    found: list[Finding] = []
    if "duplicate" in on:
        prints = {p: s.fingerprints for p, s in production.items()}
        found += duplicates.detect(prints, inputs.read, module, inputs.focus, settings.duplicate)
    if "sibling-override" in on:
        found += sibling_overrides.detect(outlines, settings.sibling_override)
    if "sibling-classes" in on:
        found += sibling_classes.detect(outlines, settings.sibling_classes)
    if "static-collaborator" in on:
        found += static_collaborator.detect(outlines, settings.static_collaborator)
    return found


def _with_similarity(finding: Finding, prints: Mapping[str, frozenset[int]]) -> Finding:
    """Co-changing files that also share code: copied knowledge, confirmed by two independent signals."""
    best = 0.0
    for a, b in combinations(finding.files, 2):
        union = len(prints[a] | prints[b])
        best = max(best, len(prints[a] & prints[b]) / union if union else 0.0)
    return replace(finding, evidence={**finding.evidence, "similarity": round(best, 2)})


def _with_co_changes(finding: Finding, facts: HistoryFacts) -> Finding:
    """Copies that are also changed together: every change has to be made twice."""
    together = max((facts.changed_together(a, b) for a, b in combinations(finding.files, 2)), default=0)
    return replace(finding, evidence={**finding.evidence, "changed_together": together})


def _with_degree(finding: Finding, edges: Mapping[str, set[str]], incoming: Mapping[str, set[str]]) -> Finding:
    """A god file that is also a hub: the change magnet sits in the middle of the dependency graph."""
    f = finding.files[0]
    degree = {"fan_in": len(incoming.get(f, ())), "fan_out": len(edges.get(f, ()))}
    return replace(finding, evidence={**finding.evidence, **degree})


def _with_history(finding: Finding, facts: HistoryFacts) -> Finding:
    return replace(finding, evidence={**finding.evidence, "changes": facts.revisions[finding.files[0]]})
