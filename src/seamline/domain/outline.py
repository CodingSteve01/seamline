"""The declared types of a file and their members, the same for every language a reader exists for.

The cross-file rules (identical overrides, near-identical siblings, static helpers that take a collaborator) work
on this outline only, so a new language needs a reader in `seamline.domain.languages` and nothing else.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Param:
    type: str  # as written, without modifiers and attributes: "IList<IOrderService>", "IShippingService?"
    name: str
    receiver: bool = False  # the `this` parameter of an extension method


@dataclass(frozen=True)
class Member:
    name: str  # a constructor has its type's name, an indexer "this"
    kind: str  # method, ctor, property, field
    modifiers: frozenset[str]
    params: tuple[Param, ...]
    line: int  # 1-based line of its name
    tokens: int = 0  # tokens of its body; 0 without one (abstract, auto-property, field)
    digest: str = ""  # of its body's tokens as written: equal digests are equal code
    shape: str = ""  # of its body with identifiers and literals made equal: a renamed copy keeps it


@dataclass(frozen=True)
class TypeDecl:
    name: str
    kind: str  # class, struct, interface, record, enum
    bases: tuple[str, ...]  # simple names without generic arguments, in declaration order
    modifiers: frozenset[str]
    line: int
    members: tuple[Member, ...] = ()
    namespace: str = ""  # as declared around it, "" for the global namespace


@dataclass(frozen=True)
class Outline:
    types: tuple[TypeDecl, ...] = ()


NO_OUTLINE = Outline()


def subclasses(outlines: Mapping[str, Outline]) -> dict[str, list[tuple[str, TypeDecl]]]:
    """Classes by the class they derive from, for bases this repository declares as a class: an interface or a
    framework base says nothing about shared code. A base name that classes in two namespaces declare is left out:
    without resolving the name, two subclasses may derive from different classes. Sorted by path, then name, so
    findings are stable."""
    namespaces: dict[str, set[str]] = {}
    for o in outlines.values():
        for t in o.types:
            if t.kind == "class":
                namespaces.setdefault(t.name, set()).add(t.namespace)
    declared = {name for name, spaces in namespaces.items() if len(spaces) == 1}
    groups: dict[str, list[tuple[str, TypeDecl]]] = {}
    for path in sorted(outlines):
        for declared_type in outlines[path].types:
            if declared_type.kind == "class" and declared_type.bases and declared_type.bases[0] in declared:
                groups.setdefault(declared_type.bases[0], []).append((path, declared_type))
    return {base: sorted(group, key=lambda m: (m[0], m[1].name)) for base, group in groups.items() if len(group) > 1}
