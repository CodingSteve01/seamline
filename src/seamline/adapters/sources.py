"""The tracked source files: line counts, token fingerprints and symbols, cached per content.

The cache key is the git blob id plus the file extension: the blob changes exactly when the content does, and the
same bytes parse differently per language.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from seamline.adapters import git
from seamline.adapters.cache import cache_dir, read_lines, write_lines
from seamline.domain.model import SourceFile
from seamline.domain.paths import PathPolicy
from seamline.domain.symbols import Symbols, extract
from seamline.domain.tokens import fingerprints

MAX_BYTES = 1_000_000  # larger files are data or bundles, not code anyone wrote
CACHE_VERSION = 4  # raise when a cached row would no longer match what the code computes


def load(repo: str, policy: PathPolicy) -> list[SourceFile]:
    """Every production file in the working tree (tracked or new, not ignored). Only changed contents are read again."""
    path = cache_dir(repo) / f"sources-v{CACHE_VERSION}.jsonl"
    cached = {row["key"]: row for row in read_lines(path)}
    blobs = {p: b for p, b in git.worktree_blobs(repo).items() if policy.is_production(p)}
    rows: dict[str, dict[str, Any]] = {}
    files: list[SourceFile] = []
    for relative, blob in sorted(blobs.items()):
        key = blob + Path(relative).suffix
        row = cached.get(key) or _read(Path(repo) / relative, key)
        if row is None:
            continue
        rows[key] = row
        files.append(SourceFile(relative, int(row["lines"]), frozenset(row["prints"]), _symbols(row["symbols"])))
    if rows.keys() != cached.keys():
        write_lines(path, rows.values())
    return files


def _read(file: Path, key: str) -> dict[str, Any] | None:
    try:
        if file.stat().st_size > MAX_BYTES:
            return None
        text = file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    symbols = extract(file.name, text)
    return {
        "key": key,
        "lines": text.count("\n") + (not text.endswith("\n") and bool(text)),
        "prints": sorted(fingerprints(text)),
        "symbols": {
            "namespace": symbols.namespace,
            "declares": symbols.declares,
            "imports": symbols.imports,
            "global_imports": symbols.global_imports,
            "qualified": symbols.qualified,
            "idents": sorted(symbols.idents),
            "types": sorted(symbols.types),
        },
    }


def _symbols(row: dict[str, Any]) -> Symbols:
    return Symbols(
        namespace=row["namespace"],
        declares=tuple(row["declares"]),
        imports=tuple(row["imports"]),
        global_imports=tuple(row["global_imports"]),
        qualified=tuple(row["qualified"]),
        idents=frozenset(row["idents"]),
        types=frozenset(row["types"]),
    )
