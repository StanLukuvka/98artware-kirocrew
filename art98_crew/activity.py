"""`activity.json`: who holds the VM right now, so status can say so."""

from __future__ import annotations

import contextlib
import json
import os
import time
from typing import Any

from . import paths

STALE_S = 120


def _file():
    return paths.data_dir() / "activity.json"


def mark(kind: str, name: str, pid: int | None = None, source: str | None = None) -> None:
    """Record that this process (or `pid`, a render child) holds the VM; replace atomically."""
    record = {
        "pid": pid or os.getpid(),
        "owner": os.getpid(),
        "kind": kind,
        "name": name,
        "since": time.time(),
        "source": source,
    }
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(f".activity.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(record), encoding="utf-8")
    os.replace(tmp, file)


def clear() -> None:
    """Remove the record, but only when this process wrote it."""
    try:
        record = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(record, dict) and record.get("owner") == os.getpid():
        with contextlib.suppress(OSError):
            _file().unlink()


def _alive(pid: Any) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read() -> dict[str, Any] | None:
    """Return the record when its process is alive (and, except a render, under 120 s old)."""
    try:
        record = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or not _alive(record.get("pid")):
        return None
    if record.get("kind") != "render" and time.time() - float(record.get("since", 0)) > STALE_S:
        return None
    return {k: record.get(k) for k in ("pid", "kind", "name", "since", "source")}


def holder_text() -> str | None:
    """Return a short phrase for who holds the VM, or None when nobody is recorded."""
    record = read()
    if not record:
        return None
    if record["kind"] == "render":
        return f"a render of this app: {record['name']}"
    return f"this app: {record['kind']} {record['name']}"
