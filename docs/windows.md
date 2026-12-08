# Windows

seamline itself is Python. Two native executables can be involved, and managed Windows machines often refuse to
start unsigned executables from per-user folders (Smart App Control, App Control for Business, AppLocker, Defender).
This page describes a path that needs no exception for anything in the uv cache. It never bypasses or switches off a
security policy; where an executable has to be allowed, IT decides.

## What starts

| Executable | Where it comes from | Avoidable |
|---|---|---|
| `python.exe` | a Python uv finds, or the one `--python` / `UV_PYTHON` names | no, but it can be an approved one |
| `seamline.exe` | the launcher uv writes for the `seamline` command | yes: `python -m seamline` |
| `ast-grep.exe` | the `seamline[rules]` extra, or an approved install | only without rule packs |

uv runs `uvx` environments from its cache (`%LOCALAPPDATA%\uv\cache`, `UV_CACHE_DIR` moves it), and its launchers
are its own small executables ([uv cache](https://docs.astral.sh/uv/concepts/cache/),
[uv tools](https://docs.astral.sh/uv/concepts/tools/)). App Control honours path rules only for folders that need
administrator rights to write ([rule levels](https://learn.microsoft.com/windows/security/application-security/application-control/app-control-for-business/design/select-types-of-rules-to-create)),
so a per-user cache cannot be allowed by path; an approved ast-grep belongs in such a folder.

## Recommended setup

1. **ast-grep, once per machine, by IT**: the official release for Windows
   ([releases](https://github.com/ast-grep/ast-grep/releases), `app-x86_64-pc-windows-msvc.zip`) or another official
   channel ([install](https://ast-grep.github.io/guide/quick-start.html)), unpacked to an admin-writable folder such
   as `C:\Program Files\ast-grep\` and allowed by hash, path or publisher, as the policy prefers.
2. **Point seamline at it**, per user or machine:
   `setx SEAMLINE_AST_GREP "C:\Program Files\ast-grep\ast-grep.exe"`. With the variable set, seamline asks nothing
   else; without it, it takes `ast-grep` or `sg` from `PATH`.
3. **Install seamline without the rules extra**, so no second ast-grep lands in the cache, and start it through
   Python. Hook command in `.claude/settings.json`:

   ```text
   uvx --quiet --from "seamline @ git+https://github.com/CodingSteve01/seamline@<commit>" python -m seamline --claude-hook
   ```

   If uv's own Python is refused too, add `--python <path of an approved python.exe>` or set `UV_PYTHON`
   ([Python discovery](https://docs.astral.sh/uv/concepts/python-versions/)).

The repository's other machines (Linux, macOS, CI) can keep `seamline[rules]`; the pinned commit is the same.

## When a start is refused

Python reports it as `OSError` with the Windows error code (`[WinError 1260]` for group policy, `[WinError 225]`
for Defender). seamline does not hide it:

- the gate run is **incomplete** (exit 3) and names the executable and the error; CI fails on it;
- the Claude hook goes on with cycles and forbidden dependencies and tells the model that the rules were not checked;
- no baseline is written from such a run.

Refused starts are logged under *Applications and Services Logs → Microsoft → Windows → CodeIntegrity →
Operational* (event 3077, or 3076 in audit mode): that entry is what IT needs to allow the file.

## Proof

CI runs `scripts/smoke_install.py` on `windows-latest` with exactly this setup: the pinned official ast-grep
release, its hash checked, named by `SEAMLINE_AST_GREP`, and seamline without the extra started as
`python -m seamline`. GitHub's runners enforce no App Control, so this proves the path, not the block; the block
itself is covered by tests that simulate the refused start.
