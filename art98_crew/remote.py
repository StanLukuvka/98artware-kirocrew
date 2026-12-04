"""Render on a 98artware-server: send one scene file, poll the job, save the MP4 (stdlib only)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from . import scenes
from .config import Config
from .errors import ToolError
from .redact import redact

POLL_S = 2.0  # tests patch this
REQUEST_TIMEOUT_S = 60.0  # one HTTP request; the whole render is `render_timeout_s`
MAX_JSON = 1024 * 1024
MAX_VIDEO = 1024 * 1024 * 1024
CHUNK = 64 * 1024
GIF_TIMEOUT_S = 120
JOB_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
MAX_SCENE = 256 * 1024
USER_AGENT = "art98-kirocrew"


class NoRedirect(HTTPRedirectHandler):
    """A redirect would send the secret headers to another host, so none is followed."""

    def redirect_request(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN201
        return None


_OPENER = build_opener(NoRedirect)
_LOOPBACK_OPENER = build_opener(ProxyHandler({}), NoRedirect)  # no environment proxy for localhost


@dataclass(frozen=True)
class Server:
    """The render server the settings name: its URL and the headers to send."""

    url: str
    headers: tuple[tuple[str, str], ...] = ()

    @property
    def host(self) -> str:
        """Return the host name (no port, no user, no path) used in every message."""
        return urlsplit(self.url).hostname or "the render server"

    def secrets(self) -> list[str]:
        """Return every header value, for redaction."""
        return [value for _name, value in self.headers]


def server_from(cfg: Config) -> Server:
    """Return the configured server, or refuse with `not_configured`."""
    if not cfg.render_server_url:
        raise ToolError(
            "The render server is not set up. Ask the owner to enter its URL in Settings "
            "(Render server URL, in the Settings tab), or to set Render target to local.",
            "not_configured",
            setting="render_server_url",
        )
    return Server(cfg.render_server_url, cfg.render_server_headers)


def host_of(cfg: Config) -> str:
    """Return the render server's host for a message, or an empty string when none is set."""
    return urlsplit(cfg.render_server_url).hostname or "" if cfg.render_server_url else ""


def _opener(server: Server):  # noqa: ANN202
    host = urlsplit(server.url).hostname or ""
    return (
        _LOOPBACK_OPENER
        if host == "localhost" or host.startswith("127.") or host == "::1"
        else _OPENER
    )


def _fail(server: Server, message: str, code: str, **extra: object) -> ToolError:
    """Build a ToolError whose text has no header value in it."""
    return ToolError(redact(message, server.secrets()), code, **extra)


def _http_error(server: Server, status: int, location: str, body: bytes) -> ToolError:
    host = server.host
    if 300 <= status < 400:
        other = urlsplit(location).hostname or "another address"
        return _fail(
            server,
            f"The render server at {host} redirected to {other}. A redirect is not followed, "
            "because it would send your headers there. Check render_server_url and "
            "render_server_headers (a Cloudflare Access login page looks like this).",
            "remote_redirect",
        )
    if status in (401, 403):
        return _fail(
            server,
            f"The render server at {host} refused access (HTTP {status}). "
            "Check render_server_headers.",
            "remote_refused",
        )
    try:
        said = json.loads(body).get("error")
    except (ValueError, AttributeError):
        said = None
    text = str(said)[:600] if said else f"HTTP {status} from {host}"
    return _fail(server, text, "remote_failed", status=status)


