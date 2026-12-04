"""The backend's routes: read routes for the page, and the owner-only ones that change things."""

from __future__ import annotations

import os
import re
import shutil
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import (
    __version__,
    activity,
    approvals,
    art98_api,
    captures,
    check_record,
    config,
    gates,
    gitcmd,
    history,
    media,
    paths,
    projects,
    prompts,
    queue,
    remote,
    render,
    repo,
    scenes,
    settings_check,
    tools,
    vmstate,
)
from . import (
    desk as desk_mod,
)
from .config import Config
from .errors import ToolError
from .http_server import Request, Response, Router, file_response, json_response
from .live import Live
from .redact import Redactor

PROJECT_ID = re.compile(r"p-[0-9a-f]{8}")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
STATUS_TTL_S = 2.0
DEFAULT_LIMIT = 50
MAX_LIMIT = 500
MAX_PROMPTS = 64 * 1024
CLIP = re.compile(r".+-\d\d\.(?:mp4|gif)")
SCENE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.py")
OWNER_ONLY = (
    "Only you, in your own Crew session, can do this. A link with ?token= or an agent cannot."
)


def _exit_soon() -> None:
    """Stop this process a moment from now; Crew starts the backend again when it exits."""
    threading.Timer(0.5, os._exit, args=(0,)).start()


def owner_only(function: Callable[[Request], Any]) -> Callable[[Request], Any]:
    """Wrap a route so that only the `owner-session` principal reaches it (else 403)."""

    def guarded(request: Request) -> Any:
        if not request.is_owner():
            raise ToolError(OWNER_ONLY, "owner_only")
        return function(request)

    guarded.__name__ = function.__name__
    guarded.__doc__ = function.__doc__
    return guarded


