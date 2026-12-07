"""Scores seamline against the annotated synthetic cases in docs/validation/.

Every group under docs/validation/cases/ is copied into a temporary git repository, analysed with its own
seamline.toml, and each labelled case is compared with the findings: a real case that is reported is a true
positive, a false case that is reported a false positive, and so on. Prints a table per detector and the
findings no case covers, so noise outside the labels stays visible. A cycle case may name the cut it expects; a
wrong cut ends the run with exit 1.

    uv run python scripts/validate_cases.py            # table
    uv run python scripts/validate_cases.py --json     # one JSON object
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "docs" / "validation"


def build_repo(source: Path, target: Path, filler: int) -> None:
    """Filler: plain C# classes with one dependency each, so hub ranks are taken among many ordinary files."""
    shutil.copytree(source, target)
    if filler:
        (target / "Filler").mkdir()
    for index in range(filler):
        text = (
            f"using Shop.Orders;\n\nnamespace Filler.N{index};\n\n"
            f"public sealed class Filler{index}\n{{\n    public Error? Last {{ get; set; }}\n}}\n"
        )
        (target / "Filler" / f"Filler{index}.cs").write_text(text, encoding="utf-8")
    git = ["git", "-C", str(target), "-c", "user.email=v@example.test", "-c", "user.name=v"]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "cases"], check=True)


def analyse(repo: Path) -> list[dict[str, Any]]:  # Any: the JSON report as seamline writes it
    command = [sys.executable, "-m", "seamline", "--repo", str(repo), "--json"]
    output = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    findings: list[dict[str, Any]] = json.loads(output)["findings"]
    return findings


def names(finding: dict[str, Any], case: dict[str, Any]) -> bool:  # Any: JSON objects
    if finding["detector"] != case["detector"]:
        return False
    if "line" in case and finding["line"] != case["line"]:
        return False
    if finding["detector"] == "forbidden-dependency":  # files: the source, then what it must not use
        return bool(finding["files"]) and finding["files"][0] == case["file"]
    return any(path == case["file"] or path.startswith(case["file"].rstrip("/") + "/") for path in finding["files"])


def cut_of(finding: dict[str, Any]) -> list[str]:  # Any: JSON
    """The module dependencies a cycle's cut names: `a -> b (3 imports, e.g. …); c -> d (…)`."""
    return sorted(part.split(" (")[0] for part in str(finding["evidence"].get("cut", "")).split("; ") if part)


def score_group(group: dict[str, Any], workdir: Path) -> tuple[list[dict[str, Any]], list[str]]:  # Any: JSON
    repo = workdir / group["dir"]
    build_repo(CASES / "cases" / group["dir"], repo, group.get("filler", 0))
    findings = analyse(repo)
    results = []
    for case in group["cases"]:
        hits = [f for f in findings if names(f, case)]
        result = {**case, "hits": len(hits)}
        if "cut" in case:
            result["cut_ok"] = any(cut_of(f) == sorted(case["cut"]) for f in hits)
        results.append(result)
    covered = {id(f) for case in group["cases"] for f in findings if names(f, case)}
    unlabelled = [
        f"{group['dir']}: {f['detector']} {', '.join(f['files'][:2])}" for f in findings if id(f) not in covered
    ]
    return results, unlabelled


def table(results: list[dict[str, Any]]) -> dict[str, dict[str, float]]:  # Any: JSON
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for case in results:
        hit = case["hits"] > 0
        kind = {(True, True): "tp", (True, False): "fn", (False, True): "fp", (False, False): "tn"}
        counts[case["detector"]][kind[case["truth"] == "real", hit]] += 1
        counts[case["detector"]]["duplicates"] += max(case["hits"] - 1, 0)
    rows: dict[str, dict[str, float]] = {}
    for detector, c in sorted(counts.items()):
        reported, real = c["tp"] + c["fp"], c["tp"] + c["fn"]
        rows[detector] = {
            **{k: float(c[k]) for k in ("tp", "fp", "fn", "tn", "duplicates")},
            "precision": round(c["tp"] / reported, 2) if reported else float("nan"),
            "recall": round(c["tp"] / real, 2) if real else float("nan"),
        }
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    spec = json.loads((CASES / "cases.json").read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []  # Any: JSON
    unlabelled: list[str] = []
    with tempfile.TemporaryDirectory() as workdir:
        for group in spec["groups"]:
            group_results, group_unlabelled = score_group(group, Path(workdir))
            results += group_results
            unlabelled += group_unlabelled
    rows = table(results)
    wrong_cut = any(case.get("cut_ok") is False for case in results)  # a cut is a claim: wrong fails the run
    if args.json:
        print(json.dumps({"detectors": rows, "cases": results, "unlabelled": unlabelled}, indent=1))
        return 1 if wrong_cut else 0
    print(f"{'detector':38} {'tp':>3} {'fp':>3} {'fn':>3} {'tn':>3} {'dup':>4} {'precision':>9} {'recall':>6}")
    for detector, r in rows.items():
        counts = " ".join(f"{int(r[k]):>3}" for k in ("tp", "fp", "fn", "tn"))
        print(f"{detector:38} {counts} {int(r['duplicates']):>4} {r['precision']:>9} {r['recall']:>6}")
    for case in results:
        mark = {(True, True): "ok  ", (True, False): "MISS", (False, True): "NOIS", (False, False): "ok  "}
        cut = "" if "cut_ok" not in case else "  cut ok" if case["cut_ok"] else "  CUT WRONG"
        print(
            f"  {mark[case['truth'] == 'real', case['hits'] > 0]} {case['id']:22} hits={case['hits']}{cut}"
            f"  {case['note']}"
        )
    if unlabelled:
        print("findings no case covers:")
        print("\n".join(f"  {line}" for line in unlabelled))
    return 1 if wrong_cut else 0


if __name__ == "__main__":
    raise SystemExit(main())
