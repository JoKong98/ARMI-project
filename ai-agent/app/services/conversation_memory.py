from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Any


class InMemoryConversationStore:
    def __init__(self, *, max_messages_per_session: int = 20) -> None:
        self._max_messages_per_session = max(2, max_messages_per_session)
        self._messages_by_session: dict[str, list[dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def recent(self, session_id: Any, *, limit: int) -> list[dict[str, Any]]:
        key = self._session_key(session_id)
        if not key:
            return []
        with self._lock:
            messages = list(self._messages_by_session.get(key, []))
        return messages[-max(0, limit) :]

    def merge(
        self,
        session_id: Any,
        provided_history: list[dict[str, Any]],
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        existing = self.recent(session_id, limit=limit)
        return _merge_history(existing, provided_history, limit=limit)

    def append_turn(
        self,
        session_id: Any,
        *,
        user_text: str | None,
        assistant_text: str | None,
    ) -> None:
        key = self._session_key(session_id)
        if not key:
            return

        timestamp = datetime.now(UTC).isoformat()
        new_items = []
        if user_text and user_text.strip():
            new_items.append(
                {"speaker": "USER", "text": user_text.strip(), "createdAt": timestamp}
            )
        if assistant_text and assistant_text.strip():
            new_items.append(
                {"speaker": "AI", "text": assistant_text.strip(), "createdAt": timestamp}
            )
        if not new_items:
            return

        with self._lock:
            messages = [*self._messages_by_session.get(key, []), *new_items]
            self._messages_by_session[key] = messages[-self._max_messages_per_session :]

    @staticmethod
    def _session_key(session_id: Any) -> str:
        return str(session_id).strip() if session_id is not None else ""


def _merge_history(
    stored_history: list[dict[str, Any]],
    provided_history: list[dict[str, Any]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for item in [*stored_history, *provided_history]:
        if not isinstance(item, dict):
            continue
        speaker = str(item.get("speaker") or item.get("role") or "").upper()
        text = str(item.get("text") or "").strip()
        created_at = str(item.get("createdAt") or item.get("timestamp") or "")
        if not text:
            continue
        if speaker == "ASSISTANT":
            speaker = "AI"
        if speaker not in {"USER", "AI"}:
            speaker = "USER"
        normalized = {"speaker": speaker, "text": text, "createdAt": created_at or None}
        key = (speaker, text, created_at)
        if key in seen:
            continue
        seen.add(key)
        merged.append(normalized)
    return merged[-max(0, limit) :]
