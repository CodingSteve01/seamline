# Method

Every factor is in 0..1 and relative to the repository it was computed on. Every threshold is a constant with a
name in the detector's module, so it can be read, tested and argued about.

## Facts

**History.** `git log --no-merges --numstat -M` over the whole history, renames followed to today's name (a rename
today relabels commits from years ago), then limited to the `since` window. Commits that touch more than
`max_changeset` code files are skipped: formatting runs, mass renames and dependency bumps say nothing about which
files belong together. Below 300 usable commits the report says the history is thin.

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
"A changed together with B, out of all changes of A", and the same for B. The factor is the smaller of the two:
coupling must hold in both directions, otherwise it is a dependency (a page using a helper), not a split. The
Wilson bound makes 3 of 3 score far below 30 of 30. Reported from 0.5. Pairs that share a file form one finding
(connected components).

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
- **C#**: a type name used in a file points to the files that declare it in a visible namespace: the file's own
  and enclosing namespaces, its usings and the project's global usings.

Files are grouped into modules by the first matching `modules` pattern (its shortest matching prefix), else by the
first `module_depth` directories. A pattern starting with `re:` is a regular expression matched at the start of the
path; the matched text is the module. It joins what directories split: in a solution with one project per layer,
`re:^Shop\.Domain\.[A-Za-z]+` makes the domain, application and infrastructure projects of a domain one module, so a
cycle between domains shows even though the project references themselves are acyclic.

## Cycle

Strongly connected components of the module graph (Tarjan, iterative). One finding per component with more than one
module, factor 1.0: a cycle is a fact, not a likelihood. The evidence names the **cheapest cut**: the module edge
carried by the fewest file imports, with one example, which is usually the import that was added by mistake.

## Forbidden dependency

Every file edge whose source matches a `[[forbid]]` `from` glob and whose target matches its `to` glob. Factor 1.0.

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

## Baseline

A finding's fingerprint is the SHA-256 of its detector, sorted file paths and, for rules, the matched code. The baseline maps fingerprints to
factors. A finding is new when its fingerprint is missing and worse when its factor rose by at least 0.05.
