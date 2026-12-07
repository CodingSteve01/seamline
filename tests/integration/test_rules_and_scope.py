"""Rule packs through ast-grep, project name maps, SARIF output and the diff scope of the command line."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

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
    repo.write("seamline.toml", CONFIG)
    repo.commit("feat: rows")
    return repo


@needs_ast_grep
def test_fetch_inside_a_vue_component_is_found_on_its_original_line(nuxt: Repo) -> None:
    files = ["app/components/RowList.vue", "app/composables/useRows.ts"]
    matches = rules.run(nuxt.path, files, ["vue-nuxt"])
    assert [(m.rule, m.path, m.line) for m in matches] == [("component-fetches-data", files[0], 8)]


@needs_ast_grep
def test_rule_findings_fail_the_gate_and_are_sarif_errors(nuxt: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", nuxt.path, "--format", "sarif", "--fail-on", "rule"]) == 1
    results = json.loads(capsys.readouterr().out)["runs"][0]["results"]
    assert [
        (r["ruleId"], r["level"], r["locations"][0]["physicalLocation"]["region"]["startLine"]) for r in results
    ] == [("rule:component-fetches-data", "error", 8)]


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
