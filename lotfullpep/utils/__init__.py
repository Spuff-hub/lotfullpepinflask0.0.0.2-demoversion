"""Утилиты: экранирование для LIKE, slug и т.д."""
from __future__ import annotations


def escape_sql_like(value: str) -> str:
    """Экранирует `%`, `_` и `\\` для использования с ESCAPE '\\\\' в SQLite/PostgreSQL."""
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
