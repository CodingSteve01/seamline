"""History and sources are read once; later runs read only what changed."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from seamline.adapters import git, history, sources
from seamline.domain.model import RawCommit
from seamline.domain.paths import PathPolicy
from tests.conftest import Repo


@pytest.fixture
def small(repo: Repo) -> Repo:
    repo.commit("one", "a.ts")
    repo.commit("two", "a.ts", "b.ts")
    return repo


def test_second_run_reads_only_new_commits(small: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    assert [c.subject for c in history.load(small.path)] == ["two", "one"]
    small.commit("three", "b.ts")
    calls: list[str] = []
    original = git.log

    def counting_log(repo: str, revisions: str) -> list[RawCommit]:
        calls.append(revisions)
        return original(repo, revisions)

    monkeypatch.setattr(git, "log", counting_log)
    assert [c.subject for c in history.load(small.path)] == ["three", "two", "one"]
    assert [c.subject for c in history.load(small.path)] == ["three", "two", "one"]
    assert len(calls) == 1
    assert ".." in calls[0]


def test_rewritten_history_is_read_again_in_full(small: Repo) -> None:
    history.load(small.path)
    small.git("reset", "-q", "--hard", "HEAD~1")
    small.commit("other", "c.ts")
    assert [c.subject for c in history.load(small.path)] == ["other", "one"]


def test_sources_are_read_again_only_when_their_content_changed(small: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    policy = PathPolicy()
    assert {s.path: s.lines for s in sources.load(small.path, policy)} == {"a.ts": 2, "b.ts": 1}
    small.write("b.ts", "changed\ncontent\n")  # not the content of a.ts: equal blobs share one cache entry
    small.commit("grow")
    read: list[str] = []
    original = sources._read

    def counting_read(file: Path, blob: str) -> dict[str, Any] | None:
        read.append(file.name)
        return original(file, blob)

    monkeypatch.setattr(sources, "_read", counting_read)
    assert {s.path: s.lines for s in sources.load(small.path, policy)} == {"a.ts": 2, "b.ts": 2}
    assert read == ["b.ts"]
