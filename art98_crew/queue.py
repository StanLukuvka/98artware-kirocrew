"""The VM queue: one file, `queue.json`, changed under a lock, so every render takes its turn."""

from __future__ import annotations

import fcntl
import itertools
import json
import os
import statistics
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from . import history, paths
from .config import Config
from .errors import ToolError

POLL_S = 0.5
BEAT_S = 5.0
STALE_S = 30.0
DEFAULT_DURATION_S = 60.0
KEEP_DURATIONS = 5
OWNER_MAX = 3
PRIORITY_OWNER, PRIORITY_REQUEST, PRIORITY_CRON = 0, 1, 2
_counter = itertools.count(1)


def _now() -> float:
    return time.time()


def _file():
    return paths.data_dir() / "queue.json"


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


@contextmanager
def _locked() -> Iterator[dict]:
    """Hold the lock, yield the (pruned) state, and write it back when the block ends."""
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file.with_name("queue.json.lock"), "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            state = _read()
            _prune(state)
            before = json.dumps(state, sort_keys=True)
            yield state
            if json.dumps(state, sort_keys=True) != before or not file.exists():
                _write(state)
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _read() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    entries = data.get("entries") if isinstance(data, dict) else None
    recent = data.get("recent") if isinstance(data, dict) else None
    return {
        "version": 1,
        "entries": [e for e in entries or [] if isinstance(e, dict) and "ticket" in e],
        "recent": recent if isinstance(recent, dict) else {},
    }


