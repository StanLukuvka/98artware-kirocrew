"""The one place that names the VM state: running, rendering, stopped or unknown."""

from __future__ import annotations

from typing import Any

from . import gates, remote
from .config import Config

STATES = ("running", "rendering", "stopped", "unknown")
NONE = "none"  # renders go to a server: there is no local VM to name


def describe(
    cfg: Config,
    desk_status: dict,
    render_running: bool = False,
    jobs: list[dict] | tuple = (),
) -> dict[str, Any]:
    """Return `{state, sentence, holder}` for the desk status the desk reported.

    `state` is one of STATES, or "none" when no local VM is used. The strip, the Settings check
    and `art98_status` all read this.
    `holder` names what holds a running VM (a revert, a push or another client), else None.
    """
    target = remote.host_of(cfg) or "the render server"
    if gates.live_desktop_missing(cfg):
        return {
            "state": NONE,
            "sentence": f"No local VM is used: renders go to {target}.",
            "holder": None,
        }
    raw = desk_status.get("vm")
    activity = desk_status.get("activity") or {}
    holder = None
    if desk_status.get("token") == "missing":
        return {
            "state": "unknown",
            "sentence": (
                "The VM state is unknown: no VM token is set. "
                "Enter the VM token in the Settings tab."
            ),
            "holder": None,
        }
    if raw in ("running", "paused", "busy") or desk_status.get("connected"):
        if render_running or (raw == "busy" and activity.get("kind") == "render"):
            name = activity.get("name")
            what = f" {name}" if activity.get("kind") == "render" and name else ""
            return {"state": "rendering", "sentence": f"The VM is rendering{what}.", "holder": None}
        if jobs:
            holder = f"a {jobs[0].get('kind', 'job')}"
        elif raw == "busy":
            holder = str(activity.get("kind") or "another client")
        sentence = "The VM is running."
        if holder:
            sentence = f"The VM is running; {holder} holds it for now."
        return {"state": "running", "sentence": sentence, "holder": holder}
    if raw == "off":
        return {
            "state": "stopped",
            "sentence": (
                "The VM is stopped. Start it yourself "
                "(art98 vm start; on a new machine run art98 up once first)."
            ),
            "holder": None,
        }
    problems = desk_status.get("problems") or []
    why = str(desk_status.get("note") or (problems[0] if problems else "")).strip()
    return {
        "state": "unknown",
        "sentence": f"The VM state is unknown. {why}".strip(),
        "holder": None,
    }


def with_jobs(named: dict[str, Any], jobs: list[dict] | tuple) -> dict[str, Any]:
    """Add a revert or push that holds a running VM to `holder` and the sentence; same state."""
    if named["state"] != "running" or not jobs or named["holder"]:
        return named
    holder = f"a {jobs[0].get('kind', 'job')}"
    return {
        **named,
        "holder": holder,
        "sentence": f"The VM is running; {holder} holds it for now.",
    }
