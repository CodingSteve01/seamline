# seamline

**Find where your components are cut wrong.** seamline reads a repository's git history and source code and reports
the places where the cut between components is too coarse, too fine, or copied: with a factor, the numbers behind
it, and a statistic you can check.

```
$ seamline --repo ../shop
Many reasons to change in one file (too coarse)
  0.94  src/orders/OrdersPage.vue
        1420 lines, 41 changes, changes with ~38.2 areas, 17 tickets

Separate files that never change independently (too fine, moved is not separated)
  0.84  6 files in src/components/inputs/  (up to 12x changed together, 97% similar code)
        date/DateInput.vue
        mail/MailInput.vue
        …

Copied code (one piece of knowledge, several owners)
  0.91  2 files in ./  (140 shared fingerprints, 1x changed together)
        Billing/Money.cs
        Shop/Money.cs
```

- **Language independent.** C#, TypeScript, Vue, Kotlin, Java, Python, Go, Rust: history is language agnostic, the
  clone detector works on tokens, and the structure pillar reads TypeScript, Vue, Nuxt, Kotlin, C# and Python.
- **Deterministic.** The same commit gives the same findings. No model, no sampling, no network.
- **Relative to your repository.** Factors are percentile ranks and confidence bounds within the repository, so there
  are no magic thresholds to tune per code base.
- **Fast on large repositories.** The parsed history and the token fingerprints are cached outside the repository;
  only new commits and changed files are read again. A repository with tens of thousands of commits and files takes
  about 40 seconds once, then 1.5 seconds.
- **Ratchet.** With a baseline, only findings a change introduces or worsens are reported, so it can gate a pull
  request in a code base that is far from clean.
- **No dependencies.** Python 3.11+ and git; ast-grep only for the rule packs.

## Install and run

```bash
uv tool install 'seamline[rules] @ git+https://github.com/CodingSteve01/seamline'   # [rules] brings ast-grep
seamline --repo path/to/repo
seamline --repo path/to/repo --json > findings.json
```

## The smells

Three pillars, independent of each other. Where two agree, the finding says so; that is the strongest evidence.

**History**: where change hurts.

| Smell | Signal | Statistic |
|---|---|---|
| **God file**: many reasons to change in one file | size, effective number of areas the file changes with, number of changes | geometric mean of the three percentile ranks; from 0.8 |
| **Co-change**: separate files that never change independently | how often each file changes only together with the other | Wilson lower bound (95 %) in both directions; from 0.5 |
| **Clone**: copied code | shared token fingerprints; literals normalised, a renamed identifier only breaks the shingles around it | Jaccard similarity of winnowed fingerprints; from 0.5 |

**Structure**: the exact dependency graph. TypeScript and Vue imports with tsconfig paths and Nuxt auto-imports
(read from `.nuxt/components.d.ts` and `imports.d.ts`), Kotlin imports and packages, C# types in visible namespaces, Python imports.

| Smell | Signal | Statistic |
|---|---|---|
| **Cycle**: modules that depend on each other | strongly connected modules | Tarjan; reports a cut that breaks every cycle (forbidden imports first, then fewest) |
| **Forbidden dependency**: your own layer rules | an edge matching a `[[forbid]]` rule | exact |
| **Hub**: a file everything depends on and that depends on everything | fan-in and fan-out | geometric mean of percentile ranks; from 0.95, at least 8 links; ordered by changes |
| **Misplaced**: a file that lives in one module but works for another | links in both directions with another module | Wilson lower bound of the share; from 0.5, own module at most 20 % |

