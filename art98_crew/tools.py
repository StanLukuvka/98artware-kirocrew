"""The tool registry, argument validation, `call()`, and the handlers of every tool."""

from __future__ import annotations

import os
import sys
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import (
    __version__,
    approvals,
    combine,
    config,
    contact_sheet,
    deliver,
    gates,
    gitcmd,
    media,
    paths,
    projects,
    prompts,
    queue,
    remote,
    render,
    repo,
    request_desk,
    scenes,
    vmstate,
)
from . import help as help_mod
from .actionlog import ActionLog
from .errors import ToolError
from .redact import Redactor

Handler = Callable[[dict, "ToolContext"], "dict | tuple[dict, bytes | None]"]
PROFILES = ("desk", "requests")


@dataclass(frozen=True)
class Tool:
    """One tool: name, model-facing description, JSON schema, handler and profiles."""

    name: str
    description: str
    schema: dict
    handler: Handler
    read_only: bool = False
    profiles: tuple[str, ...] = ("desk",)


TOOLS: dict[str, Tool] = {}


def register(tool: Tool) -> Tool:
    """Add a tool to the registry (a later task or a test may add more)."""
    TOOLS[tool.name] = tool
    return tool


def profile_tools(profile: str) -> dict[str, Tool]:
    """Return the tools a server profile serves."""
    return {n: t for n, t in TOOLS.items() if profile in t.profiles}


def default_desk_factory(cfg: config.Config) -> Any:
    """Return the real desk (no local one when renders go to a server and no checkout is set)."""
    if gates.live_desktop_missing(cfg):
        from .desk import NoLocalDesk

        return NoLocalDesk(remote.host_of(cfg))
    from .desk import Art98Desk

    return Art98Desk()


@dataclass
class ToolContext:
    """What a handler may use: configuration, the desk, the working folder, the redactor."""

    cwd: str = field(default_factory=os.getcwd)
    load_config: Callable[[], config.Config] = config.load
    desk_factory: Callable[[config.Config], Any] | None = None
    actions: ActionLog = field(default_factory=ActionLog)
    jobs: render.Jobs = field(default_factory=render.Jobs)
    runner_factory: Callable[[config.Config], Any] | None = None
    redactor: Redactor | None = None
    profile: str = "desk"  # set by `call`: which server profile is asking
    _desk: Any = None
    _desk_key: tuple = ()

    def __post_init__(self) -> None:
        if self.redactor is None:
            self.redactor = Redactor(lambda: self.load_config().secret_values())

    def cfg(self) -> config.Config:
        """Return the settings as they are now."""
        return self.load_config()

    def runner(self, cfg: config.Config) -> Any:
        """Return the child runner: the render server's, else a subprocess."""
        if self.runner_factory:
            return self.runner_factory(cfg)
        if cfg.render_target == "server":
            return remote.RemoteRunner(cfg)
        return render.SubprocessRunner()

    def desk(self, cfg: config.Config | None = None) -> Any:
        """Return the desk for the current settings (one instance per local-VM state)."""
        cfg = cfg or self.cfg()
        key = (gates.live_desktop_missing(cfg),)
        if self._desk is None or self._desk_key != key:
            factory = self.desk_factory or default_desk_factory
            self._desk = factory(cfg)
            self._desk_key = key
        return self._desk


# ---------------------------------------------------------------- validation

_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}


def _check_value(value: Any, schema: dict, where: str) -> str | None:
    kind = schema.get("type")
    if kind:
        types = _TYPES[kind]
        if not isinstance(value, types) or (kind != "boolean" and isinstance(value, bool)):
            return f"{where} must be {kind}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{where} must be one of {', '.join(map(str, schema['enum']))}"
    if isinstance(value, str):
        if len(value) > schema.get("maxLength", 10**9):
            return f"{where} is longer than {schema['maxLength']} characters"
        if len(value) < schema.get("minLength", 0):
            return f"{where} is shorter than {schema['minLength']} characters"
    if isinstance(value, int | float) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            return f"{where} must be at least {schema['minimum']}"
        if "maximum" in schema and value > schema["maximum"]:
            return f"{where} must be at most {schema['maximum']}"
    if isinstance(value, list):
        if len(value) > schema.get("maxItems", 10**9):
            return f"{where} has more than {schema['maxItems']} items"
        item = schema.get("items")
        for i, element in enumerate(value if item else []):
            problem = _check_value(element, item, f"{where}[{i}]")
            if problem:
                return problem
    return None


