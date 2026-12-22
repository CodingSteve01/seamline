"""Token fingerprints for clone detection (winnowing, Schleimer, Wilkerson and Aiken, SIGMOD 2003).

Language independent: comments are dropped, string and number literals are normalised, identifiers are kept, so
renaming a variable in a copy still leaves most fingerprints equal. Winnowing guarantees that any shared run of at
least WINDOW + SHINGLE - 1 tokens produces at least one shared fingerprint, while keeping about 2 / (WINDOW + 1) of
all shingles.
"""

from __future__ import annotations

import hashlib
import re

SHINGLE = 12  # tokens per k-gram
WINDOW = 8  # k-grams per winnowing window
# One left-to-right scan: a string is read before a comment can start inside it ("http://…" stays a string).
TOKEN = re.compile(
    r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"  # string literals
    r"|(?P<comment>//[^\n]*|/\*.*?\*/|<!--.*?-->|^[ \t]*#(?!region|endregion|if|else|elif|endif)[^\n]*)"
    r"|\d[\w.]*"  # number literals
    r"|[A-Za-z_$][\w$]*"  # identifiers and keywords
    r"|[^\s\w]",  # operators and punctuation
    re.S | re.M,
)
MODULUS = (1 << 61) - 1
BASE = 1_000_003


def strip_comments(text: str) -> str:
    """The text with every comment replaced by a space; strings, even with // inside, stay as they are."""
    return TOKEN.sub(lambda m: " " if m.group("comment") is not None else m.group(0), text)


def tokens(text: str) -> list[str]:
    result = []
    for match in TOKEN.finditer(text):
        token = match.group(0)
        if match.group("comment") is not None:
            continue
        if token[0] in "\"'`":
            result.append("$S")
        elif token[0].isdigit():
            result.append("$N")
        else:
            result.append(token)
    return result


def positioned(text: str) -> list[tuple[str, int]]:
    """Every token as written, comments left out, with its 1-based line. A literal starts with its quote or digit,
    so a caller tells it from an identifier by its first character."""
    result = []
    line, seen = 1, 0
    for match in TOKEN.finditer(text):
        if match.group("comment") is not None:
            continue
        line += text.count("\n", seen, match.start())
        seen = match.start()
        result.append((match.group(0), line))
    return result


def _token_hash(token: str, cache: dict[str, int]) -> int:
    value = cache.get(token)
    if value is None:
        value = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "big") % MODULUS
        cache[token] = value
    return value


def shingle_hashes(stream: list[str]) -> list[int]:
    """Rolling polynomial hash of every run of SHINGLE tokens. Deterministic across runs and machines."""
    if len(stream) < SHINGLE:
        return []
    cache: dict[str, int] = {}
    values = [_token_hash(t, cache) for t in stream]
    top = pow(BASE, SHINGLE - 1, MODULUS)
    current = 0
    for value in values[:SHINGLE]:
        current = (current * BASE + value) % MODULUS
    hashes = [current]
    for old, new in zip(values, values[SHINGLE:], strict=False):
        current = ((current - old * top) * BASE + new) % MODULUS
        hashes.append(current)
    return hashes


def winnow(hashes: list[int]) -> frozenset[int]:
    """The minimum of every window (rightmost on ties), each kept once."""
    if len(hashes) <= WINDOW:
        return frozenset(hashes)
    chosen: set[int] = set()
    for start in range(len(hashes) - WINDOW + 1):
        window = hashes[start : start + WINDOW]
        chosen.add(min(window))
    return frozenset(chosen)


def fingerprints(text: str) -> frozenset[int]:
    return winnow(shingle_hashes(tokens(text)))
