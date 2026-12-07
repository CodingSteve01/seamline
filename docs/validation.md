# Validation

How well seamline's findings hold up against the code, measured on three production repositories and on a set of
annotated synthetic cases. Measured on 2026-12-07 with seamline at `561d774`. Nothing in this document changes the
tool; the recommendations at the end are proposals.

The three repositories are closed source. Their names, paths and code stay out of this document; the examples
below are rewritten as neutral patterns, and the synthetic cases in [validation/cases/](validation/cases/) reproduce
them.

| | Repository A | Repository B | Repository C |
|---|---|---|---|
| Kind | .NET solution with a Vue front end and a legacy JavaScript front end | Nuxt backend-for-frontend | Android app, Kotlin |
| Source files judged | 15,349 | 566 | 420 |
| Dependencies (edges) | 79,597 | 1,813 | 1,287 |
| Commits read / usable | 4,186 / 3,010 | 163 / 86 (thin) | 424 / 199 (thin) |
| Packs | `vue` | `vue-nuxt` | `android` |
| Findings | 302 | 10 | 27 |

## How the findings were judged

Every finding of repositories B and C, and the top findings per detector of repository A (all god files,
co-changes, cycles and rules; the top 15 plus a random 8 to 10 plus the legacy ones of clones and hubs), were opened
in the code and given one verdict:

- **relevant**: a real architecture problem a reviewer would want reported;
- **debatable**: the measured relation exists, but it is expected or by design (a DI registry that is a hub, an
  entity that is large because its table is, an interface changing with its implementation, legacy scheduled to go);
- **false**: the relation does not exist or the match is not the anti-pattern (misresolved edge, a status literal
  used only for styling).

Strict precision counts only relevant findings; lenient precision counts relevant and debatable ones, i.e. every
finding that is not wrong. For signals, lenient precision answers "is the number true", strict precision answers
"is it worth a look".

## Precision per detector

| Detector | Kind | Judged | Relevant | Debatable | False | Strict | Lenient |
|---|---|---|---|---|---|---|---|
| god-file | signal | 18 | 4 | 14 | 0 | 0.22 | 1.00 |
| co-change | signal | 16 | 3 | 10 | 3 | 0.19 | 0.81 |
| clone | signal | 27 | 10 | 17 | 0 | 0.37 | 1.00 |
| cycle | fact | 7 | 2 | 5 | 0 | 0.29 | 1.00 |
| forbidden-dependency | fact | 3 | 3 | 0 | 0 | 1.00 | 1.00 |
| hub | signal | 34 | 4 | 26 | 4 | 0.12 | 0.88 |
| misplaced | signal | 0 | – | – | – | – | – |
| rule `component-fetches-data` | signal | 8 | 7 | 1 | 0 | 0.88 | 1.00 |
| rule `status-compared-in-component` | signal | 17 | 0 | 6 | 11 | 0.00 | 0.35 |
| rule `ui-saves-model` | signal | 12 | 7 | 5 | 0 | 0.58 | 1.00 |
| rule `ui-writes-data` | signal | 4 | 4 | 0 | 0 | 1.00 | 1.00 |
| rule `ui-raw-sql`, `module-scope-state` | fact | 0 | – | – | – | – | – |

Notes:

- **Facts were never wrong.** All 10 facts (7 cycles, 3 forbidden dependencies) rest on imports that exist. But only
  half of them are actionable: the three largest cycles span 6 to 9 modules and 82 to 869 imports, and their
  suggested cut does not break them (below).
- **The hub sample understates the noise.** In repository A, 62 of 155 hubs (40 %) are small static error classes
  that all declare a nested class of the same name; their fan-in and fan-out come from a resolution error (below).
  The random sample hit four of them. Counted over the population, at most 0.6 of the hubs are even true numbers.
- **misplaced** reported nothing in any of the three repositories, so its precision is unknown. Its conditions
  (links in both directions, own module at most 20 %, at least 8 links) did not hold for any file.
