"""Rule packs through ast-grep, project name maps, SARIF output and the diff scope of the command line."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from seamline.adapters import project, rules
from seamline.cli import main
from tests.conftest import Repo

needs_ast_grep = pytest.mark.skipif(
    shutil.which("ast-grep") is None and shutil.which("sg") is None, reason="ast-grep not installed"
)

FETCHING_COMPONENT = """<template>
  <div>{{ rows }}</div>
</template>

<script setup lang="ts">
const rows = ref([])
const load = async () => {
  rows.value = await $fetch('/api/rows')
}
</script>
"""

CONFIG = 'packs = ["vue-nuxt"]\ndetectors = ["rules"]\n'


@pytest.fixture
def nuxt(repo: Repo) -> Repo:
    repo.write("app/components/RowList.vue", FETCHING_COMPONENT)
    repo.write("app/composables/useRows.ts", "export const useRows = () => $fetch('/api/rows')\n")
    repo.write("app/composables/useCache.ts", "const cache = ref({})\nexport const useCache = () => cache\n")
    repo.write("seamline.toml", CONFIG)
    repo.commit("feat: rows")
    return repo


@needs_ast_grep
def test_fetch_inside_a_vue_component_is_found_on_its_original_line(nuxt: Repo) -> None:
    files = ["app/components/RowList.vue", "app/composables/useRows.ts"]
    matches = rules.run(nuxt.path, files, ["vue-nuxt"])
    assert [(m.rule, m.path, m.line) for m in matches] == [("component-fetches-data", files[0], 8)]


@needs_ast_grep
def test_error_rules_fail_the_gate_and_warning_rules_only_inform(
    nuxt: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--repo", nuxt.path, "--format", "sarif", "--fail-on", "rule"]) == 1
    results = json.loads(capsys.readouterr().out)["runs"][0]["results"]
    assert sorted(
        (r["ruleId"], r["level"], r["locations"][0]["physicalLocation"]["region"]["startLine"]) for r in results
    ) == [("rule:component-fetches-data", "warning", 8), ("rule:module-scope-state", "error", 1)]
    assert main(["--repo", nuxt.path, "--files", "app/components/RowList.vue", "--fail-on", "rule"]) == 0


@needs_ast_grep
def test_scope_limits_findings_to_the_changed_files(nuxt: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", nuxt.path, "--files", "app/composables/useRows.ts", "--fail-on", "any"]) == 0
    nuxt.touch("app/components/RowList.vue")
    nuxt.git("add", "-A")
    assert main(["--repo", nuxt.path, "--staged", "--fail-on", "any", "--json"]) == 1
    assert main(["--repo", nuxt.path, "--changed-since", "HEAD", "--fail-on", "any", "--json"]) == 1
    capsys.readouterr()


def test_unknown_pack_and_bad_config_are_reported_as_errors(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.write("seamline.toml", 'packs = ["cobol"]\ndetectors = ["rules"]\n')
    repo.commit("init", "a.ts")
    assert main(["--repo", repo.path]) == 2
    repo.write("seamline.toml", '[[forbid]]\nfrom = "a/*"\n')
    assert main(["--repo", repo.path]) == 2
    assert "seamline:" in capsys.readouterr().err


def test_packs_ship_with_the_package() -> None:
    assert {"android", "vue", "vue-nuxt"} <= set(rules.available_packs())


def test_tsconfig_paths_and_nuxt_maps_resolve_to_repository_files(tmp_path: Path) -> None:
    nuxt = tmp_path / ".nuxt"
    nuxt.mkdir()
    (nuxt / "tsconfig.json").write_text(
        json.dumps({"compilerOptions": {"paths": {"~/*": ["../app/*"], "#ext/*": ["../node_modules/x/*"]}}})
    )
    (nuxt / "components.d.ts").write_text(
        "export const RowList: typeof import(\"../app/components/RowList.vue\")['default']\n"
        "export const LazyRowList: typeof import(\"../app/components/RowList.vue\")['default']\n"
    )
    (nuxt / "imports.d.ts").write_text(
        "export { useRows, useCols as useColumns } from '../app/composables/useRows';\n"
        "export { ref } from '../node_modules/vue';\n"
    )
    maps = project.load(str(tmp_path), [".nuxt/tsconfig.json"], {"@/": "src/"}, ".nuxt")
    assert maps.aliases == {"~/": "app/", "@/": "src/"}
    assert maps.components == {"RowList": "app/components/RowList.vue"}
    assert maps.auto_imports == {"useRows": "app/composables/useRows", "useColumns": "app/composables/useRows"}
    assert maps.auto_import_excludes == ("server/",)


def test_files_outside_the_repository_are_ignored(repo: Repo, tmp_path: Path) -> None:
    repo.commit("init", "a.ts")
    assert main(["--repo", repo.path, "--files", str(tmp_path / "elsewhere.ts"), "--fail-on", "any"]) == 0


def test_a_cycle_is_reported_for_a_file_inside_one_of_its_modules(repo: Repo) -> None:
    repo.write("seamline.toml", 'detectors = ["cycle"]\nmodule_depth = 1\n')
    repo.write("orders/list.ts", "import { price } from '../billing/price'\nexport const list = price\n")
    repo.write("billing/price.ts", "import { list } from '../orders/list'\nexport const price = list\n")
    repo.commit("init")
    assert main(["--repo", repo.path, "--files", "orders/list.ts", "--fail-on", "any"]) == 1


def hook_input(monkeypatch: pytest.MonkeyPatch, payload: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(payload))


@needs_ast_grep
def test_claude_hook_blocks_with_the_findings_of_the_edited_file(
    nuxt: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    edited = str(nuxt.root / "app/composables/useCache.ts")
    hook_input(monkeypatch, json.dumps({"tool_name": "Edit", "tool_input": {"file_path": edited}}))
    assert main(["--repo", nuxt.path, "--claude-hook"]) == 2
    err = capsys.readouterr().err
    assert "module-scope-state" in err
    assert "commits read" not in err, "the model needs the finding, not the run statistics"
    assert "Factor 0..1" not in err


@needs_ast_grep
def test_claude_hook_passes_a_signal_on_as_context_without_blocking(
    nuxt: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    edited = str(nuxt.root / "app/components/RowList.vue")
    hook_input(monkeypatch, json.dumps({"tool_name": "Write", "tool_input": {"file_path": edited}}))
    assert main(["--repo", nuxt.path, "--claude-hook"]) == 0
    output = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert output["hookEventName"] == "PostToolUse"
    assert "component-fetches-data" in output["additionalContext"]


@pytest.mark.parametrize("payload", ["", "not json", '{"tool_input": {}}', '{"tool_input": {"file_path": "/x/y.md"}}'])
def test_claude_hook_never_blocks_without_a_finding(repo: Repo, monkeypatch: pytest.MonkeyPatch, payload: str) -> None:
    repo.commit("init", "a.ts")
    hook_input(monkeypatch, payload)
    assert main(["--repo", repo.path, "--claude-hook"]) == 0


def test_claude_hook_does_not_block_on_its_own_errors(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.write("seamline.toml", "unknown_key = 1\n")
    repo.commit("init", "a.ts")
    hook_input(monkeypatch, json.dumps({"tool_input": {"file_path": str(repo.root / "a.ts")}}))
    assert main(["--repo", repo.path, "--claude-hook"]) == 0


def test_a_cycle_between_domains_spread_over_layer_projects_is_reported(repo: Repo) -> None:
    repo.write("seamline.toml", 'detectors = ["cycle"]\nmodules = ["re:^Shop\\\\.Domain\\\\.[A-Za-z]+"]\n')
    repo.write("Shop.Domain.Orders/Order.cs", "namespace Shop.Domain.Orders;\npublic class Order { }\n")
    repo.write(
        "Shop.Domain.Orders.Application/Place.cs",
        "using Shop.Domain.Billing;\nnamespace Shop.Domain.Orders.Application;\npublic class Place { Invoice i; }\n",
    )
    repo.write(
        "Shop.Domain.Billing/Invoice.cs",
        "using Shop.Domain.Orders;\nnamespace Shop.Domain.Billing;\npublic class Invoice { Order o; }\n",
    )
    repo.commit("init")
    assert main(["--repo", repo.path, "--files", "Shop.Domain.Orders.Application/Place.cs", "--fail-on", "any"]) == 1


def test_the_hook_names_the_import_that_closed_the_cycle(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.write("seamline.toml", "module_depth = 1\n")
    repo.write("billing/price.ts", "import { list } from '../orders/list'\nexport const price = list\n")
    repo.write("orders/list.ts", "export const list = 1\n")
    repo.commit("init")
    repo.write("orders/list.ts", "import { price } from '../billing/price'\nexport const list = price\n")
    hook_input(monkeypatch, json.dumps({"tool_input": {"file_path": str(repo.root / "orders/list.ts")}}))
    assert main(["--repo", repo.path, "--claude-hook"]) == 2
    assert (
        "imports of the edited files inside it: orders -> billing (orders/list.ts -> billing/price.ts)"
        in capsys.readouterr().err
    )


def test_the_hook_names_a_cut_that_breaks_the_cycle_and_takes_the_forbidden_import(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rule = '[[forbid]]\nfrom = "shared/*"\nto = "orders/*"\nreason = "Shared code must not know a feature."\n'
    repo.write("seamline.toml", f'module_depth = 1\ndetectors = ["cycle"]\n{rule}')
    repo.write("shared/format.ts", "import { a } from '../orders/a'\nexport const f = a\n")
    repo.write("shared/types.ts", "import { b } from '../orders/b'\nexport const t = b\n")
    repo.write("shared/date.ts", "export const d = 1\n")
    repo.write("orders/b.ts", "export const b = 1\n")
    repo.write("orders/a.ts", "export const a = 1\n")
    repo.commit("init")
    repo.write("orders/a.ts", "import { d } from '../shared/date'\nexport const a = d\n")
    hook_input(monkeypatch, json.dumps({"tool_input": {"file_path": str(repo.root / "orders/a.ts")}}))
    assert main(["--repo", repo.path, "--claude-hook"]) == 2
    message = capsys.readouterr().err
    assert "cut that removes every cycle (2 imports):" in message
    assert "shared -> orders (2 imports, forbidden, e.g. shared/format.ts -> orders/a.ts)" in message


ACTIVE_RECORD_DIALOG = """package app.times

