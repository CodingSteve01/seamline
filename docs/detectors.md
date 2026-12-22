# What seamline finds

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

How every number is computed, and why: [docs/method.md](method.md).
How findings are judged, the annotated synthetic cases and what the checks taught:
[docs/validation.md](validation.md).

