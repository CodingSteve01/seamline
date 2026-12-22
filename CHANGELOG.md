# Changelog

## 0.3.0 (2026-12-22)

- **Releases follow tags.** A merged version bump tags its commit `vX.Y.Z` and publishes this changelog's section
  as the release. The action `.github/actions/bump-pin` moves every pin of a project to the commit of each new tag
  in one pull request, without an app or account; the pin names its release in a `# vX.Y.Z` comment.
- **Cross-file rules.** Four configurable detectors for what reviews found and no fast gate reported: copied code
  blocks (`duplicate`), the same override in sibling classes (`sibling-override`), near-identical sibling classes
  (`sibling-classes`) and static helpers that take a service (`static-collaborator`). C# first, behind a language
  outline so other languages can follow. Each has a table in `seamline.toml` with `enabled`, `severity` and its
  thresholds; all are signals by default and run in the Claude hook. Copies are aligned in linear time, shared import
  headers are no copy, near-identical siblings are reported once per group, and a hook only indexes what the edited
  file shares.
- **Baseline counts per file.** Findings of the new rules are counted per detector and files; a second one in a file
  the baseline holds is new, and so is a fact where it accepted fewer facts. Sources cache version 6.
- **Anti-pattern rules.** Twelve warning rules for components cut wrong: god composable, flag props, events named
  after the click, derived state in a watcher, validation in a component and a loading flag reset outside
  `finally` (`vue`, `vue-nuxt`); client-invented status, requests past the BFF, business rules in the BFF and
  retried writes (`vue-nuxt`); and a new `csharp` pack with money as floating point and aggregates that expose a
  mutable collection. [docs/method.md](docs/method.md) lists what each one leaves out.
- **Python in the structure graph.** `import` and `from … import`, absolute and relative, resolve to files, so
  cycle, forbidden-dependency, hub and misplaced work on Python code. Sources cache version 7.
- **seamline judges itself.** The hook and the quality gate run seamline on its own code against
  `.seamline/baseline.json`; `seamline.toml` repeats the layer contract as `[[forbid]]` rules.

## 0.2.0 (2026-12-07)

First release meant for daily use in a gate and a Claude Code hook. A fact claims only what the code shows; signals
inform. Validated on an annotated case collection
([docs/validation.md](docs/validation.md)).

- **Facts stand on unambiguous edges.** A C# name that two visible namespaces declare is inferred, not verified
  (#14). Nested C# types no longer link files that only share the nested name (#10).
- **Baseline catches escalation.** A finding accepted as a signal that is now a fact counts as worse. Baseline files
  are version 3 and record the kind; version 2 files are still read and never escalate (#15).
- **Cycle cut that cuts.** The evidence names a set of module dependencies whose removal provably leaves no cycle,
  taking imports a `[[forbid]]` rule names first (#16).
- **Rules.** One finding per call instead of one per overlapping pattern; the blocking hook message lists the facts
  first and the signals under their own heading (#12). `status-compared-in-component` leaves out comparisons that
  only sort or display (#11).

Update a pinned hook by changing the commit and writing the baseline again with the same detectors.

## 0.1.0

Detectors for god files, co-change, clones, cycles, forbidden dependencies, hubs, misplaced files and ast-grep rule
packs; baseline ratchet; text, JSON and SARIF output; Claude Code hook.
