"""Draw assets/icon.png (a grey monitor with a teal screen) with zlib and struct only."""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

SIZE = 256
CLEAR = (0, 0, 0, 0)
FACE = (0xC0, 0xC0, 0xC0, 255)
WHITE = (255, 255, 255, 255)
LIGHT = (0xDF, 0xDF, 0xDF, 255)
SHADE = (0x80, 0x80, 0x80, 255)
DARK = (0x0A, 0x0A, 0x0A, 255)
TEAL = (0x00, 0x80, 0x80, 255)
NAVY = (0x00, 0x00, 0x80, 255)


def _fill(px: list[list[tuple]], x0: int, y0: int, x1: int, y1: int, colour: tuple) -> None:
    for y in range(y0, y1):
        row = px[y]
        for x in range(x0, x1):
            row[x] = colour


def _bevel(px, x0, y0, x1, y1, raised: bool, width: int = 3) -> None:
    """Draw a two-tone border: light top and left, dark bottom and right (reversed if sunken)."""
    top_left, bottom_right = (WHITE, DARK) if raised else (DARK, WHITE)
    inner_tl, inner_br = (LIGHT, SHADE) if raised else (SHADE, LIGHT)
    for i in range(width):
        outer = i == 0
        tl = top_left if outer else inner_tl
        br = bottom_right if outer else inner_br
        _fill(px, x0 + i, y0 + i, x1 - i, y0 + i + 1, tl)
        _fill(px, x0 + i, y0 + i, x0 + i + 1, y1 - i, tl)
        _fill(px, x0 + i, y1 - i - 1, x1 - i, y1 - i, br)
        _fill(px, x1 - i - 1, y0 + i, x1 - i, y1 - i, br)


def draw() -> list[list[tuple]]:
    """Return the picture as rows of RGBA tuples."""
    px = [[CLEAR] * SIZE for _ in range(SIZE)]
    # The monitor body.
    _fill(px, 24, 28, 232, 196, FACE)
    _bevel(px, 24, 28, 232, 196, raised=True)
    # The screen, sunken, with a teal desktop.
    _fill(px, 44, 46, 212, 168, TEAL)
    _bevel(px, 40, 42, 216, 172, raised=False, width=4)
    _fill(px, 44, 46, 212, 168, TEAL)
    # A small navy title bar on the screen, with a white button.
    _fill(px, 60, 62, 156, 76, NAVY)
    _fill(px, 144, 65, 153, 73, FACE)
    _bevel(px, 144, 65, 153, 73, raised=True, width=1)
    # A grey window body under the title bar.
    _fill(px, 60, 76, 156, 116, FACE)
    _bevel(px, 60, 62, 156, 116, raised=True, width=2)
    _fill(px, 64, 66, 140, 74, NAVY)
    # The stand and the base.
    _fill(px, 104, 196, 152, 214, FACE)
    _bevel(px, 104, 196, 152, 214, raised=True, width=2)
    _fill(px, 76, 214, 180, 230, FACE)
    _bevel(px, 76, 214, 180, 230, raised=True)
    # The power light.
    _fill(px, 196, 178, 204, 184, (0x00, 0xC0, 0x00, 255))
    return px


def png_bytes(px: list[list[tuple]]) -> bytes:
    """Encode rows of RGBA tuples as a PNG."""
    raw = b"".join(b"\x00" + b"".join(bytes(p) for p in row) for row in px)

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def main(argv: list[str]) -> int:
    """Write the icon to the path given, default assets/icon.png beside this script's repo."""
    default = Path(__file__).resolve().parents[1] / "assets/icon.png"
    out = Path(argv[1]) if len(argv) > 1 else default
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(png_bytes(draw()))
    print(f"wrote {out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
