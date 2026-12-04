"""A view-only VNC reader: watches the guest screen and keeps the latest frame as a PNG."""

from __future__ import annotations

import contextlib
import ipaddress
import socket
import struct
import threading
import time
import zlib

from .errors import ToolError

IDLE_S = 30.0  # stop after this long without a request for a frame
RETRY_S = 5.0  # wait this long after a failed connect before trying again
MAX_FPS = 15  # how often to ask the server for an update
CONNECT_TIMEOUT = 3.0
READ_TIMEOUT = 1.0  # a read that waits longer between messages lets the loop check for idleness
MID_MESSAGE_TIMEOUTS = 10  # reads that may time out in a row inside one message
MAX_SIDE = 2048  # the screen is capped at 2048x2048
MAX_SKIP = 1 << 20  # the longest server message that is read and dropped
ENC_RAW, ENC_DESKTOP_SIZE = 0, -223


class VNCError(RuntimeError):
    """The server did something this reader does not accept."""


def _clock() -> float:
    return time.monotonic()


def parse_address(address: str) -> tuple[str, int]:
    """Return (host, port) for a loopback `host:port`, else refuse with `bad_arguments`."""
    host, _, port = str(address).strip().rpartition(":")
    host = host.strip("[]") or "127.0.0.1"
    try:
        number = int(port)
        loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback, number = False, 0
    if not loopback or not 1 <= number <= 65535:
        raise ToolError("The VNC address must be a loopback host:port.", "bad_arguments")
    return host, number


def png_bytes(width: int, height: int, rgb: bytes) -> bytes:
    """Encode 8-bit RGB rows as a PNG."""
    stride = width * 3
    raw = b"".join(b"\x00" + rgb[y * stride : (y + 1) * stride] for y in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 1))
        + chunk(b"IEND", b"")
    )


