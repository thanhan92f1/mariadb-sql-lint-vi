from __future__ import annotations

from pathlib import Path

import pytest

from mariadb_sql_lint import Options, lint_text
from mariadb_sql_lint.tokens import tokenize

SQL = Path(__file__).parent / "sql"


def rules(src: str, **kw: object) -> list[tuple[int, str]]:
    return [(f.line, f.rule.id) for f in lint_text(src, options=Options(**kw))]  # type: ignore[arg-type]


def test_bad_file_findings() -> None:
    found = [(f.line, f.rule.id, f.severity) for f in lint_text((SQL / "bad.sql").read_text(encoding="utf-8"))]
    assert found == [
        (2, "MDB002", "warning"),
        (4, "MDB001", "warning"),
        (7, "MDB002", "warning"),
        (7, "MDB002", "warning"),
        (9, "MDB011", "warning"),
        (12, "MDB003", "warning"),
        (13, "MDB011", "warning"),
        (14, "MDB009", "warning"),
        (17, "MDB005", "info"),
        (17, "MDB006", "warning"),
        (20, "MDB004", "warning"),
        (23, "MDB007", "warning"),
        (25, "MDB008", "warning"),
        (27, "MDB010", "warning"),
    ]


def test_good_file_is_clean() -> None:
    assert lint_text((SQL / "good.sql").read_text(encoding="utf-8")) == []


def test_messages_in_both_languages() -> None:
    src = "ALTER TABLE t DROP COLUMN c, ALGORITHM=INPLACE, LOCK=NONE;"
    vi = lint_text(src)[0]
    en = lint_text(src, options=Options(lang="en"))[0]
    assert vi.message == "Xoá cột `c` của `t`: dữ liệu mất vĩnh viễn."
    assert en.message == "Drops column `c` of `t`: the data is lost."
    assert "hai bước" in vi.hint and "two steps" in en.hint


@pytest.mark.parametrize(
    ("src", "expected"),
    [
        ("CREATE TABLE t (id INT PRIMARY KEY, amount FLOAT);", [(1, "MDB003")]),
        ("CREATE TABLE t (id INT PRIMARY KEY, soTien DOUBLE, ratio DOUBLE);", [(1, "MDB003")]),
        ("CREATE TABLE t (id INT PRIMARY KEY, gia_ban REAL);", [(1, "MDB003")]),
        ("CREATE TABLE t (id INT PRIMARY KEY, latitude DOUBLE);", []),
        ("CREATE TABLE t (id INT, PRIMARY KEY (id)) CHARACTER SET = utf8mb3;", [(1, "MDB002")]),
        ("CREATE TABLE t (id INT PRIMARY KEY, n VARCHAR(5) CHARACTER SET utf8mb4);", []),
        ("CREATE TABLE t2 LIKE t;", []),
        ("CREATE TABLE t2 AS SELECT * FROM t;", []),
        ("CREATE TEMPORARY TABLE tmp (id INT);", [(1, "MDB001")]),
        ("ALTER TABLE t ADD COLUMN c INT NOT NULL AUTO_INCREMENT, ALGORITHM=COPY, LOCK=SHARED;", []),
        ("ALTER TABLE t ADD c INT AS (a + 1) VIRTUAL, ALGORITHM=INSTANT, LOCK=NONE;", []),
        ("ALTER TABLE t ADD (a INT NOT NULL, b INT NULL), ALGORITHM=INSTANT, LOCK=NONE;", [(1, "MDB006")]),
        ("ALTER TABLE t ADD COLUMN c INT, LOCK=NONE;", [(1, "MDB005")]),
        ("ALTER TABLE t DROP INDEX i, DROP FOREIGN KEY f, ALGORITHM=INPLACE, LOCK=NONE;", []),
        ("ALTER TABLE t CHANGE old_name `desc` TEXT, ALGORITHM=INPLACE, LOCK=NONE;", [(1, "MDB011")]),
        ("ALTER TABLE t RENAME COLUMN a TO `group`, ALGORITHM=INSTANT, LOCK=NONE;", [(1, "MDB011")]),
        ("TRUNCATE TABLE t;", [(1, "MDB008")]),
        ("DROP TABLE a, b;", [(1, "MDB008"), (1, "MDB008")]),
        ("DROP TEMPORARY TABLE tmp;", []),
        ("CREATE VIEW v AS SELECT * FROM t;", [(1, "MDB010")]),
        ("CREATE VIEW v AS SELECT (SELECT COUNT(*) FROM u) AS n FROM t;", []),
        ("CREATE DEFINER=`app`@`%` SQL SECURITY INVOKER VIEW v AS SELECT t.* FROM t;", [(1, "MDB010")]),
        ("INSERT INTO t (`order`) VALUES ('DROP TABLE x; ALTER TABLE y')", []),
    ],
)
def test_rules(src: str, expected: list[tuple[int, str]]) -> None:
    assert rules(src) == expected


def test_foreign_key_index_from_later_create_index() -> None:
    src = """
CREATE TABLE a (id INT PRIMARY KEY, b_id INT, FOREIGN KEY (b_id) REFERENCES b (id));
CREATE INDEX idx_b ON a (b_id);
"""
    assert rules(src) == []


def test_foreign_key_on_altered_table_is_info() -> None:
    src = "ALTER TABLE a ADD CONSTRAINT fk FOREIGN KEY (b_id) REFERENCES b (id), ALGORITHM=INPLACE, LOCK=NONE;"
    findings = lint_text(src)
    assert [(f.rule.id, f.severity) for f in findings] == [("MDB009", "info")]
    src2 = (
        "ALTER TABLE a ADD KEY idx_b (b_id, x), ADD FOREIGN KEY (b_id) REFERENCES b (id), ALGORITHM=INPLACE, LOCK=NONE;"
    )
    assert lint_text(src2) == []


def test_inline_suppressions() -> None:
    src = """\
DROP TABLE a; -- sqllint-disable-line MDB008
-- sqllint-disable-next-line drop-table
DROP TABLE b;
DROP TABLE c;
-- sqllint-disable
DROP TABLE d;
ALTER TABLE e DROP COLUMN x;
-- sqllint-enable
-- sqllint-disable MDB005
ALTER TABLE f DROP COLUMN y;
"""
    assert rules(src) == [(4, "MDB008"), (10, "MDB007")]
    assert rules("-- sqllint-disable-file\nDROP TABLE a;") == []


def test_options_disable() -> None:
    assert rules("DROP TABLE a;", disabled=frozenset({"MDB008"})) == []


def test_tokenizer_positions_and_delimiter() -> None:
    src = "SELECT 'a;b' -- x;\n, `c;d`;\nDELIMITER $$\nCREATE TRIGGER t BEFORE INSERT ON x FOR EACH ROW BEGIN SET @a = 1; END$$\nDELIMITER ;\n/*!40101 SET @b = 2 */;"
    statements, comments = tokenize(src)
    assert [st.line for st in statements] == [1, 4, 6]
    assert [t.text for t in statements[0].tokens] == ["SELECT", "'a;b'", ",", "`c;d`"]
    assert statements[1].tokens[-1].text == "END"
    assert [t.text for t in statements[2].tokens] == ["SET", "@", "b", "=", "2"]
    assert comments[0].text == "-- x;"
    assert statements[0].tokens[3].col == 3
