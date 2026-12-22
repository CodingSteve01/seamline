"""The release a version bump on main makes: its tag and its notes from CHANGELOG.md.

A release is a pull request that sets the version in pyproject.toml and src/seamline/__init__.py and adds its section
to CHANGELOG.md (`## 0.3.0 (2026-12-22)`). After the merge, .github/workflows/release.yml tags that commit `v0.3.0`
and publishes this section as the GitHub release. Projects that pin seamline follow these tags, not every commit.

    python3 scripts/release_notes.py --tag    # v0.3.0, after checking that all three agree
    python3 scripts/release_notes.py          # the notes of the current version

Exit 1 if the versions disagree or the changelog has no section for the version: a release is never half-made.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseError(Exception):
    pass


def project_version(pyproject: str) -> str:
    return str(tomllib.loads(pyproject)["project"]["version"])


def package_version(init: str) -> str:
    match = re.search(r'^__version__ = "([^"]+)"$', init, re.MULTILINE)
    if not match:
        raise ReleaseError("src/seamline/__init__.py has no __version__")
    return match.group(1)


def section(changelog: str, version: str) -> str:
    """The text under `## <version>` (a date in parentheses may follow) up to the next `## ` heading."""
    heading = re.compile(rf"^## {re.escape(version)}(?: \(.*\))?$", re.MULTILINE)
    match = heading.search(changelog)
    if not match:
        raise ReleaseError(f"CHANGELOG.md has no section '## {version}'")
    rest = changelog[match.end() :]
    following = re.search(r"^## ", rest, re.MULTILINE)
    body = rest[: following.start()] if following else rest
    if not body.strip():
        raise ReleaseError(f"the section '## {version}' in CHANGELOG.md is empty")
    return body.strip() + "\n"


def release(pyproject: str, init: str, changelog: str) -> tuple[str, str]:
    """The tag and the notes; raises if the three files do not describe the same version."""
    version = project_version(pyproject)
    in_package = package_version(init)
    if in_package != version:
        raise ReleaseError(f"pyproject.toml says {version}, src/seamline/__init__.py says {in_package}")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ReleaseError(f"version {version} is not X.Y.Z")
    return f"v{version}", section(changelog, version)


def main(argv: list[str]) -> int:
    try:
        tag, notes = release(
            (ROOT / "pyproject.toml").read_text(encoding="utf-8"),
            (ROOT / "src" / "seamline" / "__init__.py").read_text(encoding="utf-8"),
            (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
        )
    except ReleaseError as error:
        print(f"release: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(f"{tag}\n" if "--tag" in argv else notes)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
