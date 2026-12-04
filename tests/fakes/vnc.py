"""A small RFB server for tests: sends a known frame and records every byte the client sends."""

from __future__ import annotations

import socket
import struct
import threading
import time

CLIENT_SIZES = {0: 19, 3: 9, 4: 7, 5: 5}  # bytes after the type byte of each fixed message


def pixel(x: int, y: int) -> tuple[int, int, int]:
    """Return the RGB colour the server paints at (x, y)."""
    return (x * 10) % 256, (y * 20) % 256, ((x + y) * 5) % 256


def expected_rgb(width: int, height: int) -> list[bytes]:
    """Return the rows of RGB bytes the default frame decodes to."""
    return [b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height)]


class FakeRFB:
    """Accepts loopback connections and speaks just enough RFB 3.8 for a view-only client."""

    def __init__(
        self,
        width: int = 16,
        height: int = 8,
        *,
        security: tuple[int, ...] = (1,),
        name_length: int | None = None,
        cut_text: int = 0,
    ) -> None:
        self.width, self.height = width, height
        self.security = security
        self.name_length = name_length
        self.cut_text = cut_text
        self.connections = 0
        self.handshake: list[bytes] = []
        self.messages: list[int] = []  # the type byte of every message after the handshake
        self.pending: list[bytes] = []
        self.closed = threading.Event()
        self._stop = False
        self._listener = socket.socket()
        self._listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(5)
        self._listener.settimeout(0.1)
        self.port = self._listener.getsockname()[1]
        self._threads: list[threading.Thread] = []
        self._accepter = threading.Thread(target=self._accept, daemon=True)
        self._accepter.start()

    @property
    def address(self) -> str:
        return f"127.0.0.1:{self.port}"

    def stop(self) -> None:
        self._stop = True
        self._accepter.join(timeout=3)
        for thread in self._threads:
            thread.join(timeout=3)
        self._listener.close()

    def queue_resize(self, width: int, height: int) -> None:
        """Send a DesktopSize pseudo-rectangle at the next update request."""
        self.pending.append(self._update([(0, 0, width, height, -223, b"")]))

    def queue_paint(self, x: int, y: int, w: int, h: int, rgb: tuple[int, int, int]) -> None:
        """Send a raw rectangle of one colour at the next update request."""
        data = bytes([rgb[2], rgb[1], rgb[0], 0]) * (w * h)
        self.pending.append(self._update([(x, y, w, h, 0, data)]))

    @staticmethod
    def _update(rects: list[tuple[int, int, int, int, int, bytes]]) -> bytes:
        out = struct.pack(">BxH", 0, len(rects))
        for x, y, w, h, encoding, data in rects:
            out += struct.pack(">HHHHi", x, y, w, h, encoding) + data
        return out

    def _frame(self) -> bytes:
        data = b"".join(
            bytes([b, g, r, 0])
            for y in range(self.height)
            for x in range(self.width)
            for r, g, b in [pixel(x, y)]
        )
        return self._update([(0, 0, self.width, self.height, 0, data)])

    def _accept(self) -> None:
        while not self._stop:
            try:
                conn, _ = self._listener.accept()
            except (TimeoutError, OSError):
                continue
            self.connections += 1
            thread = threading.Thread(target=self._serve, args=(conn,), daemon=True)
            self._threads.append(thread)
            thread.start()

    @staticmethod
    def _read(conn: socket.socket, count: int) -> bytes:
        data = b""
        while len(data) < count:
            chunk = conn.recv(count - len(data))
            if not chunk:
                raise ConnectionError("closed")
            data += chunk
        return data

    def _serve(self, conn: socket.socket) -> None:
        try:
            conn.settimeout(0.05)
            conn.sendall(b"RFB 003.008\n")
            conn.settimeout(5)
            self.handshake.append(self._read(conn, 12))
            conn.sendall(bytes([len(self.security), *self.security]))
            chosen = self._read(conn, 1)
            self.handshake.append(chosen)
            if chosen != b"\x01":
                return
            conn.sendall(struct.pack(">I", 0))
            self.handshake.append(self._read(conn, 1))  # ClientInit
            length = len(b"fake") if self.name_length is None else self.name_length
            init = struct.pack(">HH", self.width, self.height) + bytes(16)
            conn.sendall(init + struct.pack(">I", length) + b"fake"[:length])
            if self.cut_text:
                conn.sendall(struct.pack(">B3xI", 3, self.cut_text))
            conn.settimeout(0.05)
            sent_first = waiting = False
            while not self._stop:
                try:
                    kind = conn.recv(1)
                except TimeoutError:
                    if waiting and self.pending:  # an incremental request is held until a change
                        waiting = False
                        conn.sendall(self.pending.pop(0))
                    continue
                if not kind:
                    break
                self.messages.append(kind[0])
                if kind[0] == 2:
                    count = struct.unpack(">xH", self._read(conn, 3))[0]
                    self._read(conn, 4 * count)
                elif kind[0] in CLIENT_SIZES:
                    self._read(conn, CLIENT_SIZES[kind[0]])
                    if kind[0] == 3:
                        if not sent_first:
                            sent_first = True
                            conn.sendall(self._frame())
                        elif self.pending:
                            conn.sendall(self.pending.pop(0))
                        else:
                            waiting = True
                else:
                    break
        except (OSError, ConnectionError, struct.error):
            pass
        finally:
            conn.close()
            self.closed.set()


def wait_for(predicate, seconds: float = 5.0):
    """Poll until `predicate()` is truthy and return it; fail the test after `seconds`."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.02)
    raise AssertionError("timed out waiting")
