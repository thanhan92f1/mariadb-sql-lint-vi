# Security policy

## Supported versions

Only the latest released version receives fixes.

## Reporting a vulnerability

Please do **not** open a public issue for security problems. Report them
privately through GitHub's
[private vulnerability reporting](https://github.com/thanhan92f1/mariadb-sql-lint-vi/security/advisories/new)
("Security" tab, "Report a vulnerability"). You can expect an initial answer
within a week.

mariadb-sql-lint-vi only reads SQL files and never connects to a database.
A crafted script that makes the linter hang or crash, or the GitHub Action
running input as shell code, is considered a security issue.
