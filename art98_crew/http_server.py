"""A small JSON HTTP server on loopback: route table, signature check, body cap, byte ranges."""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote

from . import proxyauth
from .errors import ToolError

MAX_BODY = 1024 * 1024
CHUNK = 64 * 1024
CONTENT_TYPES = {
    ".mp4": "video/mp4",
    ".gif": "image/gif",
    ".png": "image/png",
    ".json": "application/json",
    ".py": "text/x-python; charset=utf-8",
}
STATUS = {
    "unauthorized": 401,
    "owner_only": 403,
    "disabled": 403,
    "not_found": 404,
    "no_route": 404,
    "too_large": 413,
    "bad_range": 416,
    "internal": 500,
    "busy": 409,
    "repo_busy": 409,
    "exists": 409,
    "not_empty": 409,
    "merge_conflict": 409,
    "wrong_branch": 409,
    "queue_full": 409,
    "not_approved": 409,
    "remote_mismatch": 409,
    "detached_head": 409,
    "not_running": 503,
    "vm_unhealthy": 503,
    "guest_error": 503,
    "not_configured": 503,
    "no_token": 503,
    "no_local_vm": 503,
}
POLL_EVERY = 50  # one answer in this many of a polling route is logged
QUIET = (200, 204, 206, 304)  # answers that are not logged unless the route is sampled
POLL_ROUTES = ("/status", "/live", "/render/current", "/jobs/")
API_PREFIX = "/api"  # Crew's proxy sends /apps/<name>/api/<path> as <prefix>/<path>


@dataclass
class Request:
    """One request as the routes see it."""

    method: str
    raw_target: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: bytes
    params: dict[str, str] = field(default_factory=dict)
    _principal: str | None = None

    def principal(self) -> str:
        """Return the caller's kind (`owner-session`, ...), checked once per request."""
        if self._principal is None:
            self._principal = proxyauth.principal(
                self.headers, self.method, self.raw_target, self.body
            )
        return self._principal

    def is_owner(self) -> bool:
        """Return True when the signed principal is the owner's own session."""
        return self.principal() == proxyauth.OWNER

    def json(self) -> dict:
        """Parse the body as a JSON object (an empty body is `{}`)."""
        if not self.body:
            return {}
        try:
            data = json.loads(self.body.decode("utf-8"))
        except (ValueError, UnicodeError):
            raise ToolError("The body is not valid JSON.", "bad_arguments") from None
        if not isinstance(data, dict):
            raise ToolError("The body must be a JSON object.", "bad_arguments")
        return data


@dataclass
class Response:
    """A status, headers and either bytes or a slice of a file."""

    status: int = 200
    body: bytes = b""
    content_type: str = "application/json"
    headers: dict[str, str] = field(default_factory=dict)
    file: Path | None = None
    start: int = 0
    length: int = 0


def json_response(data: dict, status: int = 200, headers: dict[str, str] | None = None) -> Response:
    """Return a JSON response; a success carries `ok: true`."""
    if status < 400 and "ok" not in data:
        data = {"ok": True, **data}
    body = json.dumps(data, separators=(",", ":")).encode("utf-8")
    return Response(status, body, headers=dict(headers or {}))


def error_response(error: ToolError, scrub: Callable[[Any], Any] | None = None) -> Response:
    """Return the JSON error response for a ToolError, with the status its code maps to."""
    result = error.as_result()
    return json_response(scrub(result) if scrub else result, STATUS.get(error.code, 400))