def _write(state: dict) -> None:
    file = _file()
    tmp = file.with_name(f".queue.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    os.replace(tmp, file)


def _prune(state: dict) -> None:
    now = _now()
    keep = []
    for entry in state["entries"]:
        if not _alive(entry.get("pid")):
            continue
        if entry.get("state") != "running" and now - float(entry.get("beat", 0)) > STALE_S:
            continue
        keep.append(entry)
    state["entries"] = keep


def _order(state: dict) -> list[dict]:
    """Running entries first, then waiting ones by priority and arrival."""
    return sorted(
        state["entries"],
        key=lambda e: (e.get("state") != "running", e["priority"], e["enqueued"]),
    )


def _median(state: dict, kind: str) -> float:
    durations = state["recent"].get(kind) or []
    return float(statistics.median(durations)) if durations else DEFAULT_DURATION_S


def _hourly_counts(requester: str) -> tuple[int, int]:
    """Return (all requests, this requester's requests) in the last hour, from history."""
    cutoff = _now() - 3600
    total = mine = 0
    for row in history.recent(100000, {"source": "request"}):
        try:
            when = datetime.fromisoformat(str(row.get("t"))).timestamp()
        except ValueError:
            continue
        if when < cutoff:
            continue
        total += 1
        mine += 1 if row.get("requester") == requester else 0
    return total, mine


def enqueue(kind: str, priority: int, requester: str, label: str, cfg: Config) -> str:
    """Add an entry and return its ticket, or refuse with `queue_full`, `requester_busy`,
    `rate_limited`."""
    with _locked() as state:
        entries = state["entries"]
        if priority == PRIORITY_REQUEST:
            total, mine = _hourly_counts(requester)
            waiting = [e for e in entries if e["priority"] == PRIORITY_REQUEST]
            if any(e["requester"] == requester for e in waiting):
                raise ToolError(
                    "You already have a request waiting or running. Wait for it to finish.",
                    "requester_busy",
                )
            if len(waiting) >= cfg.request_queue_max:
                raise ToolError(
                    f"The queue already holds {cfg.request_queue_max} requests. Try again later.",
                    "queue_full",
                )
            if total >= cfg.request_per_hour:
                raise ToolError(
                    f"The desk takes {cfg.request_per_hour} requests an hour and has had that "
                    "many. Try again later.",
                    "rate_limited",
                )
            if mine >= cfg.request_per_requester_hour:
                raise ToolError(
                    f"One requester can make {cfg.request_per_requester_hour} requests an hour. "
                    "Try again later.",
                    "rate_limited",
                )
        elif (
            priority == PRIORITY_OWNER
            and sum(1 for e in entries if e["priority"] == PRIORITY_OWNER) >= OWNER_MAX
        ):
            raise ToolError(
                f"{OWNER_MAX} of your renders are already waiting or running.", "queue_full"
            )
        now = _now()
        ticket = f"q-{int(now)}-{os.getpid()}-{next(_counter)}"
        entries.append(
            {
                "ticket": ticket,
                "kind": kind,
                "priority": priority,
                "requester": requester,
                "label": label,
                "pid": os.getpid(),
                "enqueued": now,
                "beat": now,
                "state": "waiting",
            }
        )
    return ticket


def _find(state: dict, ticket: str) -> dict | None:
    return next((e for e in state["entries"] if e["ticket"] == ticket), None)


def wait_turn(ticket: str, timeout: float | None = None) -> None:
    """Block until the ticket is first and the VM is free; mark it running."""
    started = time.monotonic()
    last_beat = 0.0
    while True:
        with _locked() as state:
            entry = _find(state, ticket)
            if entry is None:
                raise ToolError("This render's place in the queue was lost.", "queue_lost")
            order = _order(state)
            if order[0]["ticket"] == ticket:
                entry["state"] = "running"
                entry["beat"] = _now()
                return
            if time.monotonic() - last_beat >= BEAT_S:
                entry["beat"] = _now()
                last_beat = time.monotonic()
        if timeout is not None and time.monotonic() - started >= timeout:
            raise ToolError("The queue did not reach this render in time.", "queue_timeout")
        time.sleep(POLL_S)


def finish(ticket: str, seconds: float | None = None) -> None:
    """Remove the entry and, when it finished its work, record how long it took."""
    with _locked() as state:
        entry = _find(state, ticket)
        if entry is None:
            return
        state["entries"].remove(entry)
        if seconds is not None:
            durations = state["recent"].setdefault(entry["kind"], [])
            durations.append(round(float(seconds), 2))
            del durations[:-KEEP_DURATIONS]


@contextmanager
def turn(ticket: str, timeout: float | None = None) -> Iterator[None]:
    """Wait for the turn, run the block, and always leave the queue."""
    started = None
    done = False
    try:
        wait_turn(ticket, timeout)
        started = time.monotonic()
        yield
        done = True
    finally:
        elapsed = time.monotonic() - started if (done and started is not None) else None
        finish(ticket, elapsed)


def position(ticket: str) -> int | None:
    """Return the place in line (1 is running now), or None when the ticket is not queued."""
    with _locked() as state:
        for index, entry in enumerate(_order(state), 1):
            if entry["ticket"] == ticket:
                return index
    return None


def eta(ticket: str) -> int | None:
    """Return seconds until this entry is done: the medians of those ahead, plus its own."""
    with _locked() as state:
        total = 0.0
        for entry in _order(state):
            total += _median(state, entry["kind"])
            if entry["ticket"] == ticket:
                return round(total)
    return None


def snapshot() -> list[dict]:
    """Return every entry in order with its position and estimate."""
    with _locked() as state:
        rows, total = [], 0.0
        for index, entry in enumerate(_order(state), 1):
            total += _median(state, entry["kind"])
            rows.append(
                {
                    "ticket": entry["ticket"],
                    "kind": entry["kind"],
                    "label": entry["label"],
                    "requester": entry["requester"],
                    "priority": entry["priority"],
                    "state": entry["state"],
                    "position": index,
                    "eta_s": round(total),
                }
            )
        return rows


def requests() -> list[dict]:
    """Return the requests waiting or running, in turn order, without the requester's name."""
    with _locked() as state:
        order = _order(state)
        return [
            {
                "ticket": entry["ticket"],
                "template": entry["label"],
                "state": entry["state"],
                "position": index,
                "since": entry["enqueued"],
            }
            for index, entry in enumerate(order, 1)
            if entry["priority"] == PRIORITY_REQUEST
        ]


def prune() -> int:
    """Drop dead and stale entries now and return how many are left."""
    with _locked() as state:
        return len(state["entries"])


def recent_durations(kind: str) -> list[float]:
    """Return the last five durations of a kind."""
    with _locked() as state:
        return list(state["recent"].get(kind, []))
