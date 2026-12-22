"""Two classes with one base whose members are nearly all the same code: they want an intermediate base class."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations

from seamline.domain.model import EvidenceValue, Finding, kind_of
from seamline.domain.outline import Member, Outline, TypeDecl, subclasses

NAME = "sibling-classes"
PRINCIPLE = (
    "Near-identical sibling classes repeat one design: move the shared code into an intermediate base class"
    " or a component they both use (DRY, Extract Superclass or composition)"
)


@dataclass(frozen=True)
class SiblingClassesRule:
    severity: str = "signal"
    min_share: float = 0.7  # of the code in both classes' members that is the same, weighted by tokens
    min_tokens: int = 50  # equal code below this is too little to be worth a class of its own
    min_members: int = 2


def detect(outlines: Mapping[str, Outline], rule: SiblingClassesRule) -> list[Finding]:
    """One finding per group of near-identical siblings: twenty copies of one class are one smell, not 190 pairs."""
    findings = []
    for base, siblings in sorted(subclasses(outlines).items()):
        pairs: dict[tuple[Sibling, Sibling], tuple[int, float, int]] = {}
        for (path_a, a), (path_b, b) in combinations(sorted(siblings, key=lambda s: s[0]), 2):
            equal, share, tokens = _compare(a, b)
            if path_a != path_b and equal >= rule.min_members and share >= rule.min_share and tokens >= rule.min_tokens:
                pairs[(path_a, a.name, a.line), (path_b, b.name, b.line)] = (equal, share, tokens)
        findings += [_finding(base, group, pairs, rule) for group in _groups(pairs)]
    return findings


Sibling = tuple[str, str, int]  # path, class name, line


def _groups(pairs: Mapping[tuple[Sibling, Sibling], object]) -> list[list[Sibling]]:
    """Connected components: a class equal to two others joins them into one group."""
    group_of: dict[Sibling, list[Sibling]] = {}
    for a, b in pairs:
        first, second = group_of.setdefault(a, [a]), group_of.setdefault(b, [b])
        if first is not second:
            first += second
            group_of.update(dict.fromkeys(second, first))
    unique = {id(group): group for group in group_of.values()}
    return sorted(sorted(group) for group in unique.values())


def _finding(
    base: str,
    group: list[Sibling],
    pairs: Mapping[tuple[Sibling, Sibling], tuple[int, float, int]],
    rule: SiblingClassesRule,
) -> Finding:
    inside = [value for (a, b), value in pairs.items() if a in group and b in group]
    evidence: dict[str, EvidenceValue] = {
        "base": base,
        "classes": ", ".join(name for _, name, _ in group),
        "equal_members": min(equal for equal, _, _ in inside),
        "tokens": min(tokens for _, _, tokens in inside),
    }
    share = min(share for _, share, _ in inside)
    return Finding(
        NAME, tuple(path for path, _, _ in group), round(share, 2), PRINCIPLE, evidence, kind_of(rule.severity),
        line=group[0][2], identity="|".join(name for _, name, _ in group), counted=True,
    )  # fmt: skip


def _compare(a: TypeDecl, b: TypeDecl) -> tuple[int, float, int]:
    """(equal members, token share of equal code in both, equal tokens). A member is equal when its body is the
    same code, or the same code with other names: the copy of a class renames what it is about."""
    theirs = {_key(m): m for m in b.members if m.tokens}
    ours = {_key(m): m for m in a.members if m.tokens}
    equal = [k for k, m in ours.items() if k in theirs and _same(m, theirs[k])]
    total = sum(m.tokens for m in ours.values()) + sum(m.tokens for m in theirs.values())
    same = sum(ours[k].tokens + theirs[k].tokens for k in equal)
    return len(equal), same / total if total else 0.0, sum(ours[k].tokens for k in equal)


def _key(member: Member) -> tuple[str, str, int]:
    name = "" if member.kind == "ctor" else member.name
    return member.kind, name, len(member.params)


def _same(a: Member, b: Member) -> bool:
    return a.digest == b.digest or a.shape == b.shape
