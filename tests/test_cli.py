from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from mariadb_sql_lint import __version__
from mariadb_sql_lint.cli import main

SQL = Path(__file__).parent / "sql"


def run(*args: str, stdin: str = "") -> tuple[int, str]:
    out = io.StringIO()
    code = main(list(args), stdin=io.StringIO(stdin), stdout=out)
    return code, out.getvalue()


def test_text_report_vi() -> None:
    code, out = run(str(SQL / "bad.sql"))
    assert code == 1
    assert "bad.sql:23:23: cảnh báo MDB007 [drop-column] Xoá cột `legacy_code` của `customers`" in out
    assert out.rstrip().endswith("14 vấn đề trong 1 file: 13 cảnh báo, 1 lưu ý")


def test_directory_and_clean_exit() -> None:
    code, out = run("--lang", "en", "--disable", "MDB001,drop-table", "--disable", "MDB002", str(SQL / "good.sql"))
    assert code == 0
    assert out == "No problems found.\n"
    code, out = run("--fail-on", "error", str(SQL))
    assert code == 0
    assert "2 file(s)" not in out


def test_json_and_stdin() -> None:
    code, out = run("--format", "json", "--fail-on", "never", stdin="DROP TABLE x;")
    assert code == 0
    assert json.loads(out) == [
        {
            "rule": "MDB008",
            "name": "drop-table",
            "severity": "warning",
            "path": "<stdin>",
            "line": 1,
            "column": 1,
            "message": "DROP bảng `x`: dữ liệu mất vĩnh viễn.",
            "hint": json.loads(out)[0]["hint"],
        }
    ]


def test_sarif(tmp_path: Path) -> None:
    target = tmp_path / "report.sarif"
    code = main(["--format", "sarif", "--lang", "en", "-o", str(target), str(SQL / "bad.sql")])
    assert code == 1
    doc = json.loads(target.read_text(encoding="utf-8"))
    assert doc["version"] == "2.1.0"
    run0 = doc["runs"][0]
    assert run0["tool"]["driver"]["version"] == __version__
    assert len(run0["tool"]["driver"]["rules"]) == 11
    levels = {r["level"] for r in run0["results"]}
    assert levels == {"warning", "note"}
    loc = run0["results"][0]["locations"][0]["physicalLocation"]
    assert loc["artifactLocation"]["uri"].endswith("tests/sql/bad.sql")
    assert loc["region"] == {"startLine": 2, "startColumn": 11}


def test_errors_and_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert run("--disable", "NOPE")[0] == 2
    assert run("missing.sql")[0] == 2
    code, out = run("--list-rules", "--lang", "en")
    assert code == 0
    assert out.splitlines()[0].startswith("MDB001  missing-primary-key")
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out
