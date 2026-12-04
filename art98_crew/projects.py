"""The registry of scenes repositories (`projects.json`), written under a lock."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import paths


@dataclass(frozen=True)
class Project:
    """A registered scenes repository: its id, main checkout and default branch."""

    id: str
    path: Path
    default_branch: str
    created: str
    by: str


def project_id(path: str | Path) -> str:
    """Return `p-` and 8 hex digits of the sha256 of the real path."""
    real = os.path.realpath(path)
    return "p-" + hashlib.sha256(real.encode("utf-8")).hexdigest()[:8]


def _file() -> Path:
    return paths.data_dir() / "projects.json"


def _read() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    projects = data.get("projects")
    return {
        "version": 1,
        "default": data.get("default") or "",
        "projects": projects if isinstance(projects, dict) else {},
    }


@contextmanager
def _locked() -> Iterator[None]:
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file.with_name("projects.json.lock"), "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _write(data: dict) -> None:
    file = _file()
    tmp = file.with_name(f".projects.json.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, file)


def _project(pid: str, entry: dict) -> Project | None:
    try:
        return Project(
            pid,
            Path(entry["path"]),
            str(entry.get("default_branch") or "main"),
            str(entry.get("created") or ""),
            str(entry.get("by") or "app"),
        )
    except (KeyError, TypeError):
        return None


def register(path: str | Path, default_branch: str = "main", by: str = "app") -> Project:
    """Register a repository (idempotent) and return it; the first one becomes the default."""
    real = Path(os.path.realpath(path))
    pid = project_id(real)
    with _locked():
        data = _read()
        entry = data["projects"].get(pid)
        if entry is None:
            entry = {
                "path": str(real),
                "default_branch": default_branch,
                "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "by": by,
            }
            data["projects"][pid] = entry
        if not data["default"] or data["default"] not in data["projects"]:
            data["default"] = pid
        _write(data)
    project = _project(pid, entry)
    assert project is not None
    return project


def by_id(pid: str) -> Project | None:
    """Return the project with this id, or None."""
    entry = _read()["projects"].get(pid)
    return _project(pid, entry) if isinstance(entry, dict) else None


def by_path(path: str | Path) -> Project | None:
    """Return the project whose main checkout is `path` (compared by real path), or None."""
    return by_id(project_id(path))


def default() -> Project | None:
    """Return the default project, or None when nothing is registered."""
    data = _read()
    entry = data["projects"].get(data["default"])
    return _project(data["default"], entry) if isinstance(entry, dict) else None


def set_default(pid: str) -> None:
    """Make a registered project the default; ignore an unknown id."""
    with _locked():
        data = _read()
        if pid in data["projects"]:
            data["default"] = pid
            _write(data)


def default_branch(pid: str) -> str:
    """Return the project's default branch (`main` when unknown)."""
    project = by_id(pid)
    return project.default_branch if project else "main"


def all_projects() -> list[Project]:
    """Return every registered project."""
    found = (_project(pid, e) for pid, e in _read()["projects"].items() if isinstance(e, dict))
    return [p for p in found if p]
