"""Move every seamline pin in a repository to the commit of the newest release tag.

A pin names a commit and, on the same line, the release it belongs to:

    uvx --from "seamline[rules] @ git+https://github.com/CodingSteve01/seamline@<40-hex commit>" ...  # v0.2.0
    uses: CodingSteve01/seamline/.github/actions/bump-pin@<40-hex commit> # v0.2.0

Every pin whose release is older than the newest tag moves to that tag's commit, in every file git tracks. A pin
without the `# vX.Y.Z` comment, or with a short commit, stays as it is. A pin on a commit between two releases waits
for the next release: its version is not older, so it is never moved back to the tag of its own version.

    python3 scripts/bump_pin.py              # rewrite the files, print the new tag (nothing if all are current)
    python3 scripts/bump_pin.py --check      # change nothing, exit 1 if a pin is behind

In GitHub Actions the tag and its commit also go to $GITHUB_OUTPUT as `tag=` and `commit=`, empty when nothing moved
(.github/actions/bump-pin/action.yml).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

REMOTE = "https://github.com/CodingSteve01/seamline"
PIN = re.compile(
    r"(?P<head>CodingSteve01/seamline(?:/[\w./-]+)?@)(?P<sha>[0-9a-f]{40})(?P<middle>[^#\n]*#\s*)"
    r"v(?P<version>\d+\.\d+\.\d+)(?![\w.])"
)
TAG = re.compile(r"^(?P<sha>[0-9a-f]{40})\trefs/tags/v(?P<version>\d+\.\d+\.\d+)(?P<peeled>\^\{\})?$")

Version = tuple[int, int, int]


class Release:
    def __init__(self, version: Version, sha: str) -> None:
        self.version = version
        self.sha = sha

    @property
    def tag(self) -> str:
        return "v" + ".".join(map(str, self.version))


def parse_version(text: str) -> Version:
    major, minor, patch = (int(part) for part in text.split("."))
    return major, minor, patch


def newest_release(ls_remote: str) -> Release | None:
    """The newest vX.Y.Z tag of `git ls-remote --tags`; an annotated tag counts with the commit it points to."""
    commits: dict[Version, str] = {}
    for line in ls_remote.splitlines():
        match = TAG.match(line.strip())
        if not match:
            continue
        version = parse_version(match["version"])
        if match["peeled"] or version not in commits:
            commits[version] = match["sha"]
    if not commits:
        return None
    version = max(commits)
    return Release(version, commits[version])


def bump(text: str, release: Release) -> str:
    """The text with every pin older than the release moved to it."""

    def move(match: re.Match[str]) -> str:
        if parse_version(match["version"]) >= release.version:
            return match[0]
        return f"{match['head']}{release.sha}{match['middle']}{release.tag}"

    return PIN.sub(move, text)


def tracked_files(root: Path) -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True, text=True).stdout
    return [root / name for name in out.split("\0") if name]


def bump_files(files: list[Path], release: Release, *, write: bool) -> list[Path]:
    changed = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if "CodingSteve01/seamline" not in text:
            continue
        moved = bump(text, release)
        if moved == text:
            continue
        changed.append(path)
        if write:
            path.write_text(moved, encoding="utf-8")
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="change nothing, exit 1 if a pin is behind")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository to update (default: here)")
    parser.add_argument("--remote", default=REMOTE, help="where the release tags live")
    args = parser.parse_args(argv)

    tags = subprocess.run(["git", "ls-remote", "--tags", args.remote], check=True, capture_output=True, text=True)
    release = newest_release(tags.stdout)
    if release is None:
        print(f"no vX.Y.Z tag at {args.remote}", file=sys.stderr)
        return 1
    changed = bump_files(tracked_files(args.root), release, write=not args.check)
    for path in changed:
        print(f"{path.relative_to(args.root)}: {release.tag}", file=sys.stderr)
    if changed:
        print(release.tag)
    output = os.environ.get("GITHUB_OUTPUT")
    if output and not args.check:
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"tag={release.tag if changed else ''}\ncommit={release.sha if changed else ''}\n")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
