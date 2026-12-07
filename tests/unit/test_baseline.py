from seamline.domain.baseline import new_or_worse, snapshot
from seamline.domain.model import Finding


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
