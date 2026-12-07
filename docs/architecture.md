# Architecture

## Layers

```
cli  ->  render | adapters  ->  domain
```

| Package | Job | Must not |
|---|---|---|
| `domain` | Facts, statistics, detectors, analysis: pure functions over plain values | import any other layer; do I/O (`os`, `pathlib`, `subprocess`, …) |
| `domain/detectors` | One module per smell, each `detect(facts) -> findings` | import each other |
| `adapters` | git, caches, config file, baseline file; translate them into domain types | import `render` or `cli` |
| `render` | Report to text or JSON | import `adapters` or `cli` |
| `cli` | Parse arguments, wire collectors, analysis and rendering, set the exit code | hold rules |

A new smell is a new module under `domain/detectors/`, wired in `domain/analysis.py`, documented in
[method.md](method.md), and added to the independence contract in `pyproject.toml`.

A new responsibility gets a new module in the right layer, never an addition to the nearest large file.

## How the rules are enforced

The layers are [import-linter](https://import-linter.readthedocs.io/) contracts in `pyproject.toml`. They see every
import, including imports inside functions.

- `uv run lint-imports` checks them; the gate runs it as the `architecture` check.
- `tests/architecture/test_contracts.py` proves each contract: it copies the package, plants a violation and expects
  the contract to break. A new contract always comes with such a test; a contract that cannot fail is decoration.

## Adding a layer

Add the package, add it to the `layers` contract at the right position, extend the parametrised test with one
violation per new boundary, and update the table above.
