"""What a run is configured with. Defaults live here; the config file and flags only override them."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from seamline.domain.detectors.duplicates import DuplicateRule
from seamline.domain.detectors.forbidden import Forbid
from seamline.domain.detectors.sibling_classes import SiblingClassesRule
from seamline.domain.detectors.sibling_overrides import SiblingOverrideRule
from seamline.domain.detectors.static_collaborator import StaticCollaboratorRule

ALL_DETECTORS = (
    "god-file", "co-change", "clone", "cycle", "forbidden-dependency", "hub", "misplaced", "rules",
    "duplicate", "sibling-override", "sibling-classes", "static-collaborator",
)  # fmt: skip


@dataclass(frozen=True)
class Settings:
    # history
    since: str = "2 years ago"
    area_depth: int = 0  # directory levels that form an area; 0 = the file's own directory
    max_changeset: int = 40  # commits with more code files are large change sets: changes, but no pairs
    bulk_changeset: int = 400  # commits with more code files are mechanical (formatting, renames) and skipped
    # what is judged
    ignore: tuple[str, ...] = ()  # globs that are left out entirely (generated code)
    legacy: tuple[str, ...] = ()  # globs that are ranked with everything else but reported apart
    detectors: tuple[str, ...] = ALL_DETECTORS
    # clones
    min_similarity: float = 0.5  # Jaccard similarity of token fingerprints from which two files are clones
    # structure
    modules: tuple[str, ...] = ()  # globs of module directories, e.g. "src/features/*"
    module_depth: int = 2  # module of a file no glob matches: its first N directories
    aliases: Mapping[str, str] = field(default_factory=dict)  # import prefix -> repository path, e.g. "@/" -> "src/"
    tsconfig: tuple[str, ...] = ()  # tsconfig files whose compilerOptions.paths become aliases
    nuxt_dir: str = ""  # e.g. ".nuxt": read components.d.ts and imports.d.ts for auto-imports
    forbid: tuple[Forbid, ...] = ()
    # cross-file rules: [duplicate], [sibling-override], [sibling-classes], [static-collaborator] in seamline.toml
    duplicate: DuplicateRule = field(default_factory=DuplicateRule)
    sibling_override: SiblingOverrideRule = field(default_factory=SiblingOverrideRule)
    sibling_classes: SiblingClassesRule = field(default_factory=SiblingClassesRule)
    static_collaborator: StaticCollaboratorRule = field(default_factory=StaticCollaboratorRule)
    # syntax rules
    packs: tuple[str, ...] = ()  # built-in ast-grep rule packs
    rules_dir: str = ""  # a directory of your own ast-grep rules
    # output
    top: int = 15


FIELDS = frozenset(Settings.__dataclass_fields__)
