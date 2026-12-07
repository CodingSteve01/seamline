"""The baseline file: fingerprint -> what was accepted of every finding so far. Committed to the repository."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from seamline.domain.baseline import Accepted
from seamline.domain.model import Kind

VERSION = 3


def read(path: str) -> dict[str, Accepted]:
    """Version 1 stored a factor per fingerprint, version 2 [factor, weight] or [factor, weight, [part keys]],
    version 3 adds the kind after the weight where it is known: [factor, weight, kind, [part keys]]."""
    file = Path(path)
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    return {str(k): _accepted(v) for k, v in data.get("findings", {}).items()}


def _accepted(value: object) -> Accepted:
    if not isinstance(value, list):
        return Accepted(float(str(value)))
    factor, weight, rest = float(value[0]), int(value[1]), value[2:]
    kind = Kind(rest.pop(0)) if rest and isinstance(rest[0], str) else None
    parts = frozenset(map(str, rest[0])) if rest else None
    return Accepted(factor, weight, parts, kind)


def write(path: str, snapshot: Mapping[str, Accepted]) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    rows = {k: _row(v) for k, v in snapshot.items()}
    file.write_text(json.dumps({"version": VERSION, "findings": rows}, indent=1) + "\n", encoding="utf-8")


def _row(accepted: Accepted) -> list[object]:
    row: list[object] = [accepted.factor, accepted.weight or 0, *([str(accepted.kind)] if accepted.kind else [])]
    return [*row, sorted(accepted.parts)] if accepted.parts is not None else row
