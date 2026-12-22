"""Copied blocks of code across files, also when the copy was edited a little: renamed, an extra statement, another
constant. Unlike `clone`, which compares whole files, this names the block and its lines.

Candidates are file pairs that share winnowed fingerprints, so only pairs with a common run of about twenty tokens are
compared at all. A pair is then aligned in linear time: every few-token sequence of one file that the other also has
anchors a run, extended as far as both agree; runs that follow each other in both files with short gaps are chained
into one block: the gaps are the edits.
"""

from __future__ import annotations

import hashlib
import posixpath
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from itertools import combinations
from typing import NamedTuple

from seamline.domain.model import Finding, kind_of
from seamline.domain.tokens import positioned

NAME = "duplicate"
PRINCIPLE = "One owner per rule: a copied block must be changed everywhere, and one day it is not (DRY)"
SCOPES = ("directory", "module", "repo")
MAX_POSTINGS = 12  # a fingerprint in more files is boilerplate, not a copy
MIN_SHARED = 4  # fingerprints a pair must share: a copied block of 15 lines has about 90 tokens, so even edited it
# keeps four runs of 19 (shingle plus window), and winnowing guarantees a fingerprint in each
MIN_RUN = 3  # matching runs shorter than this are coincidence (`) ;`) and never start or join a block
MAX_GAP = 20  # tokens of edit between two runs that still make one block
MAX_ANCHORS = 16  # a token sequence this often in one file is boilerplate (`} } }`): runs pass it, none starts there
OPENS = {"(": 1, "{": 1, ")": -1, "}": -1}
PREAMBLE = frozenset({"using", "import", "package", "namespace", "from", "#include", "global"})
# Words that keep their meaning when identifiers are made equal; the union over the languages seamline reads.
_KEYWORD_TEXT = """
    abstract as async await base break case catch class const continue default do else enum export extends false
    final finally for foreach fun function if implements import in interface internal is let new null object
    override private protected public return sealed static super switch this throw true try typeof val var
    virtual void when where while yield
"""
KEYWORDS = frozenset(_KEYWORD_TEXT.split())


@dataclass(frozen=True)
class DuplicateRule:
    severity: str = "signal"
    min_lines: int = 15  # code lines in both copies
    similarity: float = 0.8  # matched tokens over the block's length in the longer copy
    scope: str = "module"  # compare files of one directory, one module, or the whole repository
    identifiers: str = "exact"  # "any": a copy that renamed every name still counts
    literals: str = "any"  # "exact": a copy with other strings and numbers no longer counts


@dataclass(frozen=True)
class _Tokens:
    words: list[str]  # normalised
    lines: list[int]


def detect(
    prints: Mapping[str, frozenset[int]],
    read: Callable[[str], str],
    module: Mapping[str, str],
    focus: frozenset[str],
    rule: DuplicateRule,
) -> list[Finding]:
    """One finding per copied block. With `focus`, only pairs with a focused file: the same findings a full run has
    for those files, since candidates are counted over the whole repository either way."""
    memo: dict[str, _Tokens] = {}

    def tokens_of(path: str) -> _Tokens:
        if path not in memo:
            memo[path] = _normalised(read(path), rule)
        return memo[path]

    findings = []
    for a, b in _candidates(prints, module, focus, rule.scope):
        findings += _blocks(a, b, tokens_of(a), tokens_of(b), rule)
    return sorted(findings, key=lambda f: (f.files, f.line))


def _candidates(
    prints: Mapping[str, frozenset[int]], module: Mapping[str, str], focus: frozenset[str], scope: str
) -> list[tuple[str, str]]:
    wanted = frozenset().union(*(prints.get(f, frozenset()) for f in focus)) if focus else None
    postings: dict[int, list[str]] = {}
    for path in sorted(prints):  # with focus, only the fingerprints a focus file has: a hook indexes a few hundred
        for fingerprint in prints[path] if wanted is None else prints[path] & wanted:
            postings.setdefault(fingerprint, []).append(path)
    shared: Counter[tuple[str, str]] = Counter()
    for files in postings.values():
        if 1 < len(files) <= MAX_POSTINGS and (not focus or any(f in focus for f in files)):
            shared.update(combinations(files, 2))
    return sorted(
        (a, b)
        for (a, b), count in shared.items()
        if count >= MIN_SHARED and (not focus or a in focus or b in focus) and _in_scope(a, b, module, scope)
    )


def _in_scope(a: str, b: str, module: Mapping[str, str], scope: str) -> bool:
    if scope == "repo":
        return True
    if scope == "directory":
        return posixpath.dirname(a) == posixpath.dirname(b)
    return module.get(a, a) == module.get(b, b)


def _normalised(text: str, rule: DuplicateRule) -> _Tokens:
    pairs = _without_preamble(positioned(text))
    return _Tokens([_word(token, rule) for token, _ in pairs], [line for _, line in pairs])


