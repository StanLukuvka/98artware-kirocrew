"""A test gateway: signs requests the way Crew's reverse proxy does, and a served backend."""

from __future__ import annotations

import http.client
import json
import threading
import time
from dataclasses import dataclass
from typing import Any

import pytest

from tests.signing import OWNER, SECRET, principal_value, sign  # noqa: F401


@dataclass
class Reply:
    """What the server answered."""

    status: int
    headers: dict[str, str]
    data: bytes

    def json(self) -> Any:
        return json.loads(self.data.decode("utf-8"))


class Gateway:
    """Calls a server on 127.0.0.1:`port`, signing each request."""

    def __init__(self, port: int) -> None:
        self.port = port

    def call(
        self,
        method: str,
        target: str,
        body: Any = None,
        *,
        principal: str | None = OWNER,
        signed: bool = True,
        secret: str = SECRET,
        ts: int | None = None,
        headers: dict[str, str] | None = None,
        proxy_header: str = "X-KiroCrew-Proxy",
        raw_body: bytes | None = None,
        bare: bool = False,
    ) -> Reply:
        """Send one request as Crew's proxy does (`/api` + path); `bare` sends the path as is."""
        if not bare and not target.startswith("/api/") and target != "/health":
            target = "/api" + target
        payload = (
            raw_body
            if raw_body is not None
            else (b"" if body is None else json.dumps(body).encode())
        )
        sent = dict(headers or {})
        if signed:
            sent[proxy_header] = sign(method, target, payload, secret, ts)
        if principal is not None:
            sent["X-KiroCrew-Principal"] = principal_value(
                principal, method, target, payload, secret
            )
        if payload:
            sent["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            connection.request(method, target, body=payload or None, headers=sent)
            response = connection.getresponse()
            data = response.read()
            return Reply(response.status, {k: v for k, v in response.getheaders()}, data)
        finally:
            connection.close()

    def get(self, target: str, **kw: Any) -> Reply:
        return self.call("GET", target, **kw)

    def post(self, target: str, body: Any = None, **kw: Any) -> Reply:
        return self.call("POST", target, body if body is not None else {}, **kw)

    def put(self, target: str, body: Any = None, **kw: Any) -> Reply:
        return self.call("PUT", target, body if body is not None else {}, **kw)


class Served:
    """A backend on a free port in a thread, with a gateway to call it."""

    def __init__(self, backend: Any, server: Any, log: list[str]) -> None:
        self.backend = backend
        self.server = server
        self.log = log
        self.gateway = Gateway(server.server_address[1])
        self.thread = threading.Thread(target=server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.backend.live.close()
        self.server.shutdown()
        self.server.server_close()


def serve(**kw: Any) -> Served:
    """Start a backend with the test fakes (or the factories in `kw`)."""
    from art98_crew import http_server, routes
    from tests.fakes.desk import FAKES

    backend = routes.Backend(**{**FAKES, **kw})
    lines: list[str] = []
    server = http_server.make_server(backend.router, 0, backend.redact, lines.append)
    return Served(backend, server, lines)


@pytest.fixture
def served(monkeypatch, tmp_path):
    """A running backend: the fake desk, rendering on, scenes under `tmp_path/root`."""
    from art98_crew import config

    monkeypatch.setenv("KIROCREW_PROXY_SECRET", SECRET)
    config.update({"allow_render": True})
    running = serve()
    yield running
    running.stop()


SCENE = "class A(Scene):\n    def run(self):\n        self.section('intro')\n"


@pytest.fixture
def project(served, saved_scene):
    """A scenes repository with scenes/a.py committed; returns (project id, main checkout)."""
    return saved_scene(SCENE, "a.py")


def wait_idle(gateway: Gateway, seconds: float = 30.0) -> dict:
    """Poll `render/current` until no job runs; return its answer."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        current = gateway.get("/render/current").json()
        if not current["running"]:
            return current
        time.sleep(0.05)
    raise AssertionError("the render job did not finish")


def wait_job(gateway: Gateway, job_id: str, seconds: float = 30.0) -> dict:
    """Poll `jobs/<id>` until the job has finished; return `{id, kind, running, result}`."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        state = gateway.get(f"/jobs/{job_id}").json()
        if not state["running"]:
            return state
        time.sleep(0.05)
    raise AssertionError("the job did not finish")
