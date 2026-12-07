"""Example domain rule: the most frequent words of a text."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")


@dataclass(frozen=True)
class WordCount:
    word: str
    count: int


def top_words(text: str, limit: int) -> list[WordCount]:
    """The `limit` most frequent words, case-insensitive; ties keep the order of first appearance."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    counts = Counter(match.group().lower() for match in WORD.finditer(text))
    return [WordCount(word, count) for word, count in counts.most_common(limit)]
