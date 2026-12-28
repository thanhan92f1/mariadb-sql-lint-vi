# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-29

### Added

- Rules MDB001-MDB011: missing primary key, utf8/utf8mb3, FLOAT/DOUBLE for
  money, ENUM changes, ALTER without ALGORITHM/LOCK, ADD COLUMN NOT NULL without
  DEFAULT, DROP COLUMN, DROP/TRUNCATE TABLE, foreign keys without index,
  SELECT * in views, reserved words as identifiers.
- Inline suppressions (`sqllint-disable-line`, `-next-line`, `disable`/`enable`,
  `disable-file`).
- Text, JSON and SARIF 2.1.0 output; Vietnamese and English messages.
- Composite GitHub Action (`action.yml`).
- Wheel and sdist attached to the GitHub release.

[Unreleased]: https://github.com/thanhan92f1/mariadb-sql-lint-vi/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/thanhan92f1/mariadb-sql-lint-vi/releases/tag/v0.1.0
