> **English** | [Tiếng Việt](README.vi.md)

# mariadb-sql-lint-vi

[![CI](https://github.com/thanhan92f1/mariadb-sql-lint-vi/actions/workflows/ci.yml/badge.svg)](https://github.com/thanhan92f1/mariadb-sql-lint-vi/actions/workflows/ci.yml)

> An independent personal project. Not an official product of, and not endorsed by,
> the MariaDB Foundation or MariaDB plc. MariaDB is a trademark of MariaDB plc / MariaDB Foundation.

A linter for **MariaDB migration scripts** that catches the changes that hurt
in production, with messages in Vietnamese (default) or English. Pure Python,
no dependencies, typed. Output as text, JSON or **SARIF** (GitHub code
scanning), and a ready-made **GitHub Action**.

## Rules

| Id | Name | Default | Finds |
| --- | --- | --- | --- |
| <a id="mdb001"></a>MDB001 | `missing-primary-key` | warning | `CREATE TABLE` without a primary key |
| <a id="mdb002"></a>MDB002 | `utf8-not-utf8mb4` | warning | `utf8`/`utf8mb3` character sets or collations (also `SET NAMES utf8`) |
| <a id="mdb003"></a>MDB003 | `float-for-money` | warning | `FLOAT`/`DOUBLE`/`REAL` columns named like money (price, amount, total, fee, gia, tien, …) |
| <a id="mdb004"></a>MDB004 | `enum-change` | warning | `MODIFY`/`CHANGE` of an `ENUM` column |
| <a id="mdb005"></a>MDB005 | `alter-without-algorithm-lock` | info | `ALTER TABLE` without `ALGORITHM=` and `LOCK=` |
| <a id="mdb006"></a>MDB006 | `not-null-without-default` | warning | `ADD COLUMN … NOT NULL` without `DEFAULT` |
| <a id="mdb007"></a>MDB007 | `drop-column` | warning | `DROP COLUMN` |
| <a id="mdb008"></a>MDB008 | `drop-table` | warning | `DROP TABLE`, `TRUNCATE` |
| <a id="mdb009"></a>MDB009 | `foreign-key-without-index` | warning | foreign keys without an index starting with their columns (info for tables only altered in the script) |
| <a id="mdb010"></a>MDB010 | `select-star-in-view` | warning | `SELECT *` / `t.*` in `CREATE VIEW` |
| <a id="mdb011"></a>MDB011 | `reserved-word-identifier` | warning | table/column names that are MariaDB reserved words (`order`, `key`, `desc`, …) |

`mariadb-sql-lint-vi --list-rules` prints the same list.

## Install

The package is not on PyPI; install the wheel from a
[GitHub release](https://github.com/thanhan92f1/mariadb-sql-lint-vi/releases) or from git:

```sh
pipx install https://github.com/thanhan92f1/mariadb-sql-lint-vi/releases/download/v0.1.0/mariadb_sql_lint_vi-0.1.0-py3-none-any.whl
# or
pip install git+https://github.com/thanhan92f1/mariadb-sql-lint-vi@v0.1.0
```

Requires Python 3.10+.

## Usage

```console
$ mariadb-sql-lint-vi --lang en migrations/
migrations/0007_cleanup.sql:3:24: warning MDB007 [drop-column] Drops column `legacy_code` of `customers`: the data is lost.
    hint: Make sure no code reads or writes the column, a backup exists, and deploy in two steps (stop using it first, drop later).
1 problem(s) in 12 file(s): 1 warning
```

```text
mariadb-sql-lint-vi [paths ...]          files or directories (*.sql), default stdin
  --lang vi|en                           message language (default vi)
  --format text|json|sarif               output format
  -o FILE                                write the report to FILE
  --disable MDB005,drop-table            turn rules off (ids or names, repeatable)
  --fail-on error|warning|info|never     exit 1 at this severity or worse (default warning)
  --list-rules, --version
```

Exit codes: 0 no failing findings, 1 findings at `--fail-on` level, 2 usage or read error.

### Inline suppression

```sql
DROP TABLE tmp_import; -- sqllint-disable-line MDB008
-- sqllint-disable-next-line float-for-money
ALTER TABLE t ADD COLUMN ratio_price DOUBLE NULL;
-- sqllint-disable MDB005        (until -- sqllint-enable or end of file)
-- sqllint-disable-file          (whole file; all rules when no ids are given)
```

## GitHub Action

```yaml
- uses: actions/checkout@v4
- uses: thanhan92f1/mariadb-sql-lint-vi@v0.1.0
  with:
    paths: migrations
    lang: en
    fail-on: warning
    sarif-file: sql-lint.sarif     # optional
- uses: github/codeql-action/upload-sarif@v3   # optional: findings in the Security tab
  if: always()
  with:
    sarif_file: sql-lint.sarif
```

Inputs: `paths` (default `.`), `lang` (`vi`), `fail-on` (`warning`), `disable`,
`sarif-file`, `python-version` (`3.12`). The action installs the linter from
the action's own checkout and needs no network access to PyPI beyond `pip`
itself.

## Library

```python
from mariadb_sql_lint import Options, lint_text

for f in lint_text(sql, "0007_cleanup.sql", Options(lang="en")):
    print(f.line, f.rule.id, f.severity, f.message, f.hint)
```

## Development

```sh
pip install -e '.[dev]'
ruff check . && ruff format --check . && mypy && pytest
```

CI also loads `tests/sql/good.sql` into MariaDB 10.11, 11.4 and 11.8 to make
sure the "clean" example really is valid SQL.

## License

[MIT](LICENSE)