def _open(  # noqa: ANN202
    server: Server,
    path: str,
    data: bytes | None = None,
    content_type: str = "",
    timeout: float | None = None,
):
    """Open one request; return the response (a 2xx), or raise a ToolError with a plain sentence."""
    headers = {"User-Agent": USER_AGENT, **dict(server.headers)}
    if content_type:
        headers["Content-Type"] = content_type
    host = server.host
    wait = REQUEST_TIMEOUT_S if timeout is None else timeout
    try:
        request = Request(server.url + path, data, headers)
        return _opener(server).open(request, timeout=wait)
    except HTTPError as error:
        try:
            body = error.read(MAX_JSON)
        except OSError:
            body = b""
        raise _http_error(server, error.code, error.headers.get("Location") or "", body) from None
    except TimeoutError:
        raise _fail(
            server,
            f"The render server at {host} did not answer within {wait:g} s.",
            "remote_unreachable",
        ) from None
    except OSError as error:
        if isinstance(getattr(error, "reason", None), TimeoutError):
            raise _fail(
                server,
                f"The render server at {host} did not answer within {wait:g} s.",
                "remote_unreachable",
            ) from None
        raise _fail(
            server,
            f"Cannot reach the render server at {host}. Check render_server_url and your network.",
            "remote_unreachable",
        ) from None
    except ValueError:  # http.client rejects a bad header, and its text holds the value
        raise _fail(
            server,
            "The request was refused before it was sent: check render_server_headers.",
            "remote_refused",
        ) from None


def _json(
    server: Server,
    path: str,
    data: bytes | None = None,
    content_type: str = "",
    timeout: float | None = None,
) -> dict:
    with _open(server, path, data, content_type, timeout) as reply:
        body = reply.read(MAX_JSON + 1)
    try:
        parsed = json.loads(body[:MAX_JSON])
    except ValueError:
        parsed = None
    if not isinstance(parsed, dict):
        raise _fail(
            server,
            f"{server.host} did not answer with JSON. Check render_server_url "
            "(Cloudflare Access may be showing a login page).",
            "remote_bad_reply",
        )
    return parsed


def health(cfg: Config, timeout: float = 10.0) -> str:
    """Ask `GET /health`; return a sentence about the answer, or raise a ToolError."""
    server = server_from(cfg)
    data = _json(server, "/health", timeout=timeout)
    if data.get("status") != "ok":
        raise _fail(
            server,
            f"{server.host} answered, but it does not look like a render server.",
            "remote_bad_reply",
        )
    return f"The render server at {server.host} answers."


def multipart(fields: list[tuple[str, str | None, bytes]]) -> tuple[str, bytes]:
    """Return (content type, body) for a multipart/form-data upload."""
    boundary = uuid.uuid4().hex
    body = b""
    for name, filename, content in fields:
        disposition = f'form-data; name="{name}"'
        if filename:
            disposition += '; filename="' + filename.replace('"', "_") + '"'
        body += f"--{boundary}\r\nContent-Disposition: {disposition}\r\n\r\n".encode()
        body += content + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return f"multipart/form-data; boundary={boundary}", body


def download(server: Server, path: str, dest: Path) -> int:
    """Save an MP4 to `dest` through `dest.part`, return its size; refuse a reply that is no MP4."""
    part = dest.with_name(dest.name + ".part")
    size = 0
    try:
        with _open(server, path) as reply:
            first = reply.read(CHUNK)
            if first[4:8] != b"ftyp":
                raise _fail(
                    server,
                    f"The render server at {server.host} sent something that is not an MP4. "
                    "Check render_server_url.",
                    "remote_bad_reply",
                )
            with part.open("wb") as out:
                chunk = first
                while chunk:
                    size += len(chunk)
                    if size > MAX_VIDEO:
                        raise _fail(server, "The video is larger than 1 GiB.", "remote_failed")
                    out.write(chunk)
                    chunk = reply.read(CHUNK)
        part.replace(dest)
    except OSError as error:
        part.unlink(missing_ok=True)
        raise ToolError(
            f"The video could not be saved ({type(error).__name__}).", "remote_failed"
        ) from None
    except ToolError:
        part.unlink(missing_ok=True)
        raise
    return size


