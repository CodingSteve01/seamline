# Architecture

## Layers

```
cli  ->  adapters  ->  domain
```

| Package | Job | Must not |
|---|---|---|
| `domain` | Types and rules, pure functions over plain values | import `adapters` or `cli`; do I/O (`subprocess`, `socket`, `sqlite3`, `urllib`, `http`, `shutil`) |
| `adapters` | Files, processes, network; translate them into domain types | import `cli` |
| `cli` | Parse arguments, call adapters and domain, print | hold rules |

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
