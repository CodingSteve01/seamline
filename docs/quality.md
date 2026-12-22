# Code quality

One command checks everything a change has to pass:

```bash
bash scripts/quality-gate.sh --json
```

Exit 0 means green. CI runs the same script with `--strict`, where a missing optional tool (semgrep, actionlint)
fails instead of being skipped.

## The checks

| Check | What | Where |
|---|---|---|
| format | `ruff format --check` | `pyproject.toml` `[tool.ruff]` |
| lint | ruff: bugs, security, naming, complexity, arguments, statements, nesting | `[tool.ruff.lint]` |
| types | `mypy --strict` over `src`, `tests`, `scripts` | `[tool.mypy]` |
| architecture | import-linter contracts | `[tool.importlinter]`, see [architecture.md](architecture.md) |
| seamline | seamline on its own source: rules, cycles and forbidden dependencies beyond the baseline | `seamline.toml`, `.seamline/baseline.json`, `scripts/check-seamline.sh` |
| code-quality | file size, function length, duplicates, test obligation, on the diff only | `scripts/check_code_quality.py` |
| deadcode | vulture | `[tool.vulture]` |
| sh-syntax, actionlint, semgrep | shell scripts, workflows, security patterns on changed files | |
| commit-titles | Conventional Commits on every commit of the branch | `scripts/check_commits.py` |
| test | pytest with a branch-coverage floor | `[tool.coverage]` |

## The limits and why

| What | Limit | Why |
|---|---|---|
| File | 600 healthy, 800 hard | above that a file has more than one job |
| Function | 60 lines of code | it no longer fits in one head and one test |
| Complexity | 15 | more cases than one test can hold |
| Nesting | 3 | deeper is where an early return is missing |
| Arguments | 7 | more is an object that has no name yet |
| Duplicate | 10 equal code lines | from there a shared function pays off |
| Test obligation | from 10 added lines under `src/` | without a test the change is not proven |
| Coverage | 85 % branch coverage | a floor for the whole suite; raised, never lowered |

## Ratchet

`check_code_quality.py` judges only what the branch adds or grows, so an existing large file never blocks unrelated
work. Base versions are formatted with ruff first, so reformatting does not count as added code. Ruff and mypy apply
to the whole tree: fix a finding or silence it on the line with the rule code and a reason
(`# noqa: S603 - fixed argument list`).

## Hooks

`lefthook install` sets up:

- **pre-commit**: `ruff format` and `ruff check --fix` on the staged files,
- **commit-msg**: Conventional Commit check,
- **pre-push**: `quality-gate.sh --fast`.

## Repository settings

`bash scripts/harden-repo.sh` sets squash-only merges, Dependabot, secret scanning, read-only workflow tokens,
SHA-pinned actions and a `main` ruleset (PR and green CI required). Rulesets and secret scanning need a public
repository or a paid plan; the script prints `SKIP` for those and switches them on when run again after the
repository went public.
