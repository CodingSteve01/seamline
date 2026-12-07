"""The report for machines. Stable keys; findings carry their fingerprint for baselines and annotations."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict

from seamline.domain.model import Finding, Report


def render(report: Report, findings: Iterable[Finding]) -> str:
    return json.dumps(
        {
            "repo": report.repo,
            "history": asdict(report.history),
            "structure": asdict(report.structure),
            "findings": [
                {
                    "fingerprint": f.fingerprint,
                    "detector": f.detector,
                    "kind": f.kind.value,
                    "factor": f.factor,
                    "files": list(f.files),
                    "line": f.line,
                    "legacy": f.legacy,
                    "evidence": dict(f.evidence),
                    "principle": f.principle,
                }
                for f in findings
            ],
            "mirrors": [list(m) for m in report.mirrors],
        },
        indent=2,
        ensure_ascii=False,
    )