- `ui-raw-sql` and `module-scope-state` had no match in today's code. A text search confirms there are none to
  find, so they are covered by the synthetic cases only.

## Recall

Recall needs the cases a detector should have found. For the statistical signals there is no such ground truth;
for the rules and the forbidden dependencies the code was searched for what they missed.

| Rule | Found | Missed | Recall | What was missed |
|---|---|---|---|---|
| `component-fetches-data` (A) | 8 | 11 | 0.42 | components calling a repository class or an API client directly |
| `component-fetches-data` (B) | 0 | 1 | 0.00 | a component calling the project's own wrapper around `useFetch` |
| `status-compared-in-component` (A, B) | 0 relevant | 5 | – | `[...].includes(x.status)`, `x.Status` (PascalCase from a C# API), business literals on fields named otherwise |
| `ui-writes-data` (C) | 4 | 3 | 0.57 | write methods named `cache…`, `record…`, `create…` |
| forbidden dependency, screen -> database helper (C) | 3 files | 6 files | 0.33 | screens and adapters reaching the helper through a global object, without importing it |

All 8 raw `fetch` calls in components of repository A were found: the rule is complete for the names it knows and
blind to everything else.

## Synthetic cases

[validation/cases.json](validation/cases.json) labels 60 cases in five small repositories under
[validation/cases/](validation/cases/), each modelled on a judged finding or a found miss. Run them with:

```bash
uv run python scripts/validate_cases.py          # table and every case
uv run python scripts/validate_cases.py --json
```

Result at `561d774` (`dup`: extra findings for one case):

| Detector | TP | FP | FN | TN | dup | Precision | Recall |
|---|---|---|---|---|---|---|---|
| clone | 2 | 0 | 0 | 2 | 0 | 1.00 | 1.00 |
| cycle | 3 | 0 | 0 | 1 | 0 | 1.00 | 1.00 |
| forbidden-dependency | 4 | 0 | 1 | 2 | 0 | 1.00 | 0.80 |
| hub | 0 | 10 | 0 | 0 | 0 | 0.00 | – |
| rule `component-fetches-data` | 5 | 1 | 2 | 2 | 1 | 0.83 | 0.71 |
| rule `module-scope-state` | 1 | 0 | 1 | 2 | 0 | 1.00 | 0.50 |
| rule `status-compared-in-component` | 4 | 3 | 3 | 0 | 1 | 0.57 | 0.57 |
| rule `ui-raw-sql` | 2 | 0 | 0 | 1 | 2 | 1.00 | 1.00 |
| rule `ui-saves-model` | 1 | 1 | 0 | 1 | 0 | 0.50 | 1.00 |
| rule `ui-writes-data` | 2 | 1 | 2 | 0 | 0 | 0.67 | 0.50 |

The cases are chosen to show the boundaries, not to be representative: precision and recall here say which
patterns work, the real-repository numbers above say how often they occur. The hub cases are all negatives that
seamline reports today; they turn green once the nested-name resolution is fixed.

## Examples

Right:

- **God file.** A 1,800-line JavaScript module that builds the screen of one entity, changed 66 times in two
  years, assembles about twenty independent card groups, each with its own data and actions. Factor 0.95.
- **Cycle.** Business domains of repository A: a command handler of one domain uses a repository interface of
  another, and the way back runs through three more domains. Five domains, 38 imports, and the cut is one
  interface. Actionable.
- **Cycle.** Repository B: a constants module imports an error helper, and the HTTP client that the helper's module
  belongs to imports the constants. Two files, easy to fix.
- **Clone.** The same file-upload extension class, 190 shared fingerprints, in two projects of one solution.
  Small helpers copied verbatim into a project that already references the project holding the original. Two
  password-change handlers that each implement the password policy.
- **Forbidden dependency** and **`ui-writes-data`.** Dialogs of the Android app import the database helper or call
  `db.insertEvent(...)` directly.
- **`component-fetches-data`.** Seven components of repository A post with raw `fetch` to endpoints for which a
  generated API client exists.

Wrong or not worth a look:

- **Hub through a name collision.** A team generates a static error class per area, each with a nested
  `public static class Codes { public const string NotFound = …; }`. Fourteen of them share one namespace. A use of
  `Codes.NotFound` in one file resolves to every file that declares `Codes` in a visible namespace, so each error
  class gets fan-in and fan-out of 14 to 26, while five files really use it. Reproduced in
  `cases/csharp-nested`.
- **`status-compared-in-component` on UI state.** A sort comparator `(a, b) => (a.status === 'running' ? 0 : 1) - …`
  (reported twice on one line), an opacity `event.status === 'pending' ? 0.5 : 1`, and the result union of a
  confirmation dialog `if (outcome.status === 'cancelled') return`. 11 of 17 findings were like these; none of the
  17 was a business rule.
- **Co-change from cross-cutting tickets.** Register and forgot-password pages, change-password and two-factor
  settings: paired by 7 to 9 small commits (6 to 26 files each) of tickets that polished every view, not by one
  concept split in two.
- **Cycle cut that is no cut.** In a 6-module cycle the evidence names a 1-import edge from a job manager to a
  logger as the cheapest cut; three other back edges keep the component together. Reproduced in
  `cases/structure` (`alpha -> beta` is suggested, `gamma <-> delta` remains).
- **Cut against the rules.** When a forbidden import closes a cycle (`shared -> feature` and `feature -> shared`),
  the cheapest cut names the allowed direction, not the forbidden one.
- **Duplicate matches.** `helper.writableDatabase.execSQL(...)` matches `$X.writableDatabase` and
  `$X.execSQL($$$)`: two findings, two baseline entries, for one call. `useAsyncData('k', () => $fetch(...))`
  likewise.

## Before and after a refactoring

**A domain moved into another (repository A).** One commit folded a pricing domain into the domain that uses it:
410 files renamed, project files rewired. Expected: one module fewer, no other change. Measured: modules 89 -> 88,
edges +14, cycles 4 -> 4 (the moved domain was in none), hubs and god files unchanged. But the three clone findings
inside the moved code disappeared at the old paths and reappeared at the new ones with the same or lower factor:
against a baseline, a pure move reports three new signals.

**A year of an app (repository C).** seamline ran on every 8th first-parent commit over twelve months (38 points).
Facts stayed constant (one cycle, three forbidden dependencies) with one change in 37 steps. The commit that deleted
234 unreachable API entity classes removed exactly the two hubs whose fan-in came from them. The commit that moved
validation rules out of a dialog into a plain class changed nothing; seamline has no detector for business logic in
a screen that does not write. Signals moved on 10 of 37 steps, all with code changes; a god file at factor 0.83
crossed the 0.8 line when three other screens were edited, because factors are ranks within the repository.

## Runtime and memory

Apple silicon laptop, `/usr/bin/time -l`, separate cache per repository. Full report: all detectors, `--json`.
Hook: `uvx` with the pinned commit as in the README, `--claude-hook` on one edited component, without a baseline.

| | Repository A | Repository B | Repository C |
|---|---|---|---|
| Full report, cold cache | 52.7 s, 803 MB | 1.0 s, 76 MB | 1.3 s, 148 MB |
| Full report, warm cache | 5.0 s, 613 MB | 0.3–0.5 s, 54 MB | 0.3 s, 45 MB |
| Hook, nothing cached (uv and seamline) | 21.4 s | 3.4 s | 3.3 s |
| Hook, uv cached, seamline cache cold | 15.1 s | 1.4 s | 1.3 s |
| Hook, warm | 1.7–1.9 s, ~340 MB | 0.27–0.43 s | 0.26–0.28 s |

The README's "about 40 seconds once, then 1.5 seconds" is close for the hook on repository A (15 to 21 s cold,
1.7 to 1.9 s warm); the full report with the history detectors takes 53 s cold and 5 s warm. The cold hook stays below the 90 s timeout the README suggests.

