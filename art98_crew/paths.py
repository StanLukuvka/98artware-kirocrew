"""The data folder, bare-name checks for media, and the media folders (nothing about the repo)."""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

from .errors import ToolError

APP_ROOT = Path(__file__).resolve().parents[1]
MAX_NAME = 80
SUFFIXES = {"scene": (".py",), "state": (".json",), "screenshot": (".png",)}
RECORDING_SUFFIXES = (".mp4", ".gif")
_SHA12 = re.compile(r"[0-9a-f]{12}")
_FIXED_FOLDERS = ("combined", "requests")


def app_root() -> Path:
    """Return the folder that holds `app.json` (two levels above this module's file)."""
    return APP_ROOT


def data_dir(argv0: str | None = None) -> Path:
    """Return the data folder: ART98_APP_DATA, KIROCREW_HOME, then the launcher path rule."""
    explicit = os.environ.get("ART98_APP_DATA")
    if explicit:
        return Path(explicit)
    home = os.environ.get("KIROCREW_HOME")
    if home:
        return Path(home) / "apps" / "art98" / "data"
    script = argv0 if argv0 is not None else (sys.argv[0] if sys.argv else "")
    if script:
        root = Path(script).resolve().parents[1]
        if root.name == "art98" and root.parent.name == "apps":
            return root / "data"
    raise ToolError(
        "The app cannot tell where its data folder is. Set ART98_APP_DATA to a folder.",
        "no_data_dir",
    )


def _folder(*parts: str) -> Path:
    path = data_dir().joinpath(*parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


def recordings_dir() -> Path:
    """Return `recordings/` in the data folder, made on first use."""
    return _folder("recordings")


def scenes_repo_dir() -> Path:
    """Return `scenes/` in the data folder: the one scenes repository (not made here)."""
    return data_dir() / "scenes"


def takes_dir() -> Path:
    """Return `takes/` in the data folder: one linked checkout per take (not made here)."""
    return data_dir() / "takes"


def screenshots_dir() -> Path:
    """Return `screenshots/` in the data folder, made on first use."""
    return _folder("screenshots")


def tmp_dir() -> Path:
    """Return `tmp/` in the data folder, made on first use."""
    return _folder("tmp")


def check_name(kind: str, name: object) -> str:
    """Return `name` when it is a bare name of `kind` (scene, state, screenshot), else refuse."""
    suffixes = SUFFIXES.get(kind)
    if suffixes is None:
        raise ToolError(f"unknown kind of file: {kind!r}", "bad_arguments")
    return _bare_name(name, suffixes, kind)


def _bare_name(name: object, suffixes: tuple[str, ...], what: str) -> str:
    wanted = " or ".join(suffixes)
    if not isinstance(name, str) or not name:
        raise ToolError(f"A {what} name is a bare file name ending {wanted}.", "bad_arguments")
    if len(name) > MAX_NAME:
        raise ToolError(f"A {what} name is at most {MAX_NAME} characters.", "bad_arguments")
    if name.startswith("."):
        raise ToolError(f"A {what} name does not start with a dot.", "bad_arguments")
    if "/" in name or "\\" in name:
        raise ToolError(f"A {what} name has no path separator: use the bare name.", "bad_arguments")
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise ToolError(f"A {what} name has no control character.", "bad_arguments")
    if not name.endswith(suffixes) or name in suffixes:
        raise ToolError(f"A {what} name ends in {wanted}.", "bad_arguments")
    return name


def check_recording_ref(ref: object) -> tuple[str, str]:
    """Return (folder, file) for `<sha12>/<file>`, `combined/<file>` or `requests/<file>`."""
    if not isinstance(ref, str) or ref.count("/") != 1:
        raise ToolError(
            "A recording is named <sha12>/<file>, combined/<file> or requests/<file>.",
            "bad_arguments",
        )
    folder, file = ref.split("/")
    if folder not in _FIXED_FOLDERS and not _SHA12.fullmatch(folder):
        raise ToolError(
            "A recording's folder is 12 lowercase hex digits, combined or requests.",
            "bad_arguments",
        )
    _bare_name(file, RECORDING_SUFFIXES, "recording")
    return folder, file


def resolve_recording(ref: object) -> Path:
    """Return the path of an existing recording, or refuse with `not_found`."""
    folder, file = check_recording_ref(ref)
    path = recordings_dir() / folder / file
    if not path.is_file():
        raise ToolError(f"No recording {folder}/{file}.", "not_found")
    return path


def _entry(path: Path, name: str) -> dict:
    stat = path.stat()
    modified = datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds")
    return {"name": name, "bytes": stat.st_size, "modified": modified, "_mtime": stat.st_mtime}


def listing(kind: str) -> list[dict]:
    """List recordings or screenshots, newest first, with name, bytes and modified time."""
    if kind == "screenshots":
        found = [_entry(p, p.name) for p in screenshots_dir().glob("*.png") if p.is_file()]
    elif kind == "recordings":
        found = []
        for path in recordings_dir().glob("*/*"):
            if path.suffix in RECORDING_SUFFIXES and path.is_file():
                found.append(_entry(path, f"{path.parent.name}/{path.name}"))
    else:
        raise ToolError(f"cannot list {kind!r} here", "bad_arguments")
    found.sort(key=lambda e: (e["_mtime"], e["name"]), reverse=True)
    for entry in found:
        del entry["_mtime"]
    return found
