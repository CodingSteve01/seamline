from pathlib import Path

import pytest

from starter.cli import main


def test_prints_the_top_words_of_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    file = tmp_path / "in.txt"
    file.write_text("b a b", encoding="utf-8")
    assert main([str(file), "--top", "1"]) == 0
    assert capsys.readouterr().out.split() == ["2", "b"]


def test_a_missing_file_exits_with_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(tmp_path / "missing.txt")]) == 2
    assert "missing.txt" in capsys.readouterr().err
