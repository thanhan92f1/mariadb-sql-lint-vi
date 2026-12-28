# Contributing

Thanks for your interest in improving mariadb-sql-lint-vi!

* Open an issue first for new rules or larger changes.
* A new rule needs an id (next `MDBnnn`), a name, Vietnamese and English texts
  in `src/mariadb_sql_lint/rules.py`, tests in `tests/test_linter.py`, and a row
  in both README tables.
* Keep the package free of runtime dependencies and fully typed.
* Run `ruff check . && ruff format --check . && mypy && pytest` before opening
  a pull request.
* Update `CHANGELOG.md` under `[Unreleased]` for user-visible changes.