# ---------------------------------------------------------------- byte ranges


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Return (first, last) for one satisfiable range, None to send the whole file.

    Several ranges are ignored (None). A malformed or unsatisfiable range raises `bad_range`.
    """
    if not header:
        return None
    unit, _, spec = header.partition("=")
    if unit.strip().lower() != "bytes" or not spec.strip():
        raise ToolError("That Range header is not usable.", "bad_range")
    if "," in spec:
        return None
    match = re.fullmatch(r"\s*(\d*)\s*-\s*(\d*)\s*", spec)
    if not match or (match.group(1) == "" and match.group(2) == ""):
        raise ToolError("That Range header is not usable.", "bad_range")
    first, last = match.groups()
    if first == "":
        count = int(last)
        if count == 0 or size == 0:
            raise ToolError("That range is empty.", "bad_range")
        return max(0, size - count), size - 1
    start = int(first)
    end = size - 1 if last == "" else min(int(last), size - 1)
    if start >= size or start > end:
        raise ToolError("That range starts past the end of the file.", "bad_range")
    return start, end


def file_response(
    path: Path, range_header: str | None, content_type: str | None = None
) -> Response:
    """Serve a file whole (200) or as one byte range (206), with `Accept-Ranges: bytes`."""
    size = path.stat().st_size
    kind = content_type or CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
    headers = {"Accept-Ranges": "bytes"}
    try:
        chosen = parse_range(range_header, size)
    except ToolError as error:
        response = error_response(error)
        response.headers.update(headers, **{"Content-Range": f"bytes */{size}"})
        return response
    if chosen is None:
        return Response(200, content_type=kind, headers=headers, file=path, length=size)
    first, last = chosen
    headers["Content-Range"] = f"bytes {first}-{last}/{size}"
    return Response(
        206, content_type=kind, headers=headers, file=path, start=first, length=last - first + 1
    )


# ---------------------------------------------------------------- routing

Route = tuple[str, "re.Pattern[str]", Callable[[Request], Any]]


class Router:
    """A route table of `(method, regex) -> function(request)`."""

    def __init__(self, scrub: Callable[[Any], Any] | None = None, prefix: str = API_PREFIX) -> None:
        self.prefix = prefix
        self.routes: list[Route] = []
        self.scrub: Callable[[Any], Any] = scrub or (lambda value: value)
        self.mask: Callable[[str], str] = lambda text: text  # for text that goes to the log

    def add(self, method: str, pattern: str, function: Callable[[Request], Any]) -> None:
        """Register `function` for a method and a full-match regex under the router's prefix."""
        self.routes.append((method, re.compile(re.escape(self.prefix) + pattern), function))

    def find(
        self, method: str, path: str
    ) -> tuple[Callable[[Request], Any], dict[str, str]] | None:
        """Return the function and the regex's groups, or None."""
        for route_method, pattern, function in self.routes:
            match = pattern.fullmatch(path)
            if match and route_method == method:
                return function, match.groupdict()
        return None


def safe_path(raw_path: str) -> str | None:
    """Return the decoded path, or None when a segment is hidden, `..`, or hides a separator."""
    if not raw_path.startswith("/") or "\\" in raw_path:
        return None
    segments = []
    for raw in raw_path.split("/")[1:]:
        segment = unquote(raw)
        if "/" in segment or "\\" in segment or "\0" in segment:
            return None
        if segment.startswith(".") or any(ord(c) < 32 for c in segment):
            return None
        segments.append(segment)
    return "/" + "/".join(segments)


def split_target(raw_target: str) -> tuple[str, dict[str, str]]:
    """Split a request target into the raw path and the first value of each query key."""
    raw_path, _, raw_query = raw_target.partition("?")
    query: dict[str, str] = {}
    for key, value in parse_qsl(raw_query, keep_blank_values=True, max_num_fields=50):
        query.setdefault(key, value)
    return raw_path, query


def no_route_text(method: str, raw_path: str) -> str:
    """Return the sentence for an address no route answers: the method, the path, what it means."""
    shown = "".join(c if c.isprintable() else "?" for c in raw_path)[:80]
    return (
        f"No route for {method[:10]} {shown}. The app's backend does not know that address. "
        "This is a fault in the app, not in your settings. Update the app, or report it."
    )


def handle(
    router: Router, method: str, raw_target: str, headers: dict[str, str], body: bytes
) -> Response:
    """Authenticate, route and run one request; never raises."""
    raw_path, query = split_target(raw_target)
    try:
        if method == "GET" and raw_path == "/health":
            return json_response({"status": "ok", "app": "art98"})
        if not proxyauth.verify_gateway(headers, method, raw_target, body):
            raise ToolError("The request is not signed by the Crew gateway.", "unauthorized")
        path = safe_path(raw_path)
        found = router.find(method, path) if path else None
        if found is None:
            raise ToolError(no_route_text(method, raw_path), "no_route")
        function, params = found
        request = Request(method, raw_target, path or "", query, headers, body, params)
        out = function(request)
        return out if isinstance(out, Response) else json_response(router.scrub(out))
    except ToolError as error:
        return error_response(error, router.scrub)
    except Exception as error:  # noqa: BLE001 - a handler must never take the server down
        print(router.mask("".join(traceback.format_exception(error))), file=sys.stderr)
        return json_response(
            {"ok": False, "error": f"{type(error).__name__}", "code": "internal"}, 500
        )


