"""A static method that takes a service as a parameter: the collaborator is a dependency in disguise."""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Mapping
from dataclasses import dataclass

from seamline.domain.model import Finding, kind_of
from seamline.domain.outline import Outline, Param

NAME = "static-collaborator"
PRINCIPLE = "A collaborator passed to a static helper hides a dependency: inject it into an instance (DIP)"
GENERIC = re.compile(r"<.*>")


@dataclass(frozen=True)
class StaticCollaboratorRule:
    severity: str = "signal"
    types: tuple[str, ...] = ("I*Service", "I*Repository", "I*Calculator", "I*Provider")  # globs on the simple name
    exclude: tuple[str, ...] = ("IServiceProvider", "IFormatProvider")


def detect(outlines: Mapping[str, Outline], rule: StaticCollaboratorRule) -> list[Finding]:
    """One finding per static method; the first collaborator it takes is the evidence. The receiver of an
    extension method is left alone: it is what the method extends, not what it uses."""
    findings = []
    statics = (
        (path, declared, member)
        for path in sorted(outlines)
        for declared in outlines[path].types
        for member in declared.members
        if member.kind == "method" and "static" in member.modifiers
    )
    for path, declared, member in statics:
        taken = next((p for p in member.params if not p.receiver and _collaborator(p, rule)), None)
        if taken is not None:
            evidence = {"method": f"{declared.name}.{member.name}", "parameter": f"{taken.type} {taken.name}"}
            findings.append(Finding(
                NAME, (path,), 1.0, PRINCIPLE, evidence, kind_of(rule.severity), line=member.line,
                identity=f"{declared.name}.{member.name}", counted=True,
            ))  # fmt: skip
    return findings


def _collaborator(param: Param, rule: StaticCollaboratorRule) -> bool:
    simple = GENERIC.sub("", param.type).rstrip("?").rsplit(".", 1)[-1]
    if any(fnmatch.fnmatchcase(simple, glob) for glob in rule.exclude):
        return False
    return any(fnmatch.fnmatchcase(simple, glob) for glob in rule.types)
