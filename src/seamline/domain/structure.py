"""The dependency graph between files, resolved exactly where the language allows it.

- TypeScript, JavaScript, Vue: import specifiers, relative or through configured aliases, resolved against the
  tracked files with the usual extension and index rules; Nuxt auto-imports through the name -> file maps Nuxt
  generates itself (`.nuxt/components.d.ts`, `.nuxt/imports.d.ts`).
- Kotlin: explicit imports by fully qualified name, and names used from the file's own package.
- Python: `import` and `from … import`, absolute and relative. A module's name is its path below the first
  directory without `__init__.py`, so `src/shop/orders/model.py` is `shop.orders.model` and a script in a plain
  folder is a top-level module. A name two files claim resolves to nothing.
- C#: type names used that are declared in a namespace the file can see (its own and enclosing namespaces, its
  usings, global usings).

Every edge knows whether it is verified. Imports, Nuxt's maps, Kotlin names (camelCase properties make a PascalCase
name a type, object or composable), C# qualified names and aliases are. A C# name is verified where it stands in a
type position (declaration, `new`, generic argument, cast, base list, attribute) and declared in exactly one visible
namespace; seen only as `Name.Member` it may be a property of that name, and declared in two namespaces it needs the
compiler's lookup rules, so the edge is inferred. Facts need verified edges.

External packages are never edges. Only production files take part.
"""

from __future__ import annotations

import fnmatch
import posixpath
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace

from seamline.domain.symbols import Symbols

TS_EXTENSIONS = ("", ".ts", ".tsx", ".js", ".mjs", ".jsx", ".vue", "/index.ts", "/index.js", "/index.vue")


@dataclass
class Graph:
    edges: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))  # file -> files it depends on
    inferred: set[tuple[str, str]] = field(default_factory=set)  # edges that rest on a name match only

    def add(self, source: str, target: str, *, verified: bool = True) -> None:
        if source == target:
            return
        known = target in self.edges[source]
        self.edges[source].add(target)
        if verified:
            self.inferred.discard((source, target))
        elif not known:
            self.inferred.add((source, target))

    def verified(self, source: str, target: str) -> bool:
        return (source, target) not in self.inferred

    def incoming(self) -> dict[str, set[str]]:
        result: dict[str, set[str]] = defaultdict(set)
        for source, targets in self.edges.items():
            for target in targets:
                result[target].add(source)
        return result

    def edge_count(self) -> int:
        return sum(len(t) for t in self.edges.values())


@dataclass(frozen=True)
class CsProject:
    """A .csproj, as far as name resolution needs it: its `<Using>` items and the project directories it references."""

    usings: tuple[str, ...]
    references: tuple[str, ...]


@dataclass(frozen=True)
class ProjectMaps:
    """Name resolution a build tool already computed: aliases (prefix -> repository path) and Nuxt auto-imports."""

    aliases: Mapping[str, str] = field(default_factory=dict)
    components: Mapping[str, str] = field(default_factory=dict)  # tag name -> file; visible in .vue files only
    auto_imports: Mapping[str, str] = field(default_factory=dict)  # global name -> file
    auto_import_excludes: tuple[str, ...] = ()  # path prefixes that do not see auto_imports (e.g. Nuxt's server/)
    csharp_projects: Mapping[str, CsProject] = field(default_factory=dict)  # project directory -> project


def build(symbols: Mapping[str, Symbols], maps: ProjectMaps) -> Graph:
    graph = Graph()
    files = set(symbols)
    maps = replace(
        maps,
        components=_existing_targets(maps.components, files),
        auto_imports=_existing_targets(maps.auto_imports, files),
    )
    _typescript_edges(graph, symbols, files, maps)
    _kotlin_edges(graph, symbols)
    _csharp_edges(graph, symbols, maps.csharp_projects)
    _python_edges(graph, symbols)
    return graph


# ------------------------------------------------------------------------------------------------------ TypeScript


def resolve_specifier(source: str, specifier: str, files: set[str], aliases: Mapping[str, str]) -> str | None:
    if specifier.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(source), specifier))
    else:
        prefix = max((p for p in aliases if specifier.startswith(p)), key=len, default=None)
        if prefix is None:
            return None  # a package
        base = posixpath.normpath(aliases[prefix] + specifier[len(prefix) :])
    for extension in TS_EXTENSIONS:
        if base + extension in files:
            return base + extension
    stem = base.rsplit(".", 1)[0]
    for extension in (".ts", ".tsx"):  # `import "./x.js"` written for ESM, file is x.ts
        if stem + extension in files:
            return stem + extension
    return None


def _existing_targets(names: Mapping[str, str], files: set[str]) -> dict[str, str]:
    resolved = {
        name: next((base + e for e in TS_EXTENSIONS if base + e in files), None) for name, base in names.items()
    }
    return {name: target for name, target in resolved.items() if target}


