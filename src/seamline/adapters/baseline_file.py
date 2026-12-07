"""The baseline file: fingerprint -> factor of every finding accepted so far. Committed to the repository."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path


def read(path: str) -> dict[str, float]:
    file = Path(path)
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    return {str(k): float(v) for k, v in data.get("findings", {}).items()}


def write(path: str, snapshot: Mapping[str, float]) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"version": 1, "findings": dict(snapshot)}, indent=1) + "\n", encoding="utf-8")