# ---------------------------------------------------------------- the server


def _to_stderr(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def make_handler(
    router: Router,
    redact: Callable[[str], str] = lambda text: text,
    log: Callable[[str], None] = _to_stderr,
) -> type[BaseHTTPRequestHandler]:
    """Return a request handler class bound to `router`.

    `log` gets a line for every answer that is not 200, 204, 206 or 304, and for a sample of the
    polling routes (the first answer, then one in `POLL_EVERY`). Other 200s are not logged.
    """

    counts: dict[str, int] = {}
    count_lock = threading.Lock()

    def sampled(path: str) -> bool:
        """Count a polling route; True for the first answer and every `POLL_EVERY`th after it."""
        short = path.removeprefix(API_PREFIX)
        key = next((r for r in POLL_ROUTES if short == r or short.startswith(r)), "")
        if not key:
            return False
        with count_lock:
            counts[key] = counts.get(key, 0) + 1
            return counts[key] % POLL_EVERY == 1

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "art98"
        sys_version = ""

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # `_finish` writes the lines worth keeping

        def _read_body(self) -> bytes | None:
            raw = self.headers.get("Content-Length", "0") or "0"
            if not raw.isdigit():
                self._send(
                    json_response(
                        {"ok": False, "error": "bad length", "code": "bad_arguments"}, 400
                    )
                )
                return None
            length = int(raw)
            if length > MAX_BODY:
                self.close_connection = True
                self._drain(length)
                error = ToolError("The body is larger than 1 MiB.", "too_large")
                self._send(error_response(error))
                return None
            return self.rfile.read(length) if length else b""

        def _drain(self, length: int) -> None:
            """Read and drop a refused body (up to 16 MiB) so the client sees the answer."""
            left = min(length, 16 * MAX_BODY)
            while left > 0:
                chunk = self.rfile.read(min(CHUNK, left))
                if not chunk:
                    break
                left -= len(chunk)

        def _serve(self) -> None:
            began = time.monotonic()
            self._began = began
            body = self._read_body()
            if body is None:
                return
            headers = {key: value for key, value in self.headers.items()}
            response = handle(router, self.command, self.path, headers, body)
            self._send(response)

        def _send(self, response: Response) -> None:
            length = response.length if response.file else len(response.body)
            try:
                self.send_response(response.status)
                self.send_header("Content-Type", response.content_type)
                self.send_header("Content-Length", str(length))
                for key, value in response.headers.items():
                    self.send_header(key, value)
                self.end_headers()
                if self.command != "HEAD":
                    self._write(response)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True
            self._finish(response.status)

        def _write(self, response: Response) -> None:
            if response.file is None:
                self.wfile.write(response.body)
                return
            with open(response.file, "rb") as handle_:
                handle_.seek(response.start)
                left = response.length
                while left > 0:
                    chunk = handle_.read(min(CHUNK, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)

        def _finish(self, status: int) -> None:
            path = self.path.partition("?")[0]
            if status in QUIET and not sampled(path):
                return
            ms = int((time.monotonic() - getattr(self, "_began", time.monotonic())) * 1000)
            log(redact(f"{self.command} {path} {status} {ms}ms"))

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = _serve  # noqa: N815

    return Handler


class Server(ThreadingHTTPServer):
    """A threading server that does not reuse addresses on Windows-style platforms."""

    daemon_threads = True
    allow_reuse_address = os.name != "nt"


def make_server(
    router: Router,
    port: int = 0,
    redact: Callable[[str], str] = lambda text: text,
    log: Callable[[str], None] = _to_stderr,
) -> Server:
    """Return a server bound to 127.0.0.1:`port` (0 picks a free one)."""
    return Server(("127.0.0.1", port), make_handler(router, redact, log))
