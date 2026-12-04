"""art98_contact_sheet: a grid of evenly spaced frames, in memory, with no file left behind."""

from __future__ import annotations

import shutil
import struct
import subprocess

import pytest

from art98_crew import paths, tools

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


needs_ffmpeg = pytest.mark.skipif(not HAVE_FFMPEG, reason="ffmpeg is not installed")


SHA = "0123456789ab"


def call(args):
    return tools.call("art98_contact_sheet", args, tools.ToolContext(cwd="."))


def make_clip(name="clip.mp4", size="320x240", seconds=3):
    folder = paths.recordings_dir() / SHA
    folder.mkdir(parents=True, exist_ok=True)
    argv = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    argv += [f"testsrc=size={size}:rate=10:duration={seconds}", "-pix_fmt", "yuv420p"]
    subprocess.run([*argv, str(folder / name)], check=True, timeout=60)
    return f"{SHA}/{name}"


def png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def everything_under(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))


@needs_ffmpeg
def test_a_clip_gives_a_png_of_the_expected_size_and_the_frame_times():
    ref = make_clip()
    result, png = call({"recording": ref, "count": 6})
    assert result["ok"] is True and result["recording"] == ref
    assert result["columns"] == 4 and result["rows"] == 2
    assert png_size(png) == (4 * 320, 2 * 240) == tuple(result["size"])
    times = [f["time_s"] for f in result["frames"]]
    assert len(times) == 6 and times == sorted(times) and 0 <= times[0] < times[-1] <= 3.0
    assert times[0] == pytest.approx(0.25, abs=0.1) and times[-1] == pytest.approx(2.75, abs=0.1)


@needs_ffmpeg
def test_a_wide_clip_is_scaled_so_the_sheet_is_at_most_1600_pixels_wide():
    ref = make_clip("wide.mp4", "800x600")
    result, png = call({"recording": ref, "count": 12})
    width, height = png_size(png)
    assert width == 1600 and height == 3 * 300 and tuple(result["size"]) == (width, height)
    two, png2 = call({"recording": ref, "count": 2})
    assert png_size(png2) == (1600, 600) and two["columns"] == 2


@needs_ffmpeg
def test_the_default_is_eight_frames_and_a_gif_works():
    ref = make_clip("g.gif", "100x80", 2)
    result, png = call({"recording": ref})
    assert len(result["frames"]) == 8 and png_size(png) == (400, 160)


@needs_ffmpeg
def test_nothing_is_left_behind():
    ref = make_clip()
    before = everything_under(paths.data_dir())
    call({"recording": ref, "count": 4})
    assert everything_under(paths.data_dir()) == before


@needs_ffmpeg
@pytest.mark.parametrize("count", [0, 1, 13])
def test_a_count_below_two_or_above_twelve_is_refused(count):
    ref = make_clip()
    result, png = call({"recording": ref, "count": count})
    assert result["ok"] is False and result["code"] == "bad_arguments" and png is None


def test_a_missing_file_is_not_found():
    result, png = call({"recording": f"{SHA}/missing.mp4"})
    assert result["code"] == "not_found" and png is None


@pytest.mark.parametrize("ref", ["/etc/passwd", "clip.mp4"])
def test_a_path_as_the_ref_is_refused(ref):
    result, _ = call({"recording": ref})
    assert result["ok"] is False and result["code"] == "bad_arguments"


def test_without_ffmpeg_the_answer_is_no_ffmpeg(monkeypatch):
    folder = paths.recordings_dir() / SHA
    folder.mkdir(parents=True)
    (folder / "x.mp4").write_bytes(b"x")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    result, png = call({"recording": f"{SHA}/x.mp4"})
    assert result["code"] == "no_ffmpeg" and png is None and "Install ffmpeg" in result["error"]


@needs_ffmpeg
def test_a_file_that_is_not_a_video_is_ffmpeg_failed():
    folder = paths.recordings_dir() / SHA
    folder.mkdir(parents=True)
    (folder / "bad.mp4").write_bytes(b"not a video" * 30)
    result, png = call({"recording": f"{SHA}/bad.mp4"})
    assert result["code"] == "ffmpeg_failed" and png is None
