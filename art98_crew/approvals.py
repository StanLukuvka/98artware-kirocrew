"""Owner approvals of a scene by digest (`approvals.json`), kept to 20 digests per scene."""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager

from . import paths

KEEP = 20


def _file():
    return paths.data_dir() / "approvals.json"


def _read() -> dict[str, list[str]]:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
        approved = data.get("approved", {})
    except (OSError, ValueError, AttributeError):
        return {}
    if not isinstance(approved, dict):
        return {}
    return {
        str(name): [d for d in digests if isinstance(d, str)]
        for name, digests in approved.items()
        if isinstance(digests, list)
    }


@contextmanager
def _locked() -> Iterator[None]:
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file.with_name("approvals.json.lock"), "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def is_approved(name: str, digest: str) -> bool:
    """Return True when the owner approved exactly this digest of this scene."""
    return digest in _read().get(name, [])


def approve(name: str, digest: str) -> None:
    """Record the owner's approval of one digest, keeping the newest 20 for the scene."""
    with _locked():
        approved = _read()
        digests = [d for d in approved.get(name, []) if d != digest]
        digests.append(digest)
        approved[name] = digests[-KEEP:]
        file = _file()
        tmp = file.with_name(f".approvals.json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"version": 1, "approved": approved}, indent=2), encoding="utf-8")
        os.replace(tmp, file)


def state(name: str, digest: str) -> str:
    """Return `approved`, `changed` (an older version was approved) or `none` for a scene."""
    digests = _read().get(name, [])
    if digest in digests:
        return "approved"
    return "changed" if digests else "none"
