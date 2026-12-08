"""SARIF 2.1.0, for code-scanning annotations on pull requests (GitHub, Azure DevOps, GitLab)."""

from __future__ import annotations

import json
from collections.abc import Iterable

from seamline import __version__
from seamline.domain.model import Finding, Kind, Report

SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"


def render(report: Report, findings: Iterable[Finding]) -> str:
    chosen = list(findings)
    rules = sorted({f.detector: f.principle for f in chosen}.items())
    results = [
        {
            "ruleId": f.detector,
            "level": "error" if f.kind is Kind.RULE else "warning",
            "message": {"text": _message(f)},
            "locations": [
                {"physicalLocation": {"artifactLocation": {"uri": path}, "region": {"startLine": f.line or 1}}}
                for path in f.files[:1]
            ],
            "relatedLocations": [{"physicalLocation": {"artifactLocation": {"uri": path}}} for path in f.files[1:]],
            "partialFingerprints": {"seamline/v1": f.fingerprint},
            "properties": {"factor": f.factor, "legacy": f.legacy, **dict(f.evidence)},
        }
        for f in chosen
    ]
    run = {
        "tool": {
            "driver": {
                "name": "seamline",
                "version": __version__,
                "informationUri": "https://github.com/CodingSteve01/seamline",
                "rules": [_rule(rule, text) for rule, text in rules],
            }
        },
        "results": results,
        "invocations": [_invocation(report)],
    }
    return json.dumps({"$schema": SCHEMA, "version": "2.1.0", "runs": [run]}, indent=2, ensure_ascii=False)


def _invocation(report: Report) -> dict[str, object]:
    """SARIF's own place for "the tool did not do everything it was asked to": not successful, one note each."""
    notes = [
        {"level": "error", "message": {"text": f"{d} not checked: {r}"}, "descriptor": {"id": d}}
        for d, r in report.not_checked
    ]
    return {"executionSuccessful": report.complete, "toolExecutionNotifications": notes}


def _rule(rule: str, text: str) -> dict[str, object]:
    return {"id": rule, "shortDescription": {"text": text[:200]}, "fullDescription": {"text": text}}


def _message(f: Finding) -> str:
    detail = ", ".join(f"{k} {v}" for k, v in f.evidence.items())
    others = f" (with {', '.join(f.files[1:])})" if len(f.files) > 1 else ""
    return f"{f.principle} Factor {f.factor:.2f}{others}. {detail}"
