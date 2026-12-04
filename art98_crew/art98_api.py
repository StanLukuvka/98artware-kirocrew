"""The only module that imports art98: load the checkout, attach, read keys, build child env."""

from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import os
import re
import sys
import threading
import time
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import gitcmd
from .config import Config, expand_dir
from .errors import ToolError

_LOCK = threading.RLock()
_CWD_LOCK = threading.RLock()
_CACHE: dict[str, Art98] = {}
_VERSION_CACHE: dict[str, tuple[float, dict]] = {}
VERSION_TTL_S = 60.0
_ENGINE: dict[str, Any] | None = None  # the one cached engine check (None: never made)
SET_DIR = "Ask the owner to enter the art98 checkout in the Settings tab of the Artware98 page."


def loaded_root() -> Path | None:
    """Return the checkout this process has already imported art98 from, or None."""
    with _LOCK:
        roots = [Path(key) for key in _CACHE]
    return roots[0] if roots else None


def restart_needed(cfg: Config) -> bool:
    """Return True when `art98_dir` now names another checkout than the one already imported.

    One process can hold one art98 (Python keeps the first import), so the backend, and an agent
    session's MCP server, must restart to use the new folder.
    """
    loaded = loaded_root()
    if loaded is None or not cfg.art98_dir:
        return False
    try:
        return expand_dir(cfg.art98_dir).resolve() != loaded.resolve()
    except (ToolError, OSError):
        return False


def _reset() -> None:
    """Forget what was loaded (for tests)."""
    with _LOCK:
        _CACHE.clear()
        _VERSION_CACHE.clear()
        _engine_reset()


def _engine_reset() -> None:
    global _ENGINE
    _ENGINE = None


def engine_facts() -> dict[str, Any] | None:
    """Return the cached engine check (`ok`, `at`, `vnc`, `container`, `image_stale`, `error`).

    None until the owner has asked for one. This never starts a process.
    """
    with _LOCK:
        return dict(_ENGINE) if _ENGINE is not None else None


def runtime_dir_fallback() -> None:
    """Set XDG_RUNTIME_DIR to /run/user/<uid> when it is unset and that folder exists."""
    if not os.environ.get("XDG_RUNTIME_DIR"):
        candidate = Path(f"/run/user/{os.getuid()}")
        if candidate.is_dir():
            os.environ["XDG_RUNTIME_DIR"] = str(candidate)


def checkout_root(cfg: Config) -> Path:
    """Return the checkout folder from `art98_dir`, or refuse with `not_configured`."""
    if not cfg.art98_dir:
        raise ToolError(
            f"art98 is not set up. {SET_DIR}",
            "not_configured",
            setting="art98_dir",
        )
    root = expand_dir(cfg.art98_dir)
    if not (root / "core" / "art98" / "__init__.py").is_file():
        raise ToolError(
            f"The art98 checkout in Settings names {root}, which has no core/art98. {SET_DIR}",
            "not_configured",
            setting="art98_dir",
        )
    return root


def _requires_python(root: Path) -> tuple[int, int] | None:
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    spec = str(data.get("project", {}).get("requires-python", ""))
    match = re.search(r">=\s*(\d+)\.(\d+)", spec)
    return (int(match.group(1)), int(match.group(2))) if match else None


def _module_dir(module: Any) -> Path | None:
    file = getattr(module, "__file__", None)
    return Path(file).resolve().parent if file else None


def _conflict(core: Path) -> None:
    present = sys.modules.get("art98")
    if present is not None:
        where = _module_dir(present)
        if where is None or where.parent != core.resolve():
            raise ToolError(
                f"Another art98 is already loaded from {where}, but art98_dir points at "
                f"{core.resolve().parent}. Restart the session or fix art98_dir.",
                "art98_conflict",
            )
        return
    try:
        spec = importlib.util.find_spec("art98")
    except (ImportError, ValueError):
        spec = None
    if spec is not None and spec.origin:
        found = Path(spec.origin).resolve().parent
        if found.parent != core.resolve():
            raise ToolError(
                f"Python would load art98 from {found}, but art98_dir points at "
                f"{core.resolve().parent}. Remove the other copy or fix art98_dir.",
                "art98_conflict",
            )