def render_scene(
    cfg: Config,
    source: bytes,
    file_name: str,
    scene_class: str | None,
    dest: Path,
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Send `source`, poll the job until done, save the MP4 at `dest`; return its size.

    Raises ToolError: `remote_unreachable`, `remote_refused`, `remote_redirect`, `remote_bad_reply`,
    `remote_failed` (the server's own error text) or `timeout`.
    """
    server = server_from(cfg)
    fields: list[tuple[str, str | None, bytes]] = [("scene", file_name, source)]
    if scene_class:
        fields.append(("name", None, scene_class.encode()))
    content_type, body = multipart(fields)
    started = _json(server, "/render", body, content_type)
    job = str(started.get("job", ""))
    if not JOB_ID.fullmatch(job):
        raise _fail(server, f"{server.host} did not return a job id.", "remote_bad_reply")
    path = f"/jobs/{quote(job, safe='')}"
    deadline = clock() + cfg.render_timeout_s
    while True:
        info = _json(server, path)
        status = info.get("status")
        if status == "failed":
            message = str(info.get("error") or "the render failed without a message")
            raise _fail(server, message[-600:], "remote_failed")
        if status == "done":
            break
        if status != "running":
            raise _fail(server, f"{server.host} sent an unknown job status.", "remote_bad_reply")
        if clock() >= deadline:
            raise _fail(
                server,
                f"Gave up after {cfg.render_timeout_s} s. The job may still be running on "
                f"{server.host}.",
                "timeout",
            )
        sleep(POLL_S)
    return download(server, path + "/video", dest)


# ---------------------------------------------------------------- what a render may send


def check_request(cfg: Config, worktree: Path, name: str, section: str | None) -> bytes:
    """Return the scene's bytes, or refuse a render the server cannot do.

    The server takes one file, so a scene that imports other files of the scenes repository is
    refused (inlining them could change what the script does), and so is a section render
    (it starts from a capture of the local VM).
    """
    server_from(cfg)
    if section:
        raise ToolError(
            "A section render starts from a capture made on the local VM, so it cannot go to "
            "the render server. Render the whole scene, or set Render target to local in the "
            "Settings tab.",
            "remote_section",
        )
    files = scenes.collect(scenes.working_tree_reader(worktree), name)
    helpers = sorted(path for path in files if path != f"scenes/{name}")
    if helpers:
        raise ToolError(
            f"{name} imports {', '.join(helpers)}. The render server takes one file, so put "
            "everything the scene needs into that file, or render it on the local VM.",
            "remote_helpers",
            files=helpers,
        )
    source = files[f"scenes/{name}"].encode("utf-8")
    if len(source) > MAX_SCENE:
        raise ToolError("That scene is larger than 256 KB.", "too_large")
    return source


def make_gif(video: Path, gif: Path, cfg: Config) -> bool:
    """Make the GIF of a render with ffmpeg and the gif_quality setting; False when it cannot."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    fps, scale_pct, colors = cfg.gif_options
    scale = scale_pct / 100
    graph = (
        f"fps={fps},scale=iw*{scale:g}:-1:flags=lanczos,split[a][b];"
        f"[a]palettegen=max_colors={colors}[p];[b][p]paletteuse"
    )
    part = gif.with_name(gif.name + ".part.gif")
    try:
        done = subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(video), "-vf", graph, str(part)],
            capture_output=True,
            timeout=GIF_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        part.unlink(missing_ok=True)
        return False
    if done.returncode != 0 or not part.is_file():
        part.unlink(missing_ok=True)
        return False
    part.replace(gif)
    return True


class RemoteRunner:
    """The render runner for `render_target = server`: nothing runs on this PC but ffmpeg."""

    requires_video = True
    requires_gif = False

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def __call__(self, job, on_start):  # noqa: ANN001, ANN204
        from .render import Outcome

        try:
            source = job.scene_path.read_bytes()
            render_scene(self.cfg, source, job.scene_path.name, job.scene, job.out_video)
        except ToolError as error:
            if error.code == "timeout":
                return Outcome(-9, timed_out=True, failure=(error.code, error.message))
            return Outcome(1, failure=(error.code, error.message))
        except OSError as error:
            return Outcome(
                1,
                failure=("render_failed", f"The scene could not be read ({type(error).__name__})."),
            )
        if not make_gif(job.out_video, job.out_gif, self.cfg):
            # No ffmpeg: an older GIF for this commit would be taken for this render's own.
            job.out_gif.unlink(missing_ok=True)
            job.out_gif.with_name(job.out_gif.name + ".json").unlink(missing_ok=True)
        return Outcome(0)


__all__ = ["RemoteRunner", "Server", "check_request", "health", "render_scene"]
