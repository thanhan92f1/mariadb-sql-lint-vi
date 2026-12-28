"""Rule catalogue: ids, default severities and Vietnamese/English texts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning", "info"]
Lang = Literal["vi", "en"]

SEVERITY_ORDER: dict[str, int] = {"info": 0, "warning": 1, "error": 2}


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    severity: Severity
    title_vi: str
    title_en: str
    message_vi: str
    message_en: str
    hint_vi: str
    hint_en: str

    def title(self, lang: Lang) -> str:
        return self.title_en if lang == "en" else self.title_vi

    def message(self, lang: Lang, **facts: str) -> str:
        return (self.message_en if lang == "en" else self.message_vi).format(**facts)

    def hint(self, lang: Lang) -> str:
        return self.hint_en if lang == "en" else self.hint_vi


RULES: tuple[Rule, ...] = (
    Rule(
        "MDB001",
        "missing-primary-key",
        "warning",
        "Bảng không có khoá chính",
        "Table without a primary key",
        "Bảng `{table}` không có PRIMARY KEY.",
        "Table `{table}` has no PRIMARY KEY.",
        "InnoDB sẽ tự tạo khoá ẩn; replication theo dòng và Galera chậm hoặc lỗi với bảng không khoá chính. Thêm cột id làm PRIMARY KEY.",
        "InnoDB adds a hidden key; row-based replication and Galera are slow or fail without one. Add a PRIMARY KEY.",
    ),
    Rule(
        "MDB002",
        "utf8-not-utf8mb4",
        "warning",
        "Dùng utf8 (utf8mb3) thay vì utf8mb4",
        "utf8 (utf8mb3) instead of utf8mb4",
        "Bảng mã `{value}` chỉ lưu ký tự tối đa 3 byte (không có emoji, một số chữ Hán hiếm).",
        "Character set `{value}` stores at most 3 bytes per character (no emoji, some rare CJK characters).",
        "Dùng utf8mb4 với collation như utf8mb4_uca1400_ai_ci (MariaDB 10.10+) hoặc utf8mb4_unicode_ci.",
        "Use utf8mb4 with a collation such as utf8mb4_uca1400_ai_ci (MariaDB 10.10+) or utf8mb4_unicode_ci.",
    ),
    Rule(
        "MDB003",
        "float-for-money",
        "warning",
        "Kiểu số thực cho tiền",
        "Floating point type for money",
        "Cột `{column}` có vẻ lưu tiền nhưng dùng kiểu {type}.",
        "Column `{column}` looks like money but uses {type}.",
        "FLOAT/DOUBLE làm tròn nhị phân (0.1 + 0.2 ≠ 0.3). Dùng DECIMAL(p, s), ví dụ DECIMAL(15, 2); với VND có thể dùng BIGINT.",
        "FLOAT/DOUBLE round in binary (0.1 + 0.2 != 0.3). Use DECIMAL(p, s), e.g. DECIMAL(15, 2).",
    ),
    Rule(
        "MDB004",
        "enum-change",
        "warning",
        "Thay đổi cột ENUM",
        "ENUM column change",
        "Thay đổi định nghĩa ENUM của cột `{column}`.",
        "Changes the ENUM definition of column `{column}`.",
        "Chỉ thêm giá trị vào CUỐI danh sách mới đổi tức thì; xoá, đổi tên hay chèn giữa sẽ ghi lại cả bảng và có thể làm sai dữ liệu cũ. Cân nhắc bảng tra cứu hoặc VARCHAR + CHECK.",
        "Only appending values at the END is instant; removing, renaming or inserting values rebuilds the table and can corrupt existing data. Consider a lookup table or VARCHAR + CHECK.",
    ),
    Rule(
        "MDB005",
        "alter-without-algorithm-lock",
        "info",
        "ALTER TABLE thiếu ALGORITHM/LOCK",
        "ALTER TABLE without ALGORITHM/LOCK",
        "ALTER TABLE `{table}` không ghi rõ {missing}.",
        "ALTER TABLE `{table}` does not state {missing}.",
        "Thêm ALGORITHM=INSTANT|NOCOPY|INPLACE và LOCK=NONE để MariaDB báo lỗi ngay thay vì âm thầm sao chép và khoá bảng.",
        "Add ALGORITHM=INSTANT|NOCOPY|INPLACE and LOCK=NONE so MariaDB fails fast instead of silently copying and locking the table.",
    ),
    Rule(
        "MDB006",
        "not-null-without-default",
        "warning",
        "Thêm cột NOT NULL không có DEFAULT",
        "ADD COLUMN NOT NULL without DEFAULT",
        "Cột mới `{column}` của `{table}` là NOT NULL nhưng không có DEFAULT.",
        "New column `{column}` of `{table}` is NOT NULL without a DEFAULT.",
        "Các dòng đã có sẽ nhận giá trị ngầm định (0, '' hoặc ngày 0) và ứng dụng cũ không ghi cột này sẽ lỗi. Thêm DEFAULT hoặc thêm cột NULL, điền dữ liệu rồi mới đổi NOT NULL.",
        "Existing rows get an implicit value (0, '' or a zero date) and older application code that does not write the column fails. Add a DEFAULT, or add it NULL, backfill, then make it NOT NULL.",
    ),
    Rule(
        "MDB007",
        "drop-column",
        "warning",
        "Xoá cột",
        "Dropped column",
        "Xoá cột `{column}` của `{table}`: dữ liệu mất vĩnh viễn.",
        "Drops column `{column}` of `{table}`: the data is lost.",
        "Đảm bảo không còn mã nào đọc/ghi cột, đã sao lưu, và triển khai theo hai bước (ngừng dùng trước, xoá sau).",
        "Make sure no code reads or writes the column, a backup exists, and deploy in two steps (stop using it first, drop later).",
    ),
    Rule(
        "MDB008",
        "drop-table",
        "warning",
        "Xoá hoặc làm rỗng bảng",
        "Dropped or truncated table",
        "{verb} bảng `{table}`: dữ liệu mất vĩnh viễn.",
        "{verb} table `{table}`: the data is lost.",
        "Kiểm tra bản sao lưu; cân nhắc đổi tên (RENAME TABLE ... TO ..._old) trước rồi mới xoá ở lần triển khai sau.",
        "Check the backup; consider renaming it (RENAME TABLE ... TO ..._old) first and dropping it in a later release.",
    ),
    Rule(
        "MDB009",
        "foreign-key-without-index",
        "warning",
        "Khoá ngoại không có chỉ mục khai báo",
        "Foreign key without a declared index",
        "Khoá ngoại ({columns}) của `{table}` không có chỉ mục bắt đầu bằng các cột này.",
        "Foreign key ({columns}) of `{table}` has no index starting with these columns.",
        "InnoDB sẽ tự tạo chỉ mục với tên tự sinh, khó quản lý và dễ bị xoá nhầm. Khai báo rõ KEY idx_... ({columns}).",
        "InnoDB silently creates one with a generated name that is hard to manage. Declare KEY idx_... ({columns}) explicitly.",
    ),
    Rule(
        "MDB010",
        "select-star-in-view",
        "warning",
        "SELECT * trong VIEW",
        "SELECT * in a view",
        "VIEW `{view}` dùng SELECT *.",
        "View `{view}` uses SELECT *.",
        "Danh sách cột của VIEW bị cố định lúc tạo: cột thêm sau sẽ không xuất hiện. Liệt kê cột rõ ràng.",
        "The column list is frozen when the view is created; columns added later do not appear. List the columns explicitly.",
    ),
    Rule(
        "MDB011",
        "reserved-word-identifier",
        "warning",
        "Tên trùng từ khoá dành riêng",
        "Identifier is a reserved word",
        "Tên `{name}` là từ khoá dành riêng của MariaDB.",
        "`{name}` is a MariaDB reserved word.",
        "Mọi truy vấn đều phải đặt tên này trong dấu ` `; đổi tên (ví dụ order → orders, key → api_key) sẽ an toàn hơn.",
        "Every query must quote it with backticks; renaming it (e.g. order -> orders, key -> api_key) is safer.",
    ),
)

RULES_BY_ID: dict[str, Rule] = {r.id: r for r in RULES}
RULES_BY_NAME: dict[str, Rule] = {r.name: r for r in RULES}


def resolve_rule(key: str) -> Rule | None:
    """Finds a rule by id (MDB007) or name (drop-column), case-insensitively."""
    return RULES_BY_ID.get(key.upper()) or RULES_BY_NAME.get(key.lower())
