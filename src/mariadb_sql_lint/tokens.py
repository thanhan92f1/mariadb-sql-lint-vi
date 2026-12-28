"""A small SQL tokenizer for MariaDB scripts.

It understands quoted strings and identifiers, ``--``/``#``/``/* */``
comments, executable comments (``/*! ... */``) and the client's
``DELIMITER`` command, and keeps line/column positions for every token.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_DELIMITER_RE = re.compile(r"[ \t]*DELIMITER[ \t]+(\S+)[ \t]*$", re.IGNORECASE)
_WORD_START = re.compile(r"[A-Za-z_$\u0080-\uffff]")
_WORD_CHAR = re.compile(r"[A-Za-z0-9_$\u0080-\uffff]")


@dataclass(frozen=True)
class Token:
    kind: str  # word, ident, string, number, punct, comment
    text: str
    line: int
    col: int

    @property
    def upper(self) -> str:
        """Upper-case text for keywords; identifiers keep their spelling."""
        return self.text.upper() if self.kind == "word" else self.text

    @property
    def value(self) -> str:
        """Unquoted text of identifiers and strings."""
        if self.kind in ("ident", "string") and len(self.text) >= 2:
            q = self.text[0]
            inner = self.text[1:-1].replace(q + q, q)
            if self.kind == "string":
                inner = re.sub(r"\\(.)", r"\1", inner)
            return inner
        return self.text

    def is_word(self, *words: str) -> bool:
        return self.kind == "word" and self.text.upper() in words


@dataclass
class Statement:
    tokens: list[Token]  # code tokens only
    comments: list[Token] = field(default_factory=list)

    @property
    def line(self) -> int:
        return self.tokens[0].line if self.tokens else 0

    @property
    def col(self) -> int:
        return self.tokens[0].col if self.tokens else 0


def _skip_quoted(src: str, i: int) -> int:
    q = src[i]
    j = i + 1
    while j < len(src):
        c = src[j]
        if c == "\\" and q != "`":
            j += 2
            continue
        if c == q:
            if j + 1 < len(src) and src[j + 1] == q:
                j += 2
                continue
            return j + 1
        j += 1
    return len(src)


def tokenize(src: str) -> tuple[list[Statement], list[Token]]:
    """Splits *src* into statements and returns them with all comments."""
    statements: list[Statement] = []
    comments: list[Token] = []
    current: list[Token] = []
    current_comments: list[Token] = []
    delimiter = ";"
    i = 0
    line = 1
    line_start = 0
    in_exec_comment = False

    def finish() -> None:
        nonlocal current, current_comments
        if current:
            statements.append(Statement(current, current_comments))
        current, current_comments = [], []

    while i < len(src):
        c = src[i]
        col = i - line_start + 1
        if c in "Dd" and not current and src[line_start:i].strip() == "":
            end = src.find("\n", i)
            text = src[i : end if end >= 0 else len(src)]
            m = _DELIMITER_RE.match(text)
            if m:
                delimiter = m.group(1)
                i = end if end >= 0 else len(src)
                continue
        if c == "\n":
            i += 1
            line += 1
            line_start = i
            continue
        if c in " \t\r\f":
            i += 1
            continue
        if src.startswith(delimiter, i):
            finish()
            i += len(delimiter)
            continue
        if c == "#" or (src.startswith("--", i) and (i + 2 >= len(src) or src[i + 2] in " \t\r\n")):
            end = src.find("\n", i)
            end = end if end >= 0 else len(src)
            tok = Token("comment", src[i:end], line, col)
            comments.append(tok)
            current_comments.append(tok)
            i = end
            continue
        if src.startswith("/*", i):
            m = re.match(r"/\*M?!\d*", src[i:])
            if m:
                in_exec_comment = True
                i += m.end()
                continue
            end = src.find("*/", i + 2)
            end = end + 2 if end >= 0 else len(src)
            text = src[i:end]
            tok = Token("comment", text, line, col)
            comments.append(tok)
            current_comments.append(tok)
            line += text.count("\n")
            if "\n" in text:
                line_start = i + text.rindex("\n") + 1
            i = end
            continue
        if in_exec_comment and src.startswith("*/", i):
            in_exec_comment = False
            i += 2
            continue
        if c in "'\"`":
            end = _skip_quoted(src, i)
            text = src[i:end]
            current.append(Token("ident" if c == "`" else "string", text, line, col))
            line += text.count("\n")
            if "\n" in text:
                line_start = i + text.rindex("\n") + 1
            i = end
            continue
        if c.isdigit() or (c == "." and i + 1 < len(src) and src[i + 1].isdigit()):
            m = re.match(r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", src[i:])
            assert m is not None
            end = i + m.end()
            if end < len(src) and _WORD_CHAR.match(src[end]) and not src[end].isdigit():
                # identifiers such as 1st_place
                while end < len(src) and _WORD_CHAR.match(src[end]):
                    end += 1
                current.append(Token("word", src[i:end], line, col))
            else:
                current.append(Token("number", src[i:end], line, col))
            i = end
            continue
        if _WORD_START.match(c):
            end = i + 1
            # "END$$" with DELIMITER $$: the delimiter is not part of the word.
            while end < len(src) and _WORD_CHAR.match(src[end]) and not src.startswith(delimiter, end):
                end += 1
            current.append(Token("word", src[i:end], line, col))
            i = end
            continue
        current.append(Token("punct", c, line, col))
        i += 1
    finish()
    return statements, comments
