import json
from dataclasses import replace
from pathlib import Path

from seamline.adapters import baseline_file
from seamline.domain.baseline import Accepted, counts, new_or_worse, part_key, snapshot, unjudged
from seamline.domain.detectors import cycles, rules, static_collaborator
from seamline.domain.languages import outline_of
from seamline.domain.model import Finding, Kind, RuleMatch
from seamline.domain.structure import Graph


def finding(files: tuple[str, ...], factor: float) -> Finding:
    return Finding("clone", files, factor, "p", {})


def test_known_findings_pass_and_new_or_clearly_worse_ones_block() -> None:
    known, worse, new = finding(("a", "b"), 0.6), finding(("c", "d"), 0.7), finding(("e", "f"), 0.5)
    baseline = snapshot([known, finding(("c", "d"), 0.6)])
    assert new_or_worse([finding(("a", "b"), 0.62), worse, new], baseline) == [worse, new]


def test_fingerprint_ignores_file_order_and_factor() -> None:
    assert finding(("b", "a"), 0.1).fingerprint == finding(("a", "b"), 0.9).fingerprint
    assert finding(("a", "b"), 0.1).fingerprint != Finding("co-change", ("a", "b"), 0.1, "p", {}).fingerprint


def test_a_cycle_that_gains_imports_is_worse_although_modules_and_factor_stay() -> None:
    before = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, weight=2)
    after = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, weight=3)
    same = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, weight=2)
    baseline = snapshot([before])
    assert new_or_worse([after], baseline) == [after]
    assert new_or_worse([same], baseline) == []


def test_an_old_baseline_without_weights_still_works() -> None:
    old = {finding(("a", "b"), 0.6).fingerprint: Accepted(0.6)}
    grown = Finding("clone", ("a", "b"), 0.6, "p", {}, weight=9)
    assert new_or_worse([grown], old) == []


def test_a_cycle_that_swaps_an_import_for_a_new_one_is_worse() -> None:
    """Same modules, same number of imports, but one of them is new: the edit added a dependency."""
    before = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, weight=2, parts=("a -> b", "b -> a"))
    swapped = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, weight=2, parts=("a -> b", "c -> a"))
    fewer = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, weight=1, parts=("a -> b",))
    baseline = snapshot([before])
    assert new_or_worse([swapped], baseline) == [swapped]
    assert new_or_worse([fewer], baseline) == []


def test_a_second_identical_rule_violation_in_the_same_file_is_new() -> None:
    once = rules.detect([RuleMatch("ui-saves-model", "ui/A.kt", 10, "r.save()", "m")])
    twice = rules.detect([RuleMatch("ui-saves-model", "ui/A.kt", 10, "r.save()", "m"),
                          RuleMatch("ui-saves-model", "ui/A.kt", 20, "r.save()", "m")])  # fmt: skip
    assert len(twice) == 2
    assert [f.line for f in new_or_worse(twice, snapshot(once))] == [20]


def test_a_match_inside_another_match_of_the_same_rule_is_one_finding() -> None:
    outer = RuleMatch("ui-raw-sql", "ui/A.kt", 5, 'h.writableDatabase.execSQL("DELETE")', "m", "error")
    inner = RuleMatch("ui-raw-sql", "ui/A.kt", 5, "h.writableDatabase", "m", "error")
    other_line = RuleMatch("ui-raw-sql", "ui/A.kt", 9, "h.writableDatabase", "m", "error")
    found = rules.detect([inner, outer, other_line])
    assert [(f.line, f.evidence["code"]) for f in found] == [
        (5, 'h.writableDatabase.execSQL("DELETE")'),
        (9, "h.writableDatabase"),
    ]


def test_a_signal_that_became_a_fact_is_worse() -> None:
    """A cycle accepted while it needed an inferred edge now holds on verified edges alone: it may block now."""
    signal = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, Kind.SMELL, weight=2, parts=("a -> b", "b -> a"))
    fact = replace(signal, kind=Kind.RULE)
    assert new_or_worse([fact], snapshot([signal])) == [fact]
    assert new_or_worse([signal], snapshot([fact])) == []


def test_a_baseline_without_kinds_does_not_escalate() -> None:
    """Version 2 did not store the kind: unknown is not a signal, so nothing escalates."""
    fact = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, Kind.RULE, weight=2, parts=("a -> b",))
    old = {fact.fingerprint: Accepted(1.0, 2, frozenset(map(part_key, fact.parts)))}
    assert new_or_worse([fact], old) == []


