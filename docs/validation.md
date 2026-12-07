# Validation

How well seamline's findings hold up against the code: what was checked, the annotated synthetic cases anyone can
rerun, and what the checks taught in general. Nothing in this document changes the tool.

seamline is also used on non-public code. Measurements there stay private: this document carries no names, sizes,
counts or code from such repositories, only the general lessons and the synthetic cases that reproduce them. New
public measurements belong on public open-source projects.

## How findings are judged

A finding is opened in the code and given one verdict:

- **relevant**: a real architecture problem a reviewer would want reported;
- **debatable**: the measured relation exists, but it is expected or by design (a DI registry that is a hub, an
  entity that is large because its table is, an interface changing with its implementation, legacy scheduled to go);
- **false**: the relation does not exist or the match is not the anti-pattern (misresolved edge, a status literal
  used only for styling).

Strict precision counts only relevant findings; lenient precision counts relevant and debatable ones, i.e. every
finding that is not wrong. For signals, lenient precision answers "is the number true", strict precision answers
"is it worth a look". Recall needs the cases a detector should have found: for the rules and forbidden dependencies
the code is searched for what they missed; for statistical signals there is no such ground truth.

## Synthetic cases

[validation/cases.json](validation/cases.json) labels 60 cases in five small repositories under
[validation/cases/](validation/cases/), each a neutral pattern (a shop: orders, invoices, returns) for a kind of
finding or miss. Run them with:

```bash
uv run python scripts/validate_cases.py          # table and every case
uv run python scripts/validate_cases.py --json
```

Result at 0.2.0 (`dup`: extra findings for one case):

| Detector | TP | FP | FN | TN | dup | Precision | Recall |
|---|---|---|---|---|---|---|---|
| clone | 2 | 0 | 0 | 2 | 0 | 1.00 | 1.00 |
| cycle | 3 | 0 | 0 | 1 | 0 | 1.00 | 1.00 |
| forbidden-dependency | 4 | 0 | 1 | 2 | 0 | 1.00 | 0.80 |
| hub | 0 | 0 | 0 | 10 | 0 | – | – |
| rule `component-fetches-data` | 5 | 1 | 2 | 2 | 0 | 0.83 | 0.71 |
| rule `module-scope-state` | 1 | 0 | 1 | 2 | 0 | 1.00 | 0.50 |
| rule `status-compared-in-component` | 4 | 1 | 3 | 2 | 0 | 0.80 | 0.57 |
| rule `ui-raw-sql` | 2 | 0 | 0 | 1 | 0 | 1.00 | 1.00 |
| rule `ui-saves-model` | 1 | 1 | 0 | 1 | 0 | 0.50 | 1.00 |
| rule `ui-writes-data` | 2 | 1 | 2 | 0 | 0 | 0.67 | 0.50 |

The cases are chosen to show the boundaries, not to be representative: they say which patterns work, not how
often they occur.

## What the checks taught

- **Facts hold, signals need judgement.** Cycles and forbidden dependencies on verified edges rested on imports that
  exist; statistical signals (god files, co-change, hubs) were mostly true numbers but often by design. That is why
  only facts block.
- **Name resolution is the main source of noise.** C# types nested in other types and declared under the same name
  in many files made unrelated files look connected (`cases/csharp-nested`). Fixed in 0.2.0.
- **A rule must not match UI state.** A status literal in a sort comparator, an opacity or a dialog result is not a
  business rule (`cases/vue-nuxt`, `status-*`). Narrowed in 0.2.0.
- **One call, one finding.** Nested matches of one rule on one call doubled findings and baseline entries. Fixed in
  0.2.0.
- **A cut has to cut.** The single lightest dependency of a large cycle rarely breaks it (`cases/structure`:
  `alpha -> beta` alone leaves `gamma <-> delta`); a forbidden import should be cut before an allowed one. Since
  0.2.0 the cut is a set that provably breaks every cycle of the component.
- **Rules are complete only for the names they know.** Project wrappers around the framework's fetch, repositories
  called from components and write methods with other verbs are missed (the `MISS` cases).
- **misplaced** rarely fires; its precision is unknown.
- **History signals follow ranks.** A factor is a rank within the repository, so a signal can cross the reporting
  line because other files changed; and a pure move re-reports clones at the new path against a baseline.
- **Speed.** On a large repository a cold full report takes tens of seconds, a warm one and the hook a few seconds;
  on small repositories well under a second.

## Backlog: prioritise by benefit

Not implemented. Take an item up when a repository that uses seamline shows the noise it removes.

1. **Follow renames in finding identity.** Map paths through the renames seamline already reads, so a moved file
   keeps its clone, god-file and hub identity against a baseline.
2. **Weight co-change pairs by commit size.** Weight each pair by `1/(n-1)` as the partner areas already are, or
   lower `max_changeset` for pairs, so cross-cutting tickets pair fewer files.
3. **Hysteresis for rank-based signals.** Report a signal from 0.8 but keep it until it drops below 0.75, or have
   the baseline treat a signal that drops out and comes back as known.
4. **Widen the rules where the misses cluster.** `ref<T>()` in `module-scope-state`; `.includes($X.status)` and
   PascalCase `Status`; more write verbs and receivers reached through a global object in the Android pack;
   configurable wrapper names for `component-fetches-data`.
5. **Hub: require changes.** Hubs that never changed in the window could be dropped instead of only ranked down.
6. **Large cycles.** Say when a component is too large to act on and show its smallest inner cycle instead.

What not to change without evidence: the forbidden-dependency and cycle facts, the clone detector, and
`ui-writes-data`.
