# Method

Every factor is in 0..1 and relative to the repository it was computed on. Every threshold is a constant with a
name in the detector's module, so it can be read, tested and argued about.

## Facts

**History.** `git log --no-merges --numstat -M` over the whole history, renames followed to today's name (a rename
today relabels commits from years ago), then limited to the `since` window. Commits come in three sizes:

- up to `max_changeset` (40) code files: counted fully, for changes and for pairs;
- up to `bulk_changeset` (400): a large change set, typically a squash-merged pull request. Every file in it did
  change, so it counts for revisions, churn, tickets and partner areas (weighted 1/(n-1) per partner, so a large
  commit weighs as much as a small one). Its pairs are left out: in a hundred files every file is "together" with
  every other, which says nothing about cohesion. Measured on a repository with squash merges: 5 % of the commits,
  but 73 % of all file changes; skipping them, as earlier versions did, lost most of the history;
- above that: mechanical (formatting, mass renames) and skipped.

Squash merges make one commit per pull request. For co-change that is the right unit (one reason to change, without
"fix typo" commits); it does mean fewer, larger change sets, which the sizes above account for. Below 300 usable
commits the report says the history is thin.

**Sources.** Every tracked production file in the working tree: its line count, its token fingerprints and its
symbols (namespace or package, declared names, imports, identifiers used).

Both are cached under `~/.cache/seamline/` (override with `SEAMLINE_CACHE`): the history as git wrote it, appended
with only the commits since the cached head (discarded when that head is no longer an ancestor, after a rebase or
force push); the sources keyed by git blob id, so a file is tokenised again exactly when its content changed.

## God file

For every production file with at least 8 changes:

- **lines**: size today,
- **changes**: commits that touched it,
- **reasons**: the perplexity `exp(H)` of the areas it changes with, where each co-changed file contributes
  `1 / (files in the commit - 1)` to its area. 1.0 means the file always changes with the same area; 4.0 means
  four areas, evenly. It is the effective number of reasons to change.

The factor is the geometric mean of the three percentile ranks. A file must be large **and** pulled by many areas
**and** change often; any one of them alone is normal. Reported from 0.8.

## Co-change

For every pair of production files changed together at least 5 times: the Wilson lower bound (one-sided 95 %) of
"A changed together with B, out of all changes of A", and the same for B, both counted over the commits small enough
for pairs. The factor is the smaller of the two:
coupling must hold in both directions, otherwise it is a dependency (a page using a helper), not a split. The
Wilson bound makes 3 of 3 score far below 30 of 30. Reported from 0.5. Pairs that share a file form one finding
(connected components).

Co-change is a **signal**, not a verdict. Files of different layers (controller, handler, repository of one feature)
legitimately change together; the finding asks whether the split carries its own reason to change, it does not say
the files must be merged. The same holds for god files and misplaced files: candidates for a look, never a gate.

Pairs with the same file name and the same line count are **mirrors** (generated or vendored); they are listed
apart with the advice to add them to `ignore`.

## Clone

Each file is tokenised: comments dropped, string and number literals replaced by placeholders, identifiers and
operators kept. Every run of 12 tokens is hashed with a rolling polynomial hash; winnowing (window 8, Schleimer,
Wilkerson and Aiken 2003) keeps the minimum of every window, which guarantees that any shared run of at least
19 tokens produces a shared fingerprint. Fingerprints present in more than 12 files are boilerplate and skipped.

The factor is the Jaccard similarity of two files' fingerprint sets, for files with at least 20 fingerprints and
pairs sharing at least 15. Reported from 0.5. Pairs that share a file form one finding.

## Structure graph

An edge A -> B means A cannot be understood without B. Only exact resolution, no guessing by similar names:

- **TypeScript, JavaScript, Vue**: import specifiers, relative or through aliases (tsconfig `paths`, `aliases`),
  resolved to a tracked file with the usual extensions and `index` files. Nuxt auto-imports come from the maps Nuxt
  itself generated: component names from `components.d.ts` count only in `.vue` files, composable names from
  `imports.d.ts` never under `server/`, which Nitro builds separately.
- **Kotlin**: imports by fully qualified name, wildcard imports, and names of the file's own package.
- **Python**: `import` and `from … import`, absolute and relative (`from ..billing import tax`). A module's name
  is its path below the first directory without `__init__.py`, so `src/shop/orders/model.py` is
  `shop.orders.model` and a script in a plain folder is a top-level module. `from a import b` points to the submodule
  `a.b` if there is one, otherwise to `a`. A name two files claim resolves to nothing; namespace packages without
  `__init__.py` are not resolved.