**Rules**: [ast-grep](https://ast-grep.github.io) packs for anti-patterns that cut components wrong, matched in
Vue `<script>` blocks too, with original line numbers. `pip install 'seamline[rules]'` brings ast-grep along.

| Pack | Rules |
|---|---|
| `vue-nuxt` | state at module scope of a composable (error); component fetches data itself; business rule (status compare) in a component; the `vue` anti-patterns below; client sends an object back with a new status; absolute URL past the BFF; BFF route decides a status, role or rounding; write call retried (warnings) |
| `vue` | component fetches data itself; business rule in a component; composable returning more than 15 things; five boolean props or a `mode`/`variant` prop; event named after the click; watcher that only stores derived state; schema validation in a component; loading flag reset outside `finally` (warnings) |
| `csharp` | money as `double`/`float`; domain class with a public settable `List`/`ICollection` (warnings) |
| `android` | screen (Fragment, Activity, Dialog, Adapter) runs raw SQL (error); writes through a repository, DAO or API, or saves a model itself (warnings) |

Own rules: any ast-grep rule directory via `rules_dir`.

**Cross-file rules**: what a review finds by comparing declarations and code across files. C# today; the language
reader is one module per language (`domain/languages/`), so TypeScript, Vue and Kotlin can follow.

| Rule | Finds | Hint |
|---|---|---|
| **Duplicate** (`duplicate`) | equal or near-equal code blocks in two files, also edited copies | one owner for the rule (DRY) |
| **Sibling override** (`sibling-override`) | the same override body in two or more subclasses of one base | move it into the base class |
| **Sibling classes** (`sibling-classes`) | two subclasses of one base whose members are mostly the same code | an intermediate base class or a shared component |
| **Static collaborator** (`static-collaborator`) | a static method that takes a service, repository, calculator or provider | where callers repeat it, an instance with the service injected (DIP) |

All four are signals by default and count per file against a baseline: a second finding in a file the baseline
already holds is new.

How every number is computed, and why: [docs/method.md](docs/method.md).
How findings are judged, the annotated synthetic cases and what the checks taught:
[docs/validation.md](docs/validation.md).

## Configuration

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

## In CI, a git hook or an agent hook

```bash
seamline --baseline .seamline/baseline.json --update-baseline   # once: accept today's findings
seamline --baseline .seamline/baseline.json                     # exit 1 on a new or worse fact
seamline --baseline .seamline/baseline.json --fail-on any       # strict: new signals fail too
seamline --changed-since origin/main --format sarif > seamline.sarif   # pull request annotations
seamline --staged --fail-on rule                                # pre-commit (lefthook, husky)
seamline --files src/a.vue src/b.ts --fail-on rule              # editor hook after an edit
```

The scope flags keep the analysis repository-wide (statistics need the whole picture) and report only findings that
touch the given files. A finding's identity is its detector, files and, for rules, the matched code; never line
numbers, so moving code around does not create new ones. A factor that rises by 0.05 or more counts as worse, and
so does a cycle that got harder to break (a new dependency between its modules or a costlier cut), and a signal that
became a fact. Exit 0 passed, 1 failed, 2 refused, 3 incomplete: a check that could not run is never a pass
([docs/method.md](docs/method.md#passed-failed-incomplete)).
`--fail-on rule`, the default with a baseline, fails only on facts: rules of severity error, and cycles and forbidden
dependencies on verified edges (a C# name seen only as `Name.Member` could be a property, so an edge resting on it
makes a signal). Statistics and rules of
severity warning are signals: reported, never blocking. Why, and where the analysis stops: [docs/method.md](docs/method.md#facts-and-signals).

lefthook:

```yaml
pre-commit:
  commands:
    seamline:
      run: seamline --staged --fail-on rule
```

GitHub Actions: upload `seamline.sarif` with `github/codeql-action/upload-sarif`.

### Claude Code

`--claude-hook` reads the PostToolUse input on stdin and judges the file Claude just wrote with the deterministic
detectors (rules, cycles, forbidden dependencies, the cross-file rules). It finds the repository from the edited file and uses
`.seamline/baseline.json` in it when present. A new fact goes to stderr with exit 2: Claude Code shows it to the model, which fixes the code or explains why not. Signals of the same file
follow under their own heading, marked as not blocking. For a cycle
it names the edited file's own imports that close it. A new signal (rule of severity warning) is passed on as
`additionalContext`, without blocking: the model judges whether it applies. With a baseline only
new findings count, so old debt does not nag on every edit. If seamline fails or the file is not code, the hook
stays silent: it never blocks work for its own sake. About 1.5 seconds on a large repository.

`.claude/settings.json`, with the version pinned to the commit of a release tag: `uvx` fetches it on the first edit
(a few seconds) and runs it from its cache afterwards, offline too. Colleagues need [uv](https://docs.astral.sh/uv/)
only. The command uses no shell variables, so it runs in bash and in PowerShell, which Claude Code uses on Windows
without Git Bash. The comment at its end names the release of that commit; both shells ignore it.
An update is a change of the pinned commit, together with the baseline it wrote.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "uvx --quiet --from \"seamline[rules] @ git+https://github.com/CodingSteve01/seamline@<commit of v0.2.0>\" python -m seamline --claude-hook # v0.2.0",
            "timeout": 90
          }
        ]
      }
    ]
  }
}
```

`python -m seamline` instead of the `seamline` command: on Windows `uvx` would start a small `seamline.exe` launcher
from its cache, and Smart App Control, Defender or AppLocker often refuse unsigned executables there. Python itself
is the only program that has to start. The rule packs also need `ast-grep.exe`: an ast-grep
that IT allowed is named by `SEAMLINE_AST_GREP`. If none can start, the hook goes on with cycles and forbidden
dependencies and tells the model that the rules were not checked; a gate run is incomplete (exit 3). Never bypass the
security policy: [docs/windows.md](docs/windows.md).

Every release is a tag `vX.Y.Z` with its notes ([releases](https://github.com/CodingSteve01/seamline/releases)).
A small action keeps the pin current: one pull request per release that moves every pin in the repository (Claude
Code settings, workflows, `scripts/*.sh`, lefthook) to the commit of the new tag. The pin needs the `# vX.Y.Z` comment
on its line; a commit between two releases waits for the next one. No app or account is needed, only
`.github/workflows/seamline-pin.yml`:

```yaml
name: seamline pin
on:
  schedule:
    - cron: "17 5 * * 1"
  workflow_dispatch:
permissions:
  contents: read
jobs:
  bump:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      contents: write
      pull-requests: write
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: CodingSteve01/seamline/.github/actions/bump-pin@<commit> # vX.Y.Z
```

The action pins itself the same way and moves along. The repository has to allow it once: Settings, Actions,
General, "Allow GitHub Actions to create and approve pull requests". GitHub starts no workflows for a pull request
that the default token opened; push to the branch, or pass a GitHub App or fine-grained token as `token`, to run the
gate on it.

The gate of that pull request shows what the new version finds; accept it by writing the baseline again on the same
branch. Accept today's findings once, with the same detectors:

```bash
seamline --detectors rules,cycle,forbidden-dependency --baseline .seamline/baseline.json --update-baseline
```

## Development

```bash
uv sync
bash scripts/quality-gate.sh   # format, lint, types, layer contracts, size, dead code, tests with coverage
```

Architecture and rules: [CLAUDE.md](CLAUDE.md) and [docs/](docs/).

A release is a pull request `chore: release X.Y.Z` that sets the version in `pyproject.toml` and
`src/seamline/__init__.py` and turns `## Unreleased` in [CHANGELOG.md](CHANGELOG.md) into `## X.Y.Z (date)`. After
the merge, `.github/workflows/release.yml` tags the commit `vX.Y.Z` and publishes the section as the release
(`scripts/release_notes.py` refuses versions that disagree).

## License

MIT