class _NoEngine:
    """A container engine stand-in whose every use fails at once, with no process started."""

    def __init__(self, error: type[Exception]) -> None:
        self._error = error

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Art98 runs the engine by calling it (`engine(*command, *args)`): fail at once."""
        raise self._error("the container engine is not used for a routine status")

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        raise self._error("the container engine is not used for a routine status")


class _Probe:
    """Wrap the real engine and remember whether it failed (its `port` miss does not count)."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine
        self.failed: Exception | None = None

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Forward a direct call to the wrapped engine and remember a failure."""
        try:
            return self._engine(*args, **kwargs)
        except Exception as error:
            if self.failed is None:
                self.failed = error
            raise

    def __getattr__(self, name: str) -> Any:
        target = getattr(self._engine, name)
        if name.startswith("__") or not callable(target):
            return target

        def call(*args: Any, **kwargs: Any) -> Any:
            try:
                return target(*args, **kwargs)
            except Exception as error:
                if name != "port" and self.failed is None:
                    self.failed = error
                raise

        return call


class Art98:
    """The loaded art98: every call the app makes into it goes through this object."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.core = root / "core"
        self.art98 = importlib.import_module("art98")
        self.service = importlib.import_module("art98.container.service")
        self.host = importlib.import_module("art98.container.host")
        self.settings = importlib.import_module("art98.settings")
        self.keyboard = importlib.import_module("art98.actions.keyboard")
        self.win32 = importlib.import_module("art98.guest.win32")
        self.KEY_HOLD_MS = self.keyboard.KEY_HOLD_MS
        self.KEY_SETTLE = self.keyboard.KEY_SETTLE

    # -- settings

    @contextmanager
    def cwd(self, cfg: Config | None = None) -> Iterator[Path]:
        """Change into `client_dir` (or the checkout) under one lock, and change back after."""
        target = expand_dir(cfg.client_dir) if cfg and cfg.client_dir else self.root
        with _CWD_LOCK:
            previous = os.getcwd()
            os.chdir(target)
            try:
                yield target
            finally:
                os.chdir(previous)

    def settings_load(self, cfg: Config | None = None) -> Any:
        """Return art98's Settings, found from `client_dir` or the checkout."""
        with self.cwd(cfg):
            return self.settings.load()

    def with_token(self, settings: Any, cfg: Config) -> Any:
        """Return settings that carry the token, or refuse with `no_token` (never read work/)."""
        if cfg.vm_token:
            return dataclasses.replace(settings, token=cfg.vm_token)
        if getattr(settings, "token_file", None):
            path = Path(settings.token_path).resolve()
            work = Path(settings.work_dir).resolve()
            if path == work or work in path.parents:
                raise ToolError(
                    "The token file named in art98.toml is inside art98's work/ folder, which "
                    "this app never opens. Move the file elsewhere and point `[vm] token_file` "
                    "at it, or give the app the token in the Settings tab of the Artware98 page.",
                    "no_token",
                )
            return settings
        raise ToolError(
            "No VM token is set. Ask the owner to enter the VM token in the Settings tab "
            "of the Artware98 page (or to set `[vm] token_file` in art98.toml to a file outside "
            "work/).",
            "no_token",
            setting="vm_token",
        )

    def token_state(self, settings: Any, cfg: Config) -> str:
        """Return `set`, `file` or `missing` without opening any file."""
        if cfg.vm_token:
            return "set"
        try:
            self.with_token(settings, cfg)
        except ToolError:
            return "missing"
        return "file"

    # -- calls

    def attach(self, settings: Any, *, revert: bool = False, wait: float = 0.0):
        """Return art98's attach context manager."""
        return self.service.attach(settings, revert=revert, wait=wait)

    def status(self, settings: Any) -> dict:
        """Return art98's status from the VM's control socket only (it takes no lock).

        The engine stand-in fails at once, so no container engine process is ever started and the
        engine-only facts (`vnc`, `container`, `image_stale`) stay empty. Read `engine_facts()`.
        """
        return self.service.status(settings, engine=_NoEngine(self.host.ContainerError))

    def engine_check(self, settings: Any) -> dict:
        """Ask the real container engine once (an owner action) and cache what it said.

        A failure (engine error, OS or permission error) is remembered and is not retried until
        the owner asks again. Never raises; the answer is also what `engine_facts()` returns.
        """
        global _ENGINE
        probe: _Probe | None = None
        error: Exception | None = None
        info: dict = {}
        try:
            probe = _Probe(self.service.Engine())
            info = self.service.status(settings, engine=probe)
            error = probe.failed
            if error is None and not info.get("running"):
                error = RuntimeError("the VM is not running")
        except Exception as caught:  # noqa: BLE001 - the check answers, whatever the cause
            error = caught
        facts = {
            "ok": error is None,
            "at": time.time(),
            "vnc": info.get("vnc") if error is None else None,
            "container": info.get("container") if error is None else None,
            "image_stale": bool(info.get("image_stale")) if error is None else False,
            "error": None if error is None else type(error).__name__,
        }
        with _LOCK:
            _ENGINE = facts
        return dict(facts)

    def key_chord(self, combo: str) -> tuple[str, ...]:
        return self.keyboard.key_chord(combo)

    def char_chord(self, char: str) -> tuple[str, ...]:
        return self.keyboard.char_chord(char)

    def mouse_button(self, guest: Any, button: str, down: bool) -> None:
        self.win32.mouse_button(guest, button, down)

    def screen_size(self, guest: Any) -> tuple[int, int]:
        return self.win32.screen_size(guest)

    def cursor_pos(self, guest: Any) -> tuple[int, int]:
        return self.win32.cursor_pos(guest)

    # -- facts

    def version_info(self) -> dict:
        """Return `{dir, version, commit}`, cached for 60 seconds."""
        return version_info(self.root)


