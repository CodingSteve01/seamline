import json
from dataclasses import replace
from pathlib import Path

from seamline.adapters import baseline_file
from seamline.domain.baseline import Accepted, new_or_worse, part_key, snapshot
from seamline.domain.detectors import cycles, rules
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


def test_a_baseline_before_version_4_knows_no_dependencies_of_a_cycle(tmp_path: Path) -> None:
    """Up to version 3 a cycle's parts were its file imports: compared with dependencies, every one would look new."""
    known = [("billing/b.ts", "orders/a.ts"), ("orders/a.ts", "billing/b.ts")]
    before = cycle(known)
    path = tmp_path / "baseline.json"
    version_3 = {"version": 3, "findings": {before.fingerprint: [1.0, 2, "rule", [part_key("x -> y")]]}}
    path.write_text(json.dumps(version_3), encoding="utf-8")
    assert new_or_worse([before], baseline_file.read(str(path))) == []
