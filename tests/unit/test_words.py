import pytest

from starter.domain.words import WordCount, top_words


def test_counts_words_case_insensitively() -> None:
    assert top_words("The cat and the hat. THE end", 2) == [WordCount("the", 3), WordCount("cat", 1)]


def test_keeps_apostrophes_inside_words_and_ignores_digits() -> None:
    assert top_words("don't 42 don't", 5) == [WordCount("don't", 2)]


def test_rejects_a_limit_below_one() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        top_words("a", 0)
