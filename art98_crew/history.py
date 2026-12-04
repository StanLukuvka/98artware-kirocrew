"""The render history (`history.jsonl`, one JSON line per render, keyed by commit)."""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from . import paths

FIELDS = (
    "t", "project", "commit", "branch", "scene_file", "scene", "section", "recording", "gif",
    "ok", "code", "message", "ms", "moved", "source", "art98", "requester", "target",
    "template", "fields_digest", "video_seconds",
)  # fmt: skip


def history_file():
    """Return the path of `history.jsonl` in the data folder."""
    return paths.data_dir() / "history.jsonl"


def log(entry: dict[str, Any]) -> dict[str, Any]:
    """Append one line for a render, as one `write()` under a lock, and return the entry."""
    row = {key: entry.get(key) for key in FIELDS}
    if not row["t"]:
        row["t"] = datetime.now().astimezone().isoformat(timespec="seconds")
    row["message"] = str(row["message"] or "")[:300]
    line = (json.dumps(row, sort_keys=False, separators=(",", ":")) + "\n").encode("utf-8")
    file = history_file()
    file.parent.mkdir(parents=True, exist_ok=True)
    lock = file.with_name("history.jsonl.lock")
    with open(lock, "a+") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        try:
            fd = os.open(file, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                os.write(fd, line)
            finally:
                os.close(fd)
        finally:
            fcntl.flock(guard, fcntl.LOCK_UN)
    return row


def _rows() -> Iterable[dict]:
    try:
        text = history_file().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rows = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _matches(row: dict, filters: dict[str, Any]) -> bool:
    commit = filters.get("commit")
    if commit and not str(row.get("commit") or "").startswith(commit):
        return False
    for key in ("branch", "project", "source"):
        if filters.get(key) and row.get(key) != filters[key]:
            return False
    scene = filters.get("scene")
    if scene:
        names = {row.get("scene_file"), row.get("scene"), str(row.get("scene_file") or "")[:-3]}
        if scene not in names:
            return False
    return True


def recent(limit: int = 50, filters: dict[str, Any] | None = None) -> list[dict]:
    """Return the newest renders first, skipping lines that cannot be read, with filters."""
    filters = {k: v for k, v in (filters or {}).items() if v}
    found = [r for r in reversed(list(_rows())) if _matches(r, filters)]
    return found[: max(0, int(limit))]


def by_commit(project: str | None, commits: Iterable[str]) -> dict[str, list[dict]]:
    """Return `{commit: [renders newest first]}` for a list of commits (full or abbreviated)."""
    wanted = [c for c in commits if c]
    out: dict[str, list[dict]] = {c: [] for c in wanted}
    for row in reversed(list(_rows())):
        if project and row.get("project") != project:
            continue
        full = str(row.get("commit") or "")
        for commit in wanted:
            if full and full.startswith(commit):
                out[commit].append(row)
    return out
