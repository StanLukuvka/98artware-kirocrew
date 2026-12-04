"""The desk seam: the Desk protocol, the screenshot type and the table of art98 errors."""

from __future__ import annotations

import itertools
import os
import struct
import sys
import time
import traceback
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Protocol

from . import activity, art98_api, config, paths
from .errors import ToolError
from .redact import redact


@dataclass(frozen=True)
class Shot:
    """A screenshot: PNG bytes, the screen size read from the header, and the cursor."""

    png: bytes
    width: int
    height: int
    cursor: tuple[int, int] | None = None


def png_size(png: bytes) -> tuple[int, int]:
    """Read width and height from a PNG header, with no decoding and no guest call."""
    if len(png) < 24 or png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ToolError("The VM returned something that is not a PNG.", "guest_error")
    return struct.unpack(">II", png[16:24])


class Desk(Protocol):
    """What the tools need from a desktop: the real VM (tests use a fake)."""

    name: str

    def status(self) -> dict: ...
    def screenshot(self, *, wait: float = 5.0) -> Shot: ...
    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> dict: ...
    def type_text(self, text: str) -> dict: ...
    def key(self, keys: str) -> dict: ...
    def windows(self) -> list[dict]: ...
    def open(self, program: str) -> dict: ...
    def win32(self, dll: str, function: str, args: list) -> dict: ...
    def revert(self) -> dict: ...


def _lineage(error: BaseException) -> list[tuple[str, str]]:
    return [(c.__module__ or "", c.__name__) for c in type(error).__mro__]


def _first_line(error: BaseException) -> str:
    text = str(error).strip().splitlines()
    return (text[0] if text else type(error).__name__)[:300]


def translate(error: BaseException, holder: str | None = None) -> ToolError:
    """Map an exception from art98 (matched by class name and module) to a ToolError.

    `holder` says who holds the VM when the app knows ("a render of this app", "another client").
    """
    if isinstance(error, ToolError):
        return error
    lineage = _lineage(error)
    names = {name for module, name in lineage if module.startswith("art98")}
    text = _first_line(error)
    if "Busy" in names:
        who = f" ({holder})" if holder else ""
        return ToolError(f"{text}{who}", "busy")
    if "NotRunning" in names:
        return ToolError(text, "not_running")
    if names & {"Unhealthy", "ServiceError"}:
        return ToolError(text, "vm_unhealthy")
    if names & {"UsageError", "NotFound"}:
        return ToolError(text, "bad_arguments")
    if "Art98Error" in names:
        return ToolError(text, "guest_error")
    if isinstance(error, ValueError | TypeError | KeyError):
        return ToolError(text, "bad_arguments")
    if isinstance(error, OSError):
        return ToolError(
            f"The connection to the VM failed ({type(error).__name__}).", "guest_error"
        )
    return ToolError(f"{type(error).__name__}: {text}", "internal")


# ---------------------------------------------------------------- no local VM


def no_local_sentence(host: str) -> str:
    """Return the sentence every live-desktop tool gives when only a render server exists."""
    return f"The live desktop needs a local art98 VM. Renders go to {host or 'the render server'}."


class NoLocalDesk:
    """The desk when renders go to a render server and there is no local VM to drive."""

    name = "none"

    def __init__(self, host: str) -> None:
        self.host = host
        self.sentence = no_local_sentence(host)

    def _refuse(self, *args: Any, **kwargs: Any) -> Any:
        raise ToolError(self.sentence, "no_local_vm", host=self.host)

    def status(self) -> dict:
        """Return a status that says there is no desk (not a problem) and why."""
        return {
            "connected": False,
            "vm": "none",
            "busy": False,
            "activity": None,
            "ready_snapshot": False,
            "vnc": None,
            "image_stale": False,
            "problems": [],
            "note": self.sentence,
        }

    screenshot = click = type_text = key = windows = open = win32 = revert = _refuse


# ---------------------------------------------------------------- the real desk

ACTION_WAIT_S = 5.0
REVERT_WAIT_S = 10.0
SETTLE_S = 0.3
OPEN_PAUSE_S = 1.0
STATUS_TTL_S = 2.0
_counter = itertools.count(1)
START_HINT = (
    "The VM is not running. The owner starts it (art98 `vm start`; on a new machine "
    "the owner runs art98 `up` once first)."
)


