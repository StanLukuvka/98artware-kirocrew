"""art98_combine: argument checks, the ffmpeg command, and real joins when ffmpeg is installed."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from art98_crew import combine, paths, tools

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


needs_ffmpeg = pytest.mark.skipif(not HAVE_FFMPEG, reason="ffmpeg is not installed")


SHA = "0123456789ab"


def call(args, tc=None):
    return tools.call("art98_combine", args, tc or tools.ToolContext(cwd="."))[0]


def make_clip(name: str, size: str, seconds: float, ext: str = ".mp4", folder: str = SHA) -> str:
    target = paths.recordings_dir() / folder
    target.mkdir(parents=True, exist_ok=True)
    out = target / f"{name}{ext}"
    argv = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    argv += [f"testsrc=size={size}:rate=10:duration={seconds}"]
    argv += ["-pix_fmt", "yuv420p", str(out)] if ext == ".mp4" else [str(out)]
    subprocess.run(argv, check=True, timeout=60)
    return f"{folder}/{out.name}"


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def size_of(path: Path) -> tuple[int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries"]
        + ["stream=width,height", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    stream = json.loads(out)["streams"][0]
    return stream["width"], stream["height"]


@pytest.fixture
def clips():
    """Two real clips of different sizes (skips the test without ffmpeg)."""
    if not HAVE_FFMPEG:
        pytest.skip("ffmpeg is not installed")
    return make_clip("a", "320x240", 1.0), make_clip("b", "160x120", 1.5)


def fake_files(*names: str) -> list[str]:
    folder = paths.recordings_dir() / SHA
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b"x")
    return [f"{SHA}/{n}" for n in names]


def test_one_input_is_refused():
    (ref,) = fake_files("a.mp4")
    result = call({"recordings": [ref], "output": "x.mp4"})
    assert result["ok"] is False and result["code"] == "bad_arguments"
    assert not (paths.recordings_dir() / "combined").exists()


@pytest.mark.parametrize("ref", ["a.mp4", f"{SHA}/../a.mp4"])
def test_a_bad_recording_ref_is_refused(ref):
    (good,) = fake_files("g.mp4")
    result = call({"recordings": [good, ref], "output": "x.mp4"})
    assert result["ok"] is False and result["code"] == "bad_arguments"


def test_a_recording_that_does_not_exist_is_not_found():
    (good,) = fake_files("g.mp4")
    result = call({"recordings": [good, f"{SHA}/missing.mp4"], "output": "x.mp4"})
    assert result["code"] == "not_found"


@pytest.mark.parametrize("output", ["x.avi", "../x.mp4", "x.part.mp4"])
def test_a_bad_output_name_is_refused(output):
    refs = fake_files("a.mp4", "b.mp4")
    assert call({"recordings": refs, "output": output})["code"] == "bad_arguments"


def test_an_output_that_is_also_an_input_is_refused():
    folder = paths.recordings_dir() / "combined"
    folder.mkdir(parents=True)
    (folder / "same.mp4").write_bytes(b"x")
    (other,) = fake_files("o.mp4")
    result = call({"recordings": ["combined/same.mp4", other], "output": "same.mp4"})
    assert result["ok"] is False and result["code"] == "bad_arguments"
    assert (folder / "same.mp4").read_bytes() == b"x"


def test_an_existing_output_needs_overwrite():
    refs = fake_files("a.mp4", "b.mp4")
    folder = paths.recordings_dir() / "combined"
    folder.mkdir(parents=True)
    (folder / "out.mp4").write_bytes(b"old")
    result = call({"recordings": refs, "output": "out.mp4"})
    assert result["code"] == "exists" and (folder / "out.mp4").read_bytes() == b"old"


@pytest.mark.parametrize("size", ["15x16", "3841x100", "big", "0x0"])
def test_a_size_out_of_range_is_refused(size):
    refs = fake_files("a.mp4", "b.mp4")
    result = call({"recordings": refs, "output": "x.mp4", "size": size})
    assert result["ok"] is False and result["code"] == "bad_arguments"


def test_a_fade_over_three_seconds_is_refused_by_the_schema():
    refs = fake_files("a.mp4", "b.mp4")
    result = call({"recordings": refs, "output": "x.mp4", "fade": 3.5})
    assert result["code"] == "bad_arguments"


def test_ffmpeg_missing_is_no_ffmpeg_with_the_hint(monkeypatch):
    refs = fake_files("a.mp4", "b.mp4")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    result = call({"recordings": refs, "output": "x.mp4"})
    assert result["code"] == "no_ffmpeg" and "Install ffmpeg" in result["error"]
    assert not list((paths.recordings_dir() / "combined").glob("*"))


def test_the_ffmpeg_command_for_mp4_and_for_gif(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    inputs = [tmp_path / "a.mp4", tmp_path / "b.gif"]
    for file in inputs:
        file.write_bytes(b"x")
    mp4, total = combine.build_command(inputs, tmp_path / "o.part.mp4", 320, 240, 30, 0.0, [1, 2])
    assert mp4[0] == "/bin/ffmpeg" and total == 3
    graph = mp4[mp4.index("-filter_complex") + 1]
    assert "flags=neighbor" in graph and "pad=320:240" in graph and "concat=n=2:v=1:a=0" in graph
    assert "-an" in mp4 and mp4[-1].endswith("o.part.mp4")
    assert mp4[mp4.index("-c:v") : mp4.index("-c:v") + 2] == ["-c:v", "libx264"]
    assert "+faststart" in mp4 and "18" in mp4
    gif, _ = combine.build_command(inputs, tmp_path / "o.part.gif", 320, 240, 30, 0.0, [1, 2])
    graph = gif[gif.index("-filter_complex") + 1]
    assert "palettegen" in graph and "paletteuse" in graph and "libx264" not in gif
    faded, total = combine.build_command(inputs, tmp_path / "o.part.mp4", 320, 240, 30, 0.5, [1, 2])
    assert (
        "xfade=transition=fade:duration=0.5:offset=0.500"
        in faded[faded.index("-filter_complex") + 1]
    )
    assert total == 2.5


def test_the_timeout_is_900_seconds_and_a_timeout_leaves_no_part_file(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(combine, "probe", lambda p: {"width": 20, "height": 20, "duration": 2.0})
    seen = {}

    def slow(argv, **kw):
        seen.update(kw)
        Path(argv[-1]).write_bytes(b"half")
        raise subprocess.TimeoutExpired(argv, kw["timeout"])

    monkeypatch.setattr(subprocess, "run", slow)
    inputs = [tmp_path / "a.mp4", tmp_path / "b.mp4"]
    for file in inputs:
        file.write_bytes(b"x")
    with pytest.raises(combine.CombineError) as error:
        combine.combine(inputs, tmp_path / "out" / "o.mp4")
    assert seen["timeout"] == 900 and error.value.code == "ffmpeg_failed"
    assert list((tmp_path / "out").glob("*")) == []


@needs_ffmpeg
def test_two_clips_of_different_sizes_join_to_the_first_size_and_the_summed_duration(clips):
    result = call({"recordings": list(clips), "output": "joined.mp4"})
    assert result["ok"] is True and result["recording"] == "combined/joined.mp4"
    out = paths.recordings_dir() / "combined" / "joined.mp4"
    assert result["path"] == str(out) and result["size"] == "320x240"
    assert size_of(out) == (320, 240)
    assert abs(duration(out) - 2.5) <= 0.2 and abs(result["duration"] - 2.5) <= 0.2
    assert result["bytes"] == out.stat().st_size
    assert [p.name for p in out.parent.iterdir()] == ["joined.mp4"]


@needs_ffmpeg
def test_a_fade_shortens_the_result_by_the_fade(clips):
    call({"recordings": list(clips), "output": "plain.mp4"})
    call({"recordings": list(clips), "output": "faded.mp4", "fade": 0.5})
    folder = paths.recordings_dir() / "combined"
    assert abs(duration(folder / "plain.mp4") - duration(folder / "faded.mp4") - 0.5) <= 0.25


@needs_ffmpeg
def test_a_gif_is_produced_and_a_size_is_honoured(clips):
    result = call({"recordings": list(clips), "output": "j.gif", "size": "200x100"})
    out = paths.recordings_dir() / "combined" / "j.gif"
    assert result["ok"] is True and out.read_bytes()[:3] == b"GIF"
    assert size_of(out) == (200, 100)


@needs_ffmpeg
def test_a_gif_input_joins_with_a_video(clips):
    gif = make_clip("c", "100x80", 1.0, ".gif")
    result = call({"recordings": [clips[0], gif], "output": "mix.mp4"})
    assert result["ok"] is True and abs(result["duration"] - 2.0) <= 0.2


@needs_ffmpeg
def test_overwrite_replaces_an_existing_output(clips):
    assert call({"recordings": list(clips), "output": "o.mp4"})["ok"] is True
    assert call({"recordings": list(clips), "output": "o.mp4"})["code"] == "exists"
    assert call({"recordings": list(clips), "output": "o.mp4", "overwrite": True})["ok"] is True


@needs_ffmpeg
def test_a_fade_longer_than_the_shortest_clip_is_refused(clips):
    result = call({"recordings": list(clips), "output": "f.mp4", "fade": 1.5})
    assert result["code"] == "bad_arguments" and "shorter" in result["error"]


@needs_ffmpeg
def test_a_corrupt_input_fails_and_leaves_no_part_file_and_the_inputs_unchanged(clips):
    bad_file = paths.recordings_dir() / SHA / "bad.mp4"
    bad_file.write_bytes(b"this is not a video" * 20)
    before = {p.name: p.read_bytes() for p in (paths.recordings_dir() / SHA).iterdir()}
    result = call({"recordings": [clips[0], f"{SHA}/bad.mp4"], "output": "never.mp4"})
    assert result["ok"] is False and result["code"] == "ffmpeg_failed"
    assert list((paths.recordings_dir() / "combined").glob("*")) == []
    assert {p.name: p.read_bytes() for p in (paths.recordings_dir() / SHA).iterdir()} == before
