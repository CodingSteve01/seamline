import importlib.util
import subprocess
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


pin = load("bump_pin")

OLD = "76494da970ed70e1970a3116d2b7ee5ca1905458"
NEW = "3526b79b33ba9da8c0fe85269c0b2ad5ab6c71ca"
TAG_OBJECT = "b29aba395e6aba969826a8a53aaceb1dc3978e62"
RELEASE = pin.Release((0, 3, 0), NEW)

SETTINGS = (
    f'"command": "uvx --quiet --from \\"seamline[rules] @ git+https://github.com/CodingSteve01/seamline@{OLD}\\"'
    ' python -m seamline --claude-hook # v0.2.0",'
)
ACTION = f"      - uses: CodingSteve01/seamline/.github/actions/bump-pin@{OLD} # v0.2.0"


def test_the_newest_tag_counts_with_the_commit_it_points_to() -> None:
    ls_remote = (
        f"{'1' * 40}\trefs/tags/v0.1.0\n"
        f"{TAG_OBJECT}\trefs/tags/v0.10.0\n"
        f"{NEW}\trefs/tags/v0.10.0^{{}}\n"
        f"{'2' * 40}\trefs/tags/v0.9.0\n"
        f"{'3' * 40}\trefs/tags/v1.0.0rc1\n"
        f"{'4' * 40}\trefs/tags/latest\n"
    )
    release = pin.newest_release(ls_remote)
    assert release
    assert (release.tag, release.sha) == ("v0.10.0", NEW)


def test_no_release_tag_is_no_release() -> None:
    assert pin.newest_release(f"{'4' * 40}\trefs/tags/latest\n") is None


@pytest.mark.parametrize("line", [SETTINGS, ACTION])
def test_an_older_pin_moves_to_the_release(line: str) -> None:
    assert pin.bump(line, RELEASE) == line.replace(OLD, NEW).replace("v0.2.0", "v0.3.0")


@pytest.mark.parametrize(
    "line",
    [
        SETTINGS.replace("v0.2.0", "v0.3.0"),  # current, or a commit between 0.3.0 and the next release
        SETTINGS.replace("v0.2.0", "v0.4.0"),  # newer than the newest tag
        SETTINGS.replace(" # v0.2.0", ""),  # no release named
        SETTINGS.replace(OLD, OLD[:12]),  # a short commit
        f"git+https://github.com/CodingSteve01/seamline@{OLD}\n# v0.2.0",  # the release on the next line
        SETTINGS.replace("v0.2.0", "v0.2.0rc1"),
    ],
)
def test_other_pins_stay(line: str) -> None:
    assert pin.bump(line, RELEASE) == line


def test_files_move_together_and_others_stay(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "settings.json").write_text(SETTINGS + "\n", encoding="utf-8")
    (tmp_path / "workflow.yml").write_text(ACTION + "\n", encoding="utf-8")
    (tmp_path / "other.txt").write_text("nothing pinned\n", encoding="utf-8")
    (tmp_path / "untracked.sh").write_text(SETTINGS + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "settings.json", "workflow.yml", "other.txt"], cwd=tmp_path, check=True)

    files = pin.tracked_files(tmp_path)
    assert pin.bump_files(files, RELEASE, write=False) == [tmp_path / "settings.json", tmp_path / "workflow.yml"]
    assert OLD in (tmp_path / "settings.json").read_text(encoding="utf-8")

    pin.bump_files(files, RELEASE, write=True)
    assert NEW in (tmp_path / "settings.json").read_text(encoding="utf-8")
    assert "v0.3.0" in (tmp_path / "workflow.yml").read_text(encoding="utf-8")
    assert OLD in (tmp_path / "untracked.sh").read_text(encoding="utf-8")