def validate(schema: dict, args: Any) -> str | None:
    """Return a sentence naming the first problem with `args`, or None when they fit."""
    if not isinstance(args, dict):
        return "arguments must be an object"
    props = schema.get("properties", {})
    for key in args:
        if key not in props and schema.get("additionalProperties") is False:
            return f"unknown argument {key!r}"
    for key in schema.get("required", []):
        if key not in args:
            return f"missing argument {key!r}"
    for key, value in args.items():
        problem = _check_value(value, props.get(key, {}), key)
        if problem:
            return problem
    return None


def scrub(value: Any, redactor: Redactor) -> Any:
    if isinstance(value, str):
        return redactor.secrets_only(value)
    if isinstance(value, dict):
        return {k: scrub(v, redactor) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scrub(v, redactor) for v in value]
    return value


def call(name: str, args: Any, tc: ToolContext, profile: str = "desk") -> tuple[dict, bytes | None]:
    """Run a tool and return `(result, png_or_none)`; never raises."""
    redactor = tc.redactor
    tool = profile_tools(profile).get(name)
    tc.profile = profile
    try:
        if tool is None:
            raise ToolError(f"There is no tool named {str(name)[:60]!r}.", "unknown_tool")
        problem = validate(tool.schema, args)
        if problem:
            raise ToolError(f"{tool.name}: {problem}.", "bad_arguments")
        out = tool.handler(args, tc)
        result, png = out if isinstance(out, tuple) else (out, None)
        if "ok" not in result:
            result = {"ok": True, **result}
        return scrub(result, redactor), png
    except ToolError as error:
        return scrub(error.as_result(), redactor), None
    except Exception as error:  # noqa: BLE001 - a handler must never raise into the loop
        text = redactor("".join(traceback.format_exception(error)))
        print(text, file=sys.stderr)
        message = redactor(f"{type(error).__name__}: {error}")[:300]
        return {"ok": False, "error": message, "code": "internal"}, None


def default_context() -> ToolContext:
    """Return the context a server process uses: its own working folder and the real settings."""
    return ToolContext(cwd=os.getcwd())


# ---------------------------------------------------------------- helpers shared by handlers


def _string(**extra: Any) -> dict:
    return {"type": "string", **extra}


def _repo_block(tc: ToolContext, cfg: config.Config, problems: list[str]) -> dict:
    try:
        ctx = repo.resolve(tc.cwd, cfg, create=False)
    except ToolError as error:
        if error.code == "not_found":
            return {"exists": False, "note": "No scenes folder yet; the first save makes it."}
        problems.append(f"repo: {error.message}")
        return {"exists": False, "error": error.message, "code": error.code}
    remote = cfg.remote_url
    return {
        "exists": True,
        **ctx.fields(),
        "path": str(ctx.worktree),
        "head": ctx.head,
        "default_branch": projects.default_branch(ctx.project.id),
        "remote": remote.split("@", 1)[-1] if "://" in remote and "@" in remote else remote,
    }


def _media_counts() -> dict:
    return {
        "recordings": len(paths.listing("recordings")),
        "screenshots": len(paths.listing("screenshots")),
    }


# ---------------------------------------------------------------- handlers


def _render_block(tc: ToolContext, wait_s: float) -> dict:
    job = tc.jobs.current()
    if job is not None and wait_s:
        tc.jobs.wait(job, wait_s)
        job = tc.jobs.current()
    if job is not None:
        ticket = getattr(job, "ticket", None)
        return {
            "running": True,
            "job": job.id,
            "position": queue.position(ticket) if ticket else 1,
            "eta_s": queue.eta(ticket) if ticket else None,
        }
    last = tc.jobs.last()
    if last is None:
        return {"running": False}
    return {"running": False, "job": last.id, "result": last.result}


