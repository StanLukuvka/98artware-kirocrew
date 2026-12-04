"""A stdlib JSON-RPC 2.0 loop over stdio for an MCP server: one worker, progress, clean exit."""

from __future__ import annotations

import base64
import ctypes
import json
import os
import queue
import select
import signal
import sys
import threading
from collections.abc import Callable
from typing import Any

PROTOCOL_VERSION = "2024-11-05"
PROGRESS_INTERVAL = 10.0
STOP_WAIT = 3.0
MAX_LINE = 8 * 1024 * 1024
INSTRUCTIONS = (
    "Look first: call art98_status, then art98_screenshot, before you act. "
    "Renders and raw Win32 calls are off until the owner turns them on; when a tool answers "
    "`disabled`, `not_approved` or `no_token`, stop and tell the owner."
)

REQUEST_INSTRUCTIONS = (
    "Fill one of the four templates with the requester's own words: call art98_request_templates, "
    "then art98_request_scene. You write no scene and no code. When a tool answers `disabled`, "
    "`queue_full`, `requester_busy`, `rate_limited` or `bad_fields`, tell the requester and stop."
)

ToolCall = Callable[[str, Any], "tuple[dict, bytes | None]"]


def claim_stdout() -> Any:
    """Duplicate stdout for responses and point fd 1 at stderr, so a stray print is harmless."""
    out_fd = os.dup(1)
    os.dup2(2, 1)
    return os.fdopen(out_fd, "wb", buffering=0)


def build_result(result: dict, png: bytes | None) -> dict:
    """Turn a tool's dict (and optional PNG) into an MCP tool result."""
    blocks: list[dict] = [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]
    if png:
        data = base64.b64encode(png).decode("ascii")
        blocks.append({"type": "image", "data": data, "mimeType": "image/png"})
    return {"content": blocks, "isError": result.get("ok") is False}


