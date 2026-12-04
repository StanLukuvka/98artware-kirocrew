"""A fake 98artware-server in the test process (stdlib http.server): no network, no VM."""

from __future__ import annotations

import json
import threading
import time
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x01" * 2000
JOB = "job-abc_123"


class FakeRenderServer:
    """Serves /health, POST /render, GET /jobs/<id> and /jobs/<id>/video, and records requests.

    `mode`: ok, fail (a job that fails with `error`), hang (a job that never ends), redirect
    (every answer is a 302 to another host), html (a login page), denied (403), slow (sleeps
    `delay` seconds before answering POST /render), notmp4 (a video that is not an MP4).
    """

    def __init__(self, mode: str = "ok", *, running_polls: int = 1, delay: float = 0.0) -> None:
        self.mode = mode
        self.running_polls = running_polls
        self.delay = delay
        self.error = "Traceback:\nNameError: name 'Foo' is not defined"
        self.requests: list[dict[str, Any]] = []
        self.polls = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args: Any) -> None:
                return

            def _reply(self, status: int, data: Any, headers: dict[str, str] | None = None) -> None:
                body = json.dumps(data).encode()
                self._raw(status, body, "application/json", headers)

            def _raw(
                self, status: int, body: bytes, kind: str, headers: dict[str, str] | None = None
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)

            def _note(self, body: bytes = b"") -> None:
                outer.requests.append(
                    {
                        "method": self.command,
                        "path": self.path,
                        "headers": {k.lower(): v for k, v in self.headers.items()},
                        "body": body,
                    }
                )

            def _special(self) -> bool:
                if outer.mode == "redirect":
                    self._raw(302, b"", "text/plain", {"Location": "https://login.example.net/x"})
                    return True
                if outer.mode == "denied":
                    self._reply(403, {"error": "forbidden by access policy"})
                    return True
                if outer.mode == "html":
                    self._raw(200, b"<html>Sign in</html>", "text/html")
                    return True
                return False

            def do_GET(self) -> None:  # noqa: N802
                self._note()
                if self._special():
                    return
                if self.path == "/health":
                    return self._reply(200, {"status": "ok"})
                if self.path == f"/jobs/{JOB}":
                    outer.polls += 1
                    if outer.mode == "hang" or outer.polls <= outer.running_polls:
                        return self._reply(200, {"job": JOB, "status": "running"})
                    if outer.mode == "fail":
                        return self._reply(
                            200, {"job": JOB, "status": "failed", "error": outer.error}
                        )
                    return self._reply(200, {"job": JOB, "status": "done"})
                if self.path == f"/jobs/{JOB}/video":
                    body = b"not a video at all, sorry" if outer.mode == "notmp4" else MP4
                    return self._raw(200, body, "video/mp4")
                self._reply(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                self._note(body)
                if self._special():
                    return
                if outer.delay:
                    time.sleep(outer.delay)
                if self.path != "/render":
                    return self._reply(404, {"error": "not found"})
                form = BytesParser(policy=HTTP).parsebytes(
                    b"Content-Type: "
                    + self.headers.get("Content-Type", "").encode()
                    + b"\r\n\r\n"
                    + body
                )
                fields = {}
                for part in form.iter_parts():
                    fields[part.get_param("name", header="content-disposition")] = part
                outer.requests[-1]["fields"] = {
                    name: part.get_payload(decode=True) for name, part in fields.items()
                }
                outer.requests[-1]["filename"] = (
                    fields["scene"].get_filename() if "scene" in fields else None
                )
                self._reply(202, {"job": JOB, "status": "running"})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self) -> str:
        """Return `http://127.0.0.1:<port>`."""
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def stop(self) -> None:
        """Stop serving."""
        self.httpd.shutdown()
        self.httpd.server_close()
