# seamline

Architecture smells from git history and source code. Python 3.11+, managed with uv, no runtime dependencies (ast-grep optional, for rule packs).

This core applies in every session. Details live in exactly one file per topic under `docs/`; read the matching file before working on that topic (table below).

## Layout

```
src/seamline/  cli.py -> render/ | adapters/ -> domain/   (outer to inner; import-linter enforces it)
  domain/      model, settings, stats, history, tokens, symbols, structure graph, detectors/ (one per smell), analysis
  adapters/    git, caches (history, sources), project maps (tsconfig, Nuxt), ast-grep rules, config, baseline
  render/      text, JSON and SARIF
  packs/       ast-grep rule packs shipped with the package
tests/         unit/ (plain values), integration/ (real temporary git repos), architecture/, scripts/
scripts/       quality-gate.sh and the single checks, init.sh, harden-repo.sh
```

## Confidentiality (public repository)

seamline is public; the maintainer also uses it on non-public code at work. Never publish anything about that
employer or its software in issues, PRs, PR comments, commits, docs, test data or fixtures: no company, product,
repository or module names, ticket keys, internal paths, hosts or URLs, people, copied code, metrics or sizes of
non-public repositories, their weaknesses or refactorings. Public are generic findings, fully synthetic examples in
a neutral domain (a shop: orders, invoices) and measurements on public open-source projects. Internal measurements
stay outside the repository. Doubt means leave it out and ask the maintainer. This applies to every agent and person.

## Hard rules

Apply to new and changed code. Existing code does not block, new code does (ratchet).

- **Red test first**: every change starts with a test that failed before. From 10 added lines under `src/`, the
  same diff adds lines under `tests/`.
- **Size**: file up to 600 lines healthy, a new file above 800 is blocked, a file above 800 grows by at most 40.
  Function up to 60 lines of code, complexity 15, nesting 3, 7 arguments. No new duplicates (10 equal code lines).
- **Layers**: `domain` knows nothing outside itself and does no I/O; `adapters` translate the outside world into
  domain types; `cli` only wires. Contracts in `pyproject.toml`, proven in `tests/architecture/`.
- **seamline on itself**: the hook after every Edit/Write and `scripts/check-seamline.sh` in the gate run the
  seamline of this checkout; only a finding beyond `.seamline/baseline.json` fails. The `[[forbid]]` rules in
  `seamline.toml` repeat the import-linter layers.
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
| add or change a detector, a statistic or a threshold | [docs/method.md](docs/method.md) |
| add a module, a layer or a dependency, or a contract fails | [docs/architecture.md](docs/architecture.md) |
| change a check, a limit or the gate, or a check is red | [docs/quality.md](docs/quality.md) |
| write tests | [docs/testing.md](docs/testing.md) |
| touch installation, ast-grep or anything Windows | [docs/windows.md](docs/windows.md) |
