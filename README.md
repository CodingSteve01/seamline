# Starter

A Python 3.11+ project template: [uv](https://docs.astral.sh/uv/), strict typing, layer contracts that are proven by
tests, and one quality gate that runs the same way on your machine, in git hooks and in CI.

## Use the template

```bash
gh repo create <owner>/<name> --private --template CodingSteve01/template-python --clone
cd <name>
bash scripts/init.sh MyProject        # renames the package "starter" to "my_project"
uv sync                               # virtual environment and dev tools
lefthook install                      # git hooks
bash scripts/harden-repo.sh           # GitHub settings: merge strategy, security, rulesets
```

## Daily commands

```bash
bash scripts/quality-gate.sh          # everything a branch must pass, against origin/main
bash scripts/quality-gate.sh --json   # the same as one JSON object
uv run pytest tests/unit              # a focused test run
uv run starter README.md --top 5      # the example CLI
```

## What is checked

| Check | Tool | Rule |
|---|---|---|
| format | ruff format | no discussions about formatting |
| lint | ruff | bugs, security (`S`), complexity 15, 7 arguments, 50 statements, 15 branches |
| types | mypy `--strict` | every function typed, no implicit `Any` |
| architecture | import-linter | layers `cli -> adapters -> domain`, domain without I/O |
| code-quality | `scripts/check_code_quality.py` | file size, duplicates, test obligation, on the diff only |
| deadcode | vulture | unused code |
| test | pytest + coverage | branch coverage of at least 85 % |
| commits | `scripts/check_commits.py` | Conventional Commits |
| shell, workflows, security | bash -n, actionlint, semgrep | on changed files |

Details and the reasons behind each limit: [docs/quality.md](docs/quality.md).
Layers and where code goes: [docs/architecture.md](docs/architecture.md).
