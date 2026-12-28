"""Lints MariaDB migration scripts."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from .reserved import RESERVED_WORDS
from .rules import RULES_BY_ID, Lang, Rule, Severity, resolve_rule
from .tokens import Statement, Token, tokenize


@dataclass(frozen=True)
class Finding:
    rule: Rule
    severity: Severity
    path: str
    line: int
    col: int
    message: str
    hint: str


@dataclass
class Options:
    lang: Lang = "vi"
    disabled: frozenset[str] = frozenset()  # rule ids


MONEY_WORDS = frozenset(
    """
    price prices amount amounts total subtotal cost costs balance fee fees salary money payment
    payments tax vat discount revenue refund credit debit wage
    gia tien sotien thanhtien dongia phi thue luong von tongtien
    """.split()
)
FLOAT_TYPES = frozenset({"FLOAT", "DOUBLE", "REAL", "FLOAT4", "FLOAT8"})
UTF8_CHARSETS = frozenset({"utf8", "utf8mb3"})
_DIRECTIVE_RE = re.compile(
    r"sqllint-(disable-next-line|disable-line|disable-file|disable|enable)\b[ \t:]*([A-Za-z0-9_, \t-]*)",
    re.IGNORECASE,
)


def _is_money_name(name: str) -> bool:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    parts = [p for p in re.split(r"[_\W]+", spaced.lower()) if p]
    joined = "".join(parts)
    return any(p in MONEY_WORDS for p in parts) or joined in MONEY_WORDS


def paren_group(tokens: Sequence[Token], i: int) -> tuple[list[Token], int]:
    """Returns the tokens inside the parenthesis at *i* and the index after it."""
    depth = 0
    for j in range(i, len(tokens)):
        t = tokens[j]
        if t.kind == "punct" and t.text == "(":
            depth += 1
        elif t.kind == "punct" and t.text == ")":
            depth -= 1
            if depth == 0:
                return list(tokens[i + 1 : j]), j + 1
    return list(tokens[i + 1 :]), len(tokens)


def split_top(tokens: Sequence[Token], sep: str = ",") -> list[list[Token]]:
    parts: list[list[Token]] = [[]]
    depth = 0
    for t in tokens:
        if t.kind == "punct" and t.text == "(":
            depth += 1
        elif t.kind == "punct" and t.text == ")":
            depth -= 1
        if depth == 0 and t.kind == "punct" and t.text == sep:
            parts.append([])
        else:
            parts[-1].append(t)
    return [p for p in parts if p]


def _name(tokens: Sequence[Token], i: int) -> tuple[str, Token | None, int]:
    """Reads a possibly qualified name (db.table) at *i*; returns the last part."""
    if i >= len(tokens) or tokens[i].kind not in ("word", "ident"):
        return "", None, i
    tok = tokens[i]
    i += 1
    while i + 1 < len(tokens) and tokens[i].text == "." and tokens[i + 1].kind in ("word", "ident"):
        tok = tokens[i + 1]
        i += 2
    return tok.value, tok, i


def _column_names(tokens: Sequence[Token]) -> list[str]:
    names: list[str] = []
    for part in split_top(tokens):
        first = part[0]
        if first.kind in ("word", "ident"):
            names.append(first.value.lower())
    return names


@dataclass
class _Table:
    name: str
    token: Token
    has_pk: bool = False
    created: bool = False  # defined by CREATE TABLE in this script
    indexes: list[list[str]] = field(default_factory=list)
    foreign_keys: list[tuple[list[str], Token]] = field(default_factory=list)


class _Linter:
    def __init__(self, path: str, options: Options) -> None:
        self.path = path
        self.options = options
        self.findings: list[Finding] = []
        self.tables: dict[str, _Table] = {}

    def report(self, rule_id: str, tok: Token, severity: Severity | None = None, **facts: str) -> None:
        rule = RULES_BY_ID[rule_id]
        if rule.id in self.options.disabled:
            return
        lang = self.options.lang
        self.findings.append(
            Finding(
                rule,
                severity or rule.severity,
                self.path,
                tok.line,
                tok.col,
                rule.message(lang, **facts),
                rule.hint(lang),
            )
        )

    # -- statements -------------------------------------------------------

    def statement(self, st: Statement) -> None:
        toks = st.tokens
        self.charsets(toks)
        words = [t.upper for t in toks[:6] if t.kind == "word"]
        if toks[0].is_word("CREATE"):
            i = 1
            if i + 1 < len(toks) and toks[i].is_word("OR") and toks[i + 1].is_word("REPLACE"):
                i += 2
            while i < len(toks) and toks[i].is_word("TEMPORARY", "ALGORITHM", "DEFINER", "SQL", "SECURITY"):
                i = self._skip_create_modifier(toks, i)
            if i < len(toks) and toks[i].is_word("TABLE"):
                self.create_table(toks, i + 1)
            elif i < len(toks) and toks[i].is_word("VIEW"):
                self.create_view(toks, i + 1)
            elif "INDEX" in words:
                self.create_index(toks)
        elif toks[0].is_word("ALTER") and len(toks) > 1 and toks[1].is_word("TABLE", "ONLINE", "IGNORE"):
            i = 1
            while i < len(toks) and toks[i].is_word("ONLINE", "IGNORE"):
                i += 1
            if i < len(toks) and toks[i].is_word("TABLE"):
                self.alter_table(toks, i + 1)
        elif toks[0].is_word("DROP") and len(toks) > 1 and toks[1].is_word("TABLE", "TEMPORARY"):
            if toks[1].is_word("TABLE"):
                self.drop_table(toks, 2, "DROP")
        elif toks[0].is_word("TRUNCATE"):
            self.drop_table(toks, 2 if len(toks) > 1 and toks[1].is_word("TABLE") else 1, "TRUNCATE")

    @staticmethod
    def _skip_create_modifier(toks: Sequence[Token], i: int) -> int:
        """Skips TEMPORARY, SQL SECURITY x, ALGORITHM = x or DEFINER = user@host."""
        if toks[i].is_word("TEMPORARY"):
            return i + 1
        if toks[i].is_word("SQL"):
            return i + 3
        i += 1
        if i < len(toks) and toks[i].text == "=":
            i += 1
        i += 1
        while i + 1 < len(toks) and toks[i].kind == "punct" and toks[i].text == "@":
            i += 2
        return i

    def charsets(self, toks: Sequence[Token]) -> None:
        for i, t in enumerate(toks):
            value: Token | None = None
            if t.is_word("CHARSET") or (t.is_word("CHARACTER") and i + 1 < len(toks) and toks[i + 1].is_word("SET")):
                j = i + (1 if t.is_word("CHARSET") else 2)
                if j < len(toks) and toks[j].text == "=":
                    j += 1
                value = toks[j] if j < len(toks) else None
            elif t.is_word("NAMES") and i > 0 and toks[i - 1].is_word("SET"):
                value = toks[i + 1] if i + 1 < len(toks) else None
            elif t.is_word("COLLATE"):
                j = i + 1
                if j < len(toks) and toks[j].text == "=":
                    j += 1
                if j < len(toks) and toks[j].value.lower().split("_")[0] in UTF8_CHARSETS:
                    self.report("MDB002", toks[j], value=toks[j].value)
                continue
            if value is not None and value.value.lower() in UTF8_CHARSETS:
                self.report("MDB002", value, value=value.value)

    def check_identifier(self, tok: Token | None) -> None:
        if tok is not None and tok.value.upper() in RESERVED_WORDS:
            self.report("MDB011", tok, name=tok.value)

    def column(self, table: _Table, part: Sequence[Token], adding: bool, modifying: bool) -> None:
        """Checks a column definition: name type options..."""
        name_tok = part[0]
        name = name_tok.value
        self.check_identifier(name_tok)
        if len(part) < 2:
            return
        type_tok = part[1]
        type_name = type_tok.upper
        if type_name in FLOAT_TYPES and _is_money_name(name):
            self.report("MDB003", type_tok, column=name, type=type_name)
        if type_name == "ENUM" and modifying:
            self.report("MDB004", type_tok, column=name)
        rest = [t.upper for t in part[2:] if t.kind == "word"]
        if any(t.is_word("PRIMARY") for t in part[2:]):
            table.has_pk = True
        if any(t.is_word("PRIMARY", "UNIQUE") for t in part[2:]):
            table.indexes.append([name.lower()])
        if "REFERENCES" in rest:
            ref_index = next(k for k, t in enumerate(part) if t.is_word("REFERENCES"))
            table.foreign_keys.append(([name.lower()], part[ref_index]))
        if adding:
            not_null = any(rest[k] == "NOT" and k + 1 < len(rest) and rest[k + 1] == "NULL" for k in range(len(rest)))
            exempt = {"DEFAULT", "AUTO_INCREMENT", "AS", "GENERATED"} & set(rest)
            if not_null and not exempt:
                self.report("MDB006", name_tok, column=name, table=table.name)

    def constraint(self, table: _Table, part: Sequence[Token]) -> bool:
        """Handles index/constraint definitions; returns False for columns."""
        i = 0
        if part[0].is_word("CONSTRAINT"):
            i = 2 if len(part) > 1 and not part[1].is_word("PRIMARY", "UNIQUE", "FOREIGN", "CHECK") else 1
        if i >= len(part):
            return True
        head = part[i]
        if head.is_word("PRIMARY"):
            table.has_pk = True
            table.indexes.append(self._index_columns(part, i))
            return True
        if head.is_word("UNIQUE", "KEY", "INDEX", "FULLTEXT", "SPATIAL", "VECTOR"):
            table.indexes.append(self._index_columns(part, i))
            return True
        if head.is_word("FOREIGN"):
            cols = self._index_columns(part, i)
            table.foreign_keys.append((cols, head))
            return True
        return head.is_word("CHECK", "PERIOD", "CONSTRAINT")

    @staticmethod
    def _index_columns(part: Sequence[Token], i: int) -> list[str]:
        for j in range(i, len(part)):
            if part[j].kind == "punct" and part[j].text == "(":
                inner, _ = paren_group(part, j)
                return _column_names(inner)
        return []

    def create_table(self, toks: Sequence[Token], i: int) -> None:
        if i + 2 < len(toks) and toks[i].is_word("IF") and toks[i + 1].is_word("NOT") and toks[i + 2].is_word("EXISTS"):
            i += 3
        name, name_tok, i = _name(toks, i)
        if name_tok is None:
            return
        self.check_identifier(name_tok)
        table = _Table(name, name_tok, created=True)
        self.tables[name.lower()] = table
        if i >= len(toks) or toks[i].text != "(":
            return  # CREATE TABLE ... LIKE / AS SELECT
        body, after = paren_group(toks, i)
        for part in split_top(body):
            if not self.constraint(table, part):
                self.column(table, part, adding=False, modifying=False)
        rest = [t for t in toks[after:] if t.kind == "word"]
        derived = any(t.is_word("SELECT", "AS", "LIKE") for t in rest)
        if not table.has_pk and not derived:
            self.report("MDB001", name_tok, table=name)

    def alter_table(self, toks: Sequence[Token], i: int) -> None:
        name, name_tok, i = _name(toks, i)
        if name_tok is None:
            return
        table = self.tables.setdefault(name.lower(), _Table(name, name_tok, has_pk=True))
        has_algorithm = has_lock = False
        for spec in split_top(toks[i:]):
            head = spec[0]
            if head.is_word("ALGORITHM"):
                has_algorithm = True
            elif head.is_word("LOCK"):
                has_lock = True
            elif head.is_word("ADD"):
                self._alter_add(table, spec)
            elif head.is_word("DROP"):
                self._alter_drop(table, spec)
            elif head.is_word("MODIFY", "CHANGE"):
                j = 2 if len(spec) > 1 and spec[1].is_word("COLUMN") else 1
                if j + 2 < len(spec) and spec[j].is_word("IF") and spec[j + 1].is_word("EXISTS"):
                    j += 2
                if head.is_word("CHANGE"):
                    j += 1  # old name
                if j < len(spec):
                    self.column(table, spec[j:], adding=False, modifying=True)
            elif head.is_word("RENAME") and len(spec) > 2 and spec[1].is_word("COLUMN"):
                to = next((k for k, t in enumerate(spec) if t.is_word("TO")), -1)
                if 0 <= to < len(spec) - 1:
                    self.check_identifier(spec[to + 1])
        missing = [w for w, ok in (("ALGORITHM", has_algorithm), ("LOCK", has_lock)) if not ok]
        if missing:
            self.report("MDB005", toks[0], table=name, missing="/".join(missing))

    def _alter_add(self, table: _Table, spec: Sequence[Token]) -> None:
        j = 1
        if j < len(spec) and spec[j].is_word("COLUMN"):
            j += 1
        if j + 2 < len(spec) and spec[j].is_word("IF") and spec[j + 1].is_word("NOT") and spec[j + 2].is_word("EXISTS"):
            j += 3
        if j < len(spec) and spec[j].text == "(":
            inner, _ = paren_group(spec, j)
            for part in split_top(inner):
                self.column(table, part, adding=True, modifying=False)
            return
        if j < len(spec) and self.constraint(table, spec[j:]):
            return
        if j < len(spec):
            self.column(table, spec[j:], adding=True, modifying=False)

    def _alter_drop(self, table: _Table, spec: Sequence[Token]) -> None:
        if len(spec) < 2:
            return
        if spec[1].is_word(
            "PRIMARY", "INDEX", "KEY", "FOREIGN", "CONSTRAINT", "CHECK", "PARTITION", "PERIOD", "SYSTEM"
        ):
            return
        j = 2 if spec[1].is_word("COLUMN") else 1
        if j + 1 < len(spec) and spec[j].is_word("IF") and spec[j + 1].is_word("EXISTS"):
            j += 2
        if j < len(spec):
            self.report("MDB007", spec[0], column=spec[j].value, table=table.name)

    def drop_table(self, toks: Sequence[Token], i: int, verb: str) -> None:
        if i + 1 < len(toks) and toks[i].is_word("IF") and toks[i + 1].is_word("EXISTS"):
            i += 2
        for part in split_top(toks[i:]):
            name, _tok, _ = _name(part, 0)
            if name:
                self.report("MDB008", toks[0], verb=verb, table=name)
                self.tables.pop(name.lower(), None)

    def create_view(self, toks: Sequence[Token], i: int) -> None:
        if i + 2 < len(toks) and toks[i].is_word("IF") and toks[i + 1].is_word("NOT") and toks[i + 2].is_word("EXISTS"):
            i += 3
        name, name_tok, i = _name(toks, i)
        if name_tok is None:
            return
        for k in range(i, len(toks)):
            if not toks[k].is_word("SELECT"):
                continue
            j = k + 1
            while j < len(toks) and toks[j].is_word("DISTINCT", "ALL", "DISTINCTROW", "STRAIGHT_JOIN"):
                j += 1
            select_list: list[Token] = []
            depth = 0
            for t in toks[j:]:
                if t.text == "(":
                    depth += 1
                elif t.text == ")":
                    depth -= 1
                elif depth == 0 and t.is_word("FROM"):
                    break
                select_list.append(t)
            for item in split_top(select_list):
                texts = [t.text for t in item]
                if texts == ["*"] or (len(texts) >= 3 and texts[-2:] == [".", "*"]):
                    self.report("MDB010", item[-1], view=name)
            return

    def create_index(self, toks: Sequence[Token]) -> None:
        on = next((k for k, t in enumerate(toks) if t.is_word("ON")), -1)
        if on < 0:
            return
        name, name_tok, j = _name(toks, on + 1)
        if name_tok is None or j >= len(toks) or toks[j].text != "(":
            return
        inner, _ = paren_group(toks, j)
        table = self.tables.setdefault(name.lower(), _Table(name, name_tok, has_pk=True))
        table.indexes.append(_column_names(inner))

    def finish(self) -> None:
        for table in self.tables.values():
            for cols, tok in table.foreign_keys:
                if not cols:
                    continue
                if not any(ix[: len(cols)] == cols for ix in table.indexes):
                    # For tables only altered here, an index may already exist in the database.
                    severity: Severity | None = None if table.created else "info"
                    self.report("MDB009", tok, severity, table=table.name, columns=", ".join(cols))


@dataclass
class _Suppressions:
    lines: dict[int, set[str] | None] = field(default_factory=dict)  # None = all rules
    ranges: list[tuple[int, int, set[str] | None]] = field(default_factory=list)

    def suppressed(self, f: Finding) -> bool:
        def match(ids: set[str] | None) -> bool:
            return ids is None or f.rule.id in ids

        if f.line in self.lines and match(self.lines[f.line]):
            return True
        return any(start <= f.line <= end and match(ids) for start, end, ids in self.ranges)


def _rule_ids(text: str) -> set[str] | None:
    keys = [k for k in re.split(r"[\s,]+", text.strip()) if k]
    if not keys:
        return None
    ids: set[str] = set()
    for k in keys:
        rule = resolve_rule(k)
        if rule is not None:
            ids.add(rule.id)
    return ids


def _suppressions(comments: Iterable[Token]) -> _Suppressions:
    s = _Suppressions()
    open_ranges: dict[int, tuple[int, set[str] | None]] = {}
    big = 1 << 30
    for c in comments:
        m = _DIRECTIVE_RE.search(c.text)
        if not m:
            continue
        kind = m.group(1).lower()
        ids = _rule_ids(m.group(2))
        if kind == "disable-line":
            s.lines[c.line] = ids
        elif kind == "disable-next-line":
            s.lines[c.line + 1] = ids
        elif kind == "disable-file":
            s.ranges.append((0, big, ids))
        elif kind == "disable":
            open_ranges[len(open_ranges)] = (c.line, ids)
        elif kind == "enable":
            for key, (start, rids) in list(open_ranges.items()):
                s.ranges.append((start, c.line, rids))
                del open_ranges[key]
    for start, rids in open_ranges.values():
        s.ranges.append((start, big, rids))
    return s


def lint_text(src: str, path: str = "<stdin>", options: Options | None = None) -> list[Finding]:
    """Lints a SQL script and returns the findings sorted by position."""
    opts = options or Options()
    statements, comments = tokenize(src)
    linter = _Linter(path, opts)
    for st in statements:
        if st.tokens:
            linter.statement(st)
    linter.finish()
    sup = _suppressions(comments)
    findings = [f for f in linter.findings if not sup.suppressed(f)]
    return sorted(findings, key=lambda f: (f.line, f.col, f.rule.id))
