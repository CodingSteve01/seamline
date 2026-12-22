"""The baseline file: fingerprint -> what was accepted of every finding so far. Committed to the repository."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from seamline.domain.baseline import Accepted
from seamline.domain.model import Kind

VERSION = 4


def read(path: str) -> dict[str, Accepted]:
    """Version 1 stored a factor per fingerprint, version 2 [factor, weight] or [factor, weight, [part keys]],
    version 3 adds the kind after the weight where it is known: [factor, weight, kind, [part keys]]. Version 4 keeps
    that row; a cycle's parts are its module dependencies and its weight the imports its cut removes. Older rows are
    marked stale: a cycle they accepted is unjudged (see domain.baseline.unjudged) until the file is written again."""
    file = Path(path)
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    accepted = {str(k): _accepted(v) for k, v in data.get("findings", {}).items()}
    if data.get("version", 1) < VERSION:
        accepted = {k: replace(v, parts=None, stale=True) for k, v in accepted.items()}
    return accepted


def _accepted(value: object) -> Accepted:
    if not isinstance(value, list):
        return Accepted(float(str(value)))
    factor, weight, rest = float(value[0]), int(value[1]), value[2:]
    kind = Kind(rest.pop(0)) if rest and isinstance(rest[0], str) else None
    parts = frozenset(map(str, rest[0])) if rest else None
    return Accepted(factor, weight, parts, kind)


def read_counts(path: str) -> dict[str, int]:
    """Counted findings per detector and files (domain.baseline.counts); a file without them accepted none."""
    file = Path(path)
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    return {str(k): int(v) for k, v in data.get("groups", {}).items()}


def write(path: str, snapshot: Mapping[str, Accepted], counts: Mapping[str, int] | None = None) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {"version": VERSION, "findings": {k: _row(v) for k, v in snapshot.items()}}
    if counts:
        data["groups"] = dict(counts)
    file.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def _row(accepted: Accepted) -> list[object]:
    row: list[object] = [accepted.factor, accepted.weight or 0, *([str(accepted.kind)] if accepted.kind else [])]
    return [*row, sorted(accepted.parts)] if accepted.parts is not None else row
