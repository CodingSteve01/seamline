import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest


def load(name: str) -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


commits = load("check_commits")
quality = load("check_code_quality")


@pytest.mark.parametrize("subject", ["feat: add x", "fix(cli)!: exit 2 on missing file", "Merge branch 'x'"])
def test_accepts_conventional_subjects(subject: str) -> None:
    assert commits.problem(subject) is None


@pytest.mark.parametrize("subject", ["Add x", "feat:missing space", "feature: x", "feat: " + "x" * 120])
def test_rejects_other_subjects(subject: str) -> None:
    assert commits.problem(subject) is not None


def test_added_lines_are_the_new_ones_only() -> None:
    assert quality.added_lines("a\nb\n", "a\nx\nb\ny\n") == {2, 4}
