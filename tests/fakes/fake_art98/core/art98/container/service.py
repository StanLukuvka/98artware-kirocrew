"""A fake service: attach is a context manager that logs enter and exit lines to a file."""

from __future__ import annotations

import os
import struct
import time
import zlib
from contextlib import contextmanager
from pathlib import Path

from ..errors import Art98Error
from ..guest.bridge import Bridge
from .host import ContainerError


class ServiceError(Art98Error, RuntimeError):
    """Base of the fake service errors."""


class NotRunning(ServiceError):
    """The fake VM is not running."""


class Unhealthy(ServiceError):
    """The fake VM is sick."""


class Busy(ServiceError):
    """The fake VM is held."""


def _log(line: str) -> None:
    path = os.environ.get("FAKE_ART98_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def _png(width: int = 640, height: int = 480) -> bytes:
    raw = b"".join(b"\x00" + bytes((0, 128, 128)) * width for _ in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class _VM:
    def __init__(self, token=None):
        self.keys = 0
        self.token = token

    def resume(self):
        _log("resume")

    def screenshot(self, path, format="png"):
        _log("screenshot")
        Path(path).write_bytes(_png())
        return Path(path)

    def send_keys(self, *qcodes, hold_ms=40):
        self.keys += 1
        _log(f"keys {' '.join(qcodes)}")
        fail = os.environ.get("FAKE_ART98_FAIL_KEY")
        if fail and self.keys == int(fail):
            leak = f" (token {self.token})" if os.environ.get("FAKE_ART98_LEAK") else ""
            raise Art98Error(f"the guest dropped a key{leak}")
        stop = os.environ.get("FAKE_ART98_EXIT_KEY")
        if stop and self.keys == int(stop):
            raise SystemExit(3)
        interrupt = os.environ.get("FAKE_ART98_INTERRUPT_KEY")
        if interrupt and self.keys == int(interrupt):
            raise KeyboardInterrupt


class Session:
    """The fake session: a VM and a bridge."""

    def __init__(self, token=None):
        self.vm = _VM(token)
        self.bridge = Bridge(_log)


def _busy_file() -> Path | None:
    path = os.environ.get("FAKE_ART98_LOG")
    return Path(path).with_name("busy") if path else None


@contextmanager
def attach(settings=None, *, revert=True, wait=0.0):
    token = getattr(settings, "token", None)
    _log(f"token {'given' if token else 'none'}")
    deadline = time.monotonic() + wait
    while True:
        busy = _busy_file()
        if busy is None or not busy.exists():
            break
        if time.monotonic() >= deadline:
            _log("busy")
            raise Busy("the VM is busy: another render holds it")
        time.sleep(0.02)
    session = Session(token)
    _log(f"enter revert={revert}")
    try:
        yield session
    finally:
        _log("exit")


class Engine:
    """A fake container engine: every call is logged as `engine <name>`; `FAKE_ART98_ENGINE=deny`
    makes each one fail the way a refused `docker` start does."""

    def __call__(self, *args, **kwargs) -> str:
        """The real library runs the engine by calling it, as `compose.run` does."""
        self._call(str(args[0]) if args else "run")
        return "abc123" if args and args[0] == "ps" else ""

    def _call(self, name: str):
        _log(f"engine {name}")
        if os.environ.get("FAKE_ART98_ENGINE") == "deny":
            raise ContainerError("the container engine is not available")

    def port(self, cid: str) -> tuple[str, int]:
        self._call("port")
        return "127.0.0.1", 5901


def status(settings=None, *, engine=None) -> dict:
    busy = _busy_file()
    out = {
        "running": True,
        "busy": bool(busy and busy.exists()),
        "paused": True,
        "snapshots": ["ready"],
        "started_at": "2026-01-01T00:00:00",
        "vnc": None,
        "image_stale": False,
        "container": None,
    }
    try:
        engine = engine or Engine()
        out["container"] = engine("ps")  # called itself, as compose.run does
        host, port = engine.port(out["container"])
        out["vnc"] = f"{host}:{port}"
        engine("created")
        out["image_stale"] = os.environ.get("FAKE_ART98_STALE") == "1"
    except (ContainerError, OSError):
        pass  # no engine: the facts from the socket stand alone
    return out