## Hook output

Without a baseline, an edit anywhere in a module that is part of an old cycle blocks: editing one component of
repository A reported two cycles neither of which the file closes. With a baseline this is filtered, as intended.

In failure mode the message lists the warnings of the edited file under "Rule violations" next to the facts that
block, without saying which is which. Editing that component printed eight status comparisons (signals) above the
cycle (the fact). The model cannot tell what it has to fix.

## Recommendations

Ordered by noise removed per effort. Items 1 to 5 are done in 0.2.0 (see [CHANGELOG.md](../CHANGELOG.md)), except the
second half of 5; the rest is backlog.

### Done in 0.2.0

1. **Resolve nested C# types to their own file first.** A name declared inside another type (`Codes` inside
   `XErrors`) should resolve to the declaring file's own nested type when used there, and otherwise only through
   the outer name (`XErrors.Codes`). This removes 40 % of the hubs in repository A. Until then, hubs and misplaced
   could count verified edges only, as facts already do.
2. **Narrow `status-compared-in-component` or drop it to `hint`.** Precision 0 of 17 on real code. Exclude matches
   inside sort comparators, inside style or class bindings and conditional expressions that only yield styling,
   and discriminated unions typed in the same file. Otherwise make it opt-in.
3. **One finding per call for rules.** Collapse matches of one rule that overlap in the same node (or the same
   line) into one finding: `ui-raw-sql` on `writableDatabase.execSQL`, `component-fetches-data` on
   `useAsyncData(() => $fetch())`, and two comparisons on one line.
