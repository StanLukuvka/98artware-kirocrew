"""ToolError, the one exception a handler raises on purpose, and the result shapes."""

from __future__ import annotations

from typing import Any


class ToolError(Exception):
    """A refusal or failure with a stable code, turned into an `ok: false` result."""

    def __init__(self, message: str, code: str = "error", **extra: Any) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.extra = extra

    def as_result(self) -> dict[str, Any]:
        """Return `{"ok": False, "error": ..., "code": ..., **extra}`."""
        return {"ok": False, "error": self.message, "code": self.code, **self.extra}


def ok(**fields: Any) -> dict[str, Any]:
    """Return a success result: `{"ok": True, **fields}`."""
    return {"ok": True, **fields}