def h_status(args: dict, tc: ToolContext) -> dict:
    cfg = tc.cfg()
    problems = list(cfg.problems)
    desk_status = dict(tc.desk(cfg).status())
    render_block = _render_block(tc, args.get("wait_s", 0))
    named = vmstate.describe(cfg, desk_status, bool(render_block.get("running")))
    problems += list(desk_status.pop("problems", []))
    art98_block = desk_status.pop("art98", None)
    out = {
        **desk_status,
        "vm": named["state"],
        "vm_sentence": named["sentence"],
        "vm_holder": named["holder"],
        "art98": art98_block or {"dir": cfg.art98_dir or None, "version": None, "commit": None},
        "token": desk_status.get("token") or config.token_state(cfg),
        "app": {"version": __version__},
        "target": {
            "render": cfg.render_target,
            "host": remote.host_of(cfg) or None,
            "live": not gates.live_desktop_missing(cfg),
        },
        "repo": _repo_block(tc, cfg, problems),
        "render": render_block,
        "media": _media_counts(),
        "settings": {
            k: v
            for k, v in config.public_view(cfg).items()
            if k != "problems" and not config.BY_KEY[k].secret
        },
        "problems": problems,
    }
    return out


def h_render(args: dict, tc: ToolContext) -> dict:
    cfg = tc.cfg()
    gates.render_allowed(cfg)
    runner = tc.runner(cfg)
    holder: dict[str, str] = {}
    request = render.RenderRequest(
        animation=args["animation"],
        scene=args.get("scene"),
        section=args.get("section"),
        branch=args.get("branch"),
        take=args.get("take"),
        source="tool",
        cwd=tc.cwd,
        on_ticket=lambda ticket: holder.update(ticket=ticket),
    )

    def work() -> dict:
        return {"ok": True, **render.run(request, cfg, runner).as_dict()}

    job = tc.jobs.start(work)
    wait = min(float(args.get("wait_s", render.WAIT_DEFAULT_S)), render.WAIT_MAX_S)
    if tc.jobs.wait(job, wait):
        return job.result
    job.ticket = holder.get("ticket")
    position = queue.position(job.ticket) if job.ticket else 1
    return {
        "running": True,
        "job": job.id,
        "position": position,
        "eta_s": queue.eta(job.ticket) if job.ticket else None,
        "note": "Still rendering. Call art98_status with wait_s to wait for the result.",
    }


def h_save_scene(args: dict, tc: ToolContext) -> dict:
    return scenes.save(
        tc.cwd,
        tc.cfg(),
        args["name"],
        args["source"],
        args.get("message"),
        args.get("branch"),
        args.get("take"),
    )


def h_read_scene(args: dict, tc: ToolContext) -> dict:
    name = scenes.check_name(args["name"])
    cfg = tc.cfg()
    ctx = repo.resolve(tc.cwd, cfg, create=False, take=args.get("take"))
    rev = args.get("rev")
    if rev:
        gitcmd.valid_rev(rev, ctx.worktree)
        reader = scenes.revision_reader(ctx.worktree, rev)
    else:
        reader = scenes.working_tree_reader(ctx.worktree)
    files = scenes.collect(reader, name)
    source = files[f"scenes/{name}"]
    if len(source.encode("utf-8")) > scenes.MAX_SOURCE:
        raise ToolError("That scene is larger than 256 KB.", "too_large")
    digest = scenes.digest(files)
    return {
        "name": name,
        "source": source,
        "bytes": len(source.encode("utf-8")),
        "digest": digest,
        "approved": approvals.is_approved(name, digest),
        "rev": rev or "working tree",
        **ctx.fields(),
    }


def h_media(args: dict, tc: ToolContext) -> dict:
    return media.list_kind(
        args["kind"],
        tc.cwd,
        tc.cfg(),
        scene=args.get("scene"),
        branch=args.get("branch"),
        commit=args.get("commit"),
        limit=args.get("limit", 50),
        take=args.get("take"),
    )


def h_daily_prompt(args: dict, tc: ToolContext) -> dict:
    return prompts.daily_prompt(args.get("date"))


def h_help(args: dict, tc: ToolContext) -> dict:
    if tc.profile == "requests" and args["topic"] != help_mod.TEMPLATES_TOPIC:
        raise ToolError("topic is templates.", "bad_arguments")
    return help_mod.art98_help(args["topic"])


def h_request_templates(args: dict, tc: ToolContext) -> dict:
    return request_desk.templates(args, tc)


def h_request_scene(args: dict, tc: ToolContext) -> dict:
    return request_desk.submit(args, tc)


def h_request_status(args: dict, tc: ToolContext) -> dict:
    return request_desk.status(args, tc)


# ---------------------------------------------------------------- desk handlers

SCREENSHOT_AFTER = {
    "type": "boolean",
    "description": "Return a screenshot after the action. Default: on.",
}


