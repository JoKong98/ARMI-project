from __future__ import annotations

from typing import Any


def truncate_text(value: Any, *, max_chars: int = 500) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def take_recent(items: list[Any], *, limit: int) -> list[Any]:
    if limit <= 0:
        return []
    return items[-limit:]
