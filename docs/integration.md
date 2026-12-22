# In CI, a git hook or an agent hook

seamline is most useful where code is written: after every edit of an agent, before a commit, on every pull
request. In each place it reports only what the change adds, so a code base with old debt can start today.

## Command line, CI and git hooks

```bash
seamline --baseline .seamline/baseline.json --update-baseline   # once: accept today's findings
seamline --baseline .seamline/baseline.json                     # exit 1 on a new or worse fact
seamline --baseline .seamline/baseline.json --fail-on any       # strict: new signals fail too
seamline --changed-since origin/main --format sarif > seamline.sarif   # pull request annotations
seamline --staged --fail-on rule                                # pre-commit (lefthook, husky)
seamline --files src/a.vue src/b.ts --fail-on rule              # editor hook after an edit
```

The scope flags keep the analysis repository-wide (statistics need the whole picture) and report only findings that
touch the given files. A finding's identity is its detector, files and, for rules, the matched code; never line
numbers, so moving code around does not create new ones. A factor that rises by 0.05 or more counts as worse, and
so does a cycle that got harder to break (a new dependency between its modules or a costlier cut), and a signal that
became a fact. Exit 0 passed, 1 failed, 2 refused, 3 incomplete: a check that could not run is never a pass
([docs/method.md](method.md#passed-failed-incomplete)).
`--fail-on rule`, the default with a baseline, fails only on facts: rules of severity error, and cycles and forbidden
dependencies on verified edges (a C# name seen only as `Name.Member` could be a property, so an edge resting on it
makes a signal). Statistics and rules of
severity warning are signals: reported, never blocking. Why, and where the analysis stops: [docs/method.md](method.md#facts-and-signals).

lefthook:

```yaml
pre-commit:
  commands:
    seamline:
      run: seamline --staged --fail-on rule
```

GitHub Actions: upload `seamline.sarif` with `github/codeql-action/upload-sarif`.

## Claude Code

`--claude-hook` reads the PostToolUse input on stdin and judges the file Claude just wrote with the deterministic
detectors (rules, cycles, forbidden dependencies, the cross-file rules). It finds the repository from the edited file and uses
`.seamline/baseline.json` in it when present. A new fact goes to stderr with exit 2: Claude Code shows it to the model, which fixes the code or explains why not. Signals of the same file
follow under their own heading, marked as not blocking. For a cycle
it names the edited file's own imports that close it. A new signal (rule of severity warning) is passed on as
`additionalContext`, without blocking: the model judges whether it applies. With a baseline only
new findings count, so old debt does not nag on every edit. If seamline fails or the file is not code, the hook
stays silent: it never blocks work for its own sake. About 1.5 seconds on a large repository.

`.claude/settings.json`, with the version pinned to the commit of a release tag: `uvx` fetches it on the first edit
(a few seconds) and runs it from its cache afterwards, offline too. Colleagues need [uv](https://docs.astral.sh/uv/)
only. The command uses no shell variables, so it runs in bash and in PowerShell, which Claude Code uses on Windows
without Git Bash. The comment at its end names the release of that commit; both shells ignore it.
An update is a change of the pinned commit, together with the baseline it wrote.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "uvx --quiet --from \"seamline[rules] @ git+https://github.com/CodingSteve01/seamline@<commit of v0.2.0>\" python -m seamline --claude-hook # v0.2.0",
            "timeout": 90
          }
        ]
      }
    ]
  }
}
```

`python -m seamline` instead of the `seamline` command: on Windows `uvx` would start a small `seamline.exe` launcher
from its cache, and Smart App Control, Defender or AppLocker often refuse unsigned executables there. Python itself
is the only program that has to start. The rule packs also need `ast-grep.exe`: an ast-grep
that IT allowed is named by `SEAMLINE_AST_GREP`. If none can start, the hook goes on with cycles and forbidden
dependencies and tells the model that the rules were not checked; a gate run is incomplete (exit 3). Never bypass the
security policy: [docs/windows.md](windows.md).

## Keeping the pin current

Every release is a tag `vX.Y.Z` with its notes ([releases](https://github.com/CodingSteve01/seamline/releases)).
A small action keeps the pin current: one pull request per release that moves every pin in the repository (Claude
Code settings, workflows, `scripts/*.sh`, lefthook) to the commit of the new tag. The pin needs the `# vX.Y.Z` comment
on its line; a commit between two releases waits for the next one. No app or account is needed, only
`.github/workflows/seamline-pin.yml`:

```yaml
name: seamline pin
on:
  schedule:
    - cron: "17 5 * * 1"
  workflow_dispatch:
permissions:
  contents: read
jobs:
  bump:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      contents: write
      pull-requests: write
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: CodingSteve01/seamline/.github/actions/bump-pin@<commit> # vX.Y.Z
```

The action pins itself the same way and moves along. The repository has to allow it once: Settings, Actions,
General, "Allow GitHub Actions to create and approve pull requests". GitHub starts no workflows for a pull request
that the default token opened; push to the branch, or pass a GitHub App or fine-grained token as `token`, to run the
gate on it.

The gate of that pull request shows what the new version finds; accept it by writing the baseline again on the same
branch. Accept today's findings once, with the same detectors:

```bash
seamline --detectors rules,cycle,forbidden-dependency --baseline .seamline/baseline.json --update-baseline
```