def _without_preamble(pairs: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """Drop the imports and the namespace line a file opens with: every file of a module shares them, none copied."""
    start, depth, line = 0, 0, 0
    for index, (token, at) in enumerate(pairs):
        if at != line and depth == 0:
            line = at
            if token not in PREAMBLE:
                return pairs[start:]
        depth += OPENS.get(token, 0)
        start = index + 1
    return []


def _word(token: str, rule: DuplicateRule) -> str:
    """The token as the comparison sees it: literals and names may stand for their class."""
    first = token[0]
    if first in "\"'`" and rule.literals == "any":
        return "$S"
    if first.isdigit() and rule.literals == "any":
        return "$N"
    if (first.isalpha() or first in "_$") and rule.identifiers == "any" and token not in KEYWORDS:
        return "$I"
    return token


class _Run(NamedTuple):
    a: int
    b: int
    size: int


def _blocks(a: str, b: str, ta: _Tokens, tb: _Tokens, rule: DuplicateRule) -> list[Finding]:
    findings = []
    runs = _runs(ta.words, tb.words)
    chains = map(_trimmed, _chains(runs))
    long_enough = [c for c in chains if sum(r.size for r in c) >= rule.min_lines]  # a line holds a token at least
    for chain in _widest_first(long_enough):
        start_a, start_b = chain[0].a, chain[0].b
        end_a, end_b = chain[-1].a + chain[-1].size, chain[-1].b + chain[-1].size
        matched = sum(m.size for m in chain)
        similarity = matched / max(end_a - start_a, end_b - start_b)
        lines_a = len(set(ta.lines[start_a:end_a]))
        lines_b = len(set(tb.lines[start_b:end_b]))
        if similarity < rule.similarity or min(lines_a, lines_b) < rule.min_lines:
            continue
        digest = sorted(_digest(t.words[s:e]) for t, s, e in ((ta, start_a, end_a), (tb, start_b, end_b)))
        evidence = {"lines": lines_a, "tokens": matched, "other_line": tb.lines[start_b]}
        findings.append(Finding(
            NAME, (a, b), round(similarity, 2), PRINCIPLE, evidence, kind_of(rule.severity), line=ta.lines[start_a],
            identity="|".join(digest), counted=True,
        ))  # fmt: skip
    return findings


def _runs(left: list[str], right: list[str]) -> list[_Run]:
    """Maximal runs of equal tokens, at least MIN_RUN long, in the order of `left`. Linear in the tokens plus the
    runs: positions of each MIN_RUN-gram of `right` are indexed once, a run starts only where it cannot extend left."""
    anchors: dict[tuple[str, ...], list[int]] = {}
    for j in range(len(right) - MIN_RUN + 1):
        anchors.setdefault(tuple(right[j : j + MIN_RUN]), []).append(j)
    runs = []
    reach: dict[int, int] = {}  # per diagonal (i - j): where the last run on it ended
    for i in range(len(left) - MIN_RUN + 1):
        starts = anchors.get(tuple(left[i : i + MIN_RUN]), ())
        if len(starts) > MAX_ANCHORS:
            continue
        for j in starts:
            if reach.get(i - j, -1) > i:
                continue  # inside a run already found
            size = MIN_RUN
            while i + size < len(left) and j + size < len(right) and left[i + size] == right[j + size]:
                size += 1
            reach[i - j] = i + size
            runs.append(_Run(i, j, size))
    return runs


def _chains(runs: list[_Run]) -> list[list[_Run]]:
    """Runs that follow each other in both files within MAX_GAP tokens; several chains stay open at once, so a
    boilerplate match elsewhere in the other file does not cut a copy in two."""
    open_chains: list[list[_Run]] = []
    done: list[list[_Run]] = []
    for run in runs:
        still = [c for c in open_chains if run.a - (c[-1].a + c[-1].size) <= MAX_GAP]
        done += [c for c in open_chains if run.a - (c[-1].a + c[-1].size) > MAX_GAP]
        follows = next((c for c in still if _follows(c[-1], run)), None)
        if follows is None:
            still.append([run])
        else:
            follows.append(run)
        open_chains = still
    return done + open_chains


def _widest_first(chains: list[list[_Run]]) -> list[list[_Run]]:
    """The longest chain per stretch of code: where the same lines match twice in the other file, one block stays."""
    kept: list[list[_Run]] = []
    for chain in sorted(chains, key=lambda c: -sum(r.size for r in c)):
        a0, a1 = chain[0].a, chain[-1].a + chain[-1].size
        b0, b1 = chain[0].b, chain[-1].b + chain[-1].size
        overlaps = any(
            (a0 < k[-1].a + k[-1].size and k[0].a < a1) or (b0 < k[-1].b + k[-1].size and k[0].b < b1) for k in kept
        )
        if not overlaps:
            kept.append(chain)
    return kept


def _trimmed(chain: list[_Run]) -> list[_Run]:
    """Without the short runs at either end that are further from the block than they are long: a stray `) ;` next
    to a copy is no part of it and only thins its similarity."""
    while len(chain) > 1 and chain[0].size < chain[1].a - (chain[0].a + chain[0].size):
        chain = chain[1:]
    while len(chain) > 1 and chain[-1].size < chain[-1].a - (chain[-2].a + chain[-2].size):
        chain = chain[:-1]
    return chain


def _follows(last: _Run, run: _Run) -> bool:
    gap_a, gap_b = run.a - (last.a + last.size), run.b - (last.b + last.size)
    return 0 <= gap_a <= MAX_GAP and 0 <= gap_b <= MAX_GAP


def _digest(words: list[str]) -> str:
    return hashlib.blake2b(" ".join(words).encode(), digest_size=8).hexdigest()
