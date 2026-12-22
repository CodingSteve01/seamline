"""The tracked source files: line counts, token fingerprints and symbols, cached per content.

The cache key is the git blob id plus the file extension: the blob changes exactly when the content does, and the
same bytes parse differently per language.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from seamline.adapters import git
from seamline.adapters.cache import cache_dir, read_lines, write_lines
from seamline.domain.languages import outline_of
from seamline.domain.model import SourceFile
from seamline.domain.outline import Member, Outline, Param, TypeDecl
from seamline.domain.paths import PathPolicy
from seamline.domain.symbols import Symbols, extract
from seamline.domain.tokens import fingerprints

MAX_BYTES = 1_000_000  # larger files are data or bundles, not code anyone wrote
CACHE_VERSION = 6  # raise when a cached row would no longer match what the code computes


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
        prints, symbols = frozenset(row["prints"]), _symbols(row["symbols"])
        files.append(SourceFile(relative, int(row["lines"]), prints, symbols, _outline(row.get("outline", []))))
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
        "outline": _outline_row(outline_of(file.name, text)),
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


def reader(repo: str) -> Callable[[str], str]:
    """A file's text in the working tree by repository path, each read once per run; unreadable reads as empty."""
    texts: dict[str, str] = {}

    def read(relative: str) -> str:
        if relative not in texts:
            try:
                texts[relative] = (Path(repo) / relative).read_text(encoding="utf-8", errors="replace")
            except OSError:
                texts[relative] = ""
        return texts[relative]

    return read


def _outline_row(outline: Outline) -> list[Any]:
    """Compact rows: the cache holds one per file of the repository."""
    return [
        [t.name, t.kind, list(t.bases), sorted(t.modifiers), t.line, [_member_row(m) for m in t.members], t.namespace]
        for t in outline.types
    ]


def _member_row(m: Member) -> list[Any]:
    params = [[p.type, p.name, p.receiver] for p in m.params]
    return [m.name, m.kind, sorted(m.modifiers), params, m.line, m.tokens, m.digest, m.shape]


def _outline(rows: list[Any]) -> Outline:
    return Outline(tuple(
        TypeDecl(name, kind, tuple(bases), frozenset(mods), line, tuple(_member(m) for m in members), namespace)
        for name, kind, bases, mods, line, members, namespace in rows
    ))  # fmt: skip


def _member(row: list[Any]) -> Member:
    name, kind, mods, params, line, tokens, digest, shape = row
    return Member(name, kind, frozenset(mods), tuple(Param(*p) for p in params), line, tokens, digest, shape)