class Server:
    """Reads requests from `in_fd`, runs tool calls on one worker thread, writes to `out`."""

    def __init__(
        self,
        tools: dict[str, Any],
        call: ToolCall,
        out: Any,
        *,
        server_name: str = "art98",
        version: str = "0",
        in_fd: int = 0,
        progress_interval: float = PROGRESS_INTERVAL,
        instructions: str = INSTRUCTIONS,
    ) -> None:
        self.instructions = instructions
        self.tools = tools
        self.call = call
        self.out = out
        self.server_name = server_name
        self.version = version
        self.in_fd = in_fd
        self.progress_interval = progress_interval
        self.stop = threading.Event()
        self._write_lock = threading.Lock()
        self._jobs: queue.Queue = queue.Queue()
        self._cancelled: set[Any] = set()
        self._idle = threading.Event()
        self._idle.set()
        self._pending = 0
        self._pending_lock = threading.Lock()
        self._worker = threading.Thread(target=self._work, name="tool-worker", daemon=True)

    # -- output

    def send(self, message: dict) -> None:
        """Write one JSON object as one line, under a lock."""
        line = (json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False) + "\n").encode()
        with self._write_lock:
            try:
                self.out.write(line)
                self.out.flush()
            except (BrokenPipeError, ValueError, OSError):
                self.stop.set()

    def _error(self, request_id: Any, code: int, message: str) -> None:
        self.send({"id": request_id, "error": {"code": code, "message": message}})

    # -- requests

    def handle_line(self, raw: bytes) -> None:
        """Handle one input line."""
        if not raw.strip():
            return
        try:
            message = json.loads(raw)
        except ValueError:
            self._error(None, -32700, "Parse error")
            return
        if not isinstance(message, dict) or not isinstance(message.get("method"), str):
            self._error(
                message.get("id") if isinstance(message, dict) else None, -32600, "Invalid Request"
            )
            return
        method, request_id = message["method"], message.get("id")
        params = message.get("params")
        params = params if isinstance(params, dict) else {}
        has_id = "id" in message
        if method == "initialize":
            self.send({"id": request_id, "result": self._initialize()})
        elif method == "ping":
            self.send({"id": request_id, "result": {}})
        elif method == "tools/list":
            self.send({"id": request_id, "result": {"tools": self._tool_list()}})
        elif method == "tools/call":
            self._enqueue(request_id, params)
        elif method == "notifications/cancelled":
            self._cancelled.add(params.get("requestId"))
        elif has_id:
            self._error(request_id, -32601, f"Method not found: {method[:80]}")

    def _initialize(self) -> dict:
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": self.server_name, "version": self.version},
            "instructions": self.instructions,
        }

    def _tool_list(self) -> list[dict]:
        return [
            {"name": t.name, "description": t.description, "inputSchema": t.schema}
            for t in self.tools.values()
        ]

    def _enqueue(self, request_id: Any, params: dict) -> None:
        name = params.get("name")
        if not isinstance(name, str) or name not in self.tools:
            self._error(request_id, -32602, f"Unknown tool: {str(name)[:80]}")
            return
        arguments = params.get("arguments")
        meta = params.get("_meta")
        token = meta.get("progressToken") if isinstance(meta, dict) else None
        with self._pending_lock:
            self._pending += 1
            self._idle.clear()
        self._jobs.put((request_id, name, {} if arguments is None else arguments, token))

    # -- the worker

    def _work(self) -> None:
        while True:
            request_id, name, arguments, token = self._jobs.get()
            ticker_stop = threading.Event()
            if token is not None:
                threading.Thread(target=self._tick, args=(token, ticker_stop), daemon=True).start()
            try:
                result, png = self.call(name, arguments)
                response = build_result(result, png)
            except BaseException as error:  # noqa: BLE001 - the loop must survive anything
                response = build_result(
                    {"ok": False, "error": f"{type(error).__name__}", "code": "internal"}, None
                )
            finally:
                ticker_stop.set()
            if request_id in self._cancelled:
                self._cancelled.discard(request_id)
            else:
                self.send({"id": request_id, "result": response})
            with self._pending_lock:
                self._pending -= 1
                if self._pending == 0:
                    self._idle.set()

    def _tick(self, token: Any, done: threading.Event) -> None:
        count = 0
        while not done.wait(self.progress_interval):
            count += 1
            self.send(
                {
                    "method": "notifications/progress",
                    "params": {"progressToken": token, "progress": count, "message": "running"},
                }
            )

    # -- the loop

    def serve(self) -> int:
        """Read until stdin closes or a signal arrives; then stop within a few seconds."""
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: self.stop.set())
        self._worker.start()
        buffer = b""
        while not self.stop.is_set():
            try:
                ready, _, _ = select.select([self.in_fd], [], [], 0.2)
            except (OSError, ValueError, InterruptedError):
                continue
            if not ready:
                continue
            chunk = os.read(self.in_fd, 65536)
            if not chunk:
                break
            buffer += chunk
            if len(buffer) > MAX_LINE and b"\n" not in buffer:
                self._error(None, -32600, "Request too large")
                buffer = b""
            while b"\n" in buffer:
                line, _, buffer = buffer.partition(b"\n")
                self.handle_line(line)
        self._shutdown()
        return 0

    def _shutdown(self) -> None:
        if self._idle.wait(STOP_WAIT):
            return
        # A call is still running: raise SystemExit inside it so its `with attach()` unwinds.
        ident = self._worker.ident
        if ident is not None:
            ctypes.pythonapi.PyThreadState_SetAsyncExc(
                ctypes.c_ulong(ident), ctypes.py_object(SystemExit)
            )
        self._idle.wait(1.0)


def serve(
    tools: dict[str, Any],
    call: ToolCall,
    version: str = "0",
    progress_interval: float | None = None,
    instructions: str = INSTRUCTIONS,
) -> int:
    """Serve `tools` over stdio until the client goes away; return the exit code."""
    out = claim_stdout()
    interval = progress_interval
    if interval is None:
        interval = float(os.environ.get("ART98_PROGRESS_INTERVAL", PROGRESS_INTERVAL))
    server = Server(
        tools, call, out, version=version, progress_interval=interval, instructions=instructions
    )
    code = server.serve()
    print("art98 server stopped", file=sys.stderr)
    return code
