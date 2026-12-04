"""Fake keyboard helpers with the real names and behaviour for plain keys."""

from __future__ import annotations

from ..errors import UsageError

KEY_HOLD_MS = 40
KEY_SETTLE = 0.0
_NAMES = {"enter": "ret", "escape": "esc", "space": "spc"}


def key_chord(combo: str) -> tuple[str, ...]:
    names = combo.lower().split("+")
    for name in names:
        if not (name in _NAMES or name.isalnum()):
            raise UsageError(f"no key called {name!r} in {combo!r}")
    return tuple(_NAMES.get(n, n) for n in names)


def char_chord(char: str) -> tuple[str, ...]:
    if char == "\n":
        return ("ret",)
    if char == " ":
        return ("spc",)
    if char.isascii() and char.isalnum():
        return ("shift", char.lower()) if char.isupper() else (char,)
    if char.isascii() and char.isprintable():
        return ("sym", char)
    raise UsageError(f"no key types {char!r}")