class Art98Desk:
    """The desktop of a real art98 VM: one `with attach(...)` block per action."""

    name = "art98"

    def __init__(self, load_config: Callable[[], config.Config] = config.load) -> None:
        self._load_config = load_config
        self._status: tuple[float, dict] | None = None

    # -- plumbing

    def _prepare(self) -> tuple[art98_api.Art98, Any, config.Config]:
        cfg = self._load_config()
        art = art98_api.load(cfg)
        settings = art.with_token(art.settings_load(cfg), cfg)
        return art, settings, cfg

    @contextmanager
    def _session(
        self, what: str, *, revert: bool = False, wait: float = ACTION_WAIT_S, prepared=None
    ) -> Iterator[tuple[Any, Any]]:
        art, settings, cfg = prepared or self._prepare()
        holder = activity.holder_text() or "another client"
        marked = False
        try:
            with art.attach(settings, revert=revert, wait=wait) as session:
                activity.mark("action", what)
                marked = True
                yield art, session
        except Exception as error:
            problem = translate(error, holder)
            if problem.code == "internal":
                trace = "".join(traceback.format_exception(error))
                print(redact(trace, cfg.secret_values()), file=sys.stderr)
            safe = redact(problem.message, cfg.secret_values())
            raise ToolError(safe, problem.code, **problem.extra) from None
        finally:
            if marked:
                activity.clear()

    @staticmethod
    def _settle(art: Any, session: Any) -> None:
        time.sleep(SETTLE_S)
        session.bridge.sync()

    # -- the Desk protocol

    def status(self) -> dict:
        """Return the DeskStatus; any failure becomes `connected: false` with a note."""
        now = time.monotonic()
        if self._status and now - self._status[0] < STATUS_TTL_S:
            return self._status[1]
        info = self._build_status()
        self._status = (now, info)
        return info

    def _build_status(self) -> dict:
        cfg = self._load_config()
        # Renders go to a server: no VM is needed, so a VM problem is not the owner's to fix.
        server = cfg.render_target == "server"
        base: dict[str, Any] = {
            "connected": False,
            "vm": "none",
            "busy": False,
            "activity": None,
            "ready_snapshot": False,
            "vnc": None,
            "image_stale": False,
            "problems": [],
        }
        try:
            art = art98_api.load(cfg)
            settings = art.settings_load(cfg)
            base["art98"] = art.version_info()
            base["token"] = art.token_state(settings, cfg)
            settings = art.with_token(settings, cfg)
        except ToolError as error:
            if not server:
                base["problems"].append(error.message)
            base["note"] = error.message
            return base
        except Exception as error:
            base["vm"] = "unknown"
            base["note"] = f"art98 could not be read ({type(error).__name__})."
            if not server:
                base["problems"].append(base["note"])
            return base
        try:
            info = art.status(settings)
        except Exception as error:
            note = redact(f"The VM status failed ({type(error).__name__}).", cfg.secret_values())
            base.update(vm="unknown", note=note)
            if not server:
                base["problems"].append(note)
            return base
        running = bool(info.get("running"))
        record = activity.read()
        base["connected"] = running
        base["busy"] = bool(info.get("busy"))
        if not running:
            base["vm"] = "off"
        elif base["busy"]:
            base["vm"] = "busy"
        else:
            base["vm"] = "paused" if info.get("paused") else "running"
        base["ready_snapshot"] = "ready" in (info.get("snapshots") or [])
        # The engine-only facts come from the owner's last explicit check, never from a poll.
        facts = art98_api.engine_facts()
        base["engine"] = (
            {"checked": False}
            if facts is None
            else {"checked": True, "ok": facts["ok"], "at": facts["at"], "error": facts["error"]}
        )
        base["vnc"] = cfg.vnc_address or (facts or {}).get("vnc")
        base["image_stale"] = bool((facts or {}).get("image_stale"))
        if record:
            base["activity"] = {k: record[k] for k in ("kind", "name", "since")}
        elif base["busy"]:
            base["activity"] = {"kind": "another client", "name": None, "since": None}
        if not server:
            if not running:
                base["problems"].append(START_HINT)
            elif not base["ready_snapshot"]:
                base["problems"].append(
                    "The VM has no `ready` snapshot. The owner runs `art98 up`."
                )
            if base["image_stale"]:
                base["problems"].append(
                    "The VM image is older than the code (`art98 up --rebuild`)."
                )
        return base

    def check_engine(self) -> dict:
        """Ask the container engine once (an owner action), cache the answer, drop the 2 s cache."""
        try:
            art, settings, cfg = self._prepare()
        except ToolError as error:
            return {"ok": False, "error": error.message}
        facts = art.engine_check(settings)
        self._status = None
        return facts

    def screenshot(self, *, wait: float = ACTION_WAIT_S) -> Shot:
        """Read the screen without reverting; the VM is left paused as it was."""
        with self._session("screenshot", wait=wait) as (art, session):
            tmp = paths.tmp_dir() / f"shot-{os.getpid()}-{next(_counter)}.png"
            try:
                session.vm.screenshot(tmp)
                png = tmp.read_bytes()
            finally:
                tmp.unlink(missing_ok=True)
            try:
                cursor = tuple(art.cursor_pos(session.bridge))
            except Exception:
                cursor = None
        width, height = png_size(png)
        return Shot(png, width, height, cursor)

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> dict:
        """Move the pointer and press the button once or twice."""
        with self._session("click") as (art, session):
            width, height = art.screen_size(session.bridge)
            if not (0 <= x < width and 0 <= y < height):
                size = f"{width}x{height}"
                raise ToolError(f"({x}, {y}) is outside the {size} screen", "bad_arguments")
            session.bridge.user32.SetCursorPos(x, y)
            for _ in range(2 if double else 1):
                art.mouse_button(session.bridge, button, True)
                art.mouse_button(session.bridge, button, False)
            self._settle(art, session)
        return {"clicked": [x, y], "button": button, "double": double}

    def _press(self, what: str, chords: list, prepared: tuple) -> None:
        with self._session(what, prepared=prepared) as (art, session):
            for chord in chords:
                session.vm.send_keys(*chord, hold_ms=art.KEY_HOLD_MS)
                time.sleep(art.KEY_SETTLE)
            self._settle(art, session)

    def type_text(self, text: str) -> dict:
        """Type text; every character is checked before any key is pressed."""
        prepared = self._prepare()
        try:
            chords = [prepared[0].char_chord(c) for c in text]
        except Exception as error:
            raise translate(error) from None
        self._press("type", chords, prepared)
        return {"typed": len(text)}

    def key(self, keys: str) -> dict:
        """Press space-separated keys and chords."""
        names = keys.split()
        if not names:
            raise ToolError("keys is empty", "bad_arguments")
        prepared = self._prepare()
        try:
            chords = [prepared[0].key_chord(k) for k in names]
        except Exception as error:
            raise translate(error) from None
        self._press("key", chords, prepared)
        return {"pressed": names}

    @staticmethod
    def _window_rows(session: Any) -> list[dict]:
        return [
            {
                "hwnd": w.hwnd,
                "class": w.class_name,
                "title": w.title,
                "rect": list(w.rect),
                "visible": w.visible,
                "pid": w.pid,
            }
            for w in session.bridge.windows()
            if w.visible and w.title
        ]

    def windows(self) -> list[dict]:
        """List visible, titled top-level windows."""
        with self._session("windows") as (_, session):
            return self._window_rows(session)

    def open(self, program: str) -> dict:
        """Start a program in the guest and return the windows afterwards."""
        with self._session("open") as (art, session):
            pid = session.bridge.spawn(program)
            time.sleep(OPEN_PAUSE_S)
            self._settle(art, session)
            rows = self._window_rows(session)
        return {"opened": program, "pid": pid, "windows": rows}

    def win32(self, dll: str, function: str, args: list) -> dict:
        """Call a Win32 function in the guest; the tool checked the gate."""
        with self._session("win32") as (_, session):
            result = session.bridge.call(dll, function, *args)
        return {"value": int(result.value)}

    def revert(self) -> dict:
        """Restore the `ready` snapshot, waiting up to 10 s for a busy VM."""
        with self._session("revert", revert=True, wait=REVERT_WAIT_S) as (art, session):
            self._settle(art, session)
        return {"reverted": "ready"}
