"""The facts seamline reads and the findings it reports."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from seamline.domain.outline import NO_OUTLINE, Outline
from seamline.domain.symbols import Symbols

EvidenceValue = int | float | str
NO_SYMBOLS = Symbols()


@dataclass(frozen=True)
class RawCommit:
    """One commit as git wrote it: paths may still carry rename notation (`a => b`, `dir/{a => b}/x`)."""

    sha: str
    time: int
    subject: str
    changes: tuple[tuple[str, int], ...]  # (path as written, lines added + deleted)


@dataclass
class Commit:
    """One commit with every path renamed to the name the file has today."""

    sha: str
    subject: str
    files: dict[str, int] = field(default_factory=dict)  # current path -> lines added + deleted


@dataclass(frozen=True)
class SourceFile:
    """A tracked file as the source collector saw it."""

    path: str
    lines: int
    fingerprints: frozenset[int]
    symbols: Symbols = NO_SYMBOLS
    outline: Outline = NO_OUTLINE  # declared types and members, for languages that have a reader


@dataclass(frozen=True)
class RuleMatch:
    """One hit of a syntax rule."""

    rule: str
    path: str
    line: int  # 1-based
    text: str
    message: str
    severity: str = "error"  # the rule's own: only error is a fact that may block, warning and hint are signals


class Kind(StrEnum):
    SMELL = "smell"  # statistical, ranked, warns
    RULE = "rule"  # deterministic, present or not, may block


SEVERITIES = ("signal", "fact")


def kind_of(severity: str) -> Kind:
    """A configured severity: a fact blocks the gate, a signal warns."""
    return Kind.RULE if severity == "fact" else Kind.SMELL


@dataclass(frozen=True)
class Finding:
    detector: str
    files: tuple[str, ...]
    factor: float  # 0..1, how strongly it stands out
    principle: str
    evidence: Mapping[str, EvidenceValue]
    kind: Kind = Kind.SMELL
    legacy: bool = False
    line: int = 0  # 1-based line in files[0] when the finding has one place, else 0
    identity: str = ""  # tells apart two findings of one detector on the same files (e.g. two rule matches)
    weight: int = 0  # how much stands behind it, e.g. the imports inside a cycle; more of it is worse
    parts: tuple[str, ...] = ()  # what it is made of, e.g. a cycle's file imports; a part the baseline lacks is worse
    counted: bool = False  # the baseline judges it by how many its detector has on the same files, not by identity

    @property
    def fingerprint(self) -> str:
        """Stable across runs and line shifts: detector, files and identity, never line numbers or factors."""
        key = "\0".join((self.detector, *sorted(self.files), self.identity))
        return hashlib.sha256(key.encode()).hexdigest()[:12]


@dataclass(frozen=True)
class HistorySummary:
    commits_read: int
    commits_used: int
    commits_skipped_bulk: int
    files_judged: int
    thin: bool
    commits_unpaired: int = 0


@dataclass(frozen=True)
class StructureSummary:
    files: int
    edges: int
    modules: int


@dataclass(frozen=True)
class Report:
    repo: str
    history: HistorySummary
    structure: StructureSummary
    findings: tuple[Finding, ...]
    mirrors: tuple[tuple[str, str], ...]
    not_checked: tuple[tuple[str, str], ...] = ()  # (detector, reason): enabled but could not run, so not passed

    @property
    def complete(self) -> bool:
        return not self.not_checked
