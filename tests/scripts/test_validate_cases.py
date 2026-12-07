"""The case collection's cuts are claims: the test suite holds them, not only a manual run of the script."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType


def load(name: str) -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


cases = load("validate_cases")


def test_every_cycle_case_names_the_cut_it_expects(tmp_path: Path) -> None:
    spec = json.loads((cases.CASES / "cases.json").read_text(encoding="utf-8"))
    [group] = [g for g in spec["groups"] if g["dir"] == "structure"]
    results, _ = cases.score_group(group, tmp_path)
    judged = {r["id"]: r["cut_ok"] for r in results if "cut" in r}
    assert judged == {"cycle-small": True, "cycle-large": True, "cycle-via-forbidden": True}


def test_cut_of_reads_the_module_dependencies() -> None:
    finding = {"evidence": {"cut": "a -> b (1 imports, e.g. a/x.ts -> b/y.ts); c -> d (2 imports, forbidden, e.g. …)"}}
    assert cases.cut_of(finding) == ["a -> b", "c -> d"]
