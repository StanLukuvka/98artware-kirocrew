"""The live view: pick VNC or a screenshot, and number each distinct frame."""

from __future__ import annotations

import threading
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from . import vnc
from .config import Config
from .errors import ToolError

ADDRESS_TTL_S = 5.0


@dataclass(frozen=True)
class Frame:
    """One answer: the frame's version, where it came from, and the PNG (None when unchanged)."""

    version: int
    source: str
    png: bytes | None


def vnc_address(value: Any) -> str | None:
    """Turn art98's `vnc` status value (`host:port`, a port number or empty) into `host:port`."""
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return f"127.0.0.1:{value}"
    if isinstance(value, str) and value.strip():
        text = value.strip()
        return f"127.0.0.1:{text}" if text.isdigit() else text
    return None


class Live:
    """Serves `frame(since)` for any number of pollers, with one VNC watcher at a time."""

    def __init__(
        self,
        load_config: Callable[[], Config],
        get_desk: Callable[[Config], Any],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._load_config = load_config
        self._get_desk = get_desk
        self._clock = clock
        self._lock = threading.Lock()
        self._watcher: vnc.Watcher | None = None
        self._watcher_address = ""
        self._address: tuple[float, str | None] | None = None
        self._version = 0
        self._key: tuple[str, int] | None = None
        self._png: bytes | None = None

    def close(self) -> None:
        """Stop the VNC watcher, if one runs."""
        with self._lock:
            watcher, self._watcher = self._watcher, None
        if watcher is not None:
            watcher.close()

    def _address_for(self, cfg: Config, desk: Any) -> str | None:
        if cfg.vnc_address:
            return cfg.vnc_address
        now = self._clock()
        if self._address is not None and now - self._address[0] < ADDRESS_TTL_S:
            return self._address[1]
        try:
            found = vnc_address(desk.status().get("vnc"))
        except ToolError:
            found = None
        self._address = (now, found)
        return found

    def _vnc_frame(self, address: str) -> tuple[int, bytes] | None:
        if self._watcher is None or self._watcher_address != address:
            old, self._watcher = self._watcher, None
            if old is not None:
                old.close()
            try:
                self._watcher = vnc.Watcher(address)
            except ToolError:
                return None
            self._watcher_address = address
        got = self._watcher.frame()
        return (got[0], got[1]) if got and got[1] else None

    def frame(self, since: int | None = None) -> Frame:
        """Return the current frame, or the same version with no PNG when `since` is current.

        Raises ToolError (`busy`, `not_running`, ...) when no source works.
        """
        with self._lock:
            cfg = self._load_config()
            desk = self._get_desk(cfg)
            source, key, png = "", (("", 0)), None
            address = self._address_for(cfg, desk)
            got = self._vnc_frame(address) if address else None
            if got:
                source, key, png = "vnc", ("vnc", got[0]), got[1]
            if png is None:
                shot = desk.screenshot(wait=0)
                source = "screenshot"
                key, png = (source, zlib.crc32(shot.png)), shot.png
            if key != self._key:
                self._version += 1
                self._key, self._png = key, png
            version = self._version
            if since is not None and since == version:
                return Frame(version, source, None)
            return Frame(version, source, self._png)
