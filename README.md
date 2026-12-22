# seamline

**Keeps the architecture of a code base intact while people and AI agents change it.**

Linters check lines. Tests check behaviour. Neither notices when the *cut* between components goes wrong: a module
that suddenly imports the one that imports it, a file that every ticket has to touch, a component copied six times
because copying was quicker. Each of these makes the next change slower, and an agent that writes hundreds of lines
an hour produces them faster than any review catches them.

seamline finds them, from your git history and your source code, and tells the agent at the moment it writes them.

<p align="center">
  <img src="docs/img/hook-loop.svg" alt="Claude edits invoice.ts and imports orders from billing. seamline reports the new cycle between billing and orders and names the import that closes it. Claude moves the function into orders, and the hook stays silent." width="880">
</p>

*A real run of the Claude Code hook: the edit closes a dependency cycle, seamline blocks it with the one import to
remove, Claude fixes it before anyone reviews the code.*

## What you can do with it

| You want to … | seamline … |
|---|---|
| **keep an agent from eroding the structure** | runs after every edit Claude Code makes. A new cycle, a forbidden import or an error rule blocks, and the agent fixes it; a warning arrives as a hint the agent weighs. Old debt stays quiet. [Set it up](docs/integration.md#claude-code) |
| **find where the code base hurts most** | ranks the files and modules where change is expensive: too much in one file, files that only ever change together, copied code, cycles, hubs. Every finding comes with the numbers behind it. [What it finds](docs/detectors.md) |
| **stop things getting worse without fixing everything first** | accepts today's findings once as a baseline and fails a pull request only on what it adds or worsens. [In CI and git hooks](docs/integration.md) |
| **enforce your layer rules** | checks rules like "the client must not import server code" on the real import graph. [Configuration](docs/configuration.md) |

## What it finds in a real project

<p align="center">
  <img src="docs/img/report-vite.svg" alt="seamline on the public vite repository: css.ts ranks first among files with many reasons to change (3871 lines, 143 changes, about 12 areas); config.ts is the strongest hub with 40 files depending on it and 33 it depends on; the create-vite templates show up as copied code." width="880">
</p>

*seamline on [vitejs/vite](https://github.com/vitejs/vite), shortened; the full report has 158 findings. One command,
no configuration, about ten seconds.*

What the numbers say: `css.ts` has grown to almost 3,900 lines and changes together with a dozen different areas,
so most CSS work touches it. `config.ts` sits between 40 files that use it and 33 it uses, so a change there
reaches far. The copied create-vite templates are copies on purpose: seamline cannot know that, and one `ignore`
line in `seamline.toml` tells it. That is the split seamline keeps throughout: **facts** (a cycle, a forbidden
import, an error rule) block; **signals** (statistics, warnings) inform and leave the judgement to you or the agent.

## Why trust the findings

- **Every number can be checked.** A factor is a percentile rank or a confidence bound within your repository, with
  the counts behind it. No model, no sampling, no network: the same commit gives the same findings.
  [How each number is computed](docs/method.md).
- **Measured against annotated cases.** On 60 labelled cases, cycles and clones find every case and forbidden
  dependencies four of five, with no false alarm; the rules are right in 50 to 100 % of their findings. The cases
  are chosen to show where each detector stops, and every miss is written down. [Validation](docs/validation.md).
- **seamline checks itself.** Its own hook and quality gate run seamline on its source against its layer contract.

## Quick start

```bash
uv tool install 'seamline[rules] @ git+https://github.com/CodingSteve01/seamline'   # [rules] brings ast-grep
seamline --repo path/to/repo                                       # the report
seamline --baseline .seamline/baseline.json --update-baseline      # accept today's findings once
seamline --baseline .seamline/baseline.json                        # from now on: exit 1 on a new or worse fact
```

Then add the [Claude Code hook](docs/integration.md#claude-code) or the [CI step](docs/integration.md). It needs
Python 3.11+ and git; [uv](https://docs.astral.sh/uv/) runs it without an install.

**Languages:** history and clones work for any language. The import graph reads TypeScript, Vue, Nuxt, Kotlin, C#
and Python. Rule packs exist for Vue/Nuxt, C# and Android. **Speed:** a repository with tens of thousands of commits
and files takes about 40 seconds once, then 1.5 seconds, because history and fingerprints are cached.

## Documentation

| Read this | when you want to … |
|---|---|
| [What seamline finds](docs/detectors.md) | know every smell, rule pack and cross-file rule, and what each one means |
| [Integration](docs/integration.md) | run it in Claude Code, CI, a git hook, and keep the pinned version current |
| [Configuration](docs/configuration.md) | set modules, layer rules, thresholds and what to ignore |
| [Method](docs/method.md) | check how a number is computed, what blocks and where the analysis stops |
| [Validation](docs/validation.md) | see how well each detector does on annotated cases |
| [Windows](docs/windows.md) | run the hook where Smart App Control or AppLocker restrict programs |
| [Architecture](docs/architecture.md), [Quality](docs/quality.md), [Testing](docs/testing.md) | work on seamline itself |

## Development

```bash
uv sync
bash scripts/quality-gate.sh   # format, lint, types, layer contracts, size, dead code, tests with coverage
```

Architecture and rules: [CLAUDE.md](CLAUDE.md) and [docs/](docs/).

A release is a pull request `chore(release): X.Y.Z` that sets the version in `pyproject.toml`,
`src/seamline/__init__.py` and `uv.lock` and turns `## Unreleased` in [CHANGELOG.md](CHANGELOG.md) into
`## X.Y.Z (date)`. After the merge, `.github/workflows/release.yml` tags the commit `vX.Y.Z` and publishes the
section as the release (`scripts/release_notes.py` refuses versions that disagree).

## License

MIT
