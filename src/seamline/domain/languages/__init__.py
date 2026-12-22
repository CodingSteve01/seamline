"""One outline reader per language; a file without one has an empty outline, so the rules that need it skip it."""

from __future__ import annotations

from seamline.domain.languages import csharp
from seamline.domain.outline import NO_OUTLINE, Outline


def outline_of(path: str, text: str) -> Outline:
    if path.endswith(".cs"):
        return csharp.outline(text)
    return NO_OUTLINE
