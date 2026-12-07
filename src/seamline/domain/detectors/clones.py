"""Copied code: files whose token fingerprints overlap. Works without any history."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations

from seamline.domain.graph import connected_groups
from seamline.domain.model import Finding
from seamline.domain.stats import jaccard

NAME = "clone"
PRINCIPLE = "One owner per piece of knowledge: a copy must be changed everywhere, and one day it is not."
MIN_FINGERPRINTS = 20  # smaller files are too short to call a copy
MIN_SHARED = 15
MAX_POSTINGS = 12  # a fingerprint in more files than this is boilerplate (imports, framework skeleton)


@dataclass(frozen=True)
class ClonePair:
    a: str
    b: str
    similarity: float
    shared: int


def similar_pairs(prints: Mapping[str, frozenset[int]], min_similarity: float) -> list[ClonePair]:
    """Pairs with a Jaccard similarity of fingerprint sets of at least `min_similarity`, via an inverted index."""
    usable = {path: p for path, p in prints.items() if len(p) >= MIN_FINGERPRINTS}
    postings: dict[int, list[str]] = {}
    for path in sorted(usable):
        for fingerprint in usable[path]:
            postings.setdefault(fingerprint, []).append(path)
    shared: Counter[tuple[str, str]] = Counter()
    for files in postings.values():
        if 1 < len(files) <= MAX_POSTINGS:
            shared.update(combinations(files, 2))
    pairs = []
    for (a, b), count in shared.items():
        if count < MIN_SHARED:
            continue
        similarity = jaccard(count, len(usable[a]), len(usable[b]))
        if similarity >= min_similarity:
            pairs.append(ClonePair(a, b, round(similarity, 2), count))
    return pairs


def detect(prints: Mapping[str, frozenset[int]], min_similarity: float) -> list[Finding]:
    pairs = similar_pairs(prints, min_similarity)
    findings = []
    for group in connected_groups((p.a, p.b) for p in pairs):
        members = set(group)
        inside = [p for p in pairs if p.a in members]
        evidence = {"pairs": len(inside), "shared_fingerprints": max(p.shared for p in inside)}
        findings.append(Finding(NAME, tuple(group), max(p.similarity for p in inside), PRINCIPLE, evidence))
    return sorted(findings, key=lambda x: (x.factor, x.evidence["shared_fingerprints"]), reverse=True)
