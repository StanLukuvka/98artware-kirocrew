"""Join videos end to end with ffmpeg into one silent .mp4 or .gif (no import from the app)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

TIMEOUT_S = 900
MAX_FADE_S = 3.0
MIN_SIDE, MAX_W, MAX_H = 16, 3840, 2160
HINT = "Install ffmpeg (for example `sudo apt install ffmpeg`) and try again."


class CombineError(Exception):
    """A refusal or failure with a stable code such as `no_ffmpeg` or `exists`."""

    def __init__(self, message: str, code: str = "bad_arguments") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise CombineError(f"{tool} is not installed. {HINT}", "no_ffmpeg")
    return path


def probe(path: Path) -> dict:
    """Return width, height and duration (seconds) of a video's first video stream."""
    try:
        out = subprocess.run(
            [
                _need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets",
                "-show_entries",
                "stream=width,height,duration,nb_read_packets,r_frame_rate:format=duration",
                "-of", "json", str(path),
            ],
            capture_output=True, text=True, timeout=60, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        raise CombineError(f"ffprobe took too long on {path.name}", "ffmpeg_failed") from None
    if out.returncode != 0:
        reason = out.stderr.strip().splitlines()[-1:] or ["not a video"]
        raise CombineError(f"cannot read {path.name}: {reason[0][:200]}", "ffmpeg_failed")
    data = json.loads(out.stdout or "{}")
    if not data.get("streams"):
        raise CombineError(f"{path.name} has no video stream", "ffmpeg_failed")
    stream = data["streams"][0]
    duration = stream.get("duration") or data.get("format", {}).get("duration")
    if duration in (None, "N/A"):  # some GIFs: frames over frame rate
        num, _, den = (stream.get("r_frame_rate") or "10/1").partition("/")
        duration = int(stream.get("nb_read_packets") or 0) / (float(num) / float(den or 1))
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "duration": float(duration),
    }


def _even(n: int) -> int:
    return n + (n % 2)


def parse_size(text: object) -> tuple[int, int]:
    """Return (width, height) from `WxH`, between 16x16 and 3840x2160."""
    try:
        width, height = (int(v) for v in str(text).lower().split("x"))
    except ValueError:
        raise CombineError("size looks like 1280x720.") from None
    if not (MIN_SIDE <= width <= MAX_W and MIN_SIDE <= height <= MAX_H):
        raise CombineError(f"size is between {MIN_SIDE}x{MIN_SIDE} and {MAX_W}x{MAX_H}.")
    return width, height


def build_command(
    inputs: list[Path], tmp: Path, w: int, h: int, fps: int, fade: float, durations: list[float]
) -> tuple[list[str], float]:
    """Return the ffmpeg argument list that writes `tmp`, and the expected total duration."""
    chains = [
        f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=neighbor,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps},format=yuv420p,"
        f"settb=AVTB,setpts=PTS-STARTPTS[v{i}]"
        for i in range(len(inputs))
    ]
    if fade:
        last, offset = "v0", 0.0
        for i in range(1, len(inputs)):
            offset += durations[i - 1] - fade
            chains.append(
                f"[{last}][v{i}]xfade=transition=fade:duration={fade}:offset={offset:.3f}[x{i}]"
            )
            last = f"x{i}"
        total = sum(durations) - fade * (len(inputs) - 1)
    else:
        joined = "".join(f"[v{i}]" for i in range(len(inputs)))
        chains.append(f"{joined}concat=n={len(inputs)}:v=1:a=0[x]")
        last, total = "x", sum(durations)
    graph = ";".join(chains)
    if tmp.suffix.lower() == ".gif":
        graph += f";[{last}]split[g1][g2];[g1]palettegen=stats_mode=diff[p];[g2][p]paletteuse[out]"
        codec: list[str] = []
    else:
        graph += f";[{last}]null[out]"
        codec = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart"]
    args = [_need("ffmpeg"), "-y", "-loglevel", "error"]
    for path in inputs:
        args += ["-i", str(path)]
    args += ["-filter_complex", graph, "-map", "[out]", "-an", *codec, str(tmp)]
    return args, total


def combine(
    inputs: list[Path],
    out: Path,
    *,
    size: tuple[int, int] | None = None,
    fps: int = 30,
    fade: float = 0.0,
    overwrite: bool = False,
) -> dict:
    """Join `inputs` in order into `out`; the first clip's size unless `size`; returns a summary."""
    if len(inputs) < 2:
        raise CombineError("Give at least two recordings to join.")
    for path in inputs:
        if not path.is_file():
            raise CombineError(f"No such recording: {path.name}", "not_found")
        if path.resolve() == out.resolve():
            raise CombineError(f"The output {out.name} is also an input.")
    if out.exists() and not overwrite:
        raise CombineError(f"{out.name} exists. Pass overwrite to replace it.", "exists")
    if not isinstance(fade, int | float) or not 0 <= fade <= MAX_FADE_S:
        raise CombineError(f"fade is from 0 to {MAX_FADE_S:g} seconds.")
    info = [probe(p) for p in inputs]
    shortest = min(i["duration"] for i in info)
    if fade and fade >= shortest:
        raise CombineError(f"fade must be shorter than the shortest clip ({shortest:.2f} s).")
    w, h = size or (info[0]["width"], info[0]["height"])
    w, h = _even(int(w)), _even(int(h))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f"{out.stem}.part{out.suffix}")
    args, total = build_command(inputs, tmp, w, h, fps, float(fade), [i["duration"] for i in info])
    try:
        run = subprocess.run(args, capture_output=True, text=True, timeout=TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise CombineError(f"ffmpeg took longer than {TIMEOUT_S} s.", "ffmpeg_failed") from None
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    if run.returncode != 0:
        tmp.unlink(missing_ok=True)
        reason = (run.stderr.strip().splitlines() or ["no output"])[-1]
        raise CombineError(f"ffmpeg failed: {reason[:200]}", "ffmpeg_failed")
    tmp.replace(out)
    return {
        "size": f"{w}x{h}",
        "duration": round(total, 2),
        "bytes": out.stat().st_size,
    }
