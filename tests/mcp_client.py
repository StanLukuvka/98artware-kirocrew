"""A tiny MCP client for tests: runs a server as a subprocess and speaks JSON-RPC lines."""

from __future__ import annotations

import contextlib
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "mcp_server" / "server.py"
FAKE_SERVER = ROOT / "tests" / "server_with_fake_desk.py"
TEST_SERVER = ROOT / "tests" / "server_with_test_tools.py"


class McpClient:
    """Start a server, send requests, read responses and notifications."""

    def __init__(
        self,
        data: Path,
        cwd: Path,
        *,
        script: Path = FAKE_SERVER,
        args: list[str] | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        base = {
            k: os.environ[k]
            for k in ("PATH", "HOME", "LANG", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")
            if k in os.environ
        }
        base.update({"ART98_APP_DATA": str(data), "PYTHONUNBUFFERED": "1"})
        base.update(env or {})
        self.proc = subprocess.Popen(
            [sys.executable, str(script), *(args or [])],
            cwd=cwd,
            env=base,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        self.lines: queue.Queue[bytes] = queue.Queue()
        self.raw: list[bytes] = []
        self.stderr = b""
        self._next = 1
        threading.Thread(target=self._read_out, daemon=True).start()
        threading.Thread(target=self._read_err, daemon=True).start()

    def _read_out(self) -> None:
        for line in self.proc.stdout:
            self.raw.append(line)
            self.lines.put(line)

    def _read_err(self) -> None:
        self.stderr = self.proc.stderr.read()

    def send_raw(self, data: bytes) -> None:
        """Write bytes to the server's stdin."""
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def send(self, message: dict) -> None:
        """Write one JSON message."""
        self.send_raw(json.dumps(message).encode() + b"\n")

    def read(self, timeout: float = 20.0) -> dict:
        """Read the next JSON message from the server."""
        return json.loads(self.lines.get(timeout=timeout))

    def request(self, method: str, params: dict | None = None, timeout: float = 20.0) -> dict:
        """Send a request and return the response with the matching id."""
        request_id = self._next
        self._next += 1
        message: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        self.send(message)
        while True:
            reply = self.read(timeout)
            if reply.get("id") == request_id:
                return reply

    def initialize(self) -> dict:
        """Run the initialize handshake."""
        reply = self.request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return reply

    def call(self, name: str, arguments: dict | None = None, **kw: Any) -> dict:
        """Call a tool and return `{"result": dict, "image": bytes|None, "isError": bool}`."""
        params: dict[str, Any] = {"name": name, "arguments": arguments or {}}
        if "meta" in kw:
            params["_meta"] = kw.pop("meta")
        reply = self.request("tools/call", params, **kw)
        if "error" in reply:
            return {"error": reply["error"]}
        blocks = reply["result"]["content"]
        text = next(b for b in blocks if b["type"] == "text")
        image = next((b for b in blocks if b["type"] == "image"), None)
        return {
            "result": json.loads(text["text"]),
            "image": image,
            "isError": reply["result"]["isError"],
        }

    def close(self, wait: float = 10.0) -> int | None:
        """Close stdin and wait for the server to exit."""
        with contextlib.suppress(OSError):
            self.proc.stdin.close()
        try:
            return self.proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            return None

    def __enter__(self) -> McpClient:
        return self

    def __exit__(self, *exc: object) -> None:
        if self.proc.poll() is None:
            self.close()
        self.proc.wait(timeout=10)
