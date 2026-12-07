"""Following renames, so a file's history survives `git mv`."""

from __future__ import annotations

from collections.abc import Iterable

from seamline.domain.model import Commit, RawCommit


def resolve_rename(path: str) -> tuple[str, str | None]:
    """numstat writes renames as `old => new` or `dir/{old => new}/rest`; returns (new, old)."""
    if " => " not in path:
        return path, None
    if "{" in path and "}" in path:
        prefix, rest = path.split("{", 1)
        inner, suffix = rest.split("}", 1)
        old_inner, new_inner = inner.split(" => ", 1)
        return (prefix + new_inner + suffix).replace("//", "/"), (prefix + old_inner + suffix).replace("//", "/")
    old, new = path.split(" => ", 1)
    return new, old


def follow_renames(newest_first: Iterable[RawCommit], cutoff: int = 0) -> list[Commit]:
    """Commits newer than `cutoff` (unix time), newest first, every path under its current name.

    Runs over the whole history, so a rename made today also relabels commits from years ago.
    """
    alias: dict[str, str] = {}  # older name -> current name
    commits: list[Commit] = []
    for raw in newest_first:
        commit = Commit(raw.sha, raw.subject)
        for path, churn in raw.changes:
            new, old = resolve_rename(path)
            current = alias.get(new, new)
            if old:
                alias[old] = current
            commit.files[current] = commit.files.get(current, 0) + churn
        if raw.time >= cutoff:
            commits.append(commit)
    return commits
