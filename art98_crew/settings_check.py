"""The checks behind the Settings tab: each says in one plain sentence whether a setting works."""

from __future__ import annotations

import os
import time
from typing import Any

from . import art98_api, gates, queue, remote, render, request_templates
from .config import Config
from .errors import ToolError

CHECKS = ("checkout", "vm", "render_server", "requests")
LABELS = {
    "checkout": "art98 checkout",
    "vm": "VM",
    "render_server": "Render server",
    "requests": "Request desk",
}


def _checkout(cfg: Config, backend: Any) -> tuple[bool | None, str]:
    if gates.live_desktop_missing(cfg):
        return None, f"Not needed: renders go to {remote.host_of(cfg) or 'the render server'}."
    root = art98_api.checkout_root(cfg)
    info = art98_api.version_info(root)
    found = f"art98 {info.get('version') or '?'}"
    if info.get("commit"):
        found += f" ({info['commit']})"
    return True, f"{found} found in {root}."


def _vm(cfg: Config, backend: Any) -> tuple[bool | None, str]:
    engine = backend.check_engine()  # the Check button is the owner's one explicit engine ask
    data = backend.status()
    state = data.get("vm")
    sentence = str(data.get("vm_sentence") or "The VM state is unknown.")
    if state == "none":
        return None, sentence
    if engine.get("ok") is False and state in ("running", "rendering"):
        sentence += " The container engine could not be asked; set vnc_address for the live view."
    return state in ("running", "rendering"), sentence


def _launcher_sentence() -> str:
    name, _path = render.detect_launcher(os.environ.get("PATH"))
    if name == "uv":
        return "Local renders start with uv (found on PATH)."
    return "uv was not found on PATH, so local renders start with python."


def _render_server(cfg: Config, backend: Any) -> tuple[bool | None, str]:
    if not cfg.render_server_url:
        if cfg.render_target == "server":
            return False, "render_target is server, but render_server_url is empty."
        return None, f"No render server is set. Renders run on the local VM. {_launcher_sentence()}"
    sentence = remote.health(cfg)
    if cfg.render_target != "server":
        sentence += f" (It is not used while render_target is local.) {_launcher_sentence()}"
    return True, sentence


def _requests(cfg: Config, backend: Any) -> tuple[bool | None, str]:
    found = [t for t in request_templates.TEMPLATES if request_templates.template_file(t).is_file()]
    total = len(request_templates.TEMPLATES)
    queued = len(queue.requests())
    waiting = (
        "an empty queue" if not queued else f"{queued} in the queue (up to {cfg.request_queue_max})"
    )
    templates = f"{len(found)} of {total} templates found"
    if len(found) < total:
        return False, f"The Request desk is missing template files: {templates}. Reinstall the app."
    try:
        gates.render_allowed(cfg)
        renders = "renders are allowed"
        can_render = True
    except ToolError:
        renders = "renders are off (turn on Allow renders on this PC)"
        can_render = False
    if not cfg.allow_requests:
        return None, f"Requests are off (Allow requests); {templates}, {renders}, {waiting}."
    return can_render, f"Requests are on; {templates}, {renders}, {waiting}."


_RUN = {
    "checkout": _checkout,
    "vm": _vm,
    "render_server": _render_server,
    "requests": _requests,
}


def run(backend: Any, only: str | None = None) -> list[dict]:
    """Run one check or all; each answer is `{id, label, ok, message}` and never raises.

    `ok` is True (works), False (does not, and the message says what to do) or None (not needed).
    """
    cfg = backend.cfg()
    out = []
    for name in (only,) if only else CHECKS:
        try:
            ok, message = _RUN[name](cfg, backend)
        except ToolError as error:
            ok, message = False, error.message
        except Exception as error:  # noqa: BLE001 - a check must answer, not crash the route
            ok, message = False, f"The check failed ({type(error).__name__})."
        if name == "render_server":
            backend.server_check = {"ok": ok, "at": time.time()}
        out.append(
            {"id": name, "label": LABELS[name], "ok": ok, "message": backend.redact(message)}
        )
    return out


__all__ = ["CHECKS", "run"]
