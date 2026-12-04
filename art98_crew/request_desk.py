"""The Request desk: validate a request, wait in the queue, render a template, return a GIF."""

from __future__ import annotations

import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import deliver, gates, gitcmd, paths, queue, render, request_templates
from .config import Config
from .errors import ToolError

WAIT_DEFAULT_S = render.WAIT_DEFAULT_S
WAIT_MAX_S = render.WAIT_MAX_S
KEEP = 50  # finished requests this process remembers
SCRATCH_MAX_AGE_S = 3600
IN_REPO_NOTE = (
    "The working folder is inside a git repository, so the GIF was not copied there. Use gif_path."
)


@dataclass
class Request:
    """One request in this process: who, what, where it stands and, at the end, the answer."""

    ticket: str
    template: str
    requester: str
    copy_to_cwd: bool
    cwd: str
    position: int
    submitted: float = field(default_factory=time.time)
    started: float | None = None
    result: dict | None = None
    done: threading.Event = field(default_factory=threading.Event)


_LOCK = threading.Lock()
_REQUESTS: dict[str, Request] = {}


def _remember(request: Request) -> None:
    with _LOCK:
        _REQUESTS[request.ticket] = request
        finished = [t for t, r in _REQUESTS.items() if r.done.is_set()]
        for ticket in finished[: max(0, len(finished) - KEEP)]:
            del _REQUESTS[ticket]


def _sweep() -> None:
    """Remove scratch folders that an earlier process left behind (killed during a render)."""
    root = paths.data_dir() / "requests"
    if not root.is_dir():
        return
    with _LOCK:
        known = set(_REQUESTS)
    for folder in root.iterdir():
        try:
            old = time.time() - folder.stat().st_mtime > SCRATCH_MAX_AGE_S
        except OSError:
            continue
        if folder.is_dir() and folder.name not in known and old:
            shutil.rmtree(folder, ignore_errors=True)


def _deliver(gif: Path, ticket: str, cwd: str) -> dict:
    """Copy the GIF to `art98-out/` of the worker's folder when it is in no git repository."""
    top, _ = gitcmd.toplevel_and_common_dir(cwd)
    if top is not None:
        return {"note": IN_REPO_NOTE}
    try:
        return {"gif_in_cwd": deliver.copy_to_cwd(gif, f"{ticket}.gif", cwd)}
    except ToolError as error:
        return {"note": f"The GIF was not copied to the working folder: {error.message}"}


def _done(request: Request, rendered: render.RenderResult) -> dict:
    out: dict[str, Any] = {
        "ok": True,
        "state": "done",
        "ticket": request.ticket,
        "template": request.template,
        "gif_path": rendered.gif_path,
        "bytes": rendered.bytes,
        "render_seconds": rendered.render_seconds,
        "video_seconds": rendered.video_seconds,
    }
    if request.copy_to_cwd and rendered.gif_path:
        out.update(_deliver(Path(rendered.gif_path), request.ticket, request.cwd))
    return out


def _work(request: Request, cfg: Config, runner: Any, fields: dict[str, str]) -> None:
    """Thread body: take the turn, make the private copy, render, clean up, store the answer."""
    scratch: Path | None = None
    try:
        rcfg = render.request_cfg(cfg)
        with queue.turn(request.ticket):
            request.started = time.time()
            made = request_templates.render_template(
                request.template, fields, request.ticket, embed=cfg.render_target == "server"
            )
            scratch = made["folder"]
            rendered = render.run(
                render.RenderRequest(
                    animation="scene.py",
                    source="request",
                    requester=request.requester,
                    scene_path=made["scene"],
                    out_stem=request.ticket,
                    template=request.template,
                    fields_digest=request_templates.digest(fields),
                ),
                rcfg,
                runner,
            )
        request.result = _done(request, rendered)
    except ToolError as error:
        request.result = {**error.as_result(), "ticket": request.ticket}
    except BaseException as error:  # noqa: BLE001 - the thread must always store an answer
        request.result = {
            "ok": False,
            "error": f"The request failed ({type(error).__name__}).",
            "code": "internal",
            "ticket": request.ticket,
        }
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)
        request.done.set()


def submit(args: dict, tc: Any) -> dict:
    """Steps 1 to 3: check, enqueue, start the worker thread and wait up to `wait_s`."""
    cfg = tc.cfg()
    gates.requests_allowed(cfg)
    template_id = request_templates.template(args["template"]).id
    fields = request_templates.validate(template_id, args["fields"])
    requester = request_templates.requester_name(args["requester"])
    _sweep()
    ticket = queue.enqueue("request", queue.PRIORITY_REQUEST, requester, template_id, cfg)
    request = Request(
        ticket,
        template_id,
        requester,
        bool(args.get("copy_to_cwd", True)),
        tc.cwd,
        queue.position(ticket) or 1,
    )
    _remember(request)
    runner = tc.runner(render.request_cfg(cfg))
    try:
        threading.Thread(
            target=_work, args=(request, cfg, runner, fields), name=ticket, daemon=True
        ).start()
    except BaseException:
        queue.finish(ticket)
        request.done.set()
        raise
    return answer(request, args.get("wait_s", WAIT_DEFAULT_S))


def answer(request: Request, wait_s: float) -> dict:
    """Wait up to `wait_s` for the request and return its answer, or where it stands."""
    request.done.wait(max(0.0, min(float(wait_s), WAIT_MAX_S)))
    if request.done.is_set() and request.result is not None:
        result = dict(request.result)
        result["position"] = request.position
        if request.started:
            result["waited_s"] = round(request.started - request.submitted, 1)
        return result
    return {
        "ok": True,
        "state": "running" if request.started else "queued",
        "ticket": request.ticket,
        "template": request.template,
        "position": queue.position(request.ticket) or 1,
        "eta_s": queue.eta(request.ticket),
        "note": "Not done yet. Call art98_request_status with this ticket and wait_s.",
    }


def status(args: dict, tc: Any) -> dict:
    """Return where a request of this session stands, waiting up to `wait_s` for it."""
    ticket = args["ticket"]
    if not request_templates.TICKET.fullmatch(ticket):
        raise ToolError("That is not a request ticket.", "bad_arguments")
    with _LOCK:
        request = _REQUESTS.get(ticket)
    if request is None:
        raise ToolError("This session has no request with that ticket.", "not_found")
    return answer(request, args.get("wait_s", 0))


def templates(args: dict, tc: Any) -> dict:
    """Return the templates, their fields and the limits that apply."""
    cfg = tc.cfg()
    return {
        "templates": request_templates.catalogue(),
        "enabled": cfg.allow_requests,
        "limits": {
            "queue_max": cfg.request_queue_max,
            "per_hour": cfg.request_per_hour,
            "per_requester_hour": cfg.request_per_requester_hour,
            "time_limit_s": cfg.request_timeout_s,
        },
    }


def forget_all() -> None:
    """Drop every remembered request (tests)."""
    with _LOCK:
        _REQUESTS.clear()


__all__ = ["Request", "answer", "forget_all", "status", "submit", "templates"]
