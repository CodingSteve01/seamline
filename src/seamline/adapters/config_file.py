"""seamline.toml in the repository root: the per-repository settings."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import fields, replace
from pathlib import Path
from typing import Any

from seamline.domain.detectors.duplicates import SCOPES
from seamline.domain.detectors.forbidden import Forbid
from seamline.domain.model import SEVERITIES
from seamline.domain.settings import ALL_DETECTORS, FIELDS, Settings

FILE_NAME = "seamline.toml"


# A table in seamline.toml per cross-file rule: its detector name, and the Settings field that holds it.
RULE_TABLES = {
    "duplicate": "duplicate",
    "sibling-override": "sibling_override",
    "sibling-classes": "sibling_classes",
    "static-collaborator": "static_collaborator",
}
CHOICES = {"severity": SEVERITIES, "scope": SCOPES, "identifiers": ("exact", "any"), "literals": ("exact", "any")}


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
    known = (FIELDS - set(RULE_TABLES.values())) | set(RULE_TABLES)
    unknown = set(values) - known
    if unknown:
        raise ConfigError(f"{path}: unknown keys {sorted(unknown)}; known are {sorted(known)}")
    tables = {table: values.pop(table) for table in RULE_TABLES if table in values}
    values.update({k: v for k, v in overrides.items() if v is not None})
    for key in ("ignore", "legacy", "detectors", "modules", "tsconfig", "packs"):
        if key in values:
            values[key] = tuple(values[key])
    if "forbid" in values:
        values["forbid"] = tuple(_forbid(path, rule) for rule in values["forbid"])
    unknown_detectors = set(values.get("detectors", ())) - set(ALL_DETECTORS)
    if unknown_detectors:
        raise ConfigError(f"{path}: unknown detectors {sorted(unknown_detectors)}; known are {list(ALL_DETECTORS)}")
    settings = replace(Settings(), **values)
    off = set()
    for table, body in tables.items():
        rule, enabled = _rule(path, table, getattr(settings, RULE_TABLES[table]), body)
        settings = replace(settings, **{RULE_TABLES[table]: rule})
        off |= set() if enabled else {table}
    return replace(settings, detectors=tuple(d for d in settings.detectors if d not in off))


def _rule(path: Path, table: str, default: Any, body: Mapping[str, Any]) -> tuple[Any, bool]:
    """A rule's dataclass with the table's values, and whether it is enabled. Any: one of the four rule types."""
    names = {f.name for f in fields(default)}
    unknown = set(body) - names - {"enabled"}
    if unknown:
        raise ConfigError(f"{path}: [{table}] has unknown keys {sorted(unknown)}; known are {sorted(names)}")
    for key, allowed in CHOICES.items():
        if key in body and body[key] not in allowed:
            raise ConfigError(f"{path}: [{table}] {key} must be one of {list(allowed)}, not {body[key]!r}")
    values = {k: tuple(v) if isinstance(v, list) else v for k, v in body.items() if k != "enabled"}
    return replace(default, **values), bool(body.get("enabled", True))


def _forbid(path: Path, rule: Mapping[str, str]) -> Forbid:
    try:
        return Forbid(rule["from"], rule["to"], rule.get("reason", f"{rule['from']} must not depend on {rule['to']}"))
    except (KeyError, TypeError) as error:
        raise ConfigError(f"{path}: every [[forbid]] needs 'from' and 'to' globs") from error
