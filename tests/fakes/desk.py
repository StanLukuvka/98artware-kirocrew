"""Test doubles: FakeDesk (a drawn 640x480 desktop) and FakeRenderer. Never shipped with the app."""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import threading
import time
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from art98_crew.desk import Shot
from art98_crew.errors import ToolError

WIDTH, HEIGHT = 640, 480
TEAL = (0, 128, 128)
GREY = (192, 192, 192)
NAVY = (0, 0, 128)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
KEY_NAME = re.compile(
    r"(?:ctrl|alt|shift|win|enter|return|escape|esc|space|tab|backspace|del|delete|insert|home|end"
    r"|pageup|pagedown|up|down|left|right|f(?:[1-9]|1[0-2])|[a-z0-9])"
)


def _png(rows: list[bytearray]) -> bytes:
    raw = b"".join(b"\x00" + bytes(row) for row in rows)

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


def _fill(rows: list[bytearray], x0: int, y0: int, x1: int, y1: int, colour: tuple) -> None:
    x0, x1 = max(0, x0), min(WIDTH, x1)
    block = bytes(colour) * max(0, x1 - x0)
    for y in range(max(0, y0), min(HEIGHT, y1)):
        rows[y][x0 * 3 : x1 * 3] = block


def draw(windows: list[dict], pointer: tuple[int, int]) -> bytes:
    """Draw the desktop: teal ground, one grey window per entry, typed text, a red pointer."""
    rows = [bytearray(bytes(TEAL) * WIDTH) for _ in range(HEIGHT)]
    for win in windows:
        left, top, right, bottom = win["rect"]
        _fill(rows, left, top, right, bottom, BLACK)
        _fill(rows, left + 1, top + 1, right - 1, bottom - 1, GREY)
        _fill(rows, left + 2, top + 2, right - 2, top + 20, NAVY)
        for index, _char in enumerate(win.get("text", "")[:400]):
            col, line = index % 40, index // 40
            x, y = left + 6 + col * 5, top + 28 + line * 10
            if x + 4 < right - 4 and y + 8 < bottom - 4:
                _fill(rows, x, y, x + 4, y + 8, BLACK)
    px, py = pointer
    _fill(rows, px - 3, py - 3, px + 4, py + 4, RED)
    return _png(rows)