def _typescript_edges(graph: Graph, symbols: Mapping[str, Symbols], files: set[str], maps: ProjectMaps) -> None:
    script = (".ts", ".tsx", ".js", ".mjs", ".jsx", ".vue")
    for source, s in symbols.items():
        if not source.endswith(script):
            continue
        for specifier in s.imports:
            target = resolve_specifier(source, specifier, files, maps.aliases)
            if target:
                graph.add(source, target)
        if source.endswith(".vue"):
            for name in s.idents & maps.components.keys():
                graph.add(source, maps.components[name])
        if not source.startswith(maps.auto_import_excludes):
            for name in s.idents & maps.auto_imports.keys():
                graph.add(source, maps.auto_imports[name])


# ---------------------------------------------------------------------------------------------------------- Kotlin


def _kotlin_edges(graph: Graph, symbols: Mapping[str, Symbols]) -> None:
    kotlin = {p: s for p, s in symbols.items() if p.endswith((".kt", ".kts"))}
    by_fqn: dict[str, set[str]] = defaultdict(set)
    by_package: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for path, s in kotlin.items():
        for name in s.declares:
            by_fqn[f"{s.namespace}.{name}" if s.namespace else name].add(path)
            by_package[s.namespace][name].add(path)
    for source, s in kotlin.items():
        targets: set[str] = set()
        for imported in s.imports:
            if imported.endswith(".*"):
                targets |= _used(s.idents, by_package.get(imported[:-2], {}))
            else:
                targets |= by_fqn.get(imported, set())
        targets |= _used(s.idents, by_package.get(s.namespace, {}))
        for target in targets:
            graph.add(source, target)


def _used(idents: frozenset[str], declared: Mapping[str, set[str]]) -> set[str]:
    """Files that declare a name this file uses."""
    return {target for name in idents & declared.keys() for target in declared[name]}


# ---------------------------------------------------------------------------------------------------------- Python


def _python_edges(graph: Graph, symbols: Mapping[str, Symbols]) -> None:
    files = [p for p in symbols if p.endswith(".py")]
    modules = _python_modules(files)
    unique = {name: paths.pop() for name, paths in modules.items() if len(paths) == 1}
    names = {path: name for name, path in unique.items()}
    for source in files:
        own = names.get(source)
        package = own if own is not None and source.endswith("/__init__.py") else (own or "").rpartition(".")[0]
        for imported in symbols[source].imports:
            target = _python_target(imported, package, unique)
            if target:
                graph.add(source, target)


def _python_modules(files: Iterable[str]) -> dict[str, set[str]]:
    """Module name -> files. A file's name starts below the nearest directory without `__init__.py`."""
    packages = {posixpath.dirname(p) for p in files if p.endswith("/__init__.py") or p == "__init__.py"}
    modules: dict[str, set[str]] = defaultdict(set)
    for path in files:
        directory, stem = posixpath.split(path[: -len(".py")])
        parts = [] if stem == "__init__" else [stem]
        while directory in packages and directory:
            directory, package = posixpath.split(directory)
            parts.insert(0, package)
        if parts:
            modules[".".join(parts)].add(path)
    return modules


def _python_target(imported: str, package: str, modules: Mapping[str, str]) -> str | None:
    """`a.b` or `a.b:c` (from a.b import c), relative with leading dots, to the file it names: the submodule c if
    there is one, else a.b."""
    base, _, member = imported.partition(":")
    dots = len(base) - len(base.lstrip("."))
    if dots:
        anchor = package.split(".") if package else []
        if dots - 1 > len(anchor):
            return None
        anchor = anchor[: len(anchor) - (dots - 1)]
        base = ".".join([*anchor, *filter(None, base[dots:].split("."))])
    if member and f"{base}.{member}" in modules:
        return modules[f"{base}.{member}"]
    return modules.get(base)


# -------------------------------------------------------------------------------------------------------------- C#


def _csharp_edges(graph: Graph, symbols: Mapping[str, Symbols], projects: Mapping[str, CsProject]) -> None:
    """A type name resolves in the namespaces a file sees: its own and enclosing ones, its usings and the global
    usings of its project. Fully qualified names and using aliases resolve directly. Without project files all global
    usings count everywhere; with them, an edge the project references forbid is dropped, as the compiler would."""
    csharp = {p: s for p, s in symbols.items() if p.endswith(".cs")}
    project = {path: _project_of(path, projects) for path in csharp}
    types: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))  # namespace -> name -> files
    global_usings: dict[str, set[str]] = defaultdict(set)  # project ("" without project files) -> namespaces
    for directory, csproj in projects.items():
        global_usings[directory].update(csproj.usings)
    for path, s in csharp.items():
        global_usings[project[path]].update(s.global_imports)
        for name in s.declares:
            types[s.namespace][name].add(path)
    allowed = {directory: _references(directory, projects) for directory in projects}
    for source, s in csharp.items():
        for target, verified in _csharp_targets(s, types, global_usings[project[source]]).items():
            if project[source] not in allowed or project[target] in allowed[project[source]]:
                graph.add(source, target, verified=verified)


Types = Mapping[str, Mapping[str, set[str]]]  # namespace -> name -> declaring files


