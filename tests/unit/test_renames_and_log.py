from seamline.adapters.git import parse_log
from seamline.domain.model import RawCommit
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