class Watcher:
    """Connects to a VNC server on loopback and keeps the latest screen, asking for updates only.

    It sends the handshake, one `SetPixelFormat`, one `SetEncodings` and
    `FramebufferUpdateRequest` messages. It never sends a key or a pointer event.
    """

    def __init__(self, address: str) -> None:
        self.address = parse_address(address)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._sock: socket.socket | None = None
        self._stop = False
        self._wanted = 0.0
        self._failed_at = float("-inf")
        self.error: str | None = None
        self.width = self.height = 0
        self.version = 0
        self._have = False  # True once a connection has received a first update
        self._fb = bytearray()
        self._png: tuple[int, bytes] | None = None

    # -- public

    @property
    def running(self) -> bool:
        """Return True while the reader thread is alive."""
        return bool(self._thread and self._thread.is_alive())

    def frame(self, since: int | None = None) -> tuple[int, bytes | None] | None:
        """Return (version, PNG) of the screen; the PNG is None when `since` is current.

        Returns None when there is no frame (not connected yet, or the connection failed).
        """
        self._wanted = _clock()
        self._ensure_running()
        with self._lock:
            if not self._have:
                return None
            version = self.version
            if since is not None and since == version:
                return version, None
            if self._png and self._png[0] == version:
                return self._png
            width, height, pixels = self.width, self.height, bytes(self._fb)
        png = png_bytes(width, height, pixels)
        with self._lock:
            self._png = (version, png)
        return version, png

    def close(self) -> None:
        """Stop the thread, close the socket and wait for the thread to end."""
        self._stop = True
        sock = self._sock
        if sock is not None:
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(OSError):
                sock.close()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3)

    # -- the thread

    def _ensure_running(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            if _clock() - self._failed_at < RETRY_S:
                return
            self._stop = False
            self._thread = threading.Thread(target=self._run, name="art98-vnc", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        try:
            with socket.create_connection(self.address, timeout=CONNECT_TIMEOUT) as sock:
                self._sock = sock
                sock.settimeout(READ_TIMEOUT)
                self._handshake(sock)
                self.error = None
                self._loop(sock)
        except (OSError, VNCError, struct.error) as error:
            if not self._stop:
                self.error = str(error) or type(error).__name__
                self._failed_at = _clock()
        finally:
            self._sock = None
            with self._lock:
                self._have = False
                self._png = None

    def _recv(self, sock: socket.socket, count: int, *, boundary: bool = False) -> bytes:
        buffer = bytearray()
        misses = 0
        while len(buffer) < count:
            if self._stop:
                raise VNCError("stopped")
            try:
                chunk = sock.recv(count - len(buffer))
            except TimeoutError:
                if boundary and not buffer:
                    raise
                misses += 1
                if misses > MID_MESSAGE_TIMEOUTS:
                    raise VNCError("the VNC server stopped in the middle of a message") from None
                continue
            if not chunk:
                raise VNCError("the VNC server closed the connection")
            buffer += chunk
        return bytes(buffer)

    def _skip(self, sock: socket.socket, count: int) -> None:
        if count > MAX_SKIP:
            raise VNCError(f"a server message of {count} bytes is too long")
        self._recv(sock, count)

    def _handshake(self, sock: socket.socket) -> None:
        if not self._recv(sock, 12).startswith(b"RFB 003."):
            raise VNCError("not a VNC server")
        sock.sendall(b"RFB 003.008\n")
        count = self._recv(sock, 1)[0]
        if count == 0:
            (size,) = struct.unpack(">I", self._recv(sock, 4))
            if size > 1024:
                raise VNCError("the VNC server refused the connection")
            raise VNCError(self._recv(sock, size).decode(errors="replace"))
        if 1 not in self._recv(sock, count):
            raise VNCError("the VNC server wants a password; only the None type is accepted")
        sock.sendall(b"\x01")  # security type None
        if struct.unpack(">I", self._recv(sock, 4))[0] != 0:
            raise VNCError("the VNC server refused the connection")
        sock.sendall(b"\x01")  # ClientInit: shared, so other viewers stay connected
        width, height = struct.unpack(">HH", self._recv(sock, 4))
        self._recv(sock, 16)  # the server's pixel format; ours replaces it
        (name_length,) = struct.unpack(">I", self._recv(sock, 4))
        self._skip(sock, name_length)
        self._resize(width, height)
        # 32 bits, little-endian, true colour, red at bit 16: bytes arrive as B, G, R, X.
        sock.sendall(struct.pack(">BxxxBBBBHHHBBBxxx", 0, 32, 24, 0, 1, 255, 255, 255, 16, 8, 0))
        sock.sendall(struct.pack(">BxH", 2, 2) + struct.pack(">ii", ENC_RAW, ENC_DESKTOP_SIZE))
        sock.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, width, height))

    def _loop(self, sock: socket.socket) -> None:
        while not self._stop and _clock() - self._wanted < IDLE_S:
            try:
                kind = self._recv(sock, 1, boundary=True)[0]
            except TimeoutError:
                continue
            if kind == 0:  # FramebufferUpdate
                _, rects = struct.unpack(">BH", self._recv(sock, 3))
                for _ in range(rects):
                    x, y, w, h, encoding = struct.unpack(">HHHHi", self._recv(sock, 12))
                    if encoding == ENC_RAW:
                        if x + w > self.width or y + h > self.height:
                            raise VNCError("an update rectangle lies outside the screen")
                        self._blit(x, y, w, h, self._recv(sock, w * h * 4))
                    elif encoding == ENC_DESKTOP_SIZE:
                        self._resize(w, h)
                    else:
                        raise VNCError(f"unexpected encoding {encoding}")
                self._have = True  # the first update has filled the screen
                time.sleep(1 / MAX_FPS)
                request = struct.pack(">BBHHHH", 3, 1, 0, 0, self.width, self.height)
                sock.sendall(request)
            elif kind == 1:  # SetColourMapEntries
                _, _, count = struct.unpack(">BHH", self._recv(sock, 5))
                self._skip(sock, count * 6)
            elif kind == 2:  # Bell
                pass
            elif kind == 3:  # ServerCutText
                self._recv(sock, 3)
                (count,) = struct.unpack(">I", self._recv(sock, 4))
                self._skip(sock, count)
            else:
                raise VNCError(f"unexpected server message {kind}")

    def _resize(self, width: int, height: int) -> None:
        if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
            raise VNCError(f"implausible screen size {width}x{height}")
        with self._lock:
            self.width, self.height = width, height
            self._fb = bytearray(width * height * 3)
            self.version += 1

    def _blit(self, x: int, y: int, w: int, h: int, bgrx: bytes) -> None:
        row = bytearray(w * 3)
        with self._lock:
            stride = self.width * 3
            for r in range(h):
                if y + r >= self.height:
                    break
                src = bgrx[r * w * 4 : (r + 1) * w * 4]
                row[0::3], row[1::3], row[2::3] = src[2::4], src[1::4], src[0::4]
                at = (y + r) * stride + x * 3
                self._fb[at : at + w * 3] = row
            self.version += 1
