"""What a source file declares and refers to, read from its text. Regular expressions over comment-free code: exact
for import statements and declarations, deliberately conservative everywhere else."""

from __future__ import annotations

import re
from dataclasses import dataclass

from seamline.domain.tokens import strip_comments

TS_IMPORT = re.compile(
    r"""(?:^|[;\s])(?:import|export)\s+(?:type\s+)?(?:[\w*{}\s,$]+\s+from\s+)?["']([^"'\n]+)["']"""
    r"""|\b(?:import|require)\(\s*["']([^"'\n]+)["']\s*\)""",
    re.M,
)
VUE_SCRIPT = re.compile(r"<script\b[^>]*>(.*?)</script>", re.S)
VUE_TEMPLATE = re.compile(r"<template\b[^>]*>(.*)</template>", re.S)
TAG = re.compile(r"<([A-Za-z][\w.-]*)")
KOTLIN_PACKAGE = re.compile(r"^\s*package\s+([\w.]+)", re.M)
KOTLIN_IMPORT = re.compile(r"^\s*import\s+(\w+(?:\.\w+)*(?:\.\*)?)(?:\s+as\s+\w+)?", re.M)
KOTLIN_DECLARATION = re.compile(
    r"^(?:(?:public|internal|private|data|sealed|abstract|open|enum|annotation|inline|value|fun)\s+)*"
    r"(?:class|interface|object|typealias|fun)\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?(\w+)",
    re.M,
)
CS_NAMESPACE = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)
CS_USING = re.compile(r"^\s*(global\s+)?using\s+(?!static\b)(?!\w+\s*=)([\w.]+)\s*;", re.M)
CS_ALIAS = re.compile(r"^\s*(?:global\s+)?using\s+\w+\s*=\s*([\w.]+)\s*;", re.M)
CS_QUALIFIED = re.compile(r"(?<![\w.])([A-Z]\w*(?:\.[A-Za-z_]\w*)+)\b")  # Orders.Domain.Order; starts upper case
CS_HEADER = re.compile(r"^\s*(?:global\s+)?(?:using|namespace)\b[^\n]*", re.M)
CS_DECLARATION = re.compile(r"\b(?:class|interface|record|struct|enum)\s+(?:class\s+|struct\s+)?([A-Z]\w*)")
CS_TYPED = tuple(  # a PascalCase name where only a type can stand; `Name.Member` is left out on purpose
    re.compile(pattern)
    for pattern in (
        r"\bnew\s+([A-Z]\w*)",
        r"\b(?:typeof\s*\(|is\s+|as\s+)\s*([A-Z]\w*)",
        r"[<,]\s*([A-Z]\w*)\s*(?=[<>,\[?])",  # generic argument
        r"\(\s*([A-Z]\w*)\s*\)\s*(?=[\w(@])",  # cast
        r"\[\s*([A-Z]\w*)\s*(?=[\](,])",  # attribute
        r"\b([A-Z]\w*)\s*(?:<[^;{}()]*>)?\s*\??\s*(?:\[\s*\])?\s+@?[A-Za-z_]\w*\s*(?=[;,=){])",  # declaration
    )
)
CS_BLOCK = re.compile(r"[{};]")
CS_BASES = re.compile(r"\b(?:class|interface|record|struct)\s+\w+(?:<[^{;]*?>)?(?:\([^)]*\))?\s*:\s*([^{;]+)")
PY_TRIPLE = re.compile(r'"""(?:\\.|[^\\])*?"""|\'\'\'(?:\\.|[^\\])*?\'\'\'', re.S)
PY_IMPORT = re.compile(
    r"^[ \t]*import[ \t]+([\w.]+(?:[ \t]+as[ \t]+\w+)?(?:[ \t]*,[ \t]*[\w.]+(?:[ \t]+as[ \t]+\w+)?)*)", re.M
)
PY_FROM = re.compile(r"^[ \t]*from[ \t]+(\.*[\w.]*)[ \t]+import[ \t]+(\([^)]*\)|[^\n]*)", re.M)
IDENTIFIER = re.compile(r"\b[A-Za-z_]\w{2,}\b")
STRING = re.compile(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'")


@dataclass(frozen=True)
class Symbols:
    namespace: str = ""  # C# namespace or Kotlin package
    declares: tuple[str, ...] = ()  # top-level names this file defines (C#: not nested types)
    imports: tuple[str, ...] = ()  # TS specifiers, Kotlin FQNs, C# namespaces
    global_imports: tuple[str, ...] = ()  # C# `global using`
    qualified: tuple[str, ...] = ()  # C# dotted names (fully qualified uses, alias targets); resolved if one is a type
    idents: frozenset[str] = frozenset()  # identifiers the code uses (and component tags in Vue templates)
    types: frozenset[str] = frozenset()  # C#: names used where only a type can stand (verifies a name match)


def extract(path: str, text: str) -> Symbols:
    if path.endswith(".vue"):
        return _vue(text)
    if path.endswith((".ts", ".tsx", ".js", ".mjs", ".jsx")):
        return _typescript(text)
    if path.endswith((".kt", ".kts")):
        return _kotlin(text)
    if path.endswith(".cs"):
        return _csharp(text)
    if path.endswith(".py"):
        return _python(text)
    return Symbols()


def pascal(tag: str) -> str:
    """`active-filter-card` and `ActiveFilterCard` both become `ActiveFilterCard`."""
    return "".join(part[:1].upper() + part[1:] for part in re.split(r"[-.]", tag) if part)


def _code_identifiers(code: str) -> frozenset[str]:
    return frozenset(IDENTIFIER.findall(STRING.sub(" ", code)))


def _typescript(text: str) -> Symbols:
    code = strip_comments(text)
    imports = tuple(dict.fromkeys(a or b for a, b in TS_IMPORT.findall(code)))
    return Symbols(imports=imports, idents=_code_identifiers(code))


def _vue(text: str) -> Symbols:
    scripts = " ".join(VUE_SCRIPT.findall(text))
    script = _typescript(scripts)
    template = VUE_TEMPLATE.search(text)
    tags = frozenset(pascal(t) for t in TAG.findall(template.group(1))) if template else frozenset()
    template_idents = _code_identifiers(template.group(1)) if template else frozenset()
    return Symbols(imports=script.imports, idents=script.idents | tags | template_idents)


def _kotlin(text: str) -> Symbols:
    code = strip_comments(text)
    package = KOTLIN_PACKAGE.search(code)
    return Symbols(
        namespace=package.group(1) if package else "",
        declares=tuple(dict.fromkeys(KOTLIN_DECLARATION.findall(code))),
        imports=tuple(KOTLIN_IMPORT.findall(code)),
        idents=_code_identifiers(code),
    )


def _python(text: str) -> Symbols:
    """`import a.b` stays `a.b`; `from a.b import c` becomes `a.b:c` (c may be a submodule or a member of a.b).
    Docstrings go first, so an example import inside one is no import."""
    code = strip_comments(PY_TRIPLE.sub(" ", text))
    found: list[tuple[int, list[str]]] = []
    for match in PY_IMPORT.finditer(code):
        found.append((match.start(), [part.split()[0] for part in match.group(1).split(",")]))
    for match in PY_FROM.finditer(code):
        names = match.group(2).split("#")[0].strip("() \t\n").replace("\n", " ")
        imported = [part.split()[0] for part in names.split(",") if part.strip() and part.split()[0] != "*"]
        found.append((match.start(), [f"{match.group(1)}:{name}" for name in imported] or [match.group(1)]))
    imports = [name for _, names in sorted(found) for name in names]
    return Symbols(imports=tuple(dict.fromkeys(imports)), idents=_code_identifiers(code))


def _csharp(text: str) -> Symbols:
    code = strip_comments(text)
    namespace = CS_NAMESPACE.search(code)
    usings = CS_USING.findall(code)
    return Symbols(
        namespace=namespace.group(1) if namespace else "",
        declares=_csharp_top_level_types(STRING.sub(" ", code)),
        imports=tuple(name for is_global, name in usings if not is_global),
        global_imports=tuple(name for is_global, name in usings if is_global),
        qualified=tuple(
            sorted(set(CS_ALIAS.findall(code)) | set(CS_QUALIFIED.findall(STRING.sub(" ", CS_HEADER.sub(" ", code)))))
        ),
        idents=_code_identifiers(code),
        types=_csharp_types(STRING.sub(" ", code)),
    )


def _csharp_top_level_types(code: str) -> tuple[str, ...]:
    """Types declared directly in a namespace. A nested type (`Codes` inside `OrderErrors`) is reached through its
    outer type, so registering it in the namespace would link every file that declares a `Codes` of its own."""
    names: list[str] = []
    inside: list[bool] = []  # per open brace: does it open a type body?
    start = 0
    for mark in CS_BLOCK.finditer(code):
        declaration = CS_DECLARATION.search(code, start, mark.start())
        if declaration and not any(inside):
            names.append(declaration.group(1))
        if mark.group() == "{":
            inside.append(declaration is not None)
        elif mark.group() == "}" and inside:
            inside.pop()
        start = mark.end()
    return tuple(dict.fromkeys(names))


def _csharp_types(code: str) -> frozenset[str]:
    names = {name for pattern in CS_TYPED for name in pattern.findall(code)}
    for bases in CS_BASES.findall(code):
        names.update(re.findall(r"(?:^|,)\s*([A-Z]\w*)", bases))
    return frozenset(names)