def test_the_baseline_file_keeps_the_kind_and_reads_version_2(tmp_path: Path) -> None:
    signal = Finding("cycle", ("billing", "orders"), 1.0, "p", {}, Kind.SMELL, weight=2, parts=("a -> b",))
    fact = replace(signal, kind=Kind.RULE)
    path = str(tmp_path / "baseline.json")
    baseline_file.write(path, snapshot([signal]))
    assert new_or_worse([fact], baseline_file.read(path)) == [fact]
    version_2 = {"version": 2, "findings": {signal.fingerprint: [1.0, 2, [part_key("a -> b")]]}}
    Path(path).write_text(json.dumps(version_2), encoding="utf-8")
    assert new_or_worse([fact], baseline_file.read(path)) == []
    assert new_or_worse([replace(fact, parts=("c -> d",))], baseline_file.read(path)) == []  # parts were file imports
    version_1 = {"version": 1, "findings": {signal.fingerprint: 1.0}}
    Path(path).write_text(json.dumps(version_1), encoding="utf-8")
    assert new_or_worse([replace(fact, weight=9)], baseline_file.read(path)) == []


def cycle(imports: list[tuple[str, str]]) -> Finding:
    g = Graph()
    for a, b in imports:
        g.add(a, b)
    [found] = cycles.detect(g, {f: f.split("/")[0] for pair in imports for f in pair})
    return found


def test_a_cycle_is_worse_only_when_it_is_harder_to_break() -> None:
    """billing -> orders (2 imports) and orders -> billing (1 import, the cut). Another import along billing -> orders
    leaves the cut as it was; one along the cut, or a new dependency between the modules, makes it harder to break."""
    known = [("billing/b.ts", "orders/a.ts"), ("billing/c.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts")]
    baseline = snapshot([cycle(known)])
    off_cut = cycle([*known, ("billing/d.ts", "orders/e.ts")])
    swapped = cycle([*known[1:], ("billing/d.ts", "orders/e.ts")])
    on_cut = cycle([*known, ("orders/e.ts", "billing/b.ts")])
    assert new_or_worse([off_cut, swapped], baseline) == []
    assert new_or_worse([on_cut], baseline) == [on_cut]
    three = [("billing/b.ts", "orders/a.ts"), ("orders/a.ts", "shop/s.ts"), ("shop/s.ts", "billing/b.ts")]
    new_dependency = cycle([*three, ("orders/a.ts", "billing/c.ts")])
    assert new_or_worse([new_dependency], snapshot([cycle(three)])) == [new_dependency]


def write_version_3(path: Path, accepted: Finding) -> None:
    """What version 3 stored for a cycle: total imports as weight, a key per file import as parts."""
    keys = sorted(part_key(f"{a}/x.ts -> {b}/x.ts") for a, b in (p.split(" -> ") for p in accepted.parts))
    row = [1.0, len(keys), "rule", keys]
    path.write_text(json.dumps({"version": 3, "findings": {accepted.fingerprint: row}}), encoding="utf-8")


def test_a_cycle_against_a_baseline_before_version_4_is_unjudged_not_passed(tmp_path: Path) -> None:
    """Version 3 stored file imports and their count, not dependencies and the cut's cost: it can neither confirm
    nor rule out that a cycle got harder to break. Unjudged, so the run is incomplete until the baseline is rewritten
    from the reference branch, and never silently passed."""
    known = [("billing/b.ts", "orders/a.ts"), ("billing/c.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts")]
    path = tmp_path / "baseline.json"
    write_version_3(path, cycle(known))
    old = baseline_file.read(str(path))
    new_dependency = cycle([*known, ("billing/b.ts", "orders/x.ts"), ("orders/x.ts", "billing/d.ts")])
    costlier_cut = cycle([*known, ("orders/e.ts", "billing/b.ts")])
    unchanged = cycle(known)
    for finding in (new_dependency, costlier_cut, unchanged):
        assert new_or_worse([finding], old) == []
        assert unjudged([finding], old) == [finding]
    clone = Finding("clone", ("a", "b"), 0.6, "p", {}, weight=3)
    assert unjudged([clone], {clone.fingerprint: Accepted(0.6, 3, stale=True)}) == []  # only parts changed meaning
    assert unjudged([unchanged], snapshot([unchanged])) == []


def test_inside_a_large_cycle_only_a_costlier_cut_is_worse() -> None:
    """Four modules, cut alpha -> beta (1) and delta -> gamma (3), as in the cycle detector's tests."""
    large = [
        ("alpha/a.ts", "beta/b.ts"),
        ("beta/b.ts", "gamma/g1.ts"),
        *[(f"gamma/g{i}.ts", f"delta/d{i}.ts") for i in (1, 2, 3)],
        *[(f"delta/d{i}.ts", f"gamma/g{i}.ts") for i in (1, 2, 3)],
        *[(f"gamma/g{i}.ts", "alpha/a.ts") for i in (1, 2, 3)],
    ]
    baseline = snapshot([cycle(large)])
    along_kept = cycle([*large, ("gamma/g4.ts", "alpha/a.ts"), ("beta/b2.ts", "gamma/g2.ts")])
    other_cut_as_cheap = cycle([*large, ("delta/d4.ts", "gamma/g1.ts")])  # gamma -> delta, 3 imports, now cuts
    costlier = cycle([*large, ("alpha/a2.ts", "beta/b.ts"), ("beta/b2.ts", "gamma/g1.ts")])  # 1 became 2 everywhere
    assert new_or_worse([along_kept, other_cut_as_cheap], baseline) == []
    assert new_or_worse([costlier], baseline) == [costlier]


