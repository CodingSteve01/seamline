# Configuration

`seamline.toml` in the repository root; every key is optional, flags win over the file.

```toml
since = "2 years ago"     # history window, any date git understands
top = 15                  # findings per smell
detectors = ["god-file", "co-change", "clone", "cycle", "forbidden-dependency", "hub", "misplaced", "rules",
             "duplicate", "sibling-override", "sibling-classes", "static-collaborator"]
area_depth = 0            # directory levels that form an area for co-change (0 = a file's own directory)
max_changeset = 40        # larger commits (squash-merged pull requests) count as changes, not for pairs
bulk_changeset = 400      # larger still: mechanical (formatting, mass renames), skipped
min_similarity = 0.5      # Jaccard similarity from which two files are clones
ignore = ["src/generated/*"]          # left out entirely
legacy = ["legacy/*", "wwwroot/js/*"] # judged, reported apart

# structure
modules = ["app/features/*", "app/*", "server/*"]  # first matching pattern wins; otherwise module_depth
# modules = ['re:^Shop\.Domain\.[A-Za-z]+', "Shop.*"]  # re: joins Shop.Domain.Orders and .Orders.Application
module_depth = 2
tsconfig = [".nuxt/tsconfig.json"]   # path aliases
aliases = { "@/" = "src/" }          # extra aliases
nuxt_dir = ".nuxt"                   # Nuxt auto-imports

[[forbid]]
from = "app/*"
to = "server/*"
reason = "The client must not import server code."

# rules
packs = ["vue-nuxt"]
rules_dir = ".seamline/rules"

# cross-file rules; every table is optional, severity "fact" blocks, "signal" (the default) informs
[duplicate]
enabled = true
severity = "signal"
min_lines = 15            # lines of the block in both files
similarity = 0.8          # share of equal tokens; below 1 an edited copy still counts
scope = "module"          # "directory", "module" (as `modules` above) or "repo": where a copy counts
identifiers = "exact"     # "any": renamed variables and methods still match
literals = "any"          # "exact": other strings and numbers make a different block

[sibling-override]
severity = "signal"
min_tokens = 15           # shorter overrides (return a constant) are allowed to repeat

[sibling-classes]
severity = "signal"
min_share = 0.7           # share of both classes' code that is equal
min_tokens = 50
min_members = 2

[static-collaborator]
severity = "signal"
types = ["I*Service", "I*Repository", "I*Calculator", "I*Provider"]  # simple type names, globs
exclude = ["IServiceProvider", "IFormatProvider"]
```

Tests (`test/`, `*.spec.ts`, `*Tests.cs`, `androidTest/`, `cypress/`, …), generated code (`*.g.cs`, `*.d.ts`,
`Migrations/`, …) and dependencies (`node_modules/`, `bin/`, `obj/`, …) are never judged.

