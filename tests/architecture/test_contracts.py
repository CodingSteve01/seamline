"""Proves that every import-linter contract in pyproject.toml holds today and fires on a violation.

A contract that never fails is decoration: each one gets a test that plants a violation in a copy of the package.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = next(p for p in (ROOT / "src").iterdir() if (p / "__init__.py").exists())


def lint_imports(root: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    command = [
        str(Path(sys.executable).with_name("lint-imports")),
        "--config",
        str(root / "pyproject.toml"),
        "--no-cache",
    ]
    return subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, check=False)


def copy_with(tmp_path: Path, module: str, line: str) -> Path:
    shutil.copytree(PACKAGE, tmp_path / "src" / PACKAGE.name)
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    target = tmp_path / "src" / PACKAGE.name / module
    target.write_text(target.read_text(encoding="utf-8") + f"\n{line}\n", encoding="utf-8")
    return tmp_path


def test_all_contracts_hold() -> None:
    result = lint_imports(ROOT)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    ("module", "line", "contract"),
    [
        ("domain/model.py", f"import {PACKAGE.name}.cli", "Layers"),
        ("domain/stats.py", f"import {PACKAGE.name}.adapters.git", "Layers"),
        ("adapters/cache.py", f"import {PACKAGE.name}.render.text", "Layers"),
        ("render/text.py", f"import {PACKAGE.name}.adapters.git", "Layers"),
        ("domain/stats.py", "import subprocess", "The domain does no I/O"),
        ("domain/paths.py", "from pathlib import Path", "The domain does no I/O"),
        ("domain/detectors/clones.py", f"import {PACKAGE.name}.domain.detectors.co_change", "Detectors do not know"),
    ],
)
def test_a_violation_is_reported(tmp_path: Path, module: str, line: str, contract: str) -> None:
    result = lint_imports(copy_with(tmp_path, module, line))
    assert result.returncode == 1
    assert contract in result.stdout
    assert "BROKEN" in result.stdout