class Backend:
    """Everything the routes share: settings, the desk, the render job, the live view."""

    def __init__(
        self,
        load_config: Callable[[], Config] = config.load,
        desk_factory: Callable[[Config], Any] | None = None,
        runner_factory: Callable[[Config], Any] | None = None,
        exit_process: Callable[[], None] | None = None,
    ) -> None:
        self.tc = tools.ToolContext(
            cwd="",
            load_config=load_config,
            desk_factory=desk_factory,
            runner_factory=runner_factory,
        )
        self.live = Live(load_config, self.tc.desk)
        self.ops = {
            "revert": render.Jobs("revert", "revert"),
            "push": render.Jobs("push", "push"),
        }
        self.exit_process = exit_process or _exit_soon
        self._lock = threading.Lock()
        self._status: tuple[float, dict] | None = None
        self.last_started: dict[str, Any] = {}
        self.router = Router(self.scrub)
        self.redact = Redactor(lambda: load_config().secret_values())
        self.router.mask = self.redact
        register(self)

    def scrub(self, value: Any) -> Any:
        """Mask the token anywhere in a result."""
        return tools.scrub(value, self.tc.redactor)

    def cfg(self) -> Config:
        """Return the settings as they are now."""
        return self.tc.cfg()

    def job(self, job_id: str) -> render.Job | None:
        """Return the render, revert or push job with this id (the running one or the newest)."""
        for jobs in (self.tc.jobs, *self.ops.values()):
            found = jobs.find(job_id)
            if found is not None:
                return found
        return None

    def forget_status(self) -> None:
        """Drop the cached status (after anything that changes it)."""
        self._status = None

    def check_engine(self) -> dict:
        """Ask the container engine once, on the owner's request, and cache what it says.

        The only way the engine is asked for a status. A failure is remembered and never retried
        until the owner asks again. Never raises.
        """
        try:
            desk = self.tc.desk(self.cfg())
            ask = getattr(desk, "check_engine", None)
            facts = ask() if ask else {"ok": None, "error": "no local VM"}
        except Exception as error:  # noqa: BLE001 - the answer says what happened
            facts = {"ok": False, "error": type(error).__name__}
        self.forget_status()
        return facts

    # -- projects and repositories

    def project(self, name: object, *, required: bool = True) -> projects.Project:
        """Return the one scenes repository's project (made on first use); 404 for another id."""
        found = repo.ensure_project(create=True)
        if name not in (None, "") and (
            not isinstance(name, str) or not PROJECT_ID.fullmatch(name) or name != found.id
        ):
            raise ToolError("No such project.", "not_found")
        return found

    def ctx(self, project: projects.Project, take: object = None) -> repo.Ctx:
        """Return the context of the main checkout, or of a take's checkout."""
        return repo.resolve(project.path, self.cfg(), create=True, take=take)

    # -- status

    def status(self) -> dict:
        """Return the desk status, problems, media counts and the render job (cached 2 s)."""
        with self._lock:
            now = time.monotonic()
            if self._status is None or now - self._status[0] > STATUS_TTL_S:
                try:
                    self.tc.cwd = str(repo.ensure_project(create=True).path)
                except ToolError:
                    self.tc.cwd = ""
                self._status = (now, tools.h_status({}, self.tc))
            data = dict(self._status[1])
        data["render"] = self.render_current()
        data["jobs"] = self.running_ops()
        named = vmstate.with_jobs(
            {
                "state": data.get("vm"),
                "sentence": data.get("vm_sentence"),
                "holder": data.get("vm_holder"),
            },
            data["jobs"],
        )
        data.update(vm=named["state"], vm_sentence=named["sentence"], vm_holder=named["holder"])
        data["requests"] = queue.requests()
        data["server_check"] = self.last_server_check()
        data["restart_needed"] = restart_keys(self.cfg())
        data["app"] = {"version": __version__}
        data["ffmpeg"] = shutil.which("ffmpeg") is not None
        return data

    def last_server_check(self) -> dict[str, Any] | None:
        """Return the last render server check, from this run or the one before a restart."""
        return check_record.load(self.cfg())

    def running_ops(self) -> list[dict]:
        """Return the revert and push jobs that are running, as `{kind, job, started}`."""
        out = []
        for kind, jobs in self.ops.items():
            job = jobs.current()
            if job is not None:
                out.append({"kind": kind, "job": job.id, "started": job.started})
        return out

    def render_current(self) -> dict:
        """Return `{running, job, started, position, eta_s, last}`."""
        jobs = self.tc.jobs
        job = jobs.current()
        last = jobs.last()
        out: dict[str, Any] = {"running": job is not None}
        if job is not None:
            ticket = getattr(job, "ticket", None)
            out.update(
                job=job.id,
                started=job.started,
                position=(queue.position(ticket) if ticket else None) or 1,
                eta_s=queue.eta(ticket) if ticket else None,
            )
        if last is not None:
            out["last"] = {"job": last.id, "started": last.started, "result": last.result}
        return out


# ---------------------------------------------------------------- helpers


def restart_keys(cfg: Config) -> list[str]:
    """Return the settings whose current value needs a restart to take effect (usually none)."""
    return ["art98_dir"] if art98_api.restart_needed(cfg) else []


def _limit(request: Request) -> int:
    raw = request.query.get("limit", "")
    if not raw:
        return DEFAULT_LIMIT
    if not raw.isdigit() or int(raw) < 1:
        raise ToolError("limit is a whole number from 1 to 500.", "bad_arguments")
    return min(int(raw), MAX_LIMIT)


def _rev(value: str | None, worktree: Path | None = None) -> str | None:
    """Check a revision the caller sent; a branch must exist when a worktree is given."""
    if not value:
        return None
    return gitcmd.valid_rev(value, worktree)


def _commit(value: object) -> str:
    """Check a commit the caller sent: 7 to 40 hex digits."""
    if not isinstance(value, str) or not COMMIT.fullmatch(value):
        raise ToolError("A commit is 7 to 40 hex digits.", "bad_rev")
    return value


