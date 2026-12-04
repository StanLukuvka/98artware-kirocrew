"""One PNG with evenly spaced frames of a recording, made in memory with ffprobe and ffmpeg."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from .errors import ToolError

TIMEOUT_S = 30
MIN_FRAMES, MAX_FRAMES = 2, 12
MAX_WIDTH = 1600
MAX_COLUMNS = 4
HINT = "Install ffmpeg (for example `sudo apt install ffmpeg`) and try again."


def _need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise ToolError(f"{tool} is not installed. {HINT}", "no_ffmpeg")
    return path


def _run(argv: list[str]) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(argv, capture_output=True, timeout=TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired:
        raise ToolError(f"ffmpeg took longer than {TIMEOUT_S} s.", "ffmpeg_failed") from None


def probe(path: Path) -> dict:
    """Return width, height, frame count and frame rate of a recording's first video stream."""
    done = _run(
        [
            _need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets",
            "-show_entries", "stream=width,height,nb_read_packets,r_frame_rate",
            "-of", "json", str(path),
        ]
    )  # fmt: skip
    if done.returncode != 0:
        raise ToolError(f"cannot read {path.name} as a video.", "ffmpeg_failed")
    streams = json.loads(done.stdout or b"{}").get("streams") or []
    if not streams:
        raise ToolError(f"{path.name} has no video stream.", "ffmpeg_failed")
    stream = streams[0]
    num, _, den = (stream.get("r_frame_rate") or "10/1").partition("/")
    rate = float(num) / float(den or 1) if float(den or 1) else 10.0
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "frames": int(stream.get("nb_read_packets") or 0),
        "rate": rate or 10.0,
    }


def layout(count: int, width: int, height: int) -> tuple[int, int, int, int]:
    """Return (columns, rows, frame width, frame height) for a sheet at most 1600 pixels wide."""
    columns = min(count, MAX_COLUMNS)
    rows = math.ceil(count / columns)
    frame_w = max(1, min(width, MAX_WIDTH // columns))
    frame_h = max(1, round(frame_w * height / width))
    return columns, rows, frame_w, frame_h


def make(path: Path, count: int) -> tuple[bytes, dict]:
    """Return (PNG bytes, info) for `count` evenly spaced frames of the video at `path`."""
    if (
        isinstance(count, bool)
        or not isinstance(count, int)
        or not MIN_FRAMES <= count <= MAX_FRAMES
    ):
        raise ToolError(
            f"count is a whole number from {MIN_FRAMES} to {MAX_FRAMES}.", "bad_arguments"
        )
    info = probe(path)
    if info["frames"] < MIN_FRAMES:
        raise ToolError(f"{path.name} has fewer than {MIN_FRAMES} frames.", "bad_arguments")
    count = min(count, info["frames"])
    picks = [int(info["frames"] * (2 * i + 1) / (2 * count)) for i in range(count)]
    columns, rows, frame_w, frame_h = layout(count, info["width"], info["height"])
    select = "+".join(f"eq(n,{n})" for n in picks)
    graph = (
        f"select='{select}',scale={frame_w}:{frame_h}:flags=neighbor,"
        f"tile={columns}x{rows}:padding=0:margin=0"
    )
    argv = [_need("ffmpeg"), "-v", "error", "-i", str(path), "-vf", graph]
    argv += ["-fps_mode", "passthrough", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png"]
    done = _run([*argv, "pipe:1"])
    if done.returncode != 0 or not done.stdout.startswith(b"\x89PNG"):
        raise ToolError("ffmpeg could not make the contact sheet.", "ffmpeg_failed")
    frames = [{"frame": n, "time_s": round(n / info["rate"], 2)} for n in picks]
    return done.stdout, {
        "frames": frames,
        "columns": columns,
        "rows": rows,
        "size": [columns * frame_w, rows * frame_h],
    }
