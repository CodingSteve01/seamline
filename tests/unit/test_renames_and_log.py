from seamline.adapters.git import parse_log
from seamline.domain.history import aggregate
from seamline.domain.model import Commit, RawCommit
from seamline.domain.paths import PathPolicy
from seamline.domain.renames import follow_renames, resolve_rename


def test_rename_with_braces_resolves_to_new_path() -> None:
    assert resolve_rename("app/{old => new}/x.ts") == ("app/new/x.ts", "app/old/x.ts")
    assert resolve_rename("a.ts => b.ts") == ("b.ts", "a.ts")
    assert resolve_rename("plain.ts") == ("plain.ts", None)


def test_older_commits_are_relabelled_with_the_current_name() -> None:
    newest_first = [
        RawCommit("3", 30, "edit", (("src/new.ts", 2),)),
        RawCommit("2", 20, "rename", (("src/{old.ts => new.ts}", 0),)),
        RawCommit("1", 10, "create", (("src/old.ts", 5),)),
    ]
    assert [list(c.files) for c in follow_renames(newest_first)] == [["src/new.ts"]] * 3
    assert [c.sha for c in follow_renames(newest_first, cutoff=20)] == ["3", "2"]


def test_parse_log_reads_header_and_numstat_lines() -> None:
    output = "@a\x1f10\x1ffeat: x\n\n3\t1\tsrc/a.ts\n-\t-\timg.png\n@b\x1f5\x1finit\n"
    assert parse_log(output) == [
        RawCommit("a", 10, "feat: x", (("src/a.ts", 4), ("img.png", 0))),
        RawCommit("b", 5, "init", ()),
    ]


def test_a_large_pull_request_counts_as_a_change_but_not_for_pairs() -> None:
    """Squash-merged pull requests can touch 100 files: each file did change, but pairs from them say little."""
    small = Commit("s", "PROJ-1001 small", {"a/x.ts": 1, "b/y.ts": 1})
    large = Commit("l", "PROJ-1002 large", {f"c/f{i}.ts": 1 for i in range(60)} | {"a/x.ts": 1})
    mechanical = Commit("m", "format", {f"d/g{i}.ts": 1 for i in range(500)} | {"a/x.ts": 1})
    facts = aggregate([small, large, mechanical], PathPolicy(), 0, max_changeset=40, bulk_changeset=400)
    assert facts.revisions["a/x.ts"] == 2
    assert facts.paired_revisions["a/x.ts"] == 1
    assert facts.tickets["a/x.ts"] == {"PROJ-1001", "PROJ-1002"}
    assert facts.changed_together("a/x.ts", "c/f1.ts") == 0
    assert (facts.commits_used, facts.commits_unpaired, facts.commits_skipped_bulk) == (2, 1, 1)
