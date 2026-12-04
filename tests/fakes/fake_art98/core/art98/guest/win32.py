"""Fake Win32 helpers: screen size, pointer position, mouse buttons."""

from __future__ import annotations

from ..errors import UsageError

MOUSE_BUTTONS = {"left": (2, 4), "right": (8, 16), "middle": (32, 64)}


def screen_size(guest) -> tuple[int, int]:
    return 640, 480


def cursor_pos(guest) -> tuple[int, int]:
    return guest.pointer


def mouse_button(guest, button: str, down: bool) -> None:
    if button not in MOUSE_BUTTONS:
        raise UsageError(f"no mouse button {button!r}")
    guest.user32.mouse_event(MOUSE_BUTTONS[button][0 if down else 1], 0, 0, 0, 0)