def _csharp_targets(s: Symbols, types: Types, global_usings: Iterable[str]) -> dict[str, bool]:
    """Files a C# file uses -> whether the use is verified: qualified, or the name stands in a type position and is
    declared in exactly one visible namespace. Two namespaces with the same name need the compiler's lookup rules,
    so both edges are inferred; several files in one namespace are one partial type."""
    targets: dict[str, bool] = {}
    idents = s.idents | {f"{name}Attribute" for name in s.idents}  # [Required] is RequiredAttribute
    typed = s.types | {f"{name}Attribute" for name in s.types}
    found: dict[str, list[set[str]]] = defaultdict(list)  # name -> declaring files, one set per namespace
    for namespace in _visible(s, global_usings):
        declared = types.get(namespace, {})
        for name in idents & declared.keys():
            found[name].append(declared[name])
    for name, places in found.items():
        verified = name in typed and len(places) == 1
        targets.update({t: targets.get(t, False) or verified for files in places for t in files})
    for name in s.qualified:
        namespace, _, short = name.rpartition(".")
        targets.update(dict.fromkeys(types.get(namespace, {}).get(short, set()), True))
    return targets


def _project_of(path: str, projects: Mapping[str, CsProject]) -> str:
    """The innermost project directory that contains the file, "" when there is none."""
    directory = posixpath.dirname(path)
    while directory:
        if directory in projects:
            return directory
        directory = posixpath.dirname(directory)
    return ""


def _references(directory: str, projects: Mapping[str, CsProject]) -> set[str]:
    """The project itself, what it references, and so on: what its code can see at compile time ("" too)."""
    seen = {directory, ""}
    stack = [directory]
    while stack:
        for reference in projects.get(stack.pop(), CsProject((), ())).references:
            if reference not in seen:
                seen.add(reference)
                stack.append(reference)
    return seen


def _visible(s: Symbols, global_usings: Iterable[str]) -> set[str]:
    parts = s.namespace.split(".") if s.namespace else []
    enclosing = {".".join(parts[:i]) for i in range(1, len(parts) + 1)}
    return enclosing | set(s.imports) | set(global_usings)


# ---------------------------------------------------------------------------------------------------------- modules


def module_of(path: str, patterns: tuple[str, ...], depth: int) -> str:
    """The module of the first pattern that matches at all (patterns are in priority order); otherwise the first
    `depth` directories.

    A glob pattern names the shortest directory prefix it matches. A `re:` pattern names the text its regular
    expression matches at the start of the path, so it can join directories: `re:^Shop\\.Domain\\.[A-Za-z]+`
    makes `Shop.Domain.Orders` and `Shop.Domain.Orders.Application` one module.
    """
    directories = path.split("/")[:-1]
    prefixes = ["/".join(directories[:length]) for length in range(1, len(directories) + 1)]
    for pattern in patterns:
        if pattern.startswith("re:"):
            found = re.match(pattern[3:], path)
            match = found.group(0) if found else None
        else:
            match = next((p for p in prefixes if fnmatch.fnmatchcase(p, pattern)), None)
        if match:
            return match
    return "/".join(directories[:depth]) or "."


def module_edges(graph: Graph, module: Mapping[str, str]) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """(module A, module B) -> the file edges behind it, for every A != B."""
    result: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for source, targets in graph.edges.items():
        for target in targets:
            a, b = module[source], module[target]
            if a != b:
                result[(a, b)].append((source, target))
    return result


def strongly_connected(nodes: Iterable[str], edges: Mapping[str, Iterable[str]]) -> list[list[str]]:
    """Tarjan's algorithm, iterative (deep graphs must not hit the recursion limit). Components of size > 1."""
    state = _Tarjan(edges)
    for start in sorted(nodes):
        if start not in state.index:
            state.visit(start)
    return sorted(state.components, key=lambda c: (-len(c), c[0]))


class _Tarjan:
    def __init__(self, edges: Mapping[str, Iterable[str]]) -> None:
        self.edges = edges
        self.index: dict[str, int] = {}
        self.low: dict[str, int] = {}
        self.stack: list[str] = []
        self.on_stack: set[str] = set()
        self.components: list[list[str]] = []

    def _enter(self, node: str) -> tuple[str, Iterator[str]]:
        self.index[node] = self.low[node] = len(self.index)
        self.stack.append(node)
        self.on_stack.add(node)
        return node, iter(sorted(self.edges.get(node, ())))

    def visit(self, start: str) -> None:
        work = [self._enter(start)]
        while work:
            node, children = work[-1]
            child = next(children, None)
            if child is None:
                work.pop()
                if work:
                    parent = work[-1][0]
                    self.low[parent] = min(self.low[parent], self.low[node])
                self._close(node)
            elif child not in self.index:
                work.append(self._enter(child))
            elif child in self.on_stack:
                self.low[node] = min(self.low[node], self.index[child])

    def _close(self, node: str) -> None:
        if self.low[node] != self.index[node]:
            return
        component = []
        while True:
            member = self.stack.pop()
            self.on_stack.discard(member)
            component.append(member)
            if member == node:
                break
        if len(component) > 1:
            self.components.append(sorted(component))
