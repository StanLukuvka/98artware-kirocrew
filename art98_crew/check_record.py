"""`server_check.json`: the last render server check, kept across a restart of the backend."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import time
from typing import Any

from . import paths
from .config import Config

NAME = "server_check.json"


def _settings(cfg: Config) -> dict[str, str]:
    """Return what a check depends on. The headers are kept only as a digest, never as text."""
    headers = json.dumps([list(pair) for pair in cfg.render_server_headers])
    return {
        "target": cfg.render_target,
        "url": cfg.render_server_url,
        "headers": hashlib.sha256(headers.encode("utf-8")).hexdigest(),
    }


def save(cfg: Config, ok: bool | None, at: float | None = None) -> dict[str, Any]:
    """Write the result of a check with the settings it was made with; return the record."""
    record = {"ok": ok, "at": at if at is not None else time.time(), "with": _settings(cfg)}
    with contextlib.suppress(Exception):  # a missing data folder must not fail the check
        file = paths.data_dir() / NAME
        file.parent.mkdir(parents=True, exist_ok=True)
        tmp = file.with_name(f".{NAME}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(record), encoding="utf-8")
        os.replace(tmp, file)
    return record


def load(cfg: Config) -> dict[str, Any] | None:
    """Return `{ok, at, stale}` from the last saved check, or None when there is none.

    `stale` is True when the target, the server URL or the headers differ from the check's.
    """
    try:
        record = json.loads((paths.data_dir() / NAME).read_text(encoding="utf-8"))
        ok, at, made = record["ok"], record["at"], record["with"]
    except Exception:  # noqa: BLE001 - no file, a bad file or no data folder: no record
        return None
    if ok not in (True, False, None) or not isinstance(at, int | float):
        return None
    return {"ok": ok, "at": at, "stale": made != _settings(cfg)}