def version_info(root: Path) -> dict:
    """Return `{dir, version, commit}` for a checkout without importing it (cached 60 s)."""
    key = str(root)
    now = time.monotonic()
    cached = _VERSION_CACHE.get(key)
    if cached and now - cached[0] < VERSION_TTL_S:
        return cached[1]
    version = None
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        version = data.get("project", {}).get("version")
    except (OSError, ValueError):
        pass
    info = {"dir": key, "version": version, "commit": gitcmd.short_head(root)}
    _VERSION_CACHE[key] = (now, info)
    return info


def load(cfg: Config) -> Art98:
    """Load the checkout named by `art98_dir` (once per path) and return the adapter."""
    root = checkout_root(cfg)
    key = str(root.resolve())
    with _LOCK:
        cached = _CACHE.get(key)
        if cached is not None:
            return cached
        needed = _requires_python(root)
        if needed and sys.version_info[:2] < needed:
            raise ToolError(
                f"This checkout needs Python {needed[0]}.{needed[1]} or newer; Crew runs "
                f"{sys.version_info[0]}.{sys.version_info[1]}.",
                "python_too_old",
            )
        core = root / "core"
        _conflict(core)
        sys.dont_write_bytecode = True
        runtime_dir_fallback()
        if str(core) not in sys.path:
            sys.path.insert(0, str(core))
        try:
            art = Art98(root)
        except ImportError as error:
            raise ToolError(
                f"art98 could not be imported from {core} ({type(error).__name__}).",
                "not_configured",
                setting="art98_dir",
            ) from None
        _CACHE[key] = art
        return art


def child_env(cfg: Config) -> dict[str, str]:
    """Return the only environment a render child gets (Requirement 8.3)."""
    root = checkout_root(cfg)
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR")
        if k in os.environ
    }
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime and Path(f"/run/user/{os.getuid()}").is_dir():
        runtime = f"/run/user/{os.getuid()}"
    if runtime:
        env["XDG_RUNTIME_DIR"] = runtime
    env["PYTHONPATH"] = str(root / "core")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if cfg.vm_token:
        env["ART98_TOKEN"] = cfg.vm_token
    return env


def render_cwd(cfg: Config) -> Path:
    """Return the working folder of a render child: `client_dir`, else the checkout."""
    return expand_dir(cfg.client_dir) if cfg.client_dir else checkout_root(cfg)
