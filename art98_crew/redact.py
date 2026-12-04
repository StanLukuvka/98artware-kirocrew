"""Replace secrets and token-looking strings in text before it leaves the app."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

MASK = "***"
_LONG_HEX = re.compile(r"[0-9a-f]{24,}")


def redact(text: str, secrets: Iterable[str] = (), keep: Iterable[str] = ()) -> str:
    """Mask each non-empty secret and each run of 24+ hex digits not named in `keep`.

    `keep` holds the commits and digests the app shows on purpose.
    """
    if not isinstance(text, str):
        text = str(text)
    for secret in sorted({s for s in secrets if s}, key=len, reverse=True):
        text = text.replace(secret, MASK)
    kept = set(keep)
    return _LONG_HEX.sub(lambda m: m.group(0) if m.group(0) in kept else MASK, text)


class Redactor:
    """Redact with the secrets of the current configuration, looked up at each call."""

    def __init__(self, secrets: Callable[[], Iterable[str]]) -> None:
        self._secrets = secrets

    def __call__(self, text: str, keep: Iterable[str] = ()) -> str:
        """Return `text` with the configured secrets and long hex runs masked."""
        try:
            secrets = list(self._secrets())
        except Exception:
            secrets = []
        return redact(text, secrets, keep)

    def secrets_only(self, text: str) -> str:
        """Mask only the configured secrets (for results that carry commits and digests)."""
        try:
            secrets = list(self._secrets())
        except Exception:
            secrets = []
        for secret in sorted({s for s in secrets if s}, key=len, reverse=True):
            text = text.replace(secret, MASK)
        return text
