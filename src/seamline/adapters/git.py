"""Reading a repository through the git command line."""

from __future__ import annotations

import subprocess
from pathlib import Path

from seamline.domain.model import RawCommit

LOG_FORMAT = "@%H%x1f%ct%x1f%s"


class GitError(RuntimeError):
    pass


def git(repo: str, *args: str, stdin: str | None = None) -> str:
    # Fixed argument list, no shell: the arguments come from this module, never from a string a user typed.
    command = ["git", "-C", repo, *args]
    result = subprocess.run(command, input=stdin, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def toplevel(path: str) -> str:
    """The work tree a file belongs to, from its nearest existing directory (a new file may sit in a new one)."""
    directory = Path(path).parent
    while not directory.is_dir() and directory != directory.parent:
        directory = directory.parent
    return git(str(directory), "rev-parse", "--show-toplevel").strip()


def head(repo: str) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def is_ancestor(repo: str, older: str, newer: str) -> bool:
    command = ["git", "-C", repo, "merge-base", "--is-ancestor", older, newer]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0  # noqa: S603


def cutoff(repo: str, since: str) -> int:
    """`since` in any form git understands ("2 years ago", "2025-01-01") as unix time, via git's own date parser."""
    answer = git(repo, "rev-parse", f"--since={since}").strip()
    return int(answer.split("=", 1)[1]) if answer.startswith("--max-age=") else 0


def log(repo: str, revisions: str) -> list[RawCommit]:
    """Commits without merges, newest first, with numstat and rename detection."""
    output = git(repo, "-c", "diff.renameLimit=2000", "log", "--no-merges", "--numstat", "-M", f"--format={LOG_FORMAT}",
                 revisions)  # fmt: skip
    return parse_log(output)


def parse_log(output: str) -> list[RawCommit]:
    commits: list[RawCommit] = []
    header: tuple[str, int, str] | None = None
    changes: list[tuple[str, int]] = []
    for line in output.splitlines():
        if line.startswith("@") and line.count("\x1f") >= 2:
            if header:
                commits.append(RawCommit(*header, tuple(changes)))
            sha, time, subject = line[1:].split("\x1f", 2)
            header, changes = (sha, int(time), subject), []
            continue
        parts = line.split("\t")
        if len(parts) == 3 and header:
            added, deleted, path = parts
            changes.append((path, (int(added) if added.isdigit() else 0) + (int(deleted) if deleted.isdigit() else 0)))
    if header:
        commits.append(RawCommit(*header, tuple(changes)))
    return commits


def tracked_blobs(repo: str) -> dict[str, str]:
    """Tracked path -> blob id at the index. The blob id changes exactly when the content does: a perfect cache key."""
    blobs = {}
    for line in git(repo, "ls-files", "-s", "-z").split("\0"):
        if "\t" in line:
            meta, path = line.split("\t", 1)
            blobs[path] = meta.split()[1]
    return blobs


def worktree_blobs(repo: str) -> dict[str, str]:
    """Path -> blob id of the content on disk: tracked files, with unstaged edits hashed again, and untracked files
    that are not ignored. Hooks run before anything is staged, so the working tree is what counts."""
    blobs = tracked_blobs(repo)
    edited = git(repo, "diff", "--name-only", "-z", "--diff-filter=d", "--ignore-submodules=all").split("\0")
    untracked = git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
    missing = git(repo, "ls-files", "--deleted", "-z").split("\0")
    for path in missing:
        blobs.pop(path, None)
    paths = [p for p in dict.fromkeys(edited + untracked) if p]
    if paths:
        hashed = git(repo, "hash-object", "--stdin-paths", stdin="\n".join(paths)).split()
        blobs.update(zip(paths, hashed, strict=True))
    return blobs


def changed_files(repo: str, since: str | None, staged: bool) -> set[str]:
    """Files a change touches: staged ones, or everything that differs from the merge base with `since`
    (committed, staged, unstaged and untracked). NUL-separated, so names with spaces survive."""
    if staged:
        return _names(git(repo, "diff", "--cached", "--name-only", "-z", "--diff-filter=d"))
    base = git(repo, "merge-base", since or "HEAD", "HEAD").strip()
    names = _names(git(repo, "diff", "--name-only", "-z", "--diff-filter=d", base))
    return names | _names(git(repo, "ls-files", "--others", "--exclude-standard", "-z"))


def _names(output: str) -> set[str]:
    return {name for name in output.split("\0") if name}
