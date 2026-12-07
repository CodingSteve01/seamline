# Starter

Python 3.11+, managed with uv. This core applies in every session. Details live in exactly one file per topic under
`docs/`; read the matching file before working on that topic (table below).

## Layout

```
src/starter/   cli.py -> adapters/ -> domain/   (outer to inner; import-linter enforces it)
tests/         unit/ (plain values), architecture/ (contracts fire), scripts/ (gate scripts)
scripts/       quality-gate.sh and the single checks, init.sh, harden-repo.sh
```

## Hard rules

Apply to new and changed code. Existing code does not block, new code does (ratchet).

- **Red test first**: every change starts with a test that failed before. From 10 added lines under `src/`, the
  same diff adds lines under `tests/`.
- **Size**: file up to 600 lines healthy, a new file above 800 is blocked, a file above 800 grows by at most 40.
  Function up to 60 lines of code, complexity 15, nesting 3, 7 arguments. No new duplicates (10 equal code lines).
- **Layers**: `domain` knows nothing outside itself and does no I/O; `adapters` translate the outside world into
  domain types; `cli` only wires. Contracts in `pyproject.toml`, proven in `tests/architecture/`.
- **Types**: mypy `--strict`. No `Any` without a comment saying why.
- **Gate before the PR**: `bash scripts/quality-gate.sh --json` ends with exit 0. CI runs the same script.
- **Commits and PR titles**: Conventional Commits (`feat: …`, `fix(cli): …`).
- **Language**: code, comments, docs and commits in English.

## Commands

```bash
uv sync                                  # environment and dev tools
bash scripts/quality-gate.sh             # everything, against origin/main
bash scripts/quality-gate.sh --fast      # without the test suite
uv run pytest tests/unit -k words        # focused
```

## Where to read more

| Before you … | Read |
|---|---|
| add a module, a layer or a dependency, or a contract fails | [docs/architecture.md](docs/architecture.md) |
| change a check, a limit or the gate, or a check is red | [docs/quality.md](docs/quality.md) |
| write tests | [docs/testing.md](docs/testing.md) |