- **C#**: a type name used in a file points to the files that declare it in a visible namespace: the file's own
  and enclosing namespaces, its usings and the project's global usings.
  Only types declared directly in a namespace count: a nested type (`Codes` inside `OrderErrors`) is reached
  through its outer type, so two files with a nested `Codes` each do not depend on each other.

Every edge records whether it is **verified**. Imports, Nuxt's maps, Kotlin names (properties are camelCase by
convention, so a PascalCase name is a type, an object or a composable), C# fully qualified names and aliases are. A
C# name is verified where it stands in a type position: a declaration (`Order order`), `new`, a generic argument, a
cast, `is`/`as`, `typeof`, a base list or an attribute, and only if exactly one visible namespace declares it. A
C# name seen only as `Name.Member` is **inferred**: in C# properties are PascalCase too, so `Status.Open` may be the
enum or a property called Status. So is a name that two visible namespaces declare (`Order` in `Shop.Orders` and in
`Shop.Legacy`): which one the file means follows the compiler's lookup rules, which seamline does not apply. Several
files in one namespace are one partial type and stay verified. On a solution with
14,000 C# files 17 % of the C# edges are inferred, mostly static calls such as `Error.Validation(…)`.

Files are grouped into modules by the first matching `modules` pattern (its shortest matching prefix), else by the
first `module_depth` directories. A pattern starting with `re:` is a regular expression matched at the start of the
path; the matched text is the module. It joins what directories split: in a solution with one project per layer,
`re:^Shop\.Domain\.[A-Za-z]+` makes the domain, application and infrastructure projects of a domain one module, so a
cycle between domains shows even though the project references themselves are acyclic.

## Cycle

Strongly connected components of the module graph (Tarjan, iterative), factor 1.0. A cycle that holds on verified
edges alone is a **fact**. A cycle that needs an inferred edge is a **signal** and names the module dependencies that
rest on inferred edges only: the compiler may disagree. The evidence names a **cut**: a small set of module
dependencies whose removal leaves the component without any cycle, each with its number of imports and one example.
It is a greedy feedback arc set on the module graph of the component: while Tarjan still finds a cycle, remove the
cheapest dependency inside it, where a dependency that a `[[forbid]]` rule names comes first and fewer imports come
next; then put back every removed dependency whose return closes no cycle. The loop ends only when Tarjan finds no
cycle, so the cut provably breaks the component; it is small, not always the smallest.

## Forbidden dependency

Every file edge whose source matches a `[[forbid]]` `from` glob and whose target matches its `to` glob. Factor 1.0;
a fact on a verified edge, a signal on an inferred one.

## Hub

Fan-in and fan-out of every file, each turned into a percentile rank; the factor is their geometric mean. A file
needs both: many dependents alone is a healthy library, many dependencies alone is a composition root. Reported from
0.95 with at least 8 links each way, ordered by how often the file changed (a hub that changes often ripples most).

## Misplaced

A file whose links (both directions) go mostly to one other module: Wilson lower bound (95 %) of that share at
least 0.5, own module at most 20 % of its links, at least 8 links, and links in both directions to that module (a
file only used by a layer above is in the right place).

## Rules

ast-grep rule packs, run over the production files (or only the scoped ones). Vue `<script>` blocks are written to a
temporary mirror with blank lines in front, so a match keeps the original line number. Every match is a finding with
factor 1.0; its identity is the rule and the matched code with whitespace collapsed, so it survives moving lines.

A rule's own `severity` decides what it is: `error` is a fact and may block, `warning` and `hint` are signals. A
shipped rule is an error only when the matched syntax proves the violation by itself: a screen calling SQLite
(`execSQL`, `rawQuery`), reactive state at module scope of a Nuxt composable (shared by every server-side request).
Rules that rest on a name or a convention are warnings: `.save()` in a screen may be an active record or something
else, `repository.insert()` is judged by the receiver's name, a component may own its data. A project can override
any rule with its own `rules_dir`.

`status-compared-in-component` leaves out comparisons that only order or display: inside the arguments of a
`.sort(...)` call, and as the condition of a ternary that yields a literal (`x.status === 'pending' ? 0.5 : 1`).
It cannot tell a status of the domain from the result type of a dialog (`outcome.status === 'cancelled'`); that
needs the types.

The anti-pattern rules of `vue`, `vue-nuxt` and `csharp` are all warnings: each rests on a name, a count or a
place, not on proof. What each one leaves out on purpose:

| Rule | Finds | Does not find |
|---|---|---|
| `god-composable` | a `use*` function in `composables/` whose returned object has 16 or more entries (fixed, ast-grep has no parameters) | a return of a variable, entries added by spread count as one |
| `flag-props` | `defineProps<{…}>` with five or more `boolean` props, or a prop named `mode` or `variant` | runtime props (`defineProps({ … })`), optional booleans typed as unions |
| `event-named-after-click` | emit names like `buttonClicked`, `row-click`, `onAnyAction`, `handleX`, `customEvent` in `defineEmits` | a plain `click` (fine on a base button), names emitted without `defineEmits` |
| `derived-state-in-watch` | `watch`/`watchEffect` whose callback is one `x.value = expr` | a reset to a literal (`page.value = 1`), callbacks with more than one statement |
| `validation-in-component` | `.parse`/`.safeParse` on a `…Schema` or `z.…` in `components/` | `JSON.parse`, `Date.parse`, schemas under other names |
| `loading-reset-outside-finally` | `loading`, `saving`, `busy`, `pending` (also `is…`) set to `false` after an `await` outside `finally` and `catch` | a reset in `catch` only (still wrong on success paths, but often deliberate), flags under other names |
| `client-sets-status` | an object literal with a spread and a `status`/`state` key inside a fetch call | a body built in a variable first, a command body without spread |
| `request-bypasses-bff` | an absolute `http(s)://` URL as first argument of a fetch call outside `server/` | URLs built from config (`${base}/orders`) |
| `bff-decides-business-rule` | status, state or role compared to a string literal, or `Math.round`, under `server/api` or `server/routes` | numeric HTTP status codes (`res.status === 404`), rules hidden in helpers |
| `write-retried` | a fetch call with method POST, PUT, PATCH or DELETE and `retry` other than `0` or `false` | retries set globally (`$fetch.create`) |
| `money-as-floating-point` | a `double`/`float` property or field whose name contains Price, Amount, Total, Net, Gross, Discount, Cost, Fee, Tax, Vat, Balance or Sum | amounts under other names, a `Money` type that holds a double inside |
| `aggregate-exposes-mutable-collection` | a public `List`/`IList`/`ICollection`/`Dictionary`/… property with a setter under `Domain`, `*.Domain`, `Entities` or `Aggregates` | getter-only collections that still hand out the mutable list, DTOs outside those folders (on purpose) |

A second identical match in the same file is a finding of its own (its identity carries the count), so adding one
is new against a baseline. A match that lies inside another match of the same rule on the same lines
(`h.writableDatabase` inside `h.writableDatabase.execSQL(...)`) is the same violation seen by a second pattern and
is dropped: one call, one finding.

## Cross-file rules

Read from a per-language outline (`domain/languages/`, C# today): types with their bases and modifiers, members with
modifiers, parameters, a token count and two digests per body, one of the exact tokens and one with identifiers
made equal (the *shape*). The outline is cached with the sources, keyed by blob.

- **Duplicate.** Candidate pairs come from the winnowed fingerprints the clone detector already has (an inverted
  index; a fingerprint in more than 12 files is boilerplate and skipped; a pair needs 4 shared, which a copied block
  of 15 lines keeps even when edited). The imports and the namespace line a file opens with are left out. A pair is
  aligned in linear time: each 3-token sequence of one file found in the other anchors a run, extended as far as
  both agree (a sequence more than 16 times in one file anchors nothing). Runs join into one block while the edit
  between them stays within 20 tokens in both files, a run at either end that is shorter than its gap is dropped, and
  where the same code matches twice the longer block stays. A block counts when it has `min_lines` lines in both
  files and its share of equal tokens reaches `similarity`. With `focus` (a hook or a change) only pairs that involve
  a focus file are aligned, which keeps the hook fast. Identity: the digests of both fragments, so moving the code
  keeps it.
- **Sibling override.** Subclasses are grouped by their first base that the repository declares as a class. A base
  name that classes in two namespaces declare is left out: the name alone does not say which one a subclass means. An
  override with at least `min_tokens` whose exact digest repeats in two or more siblings is one finding.
- **Sibling classes.** Two siblings are compared member by member (kind, name, parameter count); a member is equal
  when its digest or its shape is. The share is equal tokens over all tokens of both classes. Siblings that are
  near-identical to each other, directly or through a third, form one group and one finding; its factor is the
  lowest share of a pair inside it.
- **Static collaborator.** A static method with a parameter whose simple type name (generics, `?` and namespace
  removed) matches `types` and not `exclude`. The receiver of an extension method is not a collaborator. Identity:
  class, method and parameter types, so overloads are separate findings. Method injection is legitimate; the finding
  asks whether callers repeat fetching the service, not whether the parameter is wrong.

## Facts and signals

| | What | Gate |
|---|---|---|
| **Fact** | rule of severity error, cycle and forbidden dependency on verified edges | `--fail-on rule` (the default with a baseline) blocks; the Claude hook exits 2 |
| **Signal** | god file, co-change, clone, hub, misplaced, rule of severity warning, cycle or forbidden dependency that needs an inferred edge | reported, never blocking unless `--fail-on any`; the Claude hook passes it on as context |

Deterministic is not the same as correct. A cycle is exact on the graph, and the graph is only as good as name
resolution (below). Factors of signals are ranks within one repository, not probabilities of a defect.

## Limits

- **Name resolution is not a compiler.** Edges say whether they are verified (above); facts use verified edges only. TypeScript and Vue imports, Kotlin and Python imports and Nuxt's generated maps are
  exact. C# is resolved by type names in visible namespaces (own and enclosing, usings, global usings per project,
  `<Using>` items of .csproj and Directory.Build.props), fully qualified names, aliases and the `Attribute` suffix;
  edges the `ProjectReference`s forbid are dropped. Measured on a solution with 14,000 C# files against its project
  references: no impossible edge, about 96 % of the used references found. Not seen: extension methods, reflection,
  assembly scanning. A property named like a type in a visible namespace can add an edge that is not there.
