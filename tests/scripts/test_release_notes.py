import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name: str) -> ModuleType:
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


notes = load("release_notes")

PYPROJECT = '[project]\nname = "seamline"\nversion = "0.3.0"\n'
INIT = '"""Seamline."""\n\n__version__ = "0.3.0"\n'
CHANGELOG = "# Changelog\n\n## 0.3.0 (2026-12-22)\n\n- **New.** Something.\n\n## 0.2.0\n\nOlder.\n"


def test_tag_and_notes_of_the_current_version() -> None:
    tag, body = notes.release(PYPROJECT, INIT, CHANGELOG)
    assert tag == "v0.3.0"
    assert body == "- **New.** Something.\n"


def test_the_last_section_runs_to_the_end() -> None:
    old = PYPROJECT.replace("0.3.0", "0.2.0")
    assert notes.release(old, INIT.replace("0.3.0", "0.2.0"), CHANGELOG) == ("v0.2.0", "Older.\n")


@pytest.mark.parametrize(
    ("pyproject", "init", "changelog", "reason"),
    [
        (PYPROJECT, INIT.replace("0.3.0", "0.2.0"), CHANGELOG, "says 0.2.0"),
        (PYPROJECT, '"""No version."""\n', CHANGELOG, "no __version__"),
        (PYPROJECT, INIT, CHANGELOG.replace("## 0.3.0 (2026-12-22)", "## 0.3.1"), "no section '## 0.3.0'"),
        (PYPROJECT, INIT, "## 0.3.0\n\n## 0.2.0\n", "is empty"),
        (PYPROJECT.replace("0.3.0", "0.3.0rc1"), INIT.replace("0.3.0", "0.3.0rc1"), CHANGELOG, "not X.Y.Z"),
    ],
)
def test_refuses_a_half_made_release(pyproject: str, init: str, changelog: str, reason: str) -> None:
    with pytest.raises(notes.ReleaseError, match=re.escape(reason)):
        notes.release(pyproject, init, changelog)


def test_the_repository_describes_one_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert notes.main(["--tag"]) == 0
    assert re.fullmatch(r"v\d+\.\d+\.\d+\n", capsys.readouterr().out)