def _want_shot(args: dict, cfg: config.Config) -> bool:
    value = args.get("screenshot_after")
    return True if value is None else bool(value)


def _shot_fields(shot: Any) -> dict:
    out = {"size": [shot.width, shot.height]}
    if shot.cursor:
        out["cursor"] = list(shot.cursor)
    return out


def _act(
    tc: ToolContext, name: str, logged: dict, args: dict, do: Callable[[Any], dict]
) -> tuple[dict, bytes | None]:
    """Run one desk action, log it, and add the after-screenshot when it is wanted."""
    cfg = tc.cfg()
    desk = tc.desk(cfg)
    try:
        info = do(desk)
    except ToolError:
        tc.actions.add(name, logged, False)
        raise
    if name == "revert":
        tc.actions.clear()
    tc.actions.add(name, logged, True)
    png = None
    if _want_shot(args, cfg):
        try:
            shot = desk.screenshot()
            png = shot.png
            info.update(_shot_fields(shot))
        except ToolError as error:
            info["screenshot_error"] = error.message
    return info, png


def h_screenshot(args: dict, tc: ToolContext) -> tuple[dict, bytes]:
    shot = tc.desk().screenshot()
    out = _shot_fields(shot)
    if args.get("save"):
        folder = paths.screenshots_dir()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        name, n = f"shot-{stamp}.png", 1
        while (folder / name).exists():
            n += 1
            name = f"shot-{stamp}-{n}.png"
        (folder / name).write_bytes(shot.png)
        out.update(saved=name, path=str(folder / name))
    return out, shot.png


def h_click(args: dict, tc: ToolContext):
    x, y = args["x"], args["y"]
    button, double = args.get("button", "left"), bool(args.get("double", False))
    logged = {"x": x, "y": y, "button": button, "double": double}
    return _act(tc, "click", logged, args, lambda d: d.click(x, y, button, double))


def h_type(args: dict, tc: ToolContext):
    text = args["text"]
    return _act(tc, "type", {"text": text}, args, lambda d: d.type_text(text))


def h_key(args: dict, tc: ToolContext):
    keys = args["keys"]
    return _act(tc, "key", {"keys": keys}, args, lambda d: d.key(keys))


def h_windows(args: dict, tc: ToolContext) -> dict:
    return {"windows": tc.desk().windows()}


def h_open(args: dict, tc: ToolContext):
    program = args["program"]
    if any(ord(c) < 32 or ord(c) == 127 for c in program) or not program.strip():
        raise ToolError("program is a command line without control characters.", "bad_arguments")
    return _act(tc, "open", {"program": program}, args, lambda d: d.open(program))


def h_win32(args: dict, tc: ToolContext):
    gates.win32_allowed(tc.cfg())
    call_args = args.get("args", [])
    if any(isinstance(a, bool) or not isinstance(a, int | str) for a in call_args):
        raise ToolError("args are integers and strings.", "bad_arguments")
    logged = {"dll": args["dll"], "function": args["function"], "args": call_args}
    return _act(
        tc, "win32", logged, {"screenshot_after": False},
        lambda d: d.win32(args["dll"], args["function"], call_args),
    )  # fmt: skip


def h_revert(args: dict, tc: ToolContext):
    return _act(tc, "revert", {}, args, lambda d: d.revert())


def h_actions(args: dict, tc: ToolContext) -> dict:
    items = tc.actions.since_revert(args.get("limit", 200))
    return {"since_revert": True, "count": len(items), "actions": items}


# ---------------------------------------------------------------- takes, combine, contact sheet


def h_new_take(args: dict, tc: ToolContext) -> dict:
    ctx = repo.resolve(tc.cwd, tc.cfg(), create=True)
    done = repo.start_take(ctx, args["take"], args.get("from"))
    return {**ctx.fields(), **done}


def h_takes(args: dict, tc: ToolContext) -> dict:
    ctx = repo.resolve(tc.cwd, tc.cfg(), create=False)
    data = repo.list_takes(ctx)
    if args.get("copy_to_cwd"):
        copied = []
        for take in data["takes"]:
            gif = next((r["gif_ref"] for r in take["recordings"] if r["gif_ref"]), None)
            if gif:
                name = f"{take['branch'].replace('/', '-')}-{gif.split('/')[-1]}"
                src = paths.resolve_recording(gif)
                copied.append(deliver.copy_to_cwd(src, name, tc.cwd))
        data["gifs_in_cwd"] = copied
    return {**data, **ctx.fields()}