def _scene_name(name: str) -> str:
    try:
        return scenes.check_name(name)
    except ToolError:
        raise ToolError("No such scene.", "not_found") from None


def _body_project(backend: Backend, body: dict) -> projects.Project:
    return backend.project(body.get("project"))


# ---------------------------------------------------------------- read routes


def register(backend: Backend) -> None:
    """Add every route to the backend's router."""
    router = backend.router

    def get(pattern: str):
        def add(function: Callable[[Request], Any]) -> Callable[[Request], Any]:
            router.add("GET", pattern, function)
            return function

        return add

    def post(pattern: str, *, owner: bool = True):
        def add(function: Callable[[Request], Any]) -> Callable[[Request], Any]:
            router.add("POST", pattern, owner_only(function) if owner else function)
            return function

        return add

    def put(pattern: str):
        def add(function: Callable[[Request], Any]) -> Callable[[Request], Any]:
            router.add("PUT", pattern, owner_only(function))
            return function

        return add

    # -- status and projects

    @get("/status")
    def status(request: Request) -> Response:
        data = {**backend.status(), "owner": request.is_owner()}
        response = json_response(backend.scrub(data))
        response.headers["Cache-Control"] = "no-store"
        return response

    @post("/engine/check")
    def engine_check(request: Request) -> dict:
        facts = backend.check_engine()
        return backend.scrub({"engine": facts})

    @get("/projects")
    def projects_list(request: Request) -> dict:
        project = backend.project(None)
        row = {"id": project.id, "default_branch": project.default_branch, "exists": True}
        return {"default": project.id, "projects": [row]}

    # -- scenes

    @get("/scenes")
    def scenes_list(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project, request.query.get("take") or None)
        rows = []
        for row in media.repo_files(ctx, "scenes", ".py"):
            name = row["name"]
            entry: dict[str, Any] = {
                "name": name,
                "classes": row.get("scenes", []),
                "sections": row.get("sections", []),
                "committed": row["committed"],
                "last_commit": row["last_commit"],
                "bytes": row["bytes"],
                "mtime": (ctx.worktree / "scenes" / name).stat().st_mtime,
                "syntax_error": bool(row.get("syntax_error")),
            }
            try:
                files = scenes.collect(scenes.working_tree_reader(ctx.worktree), name)
                digest = scenes.digest(files)
            except ToolError:
                digest = ""
            entry["digest"] = digest
            entry["approval"] = approvals.state(name, digest) if digest else "none"
            entry["approved"] = entry["approval"] == "approved"
            entry["captures"] = [
                cls for cls in entry["classes"] if captures.usable(ctx.worktree, name, cls)
            ]
            rows.append(entry)
        return {
            "project": project.id,
            "branch": ctx.branch,
            "scenes": rows,
        }

    @get(r"/scenes/(?P<name>[^/]+)")
    def scene_source(request: Request) -> dict:
        name = _scene_name(request.params["name"])
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project, request.query.get("take") or None)
        wanted = request.query.get("ref") or request.query.get("rev")
        rev = _rev(wanted, ctx.worktree)
        reader = (
            scenes.revision_reader(ctx.worktree, rev)
            if rev
            else scenes.working_tree_reader(ctx.worktree)
        )
        files = scenes.collect(reader, name)
        source = files[f"scenes/{name}"]
        if len(source.encode("utf-8")) > scenes.MAX_SOURCE:
            raise ToolError("That scene is larger than 256 KB.", "too_large")
        digest = scenes.digest(files)
        ordered = [f"scenes/{name}", *sorted(p for p in files if p != f"scenes/{name}")]
        return {
            "name": name,
            "source": source,
            "digest": digest,
            "approval": approvals.state(name, digest),
            "approved": approvals.is_approved(name, digest),
            "rev": rev or "working tree",
            "files": [{"path": p, "source": files[p]} for p in ordered],
            "project": project.id,
        }

    # -- media

    @get(r"/media/(?P<kind>recordings|screenshots)")
    def media_list(request: Request) -> dict:
        kind = request.params["kind"]
        limit = _limit(request)
        if kind == "screenshots":
            return {"kind": kind, "files": paths.listing("screenshots")[:limit]}
        rows = media.list_kind("recordings", None, backend.cfg(), limit=MAX_LIMIT)["files"]
        for row in rows:
            row["clip"] = bool(CLIP.fullmatch(row["name"].partition("/")[2]))
        return {"kind": kind, "files": rows[:limit]}

    def serve(request: Request, ref: str) -> Response:
        try:
            path = paths.resolve_recording(ref)
        except ToolError:
            raise ToolError("No such recording.", "not_found") from None
        return file_response(path, request.headers.get("Range"))

    @get(r"/media/recordings/(?P<folder>[0-9a-f]{12})/(?P<file>[^/]+)")
    def recording_file(request: Request) -> Response:
        return serve(request, f"{request.params['folder']}/{request.params['file']}")

    @get(r"/media/(?P<folder>combined|requests)/(?P<file>[^/]+)")
    def fixed_recording_file(request: Request) -> Response:
        return serve(request, f"{request.params['folder']}/{request.params['file']}")

    @get(r"/media/screenshots/(?P<file>[^/]+)")
    def screenshot_file(request: Request) -> Response:
        try:
            name = paths.check_name("screenshot", request.params["file"])
        except ToolError:
            raise ToolError("No such screenshot.", "not_found") from None
        path = paths.screenshots_dir() / name
        if not path.is_file():
            raise ToolError("No such screenshot.", "not_found")
        return file_response(path, request.headers.get("Range"))

    # -- history and git (read)

    @get("/history")
    def history_list(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        worktree = project.path
        commit = request.query.get("commit")
        scene = request.query.get("scene")
        if scene and not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", scene):
            raise ToolError("scene is a scene file or class name.", "bad_arguments")
        filters = {
            "commit": _commit(commit) if commit else None,
            "branch": _rev(request.query.get("branch"), worktree),
            "scene": scene,
        }
        return {"history": history.recent(_limit(request), filters)}

    @get("/git/log")
    def git_log(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project)
        limit = _limit(request)
        wanted = _rev(request.query.get("branch"), ctx.worktree)
        names = [wanted] if wanted else gitcmd.branches(ctx.worktree)
        commits: dict[str, dict] = {}
        on: dict[str, list[str]] = {}
        for name in names:
            for row in gitcmd.log_detail(ctx.worktree, name, limit):
                commits.setdefault(row["commit"], row)
                on.setdefault(row["commit"], []).append(name)
        tips: dict[str, list[str]] = {}
        for tip in gitcmd.branch_tips(ctx.worktree):
            tips.setdefault(tip["commit"], []).append(tip["name"])
        rows = sorted(commits.values(), key=lambda r: r["time"], reverse=True)[:limit]
        renders = history.by_commit(None, [r["commit"] for r in rows])
        for row in rows:
            row["branches"] = tips.get(row["commit"], [])
            row["on"] = on.get(row["commit"], [])
            row["renders"] = renders.get(row["commit"], [])
        return {
            "project": project.id,
            "branch": ctx.branch,
            "default_branch": project.default_branch,
            "remote": bool(backend.cfg().remote_url),
            "commits": rows,
        }

    @get("/git/branches")
    def git_branches(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project)
        base = project.default_branch
        checked_out = {
            w["branch"]: w["path"] for w in gitcmd.worktrees(ctx.worktree) if w["branch"]
        }
        rows = []
        for tip in gitcmd.branch_tips(ctx.worktree):
            name = tip["name"]
            ahead, behind = (0, 0)
            if name != base and base in gitcmd.branches(ctx.worktree):
                ahead, behind = gitcmd.ahead_behind(ctx.worktree, base, name)
            rows.append(
                {
                    "name": name,
                    "head": tip["commit"],
                    "subject": tip["subject"],
                    "ahead": ahead,
                    "behind": behind,
                    "current": name == ctx.branch,
                    "default": name == base,
                    "worktree": checked_out.get(name),
                    "take": name.startswith("take/") or "/take-" in name,
                    "bot": name.startswith("crew/"),
                }
            )
        return {"project": project.id, "default_branch": base, "branches": rows}

    @get("/git/takes")
    def git_takes(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project)
        return {
            "project": project.id,
            "default_branch": project.default_branch,
            **repo.list_takes(ctx),
        }

    @get("/git/diff")
    def git_diff(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project)
        a, b = request.query.get("a"), request.query.get("b")
        if not a or not b:
            raise ToolError("a and b are two revisions to compare.", "bad_arguments")
        fork = request.query.get("from_fork", "")
        if fork not in ("", "0", "1"):
            raise ToolError("from_fork is 0 or 1.", "bad_arguments")
        result = repo.diff_between(ctx, a, b, request.query.get("path"), fork == "1")
        return {"project": project.id, **result}

    @get("/git/status")
    def git_status(request: Request) -> dict:
        project = backend.project(request.query.get("project"))
        ctx = backend.ctx(project)
        busy = gitcmd.busy_reason(ctx.worktree)
        return {
            "project": project.id,
            "branch": ctx.branch,
            "repo_busy": {"code": busy[0], "message": busy[1]} if busy else None,
        }

    # -- queue, settings, prompts, render state

    @get("/queue")
    def queue_list(request: Request) -> dict:
        entries = [
            {k: v for k, v in entry.items() if k != "requester"} for entry in queue.snapshot()
        ]
        return {"entries": entries, "recent": queue.recent_durations("render")}

    @get("/render/current")
    def render_current(request: Request) -> Response:
        response = json_response(backend.render_current())
        response.headers["Cache-Control"] = "no-store"
        return response

    @get("/settings")
    def settings_get(request: Request) -> dict:
        cfg = backend.cfg()
        return {
            "values": config.public_view(cfg),
            "schema": config.schema(),
            "groups": [{"id": key, "label": label} for key, label in config.GROUPS],
            "problems": list(cfg.problems),
            "restart_needed": restart_keys(cfg),
        }

    @get(r"/jobs/(?P<job>[A-Za-z0-9_-]{1,64})")
    def job_state(request: Request) -> Response:
        found = backend.job(request.params["job"])
        if found is None:
            raise ToolError(
                "That job is not known any more (the backend may have restarted).", "not_found"
            )
        out: dict[str, Any] = {
            "id": found.id,
            "kind": found.kind,
            "running": not found.done.is_set(),
        }
        if found.done.is_set():
            out["result"] = found.result
        response = json_response(out)
        response.headers["Cache-Control"] = "no-store"
        return response

    @get("/prompts")
    def prompts_get(request: Request) -> dict:
        text = prompts.prompts_file().read_text(encoding="utf-8", errors="replace")
        return {"text": text}

    register_owner(backend, post, put)
    register_live(backend, get)


# ---------------------------------------------------------------- the live route


def register_live(backend: Backend, get: Callable) -> None:
    """Add `GET /live`: a PNG (200), 204 when unchanged since `since`, or 503 with a reason."""

    @get("/live")
    def live(request: Request) -> Response:
        raw = request.query.get("since", "")
        if raw and not raw.isdigit():
            raise ToolError("since is a frame number.", "bad_arguments")
        headers = {"Cache-Control": "no-store"}
        try:
            frame = backend.live.frame(int(raw) if raw else None)
        except ToolError as error:
            return json_response(backend.scrub(error.as_result()), 503, headers)
        headers["X-Art98-Frame"] = str(frame.version)
        headers["X-Art98-Source"] = frame.source
        if frame.png is None:
            return Response(204, b"", "image/png", headers)
        return Response(200, frame.png, "image/png", headers)


# ---------------------------------------------------------------- owner routes


def _render_running(backend: Backend) -> bool:
    if backend.tc.jobs.current() is not None:
        return True
    record = activity.read()
    return bool(record and record.get("kind") == "render")


def _is_marker(field: config.Field | None, value: Any) -> bool:
    """True for the `{"set": ...}` object the page echoes back for a secret it did not touch."""
    return bool(field and field.secret and isinstance(value, dict) and "set" in value)


def _text(body: dict, key: str, *, required: bool = True, limit: int = 200) -> str | None:
    value = body.get(key)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value or len(value) > limit:
        raise ToolError(f"{key} is a short piece of text.", "bad_arguments")
    return value


def register_owner(backend: Backend, post: Callable, put: Callable) -> None:
    """Add the routes only the owner's own session may call."""

    def start_op(kind: str, work: Callable[[], dict]) -> Response:
        job = backend.ops[kind].start(work)
        return json_response({"job": job.id, "kind": kind}, 202)

    @post("/revert")
    def revert(request: Request) -> Response:
        cfg = backend.cfg()
        if gates.live_desktop_missing(cfg):
            raise ToolError(desk_mod.no_local_sentence(remote.host_of(cfg)), "no_local_vm")
        if _render_running(backend):
            raise ToolError("A render holds the VM. Wait for it to finish.", "busy")

        def work() -> dict:
            try:
                done = backend.tc.desk(cfg).revert()
                return {"ok": True, "reverted": done.get("reverted", "ready")}
            finally:
                backend.forget_status()

        return start_op("revert", work)

    @post("/render")
    def render_start(request: Request) -> Response:
        body = request.json()
        cfg = backend.cfg()
        gates.render_allowed(cfg)
        project = _body_project(backend, body)
        name = scenes.check_name(body.get("animation"))
        take = _text(body, "take", required=False, limit=40)
        ask = render.RenderRequest(
            animation=name,
            scene=_text(body, "scene", required=False, limit=64),
            section=_text(body, "section", required=False, limit=64),
            take=take,
            source="dashboard",
            cwd=str(project.path),
            requester="owner",
        )
        render.check_names(ask)
        ctx = backend.ctx(project, take)
        if not (ctx.worktree / "scenes" / name).is_file():
            raise ToolError(f"There is no scene scenes/{name} in this repository.", "not_found")
        if backend.tc.jobs.current() is not None:
            raise ToolError("A render is already running. Wait for it to finish.", "busy")
        with repo.repo_lock(ctx.worktree):
            repo.reset_leftovers(ctx.worktree)
        digest = scenes.digest(scenes.collect(scenes.working_tree_reader(ctx.worktree), name))
        approvals.approve(name, digest)
        head = gitcmd.head(ctx.worktree) or ""
        stem = render.default_name(name, ask.scene, ask.section)
        folder = paths.recordings_dir() / head[:12]
        replaces = any((folder / f"{stem}{ext}").exists() for ext in (".mp4", ".gif"))
        holder: dict[str, Any] = {}

        def on_ticket(ticket: str) -> None:
            holder["ticket"] = ticket
            if "job" in holder:
                holder["job"].ticket = ticket

        ask.on_ticket = on_ticket
        runner = backend.tc.runner(cfg)

        def work() -> dict:
            try:
                return {"ok": True, **render.run(ask, cfg, runner).as_dict()}
            finally:
                backend.forget_status()

        job = backend.tc.jobs.start(work)
        holder["job"] = job
        job.ticket = holder.get("ticket")
        backend.forget_status()
        ticket = job.ticket
        position = (queue.position(ticket) if ticket else None) or 1
        return json_response(
            {"job": job.id, "position": position, "replaces": replaces, "digest": digest}, 202
        )

    @post("/approve")
    def approve(request: Request) -> dict:
        body = request.json()
        project = _body_project(backend, body)
        name = scenes.check_name(body.get("animation"))
        ctx = backend.ctx(project)
        rev = _rev(body.get("rev") or "HEAD", ctx.worktree)
        assert rev is not None
        files = scenes.collect(scenes.revision_reader(ctx.worktree, rev), name)
        digest = scenes.digest(files)
        approvals.approve(name, digest)
        backend.forget_status()
        return {"approved": True, "digest": digest, "rev": rev, "files": sorted(files)}

    @post("/git/revert")
    def git_revert(request: Request) -> dict:
        body = request.json()
        project = _body_project(backend, body)
        result = repo.revert_commit(
            backend.ctx(project, _text(body, "take", required=False, limit=40)),
            _commit(body.get("commit")),
        )
        backend.forget_status()
        return result

    @post("/git/use-take")
    def git_use_take(request: Request) -> dict:
        body = request.json()
        extra = sorted(set(body) - {"project", "take"})
        if extra:
            raise ToolError("Use a take takes a project and a take.", "bad_arguments")
        project = _body_project(backend, body)
        take = _text(body, "take")
        assert take is not None
        result = repo.use_take(backend.ctx(project), take)
        backend.forget_status()
        return result

    @post("/git/discard-take")
    def git_discard_take(request: Request) -> dict:
        body = request.json()
        extra = sorted(set(body) - {"project", "take"})
        if extra:
            raise ToolError("Discard takes a project and a take.", "bad_arguments")
        project = _body_project(backend, body)
        take = _text(body, "take")
        assert take is not None
        result = repo.discard_take(backend.ctx(project), take)
        backend.forget_status()
        return result

    @post("/git/push")
    def git_push(request: Request) -> Response:
        body = request.json()
        extra = sorted(set(body) - {"project", "branch"})
        if extra:
            raise ToolError(
                "Push takes a project and one branch, nothing else: " + ", ".join(extra[:3]),
                "bad_arguments",
            )
        project = _body_project(backend, body)
        branch = _text(body, "branch")
        assert branch is not None
        cfg = backend.cfg()
        ctx = backend.ctx(project)
        if not cfg.remote_url:
            raise ToolError("Pushing is off. Set remote_url first.", "no_remote")
        gitcmd.valid_rev(branch, ctx.worktree)
        return start_op("push", lambda: {"ok": True, **repo.push(ctx, cfg, branch)})

    @put("/settings")
    def settings_put(request: Request) -> dict:
        changes = request.json()
        for key in [k for k, v in changes.items() if _is_marker(config.BY_KEY.get(k), v)]:
            del changes[key]  # the page sends the marker back when a secret is untouched
        before = backend.cfg()
        cfg = config.update(changes) if changes else before
        backend.forget_status()
        return {
            "values": config.public_view(cfg),
            "problems": list(cfg.problems),
            "restart_needed": restart_keys(cfg),
        }

    @post("/settings/check")
    def settings_check_route(request: Request) -> dict:
        body = request.json()
        extra = sorted(set(body) - {"only"})
        if extra:
            raise ToolError("A check takes only `only`.", "bad_arguments")
        only = body.get("only")
        if only is not None and only not in settings_check.CHECKS:
            raise ToolError(
                "only is one of " + ", ".join(settings_check.CHECKS) + ".", "bad_arguments"
            )
        return {"checks": settings_check.run(backend, only)}

    @post("/restart")
    def restart(request: Request) -> dict:
        backend.exit_process()
        return {"restarting": True}

    @put("/prompts")
    def prompts_put(request: Request) -> dict:
        text = request.json().get("text")
        if not isinstance(text, str) or "\0" in text:
            raise ToolError("text is the content of prompts.txt.", "bad_arguments")
        if len(text.encode("utf-8")) > MAX_PROMPTS:
            raise ToolError("prompts.txt is at most 64 KB.", "too_large")
        target = prompts.prompts_file()
        tmp = target.with_name(f".prompts.txt.{os.getpid()}.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, target)
        return {"bytes": len(text.encode("utf-8"))}


__all__ = ["Backend", "owner_only", "register"]
