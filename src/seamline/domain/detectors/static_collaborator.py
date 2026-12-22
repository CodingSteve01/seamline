"""A static method that takes a service as a parameter: every caller has to fetch and pass the collaborator."""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Mapping
from dataclasses import dataclass

from seamline.domain.model import Finding, kind_of
from seamline.domain.outline import Member, Outline, Param

NAME = "static-collaborator"
PRINCIPLE = (
    "A static helper that takes a service makes every caller fetch and pass it. Method injection is legitimate;"
    " where callers repeat that, an instance with the service injected keeps it in one place (DIP)"
)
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
                identity=f"{declared.name}.{_signature(member)}", counted=True,
            ))  # fmt: skip
    return findings


def _signature(member: Member) -> str:
    """Overloads are different methods: two of them taking a collaborator are two findings."""
    return f"{member.name}({','.join(p.type for p in member.params)})"


def _collaborator(param: Param, rule: StaticCollaboratorRule) -> bool:
    simple = GENERIC.sub("", param.type).rstrip("?").rsplit(".", 1)[-1]
    if any(fnmatch.fnmatchcase(simple, glob) for glob in rule.exclude):
        return False
    return any(fnmatch.fnmatchcase(simple, glob) for glob in rule.types)
