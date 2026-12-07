"""End to end on a real repository: a page split from its composable, a file pulled by four areas, a copy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from seamline.cli import main, run
from seamline.domain.model import Report
from seamline.domain.settings import Settings
from tests.conftest import Repo
from tests.unit.test_tokens_and_clones import EDITOR

WIDE = Settings(since="10 years ago")


@pytest.fixture
def history(repo: Repo) -> Repo:
    repo.touch("core/God.ts", lines=600)
    for i in range(12):
        repo.commit(f"PROJ-10{i:02} page", "orders/Page.vue", "orders/usePage.ts")
    for area in ("billing", "stock", "users", "reports"):
        for i in range(4):
            repo.commit(f"feat: {area} {i}", "core/God.ts", f"{area}/Feature.ts")
    for name in "abcde":
        for _ in range(9):
            repo.commit("solo", f"solo{name}/File.ts")
    repo.commit("test only", "orders/Page.spec.ts", "orders/Page.vue")
    for _ in range(6):
        repo.commit("regenerate", "src/Entity.js", "gen/Entity.js")
    repo.write("editors/MailEditor.vue", EDITOR)
    repo.write("editors/PhoneEditor.vue", EDITOR.replace("trim()", "replace(/ /g, '')"))
    repo.commit("feat: editors")
    return repo


def files_of(report: Report, detector: str) -> list[tuple[str, ...]]:
    return [f.files for f in report.findings if f.detector == detector]


def test_page_and_composable_that_always_change_together_are_one_component(history: Repo) -> None:
    assert ("orders/Page.vue", "orders/usePage.ts") in files_of(run(history.path, WIDE), "co-change")


def test_file_pulled_by_four_areas_is_a_god_file(history: Repo) -> None:
    god = next(f for f in run(history.path, WIDE).findings if f.detector == "god-file")
    assert god.files == ("core/God.ts",)
    assert float(god.evidence["reasons"]) > 3.5


def test_files_that_change_alone_and_tests_are_never_reported(history: Repo) -> None:
    reported = {p for f in run(history.path, WIDE).findings for p in f.files}
    assert not any(p.startswith("solo") or p.endswith(".spec.ts") for p in reported)


def test_generated_mirror_is_reported_apart(history: Repo) -> None:
    report = run(history.path, WIDE)
    assert report.mirrors == (("gen/Entity.js", "src/Entity.js"),)
    assert ("gen/Entity.js", "src/Entity.js") not in files_of(report, "co-change")


def test_ignored_paths_are_left_out(history: Repo) -> None:
    assert run(history.path, Settings(since="10 years ago", ignore=("gen/*",))).mirrors == ()


def test_legacy_findings_are_marked(history: Repo) -> None:
    report = run(history.path, Settings(since="10 years ago", legacy=("core/*",)))
    assert [f.legacy for f in report.findings if f.files == ("core/God.ts",)] == [True]


def test_copied_files_are_found_without_any_shared_history(history: Repo) -> None:
    assert ("editors/MailEditor.vue", "editors/PhoneEditor.vue") in files_of(run(history.path, WIDE), "clone")


def test_small_history_is_flagged_as_thin(history: Repo) -> None:
    assert run(history.path, WIDE).history.thin


def test_text_report(history: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", history.path, "--since", "10 years ago"]) == 0
    out = capsys.readouterr().out
    assert "core/God.ts" in out
    assert "Copied code" in out
    assert "fewer than 300 usable commits" in out


def test_config_file_and_flags(history: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    history.write("seamline.toml", 'since = "10 years ago"\nignore = ["gen/*"]\ntop = 1\n')
    assert main(["--repo", history.path, "--json", "--top", "5"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["mirrors"] == []
    assert {f["detector"] for f in report["findings"]} == {"god-file", "co-change", "clone"}


def test_unknown_config_key_is_an_error(history: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    history.write("seamline.toml", "sincee = 1\n")
    assert main(["--repo", history.path]) == 2
    assert "unknown keys ['sincee']" in capsys.readouterr().err


def test_not_a_repository_is_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", str(tmp_path)]) == 2
    assert "seamline: git" in capsys.readouterr().err


def test_strict_baseline_blocks_only_new_findings(
    history: Repo, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline = str(tmp_path / "baseline.json")
    args = ["--repo", history.path, "--since", "10 years ago", "--baseline", baseline]
    assert main([*args, "--update-baseline"]) == 0
    assert main(args) == 0
    history.write("editors/TextEditor.vue", EDITOR + "\nconst extra = 1\n")
    history.commit("feat: another copy")
    capsys.readouterr()
    assert main([*args, "--json"]) == 0, "a clone is a signal: reported, not blocking"
    capsys.readouterr()
    assert main([*args, "--json", "--fail-on", "any"]) == 1
    [new] = json.loads(capsys.readouterr().out)["findings"]
    assert "editors/TextEditor.vue" in new["files"]
