"""Where caches live: outside the repository, so seamline never writes into the code it reads."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def cache_dir(repo: str) -> Path:
    root = Path(os.environ.get("SEAMLINE_CACHE") or Path.home() / ".cache" / "seamline")
    real = Path(repo).resolve()
    key = hashlib.sha256(str(real).encode()).hexdigest()[:12]
    return root / f"{real.name}-{key}"


def write_lines(path: Path, rows: Iterable[Any]) -> None:
    """Atomic: a crash leaves the old cache, never half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    temporary.replace(path)


def read_lines(path: Path) -> list[Any]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]
