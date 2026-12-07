"""seamline.toml in the repository root: the per-repository settings."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from seamline.domain.detectors.forbidden import Forbid
from seamline.domain.settings import ALL_DETECTORS, FIELDS, Settings

FILE_NAME = "seamline.toml"


class ConfigError(ValueError):
    pass


def load(repo: str, explicit: str | None, overrides: Mapping[str, Any]) -> Settings:
    """Defaults, then the config file, then flags (`overrides` with None meaning "not given")."""
    path = Path(explicit) if explicit else Path(repo) / FILE_NAME
    values: dict[str, Any] = {}
    if path.exists():
        with path.open("rb") as handle:
            values = tomllib.load(handle)
    elif explicit:
        raise ConfigError(f"{path}: not found")
    unknown = set(values) - FIELDS
    if unknown:
        raise ConfigError(f"{path}: unknown keys {sorted(unknown)}; known are {sorted(FIELDS)}")
    values.update({k: v for k, v in overrides.items() if v is not None})
    for key in ("ignore", "legacy", "detectors", "modules", "tsconfig", "packs"):
        if key in values:
            values[key] = tuple(values[key])
    if "forbid" in values:
        values["forbid"] = tuple(_forbid(path, rule) for rule in values["forbid"])
    unknown_detectors = set(values.get("detectors", ())) - set(ALL_DETECTORS)
    if unknown_detectors:
        raise ConfigError(f"{path}: unknown detectors {sorted(unknown_detectors)}; known are {list(ALL_DETECTORS)}")
    return replace(Settings(), **values)


def _forbid(path: Path, rule: Mapping[str, str]) -> Forbid:
    try:
        return Forbid(rule["from"], rule["to"], rule.get("reason", f"{rule['from']} must not depend on {rule['to']}"))
    except (KeyError, TypeError) as error:
        raise ConfigError(f"{path}: every [[forbid]] needs 'from' and 'to' globs") from error
