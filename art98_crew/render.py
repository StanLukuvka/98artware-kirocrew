"""The render runner: gates, repo, approval, queue turn, clean tree, a child, a sidecar, history."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from . import (
    __version__,
    activity,
    approvals,
    art98_api,
    captures,
    combine,
    gates,
    gitcmd,
    history,
    paths,
    queue,
    remote,
    repo,
    request_templates,
    scenes,
)
from .config import Config
from .errors import ToolError

REQUEST_GIF = "request"  # the fixed 10 fps, 50 %, 64 colours of config.GIF_PRESETS (Req 22.5)
REQUEST_GIF_MAX = 8 * 1024 * 1024
WAIT_DEFAULT_S = 90
WAIT_MAX_S = 100
VM_WAIT = "60"
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_SECTION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")

NOT_APPROVED = (
    "The owner has not approved this version of {name} (script digest {digest}). Ask them to "
    "open the Artware98 page, Scene Scripts tab, and press Render for it. {runs}"
)
RUNS_LOCAL = "It runs as Python on their PC."
RUNS_REMOTE = "It is sent to their render server ({host})."


@dataclass
class RenderRequest:
    """What to render, and who asks."""

    animation: str
    scene: str | None = None
    section: str | None = None
    branch: str | None = None
    take: str | None = None
    source: str = "tool"
    cwd: str | None = None
    requester: str = "owner"
    priority: int = queue.PRIORITY_OWNER
    on_ticket: Callable[[str], None] | None = None
    scene_path: Path | None = None  # a request render: the private copy of a template
    out_stem: str | None = None  # a request render: the file name of the outputs, without suffix
    template: str | None = None
    fields_digest: str | None = None


@dataclass
class RenderResult:
    """A finished render."""

    ok: bool = True
    code: str | None = None
    message: str = ""
    recording: str | None = None
    gif: str | None = None
    path: str | None = None
    gif_path: str | None = None
    bytes: int = 0
    render_seconds: float = 0.0  # wall time of the render job, not the length of the video
    video_seconds: float | None = None  # length of the recording itself (ffprobe), None if unknown
    replaced: bool = False
    commit: str | None = None
    branch: str | None = None
    moved: bool = False
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        """Return the tool-result fields."""
        data = asdict(self)
        data.pop("extra")
        for key in ("ok", "code", "message"):
            data.pop(key)
        keep = ("recording", "gif", "video_seconds")
        return {k: v for k, v in data.items() if v is not None or k in keep}


@dataclass
class ChildJob:
    """Everything a child runner needs."""

    argv: list[str]
    env: dict[str, str]
    cwd: str
    scene_path: Path
    out_video: Path
    out_gif: Path
    timeout: float
    scene: str | None
    section: str | None


@dataclass
class Outcome:
    """What a child runner reports."""

    code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    failure: tuple[str, str] | None = None  # (code, message) when the runner knows it


class ChildRunner(Protocol):
    """Runs one render: a real subprocess or a remote one."""

    requires_video: bool

    def __call__(self, job: ChildJob, on_start: Callable[[int], None]) -> Outcome: ...


# ---------------------------------------------------------------- names and argv


def default_name(scene_file: str, scene: str | None, section: str | None) -> str:
    """Return `<stem>[_<Scene>][_<section>]` for the output files."""
    parts = [scene_file[:-3] if scene_file.endswith(".py") else scene_file]
    if scene:
        parts.append(scene)
    if section:
        parts.append(section)
    return "_".join(parts)


def check_names(req: RenderRequest) -> None:
    """Refuse a scene class or section name that is not a plain identifier."""
    if req.scene is not None and not _IDENT.fullmatch(req.scene):
        raise ToolError("scene is a class name: letters, digits and _.", "bad_arguments")
    if req.section is not None and not _SECTION.fullmatch(req.section):
        raise ToolError("section is a name: letters, digits, - and _.", "bad_arguments")


def detect_launcher(path: str | None) -> tuple[str, str]:
    """Return ("uv", its path) when uv is on `path`, else ("python", the interpreter)."""
    uv = shutil.which("uv", path=path)
    name = "uv" if uv else "python"
    return name, uv or sys.executable


def build(
    cfg: Config, scene_path: Path, req: RenderRequest, out_video: Path, out_gif: Path
) -> tuple[list[str], dict[str, str], str]:
    """Return (argv, env, cwd) for the render child (uv when found on PATH, else python)."""
    env = art98_api.child_env(cfg)
    cwd = str(art98_api.render_cwd(cfg))
    fps, scale_pct, colors = cfg.gif_options
    tail = [
        str(scene_path),
        *([req.scene] if req.scene else []),
        "-o",
        str(out_video),
        "--gif",
        str(out_gif),
        "--gif-fps",
        str(fps),
        "--gif-scale",
        f"{scale_pct / 100:g}",
        "--gif-colors",
        str(colors),
        "--wait",
        VM_WAIT,
        *(["--section", req.section] if req.section else []),
    ]
    name, uv = detect_launcher(env.get("PATH"))
    if name == "uv":
        root = str(art98_api.checkout_root(cfg))
        head = [uv, "run", "--project", root, "--no-dev", "--frozen", "art98", "render"]
        return [*head, *tail], env, cwd
    return [sys.executable, "-m", "art98.cli", "render", *tail], env, cwd


def parse_failure(stdout: str, stderr: str) -> tuple[str, str]:
    """Return (code, message): the last `error:` line, else the last non-empty line."""
    lines = [ln.strip() for ln in (stderr + "\n" + stdout).splitlines() if ln.strip()]
    errors = [ln for ln in lines if ln.startswith("error:")]
    message = errors[-1][len("error:") :].strip() if errors else (lines[-1] if lines else "")
    message = message or "the render failed without a message"
    lowered = message.lower()
    if "the vm is busy" in lowered:
        code = "busy"
    elif "the vm is not running" in lowered:
        code = "not_running"
    elif "no capture for section" in lowered:
        code = "no_capture"
        message = f"A section render was refused: {captures.NO_CAPTURE}. {captures.ASK_FIRST}"
    elif "starts from a capture made before" in lowered:
        code = "stale_capture"
        message = f"A section render was refused: {captures.STALE}. {captures.ASK_FIRST}"
    else:
        code = "render_failed"
    return code, message[:300]


class SubprocessRunner:
    """Run the render as a child process in its own process group."""

    requires_video = True

    def __call__(self, job: ChildJob, on_start: Callable[[int], None]) -> Outcome:
        try:
            child = subprocess.Popen(
                job.argv,
                cwd=job.cwd,
                env=job.env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
                start_new_session=True,
            )
        except OSError as error:
            raise ToolError(
                f"The render child could not start ({type(error).__name__}).", "render_failed"
            ) from None
        on_start(child.pid)
        try:
            out, err = child.communicate(timeout=job.timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except OSError:
                child.kill()
            out, err = child.communicate()
            return Outcome(-9, out or "", err or "", timed_out=True)
        return Outcome(child.returncode, out or "", err or "")


# ---------------------------------------------------------------- the run


def _digest_now(worktree: Path, name: str) -> str:
    return scenes.digest(scenes.collect(scenes.working_tree_reader(worktree), name))


def _require_approval(cfg: Config, req: RenderRequest, worktree: Path, name: str) -> None:
    if gates.approval_required(cfg, req.source):
        digest = _digest_now(worktree, name)
        if not approvals.is_approved(name, digest):
            runs = (
                RUNS_REMOTE.format(host=remote.host_of(cfg) or "the render server")
                if cfg.render_target == "server"
                else RUNS_LOCAL
            )
            raise ToolError(
                NOT_APPROVED.format(name=name, digest=digest, runs=runs),
                "not_approved",
                digest=digest,
            )


def _art_info(cfg: Config) -> dict:
    if cfg.render_target == "server":
        return {"version": "render server", "commit": None, "server": remote.host_of(cfg)}
    info = art98_api.version_info(art98_api.checkout_root(cfg))
    return {"version": info["version"], "commit": info["commit"]}


def _ref(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


def run(
    req: RenderRequest,
    cfg: Config,
    runner: ChildRunner,
    on_start: Callable[[int], None] | None = None,
) -> RenderResult:
    """Render one scene from a committed checkout; raise ToolError for any refusal.

    A request (`source = "request"`) renders its template copy instead and holds no turn here.
    """
    if req.source == "request":
        return _run_request(req, cfg, runner, on_start or (lambda pid: None))
    gates.render_allowed(cfg)
    check_names(req)
    ctx = repo.resolve(req.cwd, cfg, create=False, take=req.take)
    repo.check_branch(ctx, req.branch)
    name = scenes.check_name(req.animation)
    scene_path = ctx.worktree / "scenes" / name
    if not scene_path.is_file():
        raise ToolError(f"There is no scene scenes/{name} in this repository.", "not_found")
    if cfg.render_target == "server":
        remote.check_request(cfg, ctx.worktree, name, req.section)
    _require_approval(cfg, req, ctx.worktree, name)
    start = on_start or (lambda pid: None)
    if cfg.render_target == "server":
        # The render server has its own queue and the local VM is not used, so no local turn.
        return _run_in_turn(req, cfg, runner, start, ctx, name, scene_path)
    ticket = queue.enqueue("render", req.priority, req.requester, name, cfg)
    if req.on_ticket:
        req.on_ticket(ticket)
    with queue.turn(ticket):
        return _run_in_turn(req, cfg, runner, start, ctx, name, scene_path)


def request_cfg(cfg: Config) -> Config:
    """Return `cfg` with the fixed GIF options and the request time limit of a request render."""
    return dataclasses.replace(cfg, gif_quality=REQUEST_GIF, render_timeout_s=cfg.request_timeout_s)


def _outcome_failure(
    outcome: Outcome, runner: ChildRunner, cfg: Config, out_video: Path, out_gif: Path
) -> tuple[str, str] | None:
    """Return (code, message) when the child failed or wrote no file, else None."""
    if outcome.failure:
        return outcome.failure
    if outcome.timed_out:
        return (
            "timeout",
            f"The render ran longer than {cfg.render_timeout_s} s and was stopped.",
        )
    if outcome.code != 0:
        return parse_failure(outcome.stdout, outcome.stderr)
    if (getattr(runner, "requires_gif", True) and not out_gif.is_file()) or (
        runner.requires_video and not out_video.is_file()
    ):
        return ("render_failed", "the render wrote no file")
    return None


def video_seconds(*files: Path | None) -> float | None:
    """Return the length in seconds of the first file ffprobe can read, or None.

    This is the recording's own length, read from the file; the render's wall time is another
    number (`render_seconds`). None when ffprobe is missing or no file can be read.
    """
    for file in files:
        if file is None or not file.is_file():
            continue
        try:
            return round(combine.probe(file)["duration"], 1)
        except (combine.CombineError, OSError, ValueError, KeyError):
            continue
    return None


def _run_request(
    req: RenderRequest, cfg: Config, runner: ChildRunner, on_start: Callable[[int], None]
) -> RenderResult:
    """Render a request: the private copy of a template, no repository, no approval.

    The caller (`request_desk`) holds the queue turn and removes the scratch folder. The GIF
    options are fixed, the child gets `request_timeout_s`, and a GIF over 8 MB is refused.
    """
    gates.requests_allowed(cfg)
    cfg = request_cfg(cfg)
    scene_path = req.scene_path
    stem = req.out_stem or ""
    bad_stem = not request_templates.TICKET.fullmatch(stem)
    if scene_path is None or not scene_path.is_file() or bad_stem:
        raise ToolError("The request has no scene to render.", "not_found")
    folder = paths.recordings_dir() / "requests"
    folder.mkdir(parents=True, exist_ok=True)
    out_video, out_gif = folder / f"{stem}.mp4", folder / f"{stem}.gif"
    for stale in (out_video, out_gif):
        stale.unlink(missing_ok=True)
    argv, env, cwd = ([], {}, str(scene_path.parent))
    if isinstance(runner, SubprocessRunner):
        argv, env, cwd = build(cfg, scene_path, req, out_video, out_gif)
    job = ChildJob(argv, env, cwd, scene_path, out_video, out_gif, cfg.render_timeout_s,
                   None, None)  # fmt: skip
    label = req.template or "request"

    def started(pid: int) -> None:
        activity.mark("render", label, pid=pid, source="request")
        on_start(pid)

    began = time.monotonic()
    try:
        outcome = runner(job, started)
    finally:
        activity.clear()
    ms = int((time.monotonic() - began) * 1000)
    fields: dict[str, Any] = {
        "scene_file": f"{label}.py",
        "ms": ms,
        "source": "request",
        "requester": req.requester,
        "template": req.template,
        "fields_digest": req.fields_digest,
        "art98": _art_info(cfg),
    }
    if cfg.render_target == "server":
        fields["target"] = "server"
    failure = _outcome_failure(outcome, runner, cfg, out_video, out_gif)
    if failure is None and not out_gif.is_file():
        failure = ("no_gif", "The video could not be turned into a GIF (ffmpeg is missing).")
    if failure is None and out_gif.stat().st_size > REQUEST_GIF_MAX:
        failure = ("too_large", "The GIF is over 8 MB, so it is not handed back.")
    if failure:
        for leftover in (out_video, out_gif):
            leftover.unlink(missing_ok=True)
        history.log({**fields, "ok": False, "code": failure[0], "message": failure[1]})
        raise ToolError(failure[1], failure[0])
    video = out_video if out_video.is_file() else None
    history.log(
        {
            **fields,
            "ok": True,
            "recording": _ref(video) if video else None,
            "gif": _ref(out_gif),
            "message": "",
        }
    )
    return RenderResult(
        recording=_ref(video) if video else None,
        gif=_ref(out_gif),
        path=str(video) if video else None,
        gif_path=str(out_gif),
        bytes=out_gif.stat().st_size,
        render_seconds=round(ms / 1000, 1),
        video_seconds=video_seconds(video, out_gif),
    )


def _run_in_turn(
    req: RenderRequest,
    cfg: Config,
    runner: ChildRunner,
    on_start: Callable[[int], None],
    ctx: repo.Ctx,
    name: str,
    scene_path: Path,
) -> RenderResult:
    worktree = ctx.worktree
    with repo.repo_lock(worktree):
        repo.check_idle(worktree)
        repo.reset_leftovers(worktree)  # nobody but the app writes here: a leftover is a crash
    _require_approval(cfg, req, worktree, name)
    head = gitcmd.head(worktree)
    branch = gitcmd.branch(worktree)
    if not head:
        raise ToolError("The repository has no commit yet.", "not_found")
    stem = default_name(name, req.scene, req.section)
    folder = paths.recordings_dir() / head[:12]
    out_video, out_gif = folder / f"{stem}.mp4", folder / f"{stem}.gif"
    scene_class = req.scene
    if req.section:
        captures.check(worktree, name, req.scene)
    argv, env, cwd = ([], {}, str(worktree))
    if isinstance(runner, SubprocessRunner):
        argv, env, cwd = build(cfg, scene_path, req, out_video, out_gif)
    folder.mkdir(parents=True, exist_ok=True)
    replaced = out_video.exists() or out_gif.exists()
    server = cfg.render_target == "server"
    job = ChildJob(argv, env, cwd, scene_path, out_video, out_gif, cfg.render_timeout_s,
                   req.scene, req.section)  # fmt: skip

    def started(pid: int) -> None:
        activity.mark("render", name, pid=pid, source=req.source)
        on_start(pid)

    began = time.monotonic()
    try:
        outcome = runner(job, started)
    finally:
        activity.clear()
    ms = int((time.monotonic() - began) * 1000)
    moved = gitcmd.head(worktree) != head or bool(repo.dirty_paths(worktree))
    art_info = _art_info(cfg)
    fields: dict[str, Any] = {
        "project": ctx.project.id,
        "commit": head,
        "branch": branch,
        "scene_file": name,
        "scene": req.scene,
        "section": req.section,
        "ms": ms,
        "moved": moved,
        "source": req.source,
        "requester": req.requester,
        "art98": art_info,
    }
    if server:
        fields["target"] = "server"
    failure = _outcome_failure(outcome, runner, cfg, out_video, out_gif)
    if failure:
        history.log({**fields, "ok": False, "code": failure[0], "message": failure[1]})
        raise ToolError(failure[1], failure[0], commit=head[:12], branch=branch, moved=moved)
    produced = [p for p in (out_video, out_gif) if p.is_file()]
    if not out_gif.is_file():
        out_gif = None  # a server render has a GIF only when ffmpeg made one
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    length = video_seconds(out_video, out_gif)
    for file in produced:
        sidecar = {
            "commit": head,
            "branch": branch,
            "project": ctx.project.id,
            "scene_file": name,
            "scene": req.scene,
            "section": req.section,
            "art98": art_info,
            "app_version": __version__,
            "time": stamp,
            "ms": ms,
            "video_seconds": length,
            **({"renderer": remote.host_of(cfg)} if server else {}),
        }
        file.with_name(file.name + ".json").write_text(json.dumps(sidecar, indent=1))
    video = out_video if out_video.is_file() else None
    history.log(
        {
            **fields,
            "ok": True,
            "recording": _ref(video) if video else None,
            "gif": _ref(out_gif) if out_gif else None,
            "video_seconds": length,
            "message": "",
        }
    )
    if not req.section and not moved and not server:
        captures.record(worktree, name, scene_class, head)  # a server render makes no local capture
    return RenderResult(
        recording=_ref(video) if video else None,
        gif=_ref(out_gif) if out_gif else None,
        path=str(video) if video else None,
        gif_path=str(out_gif) if out_gif else None,
        bytes=(video or out_gif).stat().st_size,
        render_seconds=round(ms / 1000, 1),
        video_seconds=length,
        replaced=replaced,
        commit=head,
        branch=branch,
        moved=moved,
    )


# ---------------------------------------------------------------- jobs


class Job:
    """One render running on a thread, with its result as a tool-result dict."""

    def __init__(self, job_id: str, kind: str = "render") -> None:
        self.id = job_id
        self.kind = kind
        self.result: dict | None = None
        self.ticket: str | None = None
        self.done = threading.Event()
        self.started = time.time()


class Jobs:
    """At most one render job per process; the queue orders renders across processes."""

    def __init__(self, kind: str = "render", prefix: str = "r") -> None:
        self.kind = kind
        self.prefix = prefix
        self._lock = threading.Lock()
        self._current: Job | None = None
        self._last: Job | None = None
        self._count = 0
        self.ticket: str | None = None

    def current(self) -> Job | None:
        """Return the running job, if any."""
        with self._lock:
            if self._current and self._current.done.is_set():
                self._last, self._current = self._current, None
            return self._current

    def last(self) -> Job | None:
        """Return the newest finished job."""
        self.current()
        return self._last

    def start(self, work: Callable[[], dict]) -> Job:
        """Run `work` on a thread; refuse with `busy` and the job id while one runs."""
        running = self.current()
        if running is not None:
            raise ToolError(
                f"A {self.kind} is already running in this session (job {running.id}).",
                "busy",
                job=running.id,
            )
        with self._lock:
            self._count += 1
            job = Job(f"{self.prefix}-{int(time.time())}-{self._count}", self.kind)
            self._current = job

        def target() -> None:
            try:
                job.result = work()
            except ToolError as error:
                job.result = error.as_result()
            except BaseException as error:  # noqa: BLE001
                job.result = {"ok": False, "error": type(error).__name__, "code": "internal"}
            finally:
                job.done.set()

        threading.Thread(target=target, name=job.id, daemon=True).start()
        return job

    def find(self, job_id: str) -> Job | None:
        """Return the running or the newest finished job with this id, else None."""
        with self._lock:
            known = [j for j in (self._current, self._last) if j is not None]
        return next((j for j in known if j.id == job_id), None)

    def wait(self, job: Job, seconds: float) -> bool:
        """Wait up to `seconds` for a job; return True when it has finished."""
        return job.done.wait(max(0.0, seconds))
