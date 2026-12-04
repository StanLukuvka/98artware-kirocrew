"""The in-memory log of desk actions since the last revert (never written to disk)."""

from __future__ import annotations

import threading
import time
from typing import Any

LIMIT = 200
TEXT_LIMIT = 200


class ActionLog:
    """Keeps the last 200 actions of one MCP process, newest last."""

    def __init__(self, limit: int = LIMIT) -> None:
        self._limit = limit
        self._items: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def add(self, tool: str, args: dict[str, Any], ok: bool) -> None:
        """Append one action; typed text is cut to 200 characters with its length kept."""
        shown = dict(args)
        text = shown.get("text")
        if isinstance(text, str) and len(text) > TEXT_LIMIT:
            shown["text"] = text[:TEXT_LIMIT]
            shown["text_len"] = len(text)
        entry = {
            "t": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "tool": tool,
            "args": shown,
            "ok": bool(ok),
        }
        with self._lock:
            self._items.append(entry)
            del self._items[: max(0, len(self._items) - self._limit)]

    def clear(self) -> None:
        """Forget every action (a revert does this, then records itself)."""
        with self._lock:
            self._items.clear()

    def since_revert(self, limit: int = LIMIT) -> list[dict[str, Any]]:
        """Return up to `limit` of the newest actions, oldest first."""
        with self._lock:
            return list(self._items[-max(0, limit) :]) if limit else []
