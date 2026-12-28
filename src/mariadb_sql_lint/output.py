"""Text, JSON and SARIF reports."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from typing import Any

from . import __version__
from .linter import Finding
from .rules import RULES, Lang

INFO_URI = "https://github.com/thanhan92f1/mariadb-sql-lint-vi"
_LABELS = {
    "vi": {"error": "lỗi", "warning": "cảnh báo", "info": "lưu ý", "hint": "gợi ý", "none": "Không có vấn đề."},
    "en": {"error": "error", "warning": "warning", "info": "info", "hint": "hint", "none": "No problems found."},
}


def text_report(findings: Sequence[Finding], lang: Lang, files: int) -> str:
    labels = _LABELS[lang]
    lines: list[str] = []
    for f in findings:
        lines.append(f"{f.path}:{f.line}:{f.col}: {labels[f.severity]} {f.rule.id} [{f.rule.name}] {f.message}")
        lines.append(f"    {labels['hint']}: {f.hint}")
    counts = Counter(f.severity for f in findings)
    if findings:
        summary = ", ".join(f"{counts[s]} {labels[s]}" for s in ("error", "warning", "info") if counts[s])
        if lang == "en":
            lines.append(f"{len(findings)} problem(s) in {files} file(s): {summary}")
        else:
            lines.append(f"{len(findings)} vấn đề trong {files} file: {summary}")
    else:
        lines.append(labels["none"])
    return "\n".join(lines) + "\n"


def json_report(findings: Sequence[Finding]) -> str:
    items = [
        {
            "rule": f.rule.id,
            "name": f.rule.name,
            "severity": f.severity,
            "path": f.path,
            "line": f.line,
            "column": f.col,
            "message": f.message,
            "hint": f.hint,
        }
        for f in findings
    ]
    return json.dumps(items, ensure_ascii=False, indent=2) + "\n"


_SARIF_LEVEL = {"error": "error", "warning": "warning", "info": "note"}


def sarif_report(findings: Sequence[Finding], lang: Lang) -> str:
    rules: list[dict[str, Any]] = [
        {
            "id": r.id,
            "name": r.name,
            "shortDescription": {"text": r.title(lang)},
            "help": {"text": r.hint(lang)},
            "helpUri": f"{INFO_URI}#{r.id.lower()}",
            "defaultConfiguration": {"level": _SARIF_LEVEL[r.severity]},
        }
        for r in RULES
    ]
    index = {r.id: i for i, r in enumerate(RULES)}
    results = [
        {
            "ruleId": f.rule.id,
            "ruleIndex": index[f.rule.id],
            "level": _SARIF_LEVEL[f.severity],
            "message": {"text": f"{f.message} {f.hint}"},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": f.path.replace("\\", "/")},
                        "region": {"startLine": f.line, "startColumn": f.col},
                    }
                }
            ],
        }
        for f in findings
    ]
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "mariadb-sql-lint-vi",
                        "version": __version__,
                        "informationUri": INFO_URI,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
