"""Section captures: cover the helper and class-attribute gap art98 does not track."""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from . import paths, scenes
from .errors import ToolError

STALE = (
    "a helper file or a class setting of this scene changed since its last full render, so this "
    "section cannot be rendered on its own"
)
NO_CAPTURE = (
    "this scene has no full render to start a section from, so this section cannot be rendered "
    "on its own"
)
ASK_FIRST = "A full render of the whole scene would fix that. Ask the owner before you run one."


def _file() -> Path:
    return paths.data_dir() / "captures.json"


def key(worktree: Path, scene_file: str, scene_class: str | None) -> str:
    """Return the record key: the real worktree path, the scene file and the scene class."""
    return f"{os.path.realpath(worktree)}|{scene_file}|{scene_class or ''}"


def _read() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data.get("captures", {}) if isinstance(data, dict) else {}


@contextmanager
def _locked() -> Iterator[None]:
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file.with_name("captures.json.lock"), "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def digests(
    worktree: Path, scene_file: str, scene_class: str | None
) -> tuple[str, str, str | None]:
    """Return (helpers digest, class-level digest, the class used) for the working tree."""
    reader = scenes.working_tree_reader(worktree)
    files = scenes.collect(reader, scene_file)
    source = files[f"scenes/{scene_file}"]
    chosen = scene_class
    if chosen is None:
        classes = scenes.scene_info(source, scene_file)["scenes"]
        chosen = classes[0] if classes else None
    return (
        scenes.helpers_digest(files, scene_file),
        scenes.class_level_digest(source, chosen),
        chosen,
    )


def record(worktree: Path, scene_file: str, scene_class: str | None, commit: str) -> None:
    """Remember the commit and both digests after a full render."""
    helpers, class_level, chosen = digests(worktree, scene_file, scene_class)
    with _locked():
        data = _read()
        data[key(worktree, scene_file, chosen)] = {
            "commit": commit,
            "helpers": helpers,
            "class_level": class_level,
        }
        file = _file()
        tmp = file.with_name(f".captures.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"version": 1, "captures": data}, indent=1), encoding="utf-8")
        os.replace(tmp, file)


def check(worktree: Path, scene_file: str, scene_class: str | None) -> None:
    """Before a `--section` render: refuse `no_capture` or `stale_capture`, else let it run."""
    helpers, class_level, chosen = digests(worktree, scene_file, scene_class)
    saved = _read().get(key(worktree, scene_file, chosen))
    if not saved:
        raise ToolError(f"A section render was refused: {NO_CAPTURE}. {ASK_FIRST}", "no_capture")
    if saved.get("helpers") != helpers or saved.get("class_level") != class_level:
        raise ToolError(f"A section render was refused: {STALE}. {ASK_FIRST}", "stale_capture")


def usable(worktree: Path, scene_file: str, scene_class: str | None) -> bool:
    """Return True when a section render of this scene would find a current capture."""
    try:
        check(worktree, scene_file, scene_class)
    except ToolError:
        return False
    return True
