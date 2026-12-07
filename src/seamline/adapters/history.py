"""The commit history, materialised: read once, then only the commits since the cached head.

Commits never change, so the parsed log is kept as git wrote it (renames unresolved), oldest first, one commit per
line. A cached head that is no longer an ancestor of HEAD (rebase, force push, other branch) discards the cache.
"""

from __future__ import annotations

from seamline.adapters import git
from seamline.adapters.cache import cache_dir, read_lines, write_lines
from seamline.domain.model import RawCommit


def load(repo: str) -> list[RawCommit]:
    """Every commit reachable from HEAD without merges, newest first."""
    path = cache_dir(repo) / "history.jsonl"
    head = git.head(repo)
    rows = read_lines(path)
    known = rows[-1]["head"] if rows and "head" in rows[-1] else None
    commits = [_from_row(r) for r in rows if "sha" in r]
    if known == head:
        return commits[::-1]
    reusable = known is not None and git.is_ancestor(repo, known, head)
    newer = git.log(repo, f"{known}..{head}" if reusable else head)[::-1]
    commits = (commits if reusable else []) + newer
    write_lines(path, [*(_to_row(c) for c in commits), {"head": head}])
    return commits[::-1]


def _to_row(commit: RawCommit) -> dict[str, object]:
    return {"sha": commit.sha, "time": commit.time, "subject": commit.subject, "changes": commit.changes}


def _from_row(row: dict[str, object]) -> RawCommit:
    changes = tuple((str(path), int(churn)) for path, churn in row["changes"])  # type: ignore[attr-defined]
    return RawCommit(str(row["sha"]), int(row["time"]), str(row["subject"]), changes)  # type: ignore[call-overload]