- **Cross-file rules read declarations, not types.** A base class is matched by its simple name; a name that classes
  in two namespaces declare is skipped rather than guessed. Partial classes are judged per file.
- **Clones compare whole files.** Two equal methods in otherwise different large files stay below the threshold.
- **`--staged`** judges the staged files as they are on disk, including unstaged edits to them.
- **The cut is greedy.** It breaks every cycle of the component, but a cleverer choice can need fewer imports; it
  counts imports, not how hard each one is to remove.
- Files above 1 MB are not read.

## Baseline

A finding's fingerprint is the SHA-256 of its detector, sorted file paths and, for rules, the matched code. The
baseline maps fingerprints to factor, weight, kind (fact or signal) and, for cycles, a ten-character key per
dependency between its modules. A finding is new when its fingerprint is missing, and worse when its factor rose by
at least 0.05, its weight grew, it holds a part the baseline does not know, or it was accepted as a signal and is a
fact now. A cycle's weight is the number of imports its cut removes, so a cycle between the same modules is worse
when it is harder to break: a new dependency between its modules, a costlier cut, or no longer needing an
inferred edge. Another import along a dependency the cut leaves alone is not worse, nor is a cut that moves to
another dependency at the same cost: a branch that only works inside a cycle that is already there does not block.
The cut is greedy (above), so its cost is an upper bound; it is computed the same way on both sides.

The cross-file rules are **counted**: an edit can change a finding's identity (a renamed method, an edited copy)
without adding anything. The baseline also stores, per detector and set of files, how many such findings it accepted
and how many of them were facts. A counted finding with an unknown fingerprint is new only when its group now has
more findings, or more facts, than accepted; so a renamed signal that became a fact is worse, as it would be under its
old identity. A fingerprint found more often than once is new from its second occurrence on when the count rose.

Baselines written before the kind was stored (version 2) leave it unknown, so nothing escalates against them until
the baseline is written again. Baselines before version 4 stored a cycle's file imports and their count, neither its
dependencies nor its cut: a cycle they accepted is **unjudged**, the run is incomplete (below) until the baseline is
written again. Migration: write it from the unchanged base branch, never from the feature branch, which would accept
the branch's own changes:

```bash
git worktree add ../base origin/main            # the reference, untouched
cd ../base && seamline --detectors rules,cycle,forbidden-dependency \
  --baseline .seamline/baseline.json --update-baseline
```

then commit that file together with the new pinned version. A baseline is written only from a run over the whole
repository, and never from an incomplete one. With a baseline the gate fails on new or worse facts (`--fail-on rule`); `--fail-on any` is the strict
mode that fails on new signals too.

## Passed, failed, incomplete

Nothing found and nothing checked are different results. A detector that is enabled but cannot run (ast-grep
missing or refused by the operating system, see [windows.md](windows.md)) and a cycle an old baseline cannot judge
make the run **incomplete**:

| Status | Exit | Meaning |
|---|---|---|
| passed | 0 | every enabled check ran, nothing new or worse fails |
| failed | 1 | a finding fails `--fail-on`, whether or not every check ran |
| refused | 2 | bad arguments or configuration, or `--update-baseline` on an incomplete run |
| incomplete | 3 | no finding fails, but a check did not run: CI and gate scripts fail on it |

JSON carries `status` and `not_checked` (detector and reason), SARIF `invocations[0].executionSuccessful = false` with
one `toolExecutionNotifications` entry each, the text report a `Not checked:` line. The Claude hook goes on with the
checks that ran and passes the `Not checked:` line to the model as context, so the agent knows what was not judged.
