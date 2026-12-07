"""Name resolution that build tools already computed: tsconfig path aliases and Nuxt's auto-import maps."""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from seamline.domain.structure import ProjectMaps

NUXT_COMPONENT = re.compile(r"""export const (\w+): typeof import\(["']([^"']+)["']\)""")
NUXT_IMPORT = re.compile(r"""export \{([^}]*)\} from ["'](\.[^"']+)["']""")


def load(repo: str, tsconfigs: Iterable[str], aliases: Mapping[str, str], nuxt_dir: str) -> ProjectMaps:
    resolved: dict[str, str] = {}
    for tsconfig in tsconfigs:
        resolved.update(_tsconfig_aliases(repo, tsconfig))
    resolved.update(aliases)
    if not nuxt_dir:
        return ProjectMaps(aliases=resolved)
    components, auto_imports = _nuxt_auto_imports(repo, nuxt_dir)
    # Nitro (server/) has its own auto-imports; the app's composables and components are not visible there.
    return ProjectMaps(resolved, components, auto_imports, ("server/",))


def _relative(repo: str, base_dir: str, target: str) -> str:
    return posixpath.normpath(posixpath.join(base_dir, target)).removeprefix("./")


def _tsconfig_aliases(repo: str, tsconfig: str) -> dict[str, str]:
    """`"~/*": ["../app/*"]` in .nuxt/tsconfig.app.json becomes `~/` -> `app/`. External targets are dropped."""
    file = Path(repo) / tsconfig
    if not file.exists():
        return {}
    options = json.loads(file.read_text(encoding="utf-8")).get("compilerOptions", {})
    base = posixpath.join(posixpath.dirname(tsconfig), options.get("baseUrl", "."))
    result = {}
    for pattern, targets in options.get("paths", {}).items():
        if not targets or "node_modules" in targets[0] or not pattern.endswith("/*") or not targets[0].endswith("/*"):
            continue
        target = _relative(repo, base, targets[0][:-1])
        if not target.startswith(".."):
            result[pattern[:-1]] = target.rstrip("/") + "/"
    return result


def _nuxt_auto_imports(repo: str, nuxt_dir: str) -> tuple[dict[str, str], dict[str, str]]:
    components_map: dict[str, str] = {}
    names: dict[str, str] = {}
    components = Path(repo) / nuxt_dir / "components.d.ts"
    if components.exists():
        for name, target in NUXT_COMPONENT.findall(components.read_text(encoding="utf-8")):
            if "node_modules" not in target and not name.startswith("Lazy"):
                components_map[name] = _relative(repo, nuxt_dir, target)
    imports = Path(repo) / nuxt_dir / "imports.d.ts"
    if imports.exists():
        for exported, target in NUXT_IMPORT.findall(imports.read_text(encoding="utf-8")):
            path = _relative(repo, nuxt_dir, target)
            if "node_modules" in path or path.startswith(".."):
                continue
            for name in exported.split(","):
                names[name.split(" as ")[-1].strip()] = path  # resolved to a file in domain.structure
    return components_map, names
