"""Command line interface."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from . import __version__
from .linter import Finding, Options, lint_text
from .output import json_report, sarif_report, text_report
from .rules import RULES, SEVERITY_ORDER, Lang, resolve_rule


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mariadb-sql-lint-vi",
        description="Lint MariaDB migration scripts (Vietnamese/English messages).",
    )
    p.add_argument("paths", nargs="*", help="SQL files or directories (default: standard input)")
    p.add_argument("--lang", choices=["vi", "en"], default="vi", help="message language (default vi)")
    p.add_argument("--format", choices=["text", "json", "sarif"], default="text", help="output format")
    p.add_argument("--output", "-o", help="write the report to this file")
    p.add_argument(
        "--disable",
        action="append",
        default=[],
        metavar="RULES",
        help="comma-separated rule ids or names to turn off (repeatable)",
    )
    p.add_argument(
        "--fail-on",
        choices=["error", "warning", "info", "never"],
        default="warning",
        help="exit 1 when a finding of this severity or worse exists (default warning)",
    )
    p.add_argument("--list-rules", action="store_true", help="print the rules and exit")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _files(paths: Sequence[str]) -> list[Path]:
    out: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            out.extend(sorted(x for x in p.rglob("*.sql") if x.is_file()))
        else:
            out.append(p)
    return out


def main(argv: Sequence[str] | None = None, stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    out = stdout or sys.stdout
    args = _parser().parse_args(argv)
    lang: Lang = args.lang
    if args.list_rules:
        for r in RULES:
            out.write(f"{r.id}  {r.name:<30} {r.severity:<8} {r.title(lang)}\n")
        return 0
    disabled: set[str] = set()
    for chunk in args.disable:
        for key in filter(None, (k.strip() for k in chunk.split(","))):
            rule = resolve_rule(key)
            if rule is None:
                sys.stderr.write(f"error: unknown rule {key!r}\n")
                return 2
            disabled.add(rule.id)
    options = Options(lang=lang, disabled=frozenset(disabled))
    findings: list[Finding] = []
    files = _files(args.paths)
    try:
        if not args.paths:
            findings = lint_text((stdin or sys.stdin).read(), "<stdin>", options)
        for path in files:
            findings.extend(lint_text(path.read_text(encoding="utf-8-sig"), path.as_posix(), options))
    except (OSError, UnicodeDecodeError) as e:
        sys.stderr.write(f"error: {e}\n")
        return 2
    if args.format == "json":
        report = json_report(findings)
    elif args.format == "sarif":
        report = sarif_report(findings, lang)
    else:
        report = text_report(findings, lang, max(len(files), 1))
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
    else:
        out.write(report)
    if args.fail_on != "never":
        limit = SEVERITY_ORDER[args.fail_on]
        if any(SEVERITY_ORDER[f.severity] >= limit for f in findings):
            return 1
    return 0