def h_diff(args: dict, tc: ToolContext) -> dict:
    ctx = repo.resolve(tc.cwd, tc.cfg(), create=False, take=args.get("take"))
    done = repo.diff_between(
        ctx, args["a"], args.get("b", "HEAD"), args.get("path"), bool(args.get("from_fork"))
    )
    return {**done, **ctx.fields()}


def h_combine(args: dict, tc: ToolContext) -> dict:
    inputs = [paths.resolve_recording(ref) for ref in args["recordings"]]
    folder, file = paths.check_recording_ref(f"combined/{args['output']}")
    if Path(file).stem.endswith(".part"):
        raise ToolError("An output name does not end in .part.", "bad_arguments")
    out = paths.recordings_dir() / folder / file
    try:
        size = combine.parse_size(args["size"]) if args.get("size") else None
        done = combine.combine(
            inputs, out, size=size, fade=args.get("fade", 0), overwrite=bool(args.get("overwrite"))
        )
    except combine.CombineError as error:
        raise ToolError(error.message, error.code) from None
    return {"recording": f"{folder}/{file}", "path": str(out), **done}


def h_contact_sheet(args: dict, tc: ToolContext) -> tuple[dict, bytes]:
    ref = args.get("recording")
    extra: dict = {}
    if "recording" not in args:
        ctx = repo.resolve(tc.cwd, tc.cfg(), create=False, take=args.get("take"))
        found = repo.renders_of(ctx, ctx.head or "")
        if not found:
            where = f"take {ctx.take}" if ctx.take else "the main version"
            raise ToolError(f"There is no recording of {where} yet. Render it first.", "not_found")
        ref = found[0]["ref"]
        extra = ctx.fields()
    source = paths.resolve_recording(ref)
    png, info = contact_sheet.make(source, args.get("count", 8))
    return {"recording": ref, **extra, **info}, png


# ---------------------------------------------------------------- the registry

NO_ARGS = {"type": "object", "properties": {}, "additionalProperties": False}

register(
    Tool(
        "art98_status",
        "Say whether the Windows 98 VM is reachable and what state the app is in: VM state, "
        "who holds it, art98 version, whether a token is set, the "
        "scenes (folder, head, the main version), settings, and a list of "
        "problems with how to fix each, and the state of a running render. Call this first. "
        "With wait_s it first waits (up to 100 s) for a running render to finish and returns "
        "its result.",
        {
            "type": "object",
            "properties": {"wait_s": {"type": "integer", "minimum": 0, "maximum": 100}},
            "additionalProperties": False,
        },
        h_status,
        read_only=True,
    )
)
register(
    Tool(
        "art98_save_scene",
        "Save a scene script as scenes/<name>. Every save that changes the file is one new "
        "version; the old text stays in history. The script is only parsed, never run. Give a "
        "short one-line `message`. By default the save goes to the main version; pass `take` to "
        "save into a take you made with art98_new_take. The result says where it went "
        "(`committed_to`).",
        {
            "type": "object",
            "properties": {
                "name": _string(description="Bare file name ending in .py, such as intro.py"),
                "source": _string(description="The Python source, at most 256 KB"),
                "message": _string(description="One-line summary of the change", maxLength=300),
                "take": _string(description="Take to save into; default main", maxLength=40),
                "branch": _string(
                    description="Exact version name the brief gave (Studio workers); a "
                    "different checkout is refused",
                    maxLength=200,
                ),
            },
            "required": ["name", "source"],
            "additionalProperties": False,
        },
        h_save_scene,
    )
)
register(
    Tool(
        "art98_read_scene",
        "Read a scene's text: the current text of the main version by default (or of a take, with "
        "`take`), or an older version with `rev`. Returns the source, its approval digest and "
        "whether the owner approved that exact content.",
        {
            "type": "object",
            "properties": {
                "name": _string(description="Bare file name ending in .py"),
                "rev": _string(description="A commit (7 to 40 hex digits) or a take name"),
                "take": _string(description="Take to read; default main", maxLength=40),
            },
            "required": ["name"],
            "additionalProperties": False,
        },
        h_read_scene,
        read_only=True,
    )
)
register(
    Tool(
        "art98_media",
        "List scenes, states, recordings, screenshots or the render history, newest first. "
        "Scenes show the scene classes, whether the file is committed and its last commit. "
        "Recordings and history carry the commit, take and scene they were rendered from; "
        "history can be filtered by scene, take and commit. Scenes and states come from the "
        "main version, or from a take with `take`.",
        {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": ["scenes", "states", "recordings", "screenshots", "history"],
                },
                "scene": _string(description="Filter by scene file or class", maxLength=100),
                "branch": _string(description="Filter by a take's full name", maxLength=200),
                "take": _string(
                    description="For scenes and states: the take to list", maxLength=40
                ),
                "commit": _string(description="Filter by commit (a prefix is fine)", maxLength=40),
                "limit": {"type": "integer", "minimum": 1, "maximum": 500},
            },
            "required": ["kind"],
            "additionalProperties": False,
        },
        h_media,
        read_only=True,
    )
)
register(
    Tool(
        "art98_daily_prompt",
        "Return one idea for a short scene, chosen by the date, so the same day always gives "
        "the same idea.",
        {
            "type": "object",
            "properties": {"date": _string(description="YYYY-MM-DD; default today", maxLength=10)},
            "additionalProperties": False,
        },
        h_daily_prompt,
        read_only=True,
    )
)
register(
    Tool(
        "art98_help",
        "Return the text of a skill: scenes (how to write a scene), desktop (how to drive the "
        "desktop), studio (the Studio bot's briefs and check-in) or setup (who runs which "
        "command), or templates (the Request desk's four templates and their fields). Use it "
        "when you were not given the skills. The Request desk server answers only templates.",
        {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "enum": [*help_mod.TOPICS, help_mod.TEMPLATES_TOPIC]}
            },
            "required": ["topic"],
            "additionalProperties": False,
        },
        h_help,
        read_only=True,
        profiles=("desk", "requests"),
    )
)