class FakeDesk:
    """A desktop in memory. Every method opens and closes a counted session, like Art98Desk."""

    name = "fake"

    def __init__(self) -> None:
        self.sessions_entered = 0
        self.sessions_exited = 0
        self.calls: list[tuple[str, tuple]] = []
        self._windows: list[dict[str, Any]] = []
        self._pointer = (WIDTH // 2, HEIGHT // 2)
        self._next_hwnd = 0x1000
        self._fail: tuple[str, str] | None = None
        self._busy = 0
        self._slow = 0.0
        self._lock = threading.Lock()

    # -- test controls

    def fail_next(self, code: str, message: str) -> None:
        """Make the next session fail with this code and message."""
        self._fail = (code, message)

    def busy_for(self, count: int) -> None:
        """Make the next `count` sessions answer `busy`."""
        self._busy = count

    def slow(self, seconds: float) -> None:
        """Make every session take this long inside its block."""
        self._slow = seconds

    @property
    def screen_size(self) -> tuple[int, int]:
        """The size of the drawn screen."""
        return WIDTH, HEIGHT

    # -- sessions

    @contextmanager
    def _session(self, what: str, *args: Any) -> Iterator[None]:
        with self._lock:
            self.calls.append((what, args))
        if self._busy > 0:
            self._busy -= 1
            raise ToolError("the VM is busy: another render holds it", "busy")
        if self._fail is not None:
            code, message = self._fail
            self._fail = None
            raise ToolError(message, code)
        self.sessions_entered += 1
        try:
            if self._slow:
                time.sleep(self._slow)
            yield
        finally:
            self.sessions_exited += 1

    # -- the Desk protocol

    def status(self) -> dict:
        """Report an idle VM (running); this takes no session."""
        return {
            "connected": True,
            "vm": "running",
            "busy": False,
            "activity": None,
            "ready_snapshot": True,
            "vnc": None,
            "image_stale": False,
            "note": "This is a test double: a drawn desktop, no VM.",
            "art98": {"dir": None, "version": "fake", "commit": None},
            "token": "set",
        }

    def screenshot(self, *, wait: float = 5.0) -> Shot:
        """Return the drawn desktop as a PNG."""
        with self._session("screenshot"):
            return Shot(draw(self._windows, self._pointer), WIDTH, HEIGHT, self._pointer)

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> dict:
        """Move the pointer and raise the window under it."""
        with self._session("click", x, y, button, double):
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
                raise ToolError(
                    f"({x}, {y}) is outside the {WIDTH}x{HEIGHT} screen", "bad_arguments"
                )
            if button not in ("left", "right", "middle"):
                raise ToolError("button is left, right or middle", "bad_arguments")
            self._pointer = (x, y)
            for win in reversed(self._windows):
                left, top, right, bottom = win["rect"]
                if left <= x < right and top <= y < bottom:
                    self._windows.remove(win)
                    self._windows.append(win)
                    break
        return {"clicked": [x, y], "button": button, "double": double}

    def type_text(self, text: str) -> dict:
        """Type into the foreground window; refuse any character the US keyboard lacks first."""
        bad = next(
            (c for c in text if not (c.isascii() and (c.isprintable() or c in "\n\t"))), None
        )
        if bad is not None:
            raise ToolError(f"no key types {bad!r}", "bad_arguments")
        with self._session("type", text):
            if self._windows:
                self._windows[-1]["text"] = self._windows[-1].get("text", "") + text.replace(
                    "\n", " "
                ).replace("\t", " ")
        return {"typed": len(text)}

    def key(self, keys: str) -> dict:
        """Press keys; refuse a name that is not a key before pressing anything."""
        parts = keys.split()
        if not parts:
            raise ToolError("keys is empty", "bad_arguments")
        for chord in parts:
            for name in chord.lower().split("+"):
                if not KEY_NAME.fullmatch(name):
                    raise ToolError(f"no key called {name!r} in {chord!r}", "bad_arguments")
        with self._session("key", keys):
            pass
        return {"pressed": parts}

    def windows(self) -> list[dict]:
        """Return the open windows, back to front."""
        with self._session("windows"):
            return [self._public(w) for w in self._windows]

    def open(self, program: str) -> dict:
        """Open a window titled after the program and return the window list."""
        with self._session("open", program):
            stem = re.sub(r"\.[A-Za-z]{2,4}$", "", program.strip().split("\\")[-1].split("/")[-1])
            title = f"Untitled - {stem.capitalize()}" if stem else "Window"
            n = len(self._windows)
            left, top = 40 + 30 * (n % 8), 40 + 30 * (n % 8)
            self._next_hwnd += 4
            win = {
                "hwnd": self._next_hwnd,
                "class": stem.capitalize() or "Window",
                "title": title,
                "rect": (left, top, left + 320, top + 200),
                "visible": True,
                "pid": 100 + n,
                "text": "",
            }
            self._windows.append(win)
            shown = [self._public(w) for w in self._windows]
        return {"opened": program, "pid": win["pid"], "windows": shown}

    def win32(self, dll: str, function: str, args: list) -> dict:
        """Pretend to call a Win32 function and return 0."""
        with self._session("win32", dll, function, tuple(args)):
            pass
        return {"value": 0}

    def revert(self) -> dict:
        """Close every window and put the pointer back in the middle."""
        with self._session("revert"):
            self._windows.clear()
            self._pointer = (WIDTH // 2, HEIGHT // 2)
        return {"reverted": "ready"}

    @staticmethod
    def _public(win: dict) -> dict:
        return {k: win[k] for k in ("hwnd", "class", "title", "rect", "visible", "pid")}


GIF_1X1 = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00"
    b"\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


class FakeRenderer:
    """The test renderer: writes a short clip with ffmpeg, or a 1x1 GIF without it."""

    requires_video = False

    def __call__(self, job, on_start):
        """Write the outputs the real renderer would; return an Outcome-like result."""
        from art98_crew.render import Outcome

        on_start(os.getpid())
        job.out_video.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = shutil.which("ffmpeg")
        made_video = made_gif = False
        if ffmpeg:
            source = "testsrc=duration=2:size=320x240:rate=10"
            made_video = self._ffmpeg(ffmpeg, source, ["-pix_fmt", "yuv420p"], job.out_video)
            made_gif = self._ffmpeg(ffmpeg, source, ["-vf", "fps=5,scale=160:-1"], job.out_gif)
        if not made_video:
            job.out_video.unlink(missing_ok=True)
        if not made_gif:
            job.out_gif.write_bytes(GIF_1X1)
        return Outcome(0, f"Wrote {job.out_video.name} and {job.out_gif.name}\n", "")

    @staticmethod
    def _ffmpeg(ffmpeg: str, source: str, options: list[str], out) -> bool:
        argv = [ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", source, *options, str(out)]
        try:
            done = subprocess.run(argv, capture_output=True, timeout=60, check=False)
        except (OSError, subprocess.SubprocessError):
            return False
        return done.returncode == 0 and out.is_file()


def desk_factory(cfg: Any) -> Any:
    """A `desk_factory` for ToolContext and Backend: a FakeDesk, unless no local VM can be used."""
    from art98_crew import gates, tools

    if gates.live_desktop_missing(cfg):
        return tools.default_desk_factory(cfg)
    return FakeDesk()


def runner_factory(cfg: Any) -> Any:
    """A `runner_factory`: a FakeRenderer, unless the render goes to a render server."""
    from art98_crew import remote

    if cfg.render_target == "server":
        return remote.RemoteRunner(cfg)
    return FakeRenderer()


FAKES = {"desk_factory": desk_factory, "runner_factory": runner_factory}


def patch_art_info(render_module: Any, monkeypatch: Any = None) -> None:
    """Make `render._art_info` answer a fake version when no art98 checkout is set (tests only)."""
    real = render_module._art_info

    def art_info(cfg: Any) -> dict:
        if cfg.art98_dir or cfg.render_target == "server":
            return real(cfg)
        return {"version": "fake", "commit": None}

    if monkeypatch is not None:
        monkeypatch.setattr(render_module, "_art_info", art_info)
    else:
        render_module._art_info = art_info