def test_a_cut_that_moves_to_another_dependency_at_the_same_cost_is_not_worse() -> None:
    before = cycle([("billing/b.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts"), ("orders/c.ts", "billing/b.ts")])
    moved = cycle([("billing/b.ts", "orders/a.ts"), ("billing/d.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts")])
    assert before.evidence["cut"] != moved.evidence["cut"]
    assert new_or_worse([moved], snapshot([before])) == []


def test_fewer_imports_inside_a_cycle_are_not_worse() -> None:
    before = cycle([("billing/b.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts"), ("orders/c.ts", "billing/b.ts")])
    lighter = cycle([("billing/b.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts")])
    assert new_or_worse([lighter], snapshot([before])) == []


def test_a_new_sub_cycle_between_the_same_modules_is_worse() -> None:
    """shop -> billing closes billing <-> shop inside the known three-module cycle: a new dependency."""
    three = [("billing/b.ts", "orders/a.ts"), ("orders/a.ts", "shop/s.ts"), ("shop/s.ts", "billing/b.ts")]
    sub_cycle = cycle([*three, ("billing/c.ts", "shop/t.ts")])
    assert sub_cycle.files == cycle(three).files
    assert new_or_worse([sub_cycle], snapshot([cycle(three)])) == [sub_cycle]


def counted(identity: str, files: tuple[str, ...] = ("shop/Prices.cs",)) -> Finding:
    return Finding("static-collaborator", files, 1.0, "p", {}, identity=identity, counted=True)


def test_a_counted_finding_whose_identity_changed_is_not_new() -> None:
    """Renaming the helper changes its identity, not the number of collaborators taken statically in the file."""
    before = [counted("Prices.Total")]
    assert new_or_worse([counted("Prices.Sum")], snapshot(before), counts(before)) == []


def test_a_second_counted_finding_in_an_accepted_file_is_new() -> None:
    before = [counted("Prices.Total")]
    second = counted("Prices.Net")
    assert new_or_worse([counted("Prices.Total"), second], snapshot(before), counts(before)) == [second]
    assert new_or_worse([counted("Prices.Net", ("shop/Other.cs",))], snapshot(before), counts(before)) != []


def test_counts_are_written_and_read_with_the_baseline(tmp_path: Path) -> None:
    file = str(tmp_path / "baseline.json")
    found = [counted("Prices.Total"), counted("Prices.Net"), finding(("a", "b"), 0.5)]
    baseline_file.write(file, snapshot(found), counts(found))
    assert baseline_file.read_counts(file) == counts(found)
    assert list(counts(found).values()) == [2]


def test_a_new_overload_of_an_accepted_static_helper_is_new() -> None:
    """Two overloads share class and method name; a second one in the file is still a second collaborator."""
    one = "class Prices { static void Run(IOrderService service) { } }"
    two = "class Prices { static void Run(IOrderService service) { } static void Run(IPaymentService service) { } }"
    rule = static_collaborator.StaticCollaboratorRule(severity="fact")
    before = static_collaborator.detect({"shop/Prices.cs": outline_of("shop/Prices.cs", one)}, rule)
    after = static_collaborator.detect({"shop/Prices.cs": outline_of("shop/Prices.cs", two)}, rule)
    assert len({f.fingerprint for f in after}) == 2
    assert [f.evidence["parameter"] for f in new_or_worse(after, snapshot(before), counts(before))] == [
        "IPaymentService service"
    ]


def test_a_known_fingerprint_found_more_often_than_accepted_is_new() -> None:
    before = [counted("Prices.Run")]
    assert len(new_or_worse([counted("Prices.Run"), counted("Prices.Run")], snapshot(before), counts(before))) == 1


def test_a_renamed_counted_finding_that_became_a_fact_is_worse() -> None:
    before = [counted("Prices.Total")]
    renamed_fact = replace(counted("Prices.Sum"), kind=Kind.RULE)
    assert new_or_worse([renamed_fact], snapshot(before), counts(before)) == [renamed_fact]
    assert new_or_worse([replace(counted("Prices.Total"), kind=Kind.RULE)], snapshot(before), counts(before)) != []