def _int(**extra: Any) -> dict:
    return {"type": "integer", **extra}


register(
    Tool(
        "art98_screenshot",
        "Take a screenshot of the Windows 98 desktop. The picture is 1:1 with the guest screen, "
        "so (x, y) in it are the pixels art98_click uses. It does not revert or change anything. "
        "Waits up to 5 s if the VM is busy.",
        {
            "type": "object",
            "properties": {"save": {"type": "boolean", "description": "Also save it as a file"}},
            "additionalProperties": False,
        },
        h_screenshot,
        read_only=True,
    )
)
register(
    Tool(
        "art98_click",
        "Click on the Windows 98 desktop. (x, y) are Windows 98 guest pixels in the screenshot, "
        "origin top left; a point outside the screen is refused. After the click the tool "
        "waits for the guest to handle it.",
        {
            "type": "object",
            "properties": {
                "x": _int(minimum=-100000, maximum=100000),
                "y": _int(minimum=-100000, maximum=100000),
                "button": {"type": "string", "enum": ["left", "right", "middle"]},
                "double": {"type": "boolean"},
                "screenshot_after": SCREENSHOT_AFTER,
            },
            "required": ["x", "y"],
            "additionalProperties": False,
        },
        h_click,
    )
)
register(
    Tool(
        "art98_type",
        "Type text on the guest's real keyboard (printable ASCII, newline and tab; at most 300 "
        "characters per call, about ten characters a second). It goes to whichever window has "
        "the focus. A character a US keyboard cannot type is refused before anything is typed.",
        {
            "type": "object",
            "properties": {
                "text": _string(maxLength=300, minLength=1),
                "screenshot_after": SCREENSHOT_AFTER,
            },
            "required": ["text"],
            "additionalProperties": False,
        },
        h_type,
    )
)
register(
    Tool(
        "art98_key",
        "Press keys or chords, separated by spaces: `enter`, `esc`, `alt+f4`, `ctrl+esc`, `f1`.",
        {
            "type": "object",
            "properties": {
                "keys": _string(maxLength=300, minLength=1),
                "screenshot_after": SCREENSHOT_AFTER,
            },
            "required": ["keys"],
            "additionalProperties": False,
        },
        h_key,
    )
)
register(
    Tool(
        "art98_windows",
        "List the visible, titled top-level windows with handle, class, title, rectangle and "
        "process id. Use the rectangles to write a scene.",
        NO_ARGS,
        h_windows,
        read_only=True,
    )
)
register(
    Tool(
        "art98_open",
        "Start a program in the guest by command line (for example notepad.exe) and return the "
        "windows afterwards. Only base Windows 98 SE programs exist.",
        {
            "type": "object",
            "properties": {
                "program": _string(maxLength=260, minLength=1),
                "screenshot_after": SCREENSHOT_AFTER,
            },
            "required": ["program"],
            "additionalProperties": False,
        },
        h_open,
    )
)
register(
    Tool(
        "art98_win32",
        "Call a Win32 function in the guest, such as user32.MessageBeep. It is off by default: "
        "the owner must turn on allow_win32, and until then it answers `disabled` and does "
        "nothing. Arguments are integers and strings; the result is the integer return value.",
        {
            "type": "object",
            "properties": {
                "dll": _string(maxLength=64, minLength=1),
                "function": _string(maxLength=64, minLength=1),
                "args": {"type": "array", "maxItems": 16},
            },
            "required": ["dll", "function"],
            "additionalProperties": False,
        },
        h_win32,
    )
)
register(
    Tool(
        "art98_revert",
        "Restore the `ready` snapshot: every open window and process in the guest is lost, and "
        "the list of actions art98_actions shows is cleared. Use it to start from a clean "
        "desktop.",
        {
            "type": "object",
            "properties": {"screenshot_after": SCREENSHOT_AFTER},
            "additionalProperties": False,
        },
        h_revert,
    )
)
register(
    Tool(
        "art98_actions",
        "List the actions done since the last revert in this session (tool, arguments, time, "
        "ok), newest last, so you can turn them into a scene. At most 200.",
        {
            "type": "object",
            "properties": {"limit": _int(minimum=1, maximum=200)},
            "additionalProperties": False,
        },
        h_actions,
        read_only=True,
    )
)

