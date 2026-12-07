"""Reading input files."""

from __future__ import annotations

from pathlib import Path


def read_text(path: Path) -> str:
    """The file as text; undecodable bytes become U+FFFD instead of failing the whole run."""
    return path.read_text(encoding="utf-8", errors="replace")