4. **Label facts and signals in the hook message.** In failure mode print the facts that block first, under their
   own heading, and the signals after them as context, or leave the signals out of the blocking message.
5. **Pick a cut that cuts.** For a cycle, report the smallest set of module edges whose removal breaks the
   component (a feedback arc set, greedy is enough), not the single lightest edge; prefer edges that a `[[forbid]]`
   rule names. Done in #16. Backlog: say when the component is too large to act on (for example more than 5
   modules or 100 imports) and show its smallest inner cycle instead.

### Backlog: prioritise by benefit

Not implemented. Take an item up when a repository that uses seamline shows the noise it removes; the numbers are
the order measured here, not a plan.

6. **Follow renames in finding identity.** Map paths through the renames seamline already reads, so a moved file
   keeps its clone, god-file and hub identity against a baseline.
7. **Weight co-change pairs by commit size.** Pairs from a 20-file commit count as much as pairs from a 2-file
   commit today; weight each pair by `1/(n-1)` as the partner areas already are, or lower `max_changeset` for pairs
   to about 10. This targets the cross-cutting ticket pairs above.
8. **Hysteresis for rank-based signals.** Report a signal from 0.8 but keep it until it drops below 0.75, or have
   the baseline treat a signal that drops out and comes back as known.
9. **Widen the rules where the misses cluster.** `ref<T>()` and `shallowRef<T>()` in `module-scope-state` (the
   type argument defeats `ref($$$)`); `.includes($X.status)` and PascalCase `Status`; for the Android pack the verbs
   `create`, `cache`, `record` and receivers reached through a global object; configurable wrapper names for
   `component-fetches-data` (`fetch_wrappers = ["useApi"]`).
10. **Hub: require changes.** 63 of 155 hubs in repository A never changed in the window. Ordering by changes
    already pushes them down; a minimum of one or two changes would drop them from the report.

What not to change: the forbidden-dependency and cycle facts (no false finding), the clone detector (no false
finding; its debatable cases are layer mirrors that a project can `ignore`), and `ui-writes-data` (4 of 4).