register(
    Tool(
        "art98_render",
        "Render a saved scene to a video and a GIF. It runs the script as Python on the owner's "
        "PC, needs the owner's Allow renders on this PC setting, may need their approval of this "
        "exact script (`not_approved`), and renders only saved work. By default it renders the "
        "main version; pass `take` to render a take. Output is filed under the commit it came "
        "from. The result's `video_seconds` is the recording's length; `render_seconds` is how "
        "long the render took. A long render answers `running` with a job id "
        "after wait_s (default 90, at most 100); then call art98_status with wait_s.",
        {
            "type": "object",
            "properties": {
                "animation": _string(description="Scene file in scenes/, such as intro.py"),
                "scene": _string(description="Scene class, if the file has several", maxLength=64),
                "section": _string(description="Render only this section", maxLength=64),
                "take": _string(description="Take to render; default main", maxLength=40),
                "branch": _string(
                    description="Exact version name the brief gave (Studio workers); a "
                    "different checkout is refused",
                    maxLength=200,
                ),
                "wait_s": {"type": "integer", "minimum": 0, "maximum": 100},
            },
            "required": ["animation"],
            "additionalProperties": False,
        },
        h_render,
    )
)

register(
    Tool(
        "art98_new_take",
        "Start an alternative take of the scenes: a new version with its own checkout, made from "
        "`from` (default main; a commit of 7 to 40 hex digits also works). Nothing else changes: "
        "main stays as it is. Pass the take's name as `take` to art98_save_scene, "
        "art98_render, art98_read_scene and art98_diff to work in it. `exists` when the name is "
        "taken. The owner decides later whether to use or discard it.",
        {
            "type": "object",
            "properties": {
                "take": _string(description="1 to 40 characters from a-z, 0-9 and -", maxLength=40),
                "from": _string(
                    description="main, or the commit to start from; default main", maxLength=200
                ),
            },
            "required": ["take"],
            "additionalProperties": False,
        },
        h_new_take,
    )
)
register(
    Tool(
        "art98_takes",
        "List the takes (the Bot's too): saves ahead of and behind main, the latest commit, the "
        "changed files with +N -M, the first 60 lines of the diff against main and the "
        "newest recordings rendered from the latest commit, with their GIFs. With copy_to_cwd the "
        "newest GIF of each is copied into art98-out/ in your working folder.",
        {
            "type": "object",
            "properties": {"copy_to_cwd": {"type": "boolean"}},
            "additionalProperties": False,
        },
        h_takes,
        read_only=True,
    )
)
register(
    Tool(
        "art98_diff",
        "Return the unified diff of two versions (a commit of 7 to 40 hex digits, main or a "
        "take's full name from art98_takes) with a +N -M list per file, optionally for one "
        "path. Text only, at most 200 KB; `truncated` says when it was cut. `b` defaults to the "
        "latest version of the checkout (main, or the take given in `take`). For a take use "
        "`from_fork`, so a moved `main` does not show as removed lines.",
        {
            "type": "object",
            "properties": {
                "a": _string(maxLength=200, minLength=1),
                "b": _string(maxLength=200, minLength=1),
                "path": _string(description="A file path inside the scenes", maxLength=300),
                "take": _string(
                    description="Take whose checkout HEAD means; default main", maxLength=40
                ),
                "from_fork": {
                    "type": "boolean",
                    "description": "Show only what b added since it left a (a...b)",
                },
            },
            "required": ["a"],
            "additionalProperties": False,
        },
        h_diff,
        read_only=True,
    )
)
register(
    Tool(
        "art98_combine",
        "Join two or more recordings, in the order given, into one silent video "
        "recordings/combined/<output> (.mp4 or .gif). Clips of other sizes are scaled sharply "
        "and letterboxed on black. Needs ffmpeg; no VM. `exists` unless overwrite.",
        {
            "type": "object",
            "properties": {
                "recordings": {
                    "type": "array",
                    "items": _string(description="A recording ref such as 1a2b3c4d5e6f/hello.mp4"),
                    "maxItems": 20,
                },
                "output": _string(description="Bare name ending .mp4 or .gif", maxLength=80),
                "fade": {"type": "number", "minimum": 0, "maximum": 3},
                "size": _string(description="WxH, from 16x16 to 3840x2160", maxLength=12),
                "overwrite": {"type": "boolean"},
            },
            "required": ["recordings", "output"],
            "additionalProperties": False,
        },
        h_combine,
    )
)
register(
    Tool(
        "art98_contact_sheet",
        "Return one image of 2 to 12 evenly spaced frames of a recording, to check a render "
        "at a glance, and the frame times. Name the `recording`, or leave it out to take the "
        "newest recording of the main version, or of `take`. Needs ffmpeg; no VM.",
        {
            "type": "object",
            "properties": {
                "recording": _string(description="A recording ref such as 1a2b3c4d5e6f/hello.mp4"),
                "take": _string(
                    description="Without `recording`: the take to look at", maxLength=40
                ),
                "count": {"type": "integer", "minimum": 2, "maximum": 12},
            },
            "additionalProperties": False,
        },
        h_contact_sheet,
        read_only=True,
    )
)