class BreakDialog {
    fun confirm(pin: String) {
        Action().apply { this.pin = pin }.save()
        photoFile.delete()
        viewModel.save()
        breakVm.delete()
    }
}
"""


@needs_ast_grep
def test_a_screen_saving_a_model_itself_is_a_signal_but_a_file_or_view_model_is_not(repo: Repo) -> None:
    """`.save()` proves no active record: it is a signal, and a ViewModel's save is the pattern the rule asks for."""
    repo.write("app/times/BreakDialog.kt", ACTIVE_RECORD_DIALOG)
    repo.commit("init")
    matches = rules.run(repo.path, ["app/times/BreakDialog.kt"], ["android"])
    assert [(m.rule, m.line, m.severity) for m in matches] == [("ui-saves-model", 5, "warning")]


def test_a_scoped_run_cannot_overwrite_the_baseline(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit("init", "a.ts")
    baseline = str(repo.root / "baseline.json")
    assert main(["--repo", repo.path, "--files", "a.ts", "--baseline", baseline, "--update-baseline"]) == 2
    assert "whole repository" in capsys.readouterr().err
    assert not Path(baseline).exists()


def test_changed_files_with_spaces_in_their_names_are_scoped(repo: Repo) -> None:
    repo.write("seamline.toml", 'detectors = ["cycle"]\nmodule_depth = 1\n')
    repo.write("my orders/list.ts", "export const list = 1\n")
    repo.write("billing/price.ts", "import { list } from '../my orders/list'\nexport const price = list\n")
    repo.commit("init")
    repo.write("my orders/list.ts", "import { price } from '../billing/price'\nexport const list = price\n")
    repo.git("add", "-A")
    assert main(["--repo", repo.path, "--staged", "--fail-on", "any"]) == 1


def test_csharp_project_files_give_references_and_usings(repo: Repo) -> None:
    repo.write("Directory.Build.props", '<Project><ItemGroup><Using Include="Shared.Kernel" /></ItemGroup></Project>')
    repo.write(
        "src/Web/Web.csproj",
        '<Project Sdk="Microsoft.NET.Sdk.Web"><ItemGroup>'
        '<ProjectReference Include="..\\Domain\\Domain.csproj" />'
        '<Using Include="Domain.Orders" /><Using Include="System.Math" Static="true" /><Using Include="X" Alias="Y" />'
        "</ItemGroup></Project>",
    )
    repo.write("src/Domain/Domain.csproj", '<Project Sdk="Microsoft.NET.Sdk" />')
    repo.commit("init")
    projects = project.load(repo.path, [], {}, "").csharp_projects
    assert projects["src/Web"].references == ("src/Domain",)
    assert projects["src/Web"].usings == ("Domain.Orders", "Shared.Kernel")
    assert projects["src/Domain"].usings == ("Shared.Kernel",)


@needs_ast_grep
def test_the_hook_finds_repository_and_baseline_from_the_edited_file(
    nuxt: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """One command for bash and PowerShell: no $CLAUDE_PROJECT_DIR, so the hook works out where it is."""
    edited = json.dumps(
        {"tool_name": "Edit", "tool_input": {"file_path": str(nuxt.root / "app/composables/useCache.ts")}}
    )
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    hook_input(monkeypatch, edited)
    assert main(["--claude-hook"]) == 2
    assert "module-scope-state" in capsys.readouterr().err

    baseline = nuxt.root / ".seamline/baseline.json"
    baseline.parent.mkdir()
    rules_only = ["--detectors", "rules,cycle,forbidden-dependency"]
    assert main(["--repo", nuxt.path, *rules_only, "--baseline", str(baseline), "--update-baseline"]) == 0
    capsys.readouterr()
    hook_input(monkeypatch, edited)
    assert main(["--claude-hook"]) == 0, "the repository's own baseline accepts the known finding"


@needs_ast_grep
def test_with_a_baseline_only_new_facts_fail_unless_strict(nuxt: Repo, tmp_path: Path) -> None:
    """Signals inform, facts gate: a new warning alone passes, --fail-on any is the strict mode."""
    baseline = tmp_path / "baseline.json"
    baseline.write_text('{"version": 2, "findings": {}}')
    signal_only = ["--repo", nuxt.path, "--files", "app/components/RowList.vue", "--baseline", str(baseline)]
    assert main(signal_only) == 0
    assert main([*signal_only, "--fail-on", "any"]) == 1
    fact = ["--repo", nuxt.path, "--files", "app/composables/useCache.ts", "--baseline", str(baseline)]
    assert main(fact) == 1


STATUS_COMPONENT = """<script setup lang="ts">
const props = defineProps<{ jobs: { status: string }[]; order: { status: string } }>()
const sorted = computed(() => [...props.jobs].sort((a, b) => (a.status === 'running' ? 0 : 1) - (b.status === 'running' ? 0 : 1)))
const byState = (a: { status: string }, b: { status: string }) => (a.status === 'running' ? -1 : 1)
const style = computed(() => ({ opacity: props.order.status === 'pending' ? 0.5 : 1 }))
const label = computed(() => (props.order.status === 'done' ? 'Done' : 'Open'))
function cancel() {
  if (props.order.status === 'cancelled') refund()
}
</script>
"""


@needs_ast_grep
@pytest.mark.parametrize("pack", ["vue", "vue-nuxt"])
def test_a_status_compare_that_only_sorts_or_styles_is_not_a_business_rule(repo: Repo, pack: str) -> None:
    repo.write("app/components/Jobs.vue", STATUS_COMPONENT)
    repo.commit("feat: jobs")
    matches = rules.run(repo.path, ["app/components/Jobs.vue"], [pack])
    assert [(m.rule, m.line) for m in matches] == [("status-compared-in-component", 8)]


@needs_ast_grep
def test_a_blocking_hook_message_puts_the_facts_first_and_marks_the_signals(
    nuxt: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    nuxt.write(
        "app/components/RowList.vue",
        FETCHING_COMPONENT.replace(
            '<script setup lang="ts">', "<script setup lang=\"ts\">\nimport { useRows } from '../composables/useRows'"
        ),
    )
    nuxt.write(
        "app/composables/useRows.ts",
        "import RowList from '../components/RowList.vue'\nexport const useRows = () => RowList\n",
    )
    nuxt.commit("feat: cycle")
    hook_input(monkeypatch, json.dumps({"tool_input": {"file_path": str(nuxt.root / "app/components/RowList.vue")}}))
    assert main(["--repo", nuxt.path, "--claude-hook"]) == 2
    err = capsys.readouterr().err
    facts, _, signals = err.partition("Signals, not blocking")
    assert "Dependency cycles" in facts
    assert "component-fetches-data" not in facts
    assert "component-fetches-data" in signals


def test_an_ast_grep_that_cannot_start_skips_the_rules_only(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Windows security may refuse to start the unsigned ast-grep.exe: the other detectors still judge, and the
    warning says what was not checked instead of a traceback that fails the gate."""

    start = subprocess.run

    def blocked(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:  # Any: run's own options
        if command[0].endswith("ast-grep.exe"):
            raise PermissionError("[WinError 1260] This program is blocked by group policy")
        return start(command, **options)

    monkeypatch.setattr(shutil, "which", lambda name: f"C:/uv/Scripts/{name}.exe")
    monkeypatch.setattr(subprocess, "run", blocked)
    repo.write("seamline.toml", 'packs = ["vue-nuxt"]\nmodule_depth = 1\n')
    repo.write("billing/price.ts", "import { list } from '../orders/list'\nexport const price = list\n")
    repo.write("orders/list.ts", "import { price } from '../billing/price'\nexport const list = price\n")
    repo.commit("init")
    assert main(["--repo", repo.path, "--detectors", "rules,cycle", "--fail-on", "rule"]) == 1
    err = capsys.readouterr().err
    assert "rules not checked: ast-grep could not start" in err
    assert "blocked by group policy" in err
