from seamline.domain.baseline import new_or_worse, snapshot
from seamline.domain.detectors import rules
from seamline.domain.model import Finding, RuleMatch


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
    old = {finding(("a", "b"), 0.6).fingerprint: 0.6}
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
