"""The baseline file: fingerprint -> factor of every finding accepted so far. Committed to the repository."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from seamline.domain.baseline import Accepted


def read(path: str) -> dict[str, Accepted]:
    """Version 1 stored a factor per fingerprint, version 2 a [factor, weight] pair; both are read."""
    file = Path(path)
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    return {str(k): _accepted(v) for k, v in data.get("findings", {}).items()}


def _accepted(value: object) -> Accepted:
    if isinstance(value, list):
        return (float(value[0]), int(value[1]))
    return float(str(value))


def write(path: str, snapshot: Mapping[str, Accepted]) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    rows = {k: list(v) if isinstance(v, tuple) else v for k, v in snapshot.items()}
    file.write_text(json.dumps({"version": 2, "findings": rows}, indent=1) + "\n", encoding="utf-8")
