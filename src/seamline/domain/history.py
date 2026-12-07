"""Aggregating commits into co-change facts: how often each file changed, with which areas, with which files."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import combinations

from seamline.domain.model import Commit
from seamline.domain.paths import PathPolicy, area_of, is_test

TICKET = re.compile(r"\b[A-Za-z]{2,6}-\d{3,}\b")  # PROJ-1240, abc-5075; three digits at least, so utf-16 is no ticket
MIN_COMMITS_FOR_REPO = 300


@dataclass
class HistoryFacts:
    revisions: Counter[str] = field(default_factory=Counter)
    churn: Counter[str] = field(default_factory=Counter)
    tickets: defaultdict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    partner_areas: defaultdict[str, defaultdict[str, float]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(float))
    )
    together: Counter[tuple[str, str]] = field(default_factory=Counter)  # sorted pair -> commits with both
    paired_revisions: Counter[str] = field(default_factory=Counter)  # revisions in commits small enough for pairs
    commits_read: int = 0
    commits_used: int = 0
    commits_unpaired: int = 0  # large change sets: counted as changes, not as pairs
    commits_skipped_bulk: int = 0

    @property
    def thin(self) -> bool:
        return self.commits_used < MIN_COMMITS_FOR_REPO

    def changed_together(self, a: str, b: str) -> int:
        return self.together[(a, b) if a < b else (b, a)]


def aggregate(
    commits: Iterable[Commit], policy: PathPolicy, area_depth: int, max_changeset: int, bulk_changeset: int = 400
) -> HistoryFacts:
    """Three sizes of change set. Up to `max_changeset` code files a commit counts fully. Up to `bulk_changeset` it is
    a large pull request (squash merges make many): every file in it did change, so it counts for revisions, churn,
    tickets and areas, but its pairs are left out, as in a hundred files every file is "together" with every other.
    Above that it is mechanical (formatting, mass renames) and skipped."""
    facts = HistoryFacts()
    for commit in commits:
        facts.commits_read += 1
        files = [f for f in commit.files if policy.is_code(f)]
        if not files:
            continue
        if len(files) > bulk_changeset:
            facts.commits_skipped_bulk += 1
            continue
        facts.commits_used += 1
        paired = len(files) <= max_changeset
        facts.commits_unpaired += not paired
        _count(facts, commit, files, area_depth, paired)
    return facts


def _count(facts: HistoryFacts, commit: Commit, files: list[str], area_depth: int, paired: bool) -> None:
    tickets = {t.upper() for t in TICKET.findall(commit.subject)}
    production = sorted(f for f in files if not is_test(f))
    for f in files:
        facts.revisions[f] += 1
        facts.churn[f] += commit.files[f]
        facts.tickets[f] |= tickets
    for f in production:
        others = [g for g in production if g != f]
        for g in others:  # each commit weighs 1 in total, so large commits do not dominate
            facts.partner_areas[f][area_of(g, area_depth)] += 1 / len(others)
    if not paired:
        return
    for f in files:
        facts.paired_revisions[f] += 1
    for pair in combinations(production, 2):
        facts.together[pair] += 1