# ---------------------------------------------------------------- the Request desk (`requests`)

_REQUESTS = ("requests",)
register(
    Tool(
        "art98_request_templates",
        "List the four request templates (notepad-says, message-box, calculator, paint-doodle), "
        "the fields each takes with their limits, whether requests are on, and the queue limits.",
        NO_ARGS,
        h_request_templates,
        read_only=True,
        profiles=_REQUESTS,
    )
)
register(
    Tool(
        "art98_request_scene",
        "Fill one template with the requester's words and render it to a GIF. It waits in the "
        "queue behind other renders. It answers done with gif_path, or queued or running with "
        "the ticket, the position and an estimate: then call art98_request_status. Refusals: "
        "disabled, bad_fields, queue_full, requester_busy, rate_limited, too_large.",
        {
            "type": "object",
            "properties": {
                "template": _string(description="A template id from art98_request_templates"),
                "fields": {"type": "object", "description": "One entry per field, as text"},
                "requester": _string(description="Who asks, 1 to 60 characters"),
                "wait_s": {"type": "integer", "minimum": 0, "maximum": 100},
                "copy_to_cwd": {"type": "boolean", "description": "Default true"},
            },
            "required": ["template", "fields", "requester"],
            "additionalProperties": False,
        },
        h_request_scene,
        profiles=_REQUESTS,
    )
)
register(
    Tool(
        "art98_request_status",
        "Say where a request stands (queued, running or done with gif_path), waiting up to "
        "wait_s seconds for it to finish.",
        {
            "type": "object",
            "properties": {
                "ticket": _string(description="The ticket art98_request_scene gave", maxLength=60),
                "wait_s": {"type": "integer", "minimum": 0, "maximum": 100},
            },
            "required": ["ticket"],
            "additionalProperties": False,
        },
        h_request_status,
        read_only=True,
        profiles=_REQUESTS,
    )
)
