"""A fake bridge: records calls, can raise a timeout, has the real class names."""

from __future__ import annotations

import os
from dataclasses import dataclass

from ..errors import Art98Error


class BridgeError(Art98Error, RuntimeError):
    """The fake guest failed."""


class BridgeTimeout(BridgeError):
    """The fake guest did not answer."""


@dataclass
class Window:
    hwnd: int
    pid: int
    visible: bool
    rect: tuple
    class_name: str
    title: str


@dataclass
class CallResult:
    value: int = 0


class _Dll:
    def __init__(self, bridge, name):
        self._bridge, self._name = bridge, name

    def __getattr__(self, function):
        def call(*args, timeout=None):
            return self._bridge.call(self._name, function, *args)

        return call


class Bridge:
    """The fake bridge of one session."""

    def __init__(self, record):
        self._record = record
        self.pointer = (320, 240)
        self.user32 = _Dll(self, "user32")

    def call(self, dll, function, *args):
        if os.environ.get("FAKE_ART98_TIMEOUT"):
            raise BridgeTimeout(f"the guest did not answer {dll}.{function}")
        self._record(f"call {dll}.{function} {args}")
        if function == "SetCursorPos":
            self.pointer = (args[0], args[1])
        return CallResult(0)

    def windows(self, parent=0):
        return [
            Window(1, 10, True, (0, 0, 100, 100), "Notepad", "Untitled - Notepad"),
            Window(2, 11, False, (0, 0, 1, 1), "Hidden", "hidden"),
            Window(3, 12, True, (0, 0, 1, 1), "NoTitle", ""),
        ]

    def spawn(self, command, cwd=None):
        self._record(f"spawn {command}")
        return 77

    def sync(self, hwnd=0, timeout_ms=500):
        self._record("sync")
        return 0

    def ping(self, timeout=None):
        return 1
