> [English](README.md) | **Tiếng Việt**

# mariadb-sql-lint-vi

[![CI](https://github.com/thanhan92f1/mariadb-sql-lint-vi/actions/workflows/ci.yml/badge.svg)](https://github.com/thanhan92f1/mariadb-sql-lint-vi/actions/workflows/ci.yml)

> Dự án cá nhân độc lập. Không phải sản phẩm chính thức của, và không được
> MariaDB Foundation hay MariaDB plc bảo trợ. MariaDB là nhãn hiệu của MariaDB plc / MariaDB Foundation.

Công cụ kiểm tra (linter) **script migration MariaDB**, bắt các thay đổi dễ gây
sự cố trên production, thông báo bằng tiếng Việt (mặc định) hoặc tiếng Anh.
Viết bằng Python thuần, không thư viện phụ thuộc, có kiểu tĩnh. Xuất kết quả
dạng văn bản, JSON hoặc **SARIF** (GitHub code scanning), kèm sẵn **GitHub Action**.

## Quy tắc

| Mã | Tên | Mức | Phát hiện |
| --- | --- | --- | --- |
| MDB001 | `missing-primary-key` | warning | `CREATE TABLE` không có khoá chính |
| MDB002 | `utf8-not-utf8mb4` | warning | bảng mã/collation `utf8`, `utf8mb3` (kể cả `SET NAMES utf8`) |
| MDB003 | `float-for-money` | warning | cột `FLOAT`/`DOUBLE`/`REAL` có tên giống tiền (price, amount, total, fee, gia, tien, so_tien, thanh_tien, …) |
| MDB004 | `enum-change` | warning | `MODIFY`/`CHANGE` cột `ENUM` |
| MDB005 | `alter-without-algorithm-lock` | info | `ALTER TABLE` không ghi `ALGORITHM=` và `LOCK=` |
| MDB006 | `not-null-without-default` | warning | `ADD COLUMN … NOT NULL` không có `DEFAULT` |
| MDB007 | `drop-column` | warning | `DROP COLUMN` |
| MDB008 | `drop-table` | warning | `DROP TABLE`, `TRUNCATE` |
| MDB009 | `foreign-key-without-index` | warning | khoá ngoại không có chỉ mục bắt đầu bằng các cột của nó (mức info với bảng chỉ được ALTER trong script) |
| MDB010 | `select-star-in-view` | warning | `SELECT *` / `t.*` trong `CREATE VIEW` |
| MDB011 | `reserved-word-identifier` | warning | tên bảng/cột trùng từ khoá dành riêng (`order`, `key`, `desc`, …) |

Lệnh `mariadb-sql-lint-vi --list-rules` in ra danh sách này.

## Cài đặt

Gói không đăng trên PyPI; cài file wheel trong
[GitHub release](https://github.com/thanhan92f1/mariadb-sql-lint-vi/releases) hoặc từ git:

```sh
pipx install https://github.com/thanhan92f1/mariadb-sql-lint-vi/releases/download/v0.1.0/mariadb_sql_lint_vi-0.1.0-py3-none-any.whl
# hoặc
pip install git+https://github.com/thanhan92f1/mariadb-sql-lint-vi@v0.1.0
```

Cần Python 3.10 trở lên.

## Cách dùng

```console
$ mariadb-sql-lint-vi migrations/
migrations/0007_cleanup.sql:3:24: cảnh báo MDB007 [drop-column] Xoá cột `legacy_code` của `customers`: dữ liệu mất vĩnh viễn.
    gợi ý: Đảm bảo không còn mã nào đọc/ghi cột, đã sao lưu, và triển khai theo hai bước (ngừng dùng trước, xoá sau).
1 vấn đề trong 12 file: 1 cảnh báo
```

```text
mariadb-sql-lint-vi [đường dẫn ...]      file hoặc thư mục (*.sql), mặc định đọc stdin
  --lang vi|en                           ngôn ngữ thông báo (mặc định vi)
  --format text|json|sarif               định dạng kết quả
  -o FILE                                ghi kết quả ra FILE
  --disable MDB005,drop-table            tắt quy tắc (mã hoặc tên, dùng nhiều lần được)
  --fail-on error|warning|info|never     thoát mã 1 từ mức này trở lên (mặc định warning)
  --list-rules, --version
```

Mã thoát: 0 không có vấn đề ở mức `--fail-on`, 1 có vấn đề, 2 lỗi tham số hoặc không đọc được file.

### Tắt quy tắc ngay trong file SQL

```sql
DROP TABLE tmp_import; -- sqllint-disable-line MDB008
-- sqllint-disable-next-line float-for-money
ALTER TABLE t ADD COLUMN ty_le_gia DOUBLE NULL;
-- sqllint-disable MDB005        (tới -- sqllint-enable hoặc hết file)
-- sqllint-disable-file          (cả file; không ghi mã nào nghĩa là tắt mọi quy tắc)
```

### Vì sao các quy tắc này quan trọng?

* **utf8 ≠ utf8mb4**: `utf8` của MariaDB thực chất là `utf8mb3`, không lưu được
  emoji. Tiếng Việt có dấu vẫn lưu được, nhưng dữ liệu người dùng nhập (tên,
  bình luận) thường có emoji. Dùng `utf8mb4`.
* **Tiền dùng FLOAT/DOUBLE** gây sai số làm tròn khi cộng dồn hoá đơn; dùng
  `DECIMAL` (hoặc `BIGINT` cho VND không có phần lẻ).
* **ALTER TABLE không ghi ALGORITHM/LOCK** có thể âm thầm sao chép cả bảng và
  khoá ghi trong nhiều phút; ghi rõ để MariaDB báo lỗi ngay nếu không làm được
  tại chỗ.
* **NOT NULL không DEFAULT** khi thêm cột làm các dòng cũ nhận giá trị ngầm
  định (0, chuỗi rỗng) và phiên bản ứng dụng cũ không ghi cột đó sẽ lỗi.

## GitHub Action

```yaml
- uses: actions/checkout@v4
- uses: thanhan92f1/mariadb-sql-lint-vi@v0.1.0
  with:
    paths: migrations
    lang: vi
    fail-on: warning
    sarif-file: sql-lint.sarif     # không bắt buộc
- uses: github/codeql-action/upload-sarif@v3   # không bắt buộc: hiện kết quả ở tab Security
  if: always()
  with:
    sarif_file: sql-lint.sarif
```

Tham số: `paths` (mặc định `.`), `lang` (`vi`), `fail-on` (`warning`),
`disable`, `sarif-file`, `python-version` (`3.12`).

## Dùng như thư viện

```python
from mariadb_sql_lint import Options, lint_text

for f in lint_text(sql, "0007_cleanup.sql", Options(lang="vi")):
    print(f.line, f.rule.id, f.severity, f.message, f.hint)
```

## Phát triển

```sh
pip install -e '.[dev]'
ruff check . && ruff format --check . && mypy && pytest
```

CI còn nạp `tests/sql/good.sql` vào MariaDB 10.11, 11.4 và 11.8 để chắc chắn ví
dụ "sạch" là SQL hợp lệ.

## Giấy phép

[MIT](LICENSE)
