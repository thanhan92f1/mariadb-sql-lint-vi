"""Linter for MariaDB migration scripts with Vietnamese and English messages."""

__version__ = "0.1.0"

from .linter import Finding, Options, lint_text
from .rules import RULES, Rule

__all__ = ["RULES", "Finding", "Options", "Rule", "__version__", "lint_text"]
