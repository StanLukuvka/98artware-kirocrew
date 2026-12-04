"""The render runner against the fake art98 CLI and temporary scenes repositories."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from art98_crew import (
    activity,
    approvals,
    gitcmd,
    history,
    queue,
    remote,
    render,
    repo,
    scenes,
    tools,
)
from art98_crew.config import Config
from art98_crew.errors import ToolError
from tests.fakes.art98_env import TOKEN
from tests.git_env import git, requires_git

REAL_WHICH = shutil.which


@pytest.fixture(autouse=True)
def _python_launcher(monkeypatch):
    """Hide uv, so the fake art98 command runs with python whatever this PC has."""
    monkeypatch.setattr(
        render.shutil,
        "which",
        lambda name, path=None: None if name == "uv" else REAL_WHICH(name, path=path),
    )


pytestmark = requires_git


OK = "# ok\nclass A(Scene):\n    pass\n"


class Env:
    """A fake checkout, a scenes repo and a config that allows rendering."""

    def __init__(self, tmp_path: Path, fake_root: Path, **kw):
        self.tmp = tmp_path
        self.cwd = tmp_path / "work"
        self.cwd.mkdir()
        values = {
            "art98_dir": str(fake_root),
            "allow_render": True,
            "render_approval": "off",
            "vm_token": TOKEN,
            "render_timeout_s": 30,
            **kw,
        }
        self.cfg = Config(**values)
        self.runner = render.SubprocessRunner()

    def save(self, name, text, message=None):
        return scenes.save(self.cwd, self.cfg, name, text, message)

    @property
    def tree(self) -> Path:
        return repo.resolve(self.cwd, self.cfg).worktree

    def request(self, name="a.py", **kw):
        return render.RenderRequest(animation=name, cwd=str(self.cwd), **kw)

    def run(self, name="a.py", **kw):
        return render.run(self.request(name, **kw), self.cfg, self.runner)

    def refuse(self, name="a.py", **kw) -> ToolError:
        with pytest.raises(ToolError) as caught:
            self.run(name, **kw)
        return caught.value


@pytest.fixture
def env(tmp_path, fake_root):
    return Env(tmp_path, fake_root)


class Spy:
    """A runner that counts calls and never starts anything."""

    requires_video = False

    def __init__(self):
        self.calls = 0

    def __call__(self, job, on_start):
        self.calls += 1
        raise AssertionError("the child must not start")


def test_a_closed_render_gate_says_disabled_and_nothing_starts(tmp_path, fake_root):
    env = Env(tmp_path, fake_root, allow_render=False)
    env.save("a.py", OK)
    spy = Spy()
    with pytest.raises(ToolError) as caught:
        render.run(env.request(), env.cfg, spy)
    assert caught.value.code == "disabled" and "Allow renders on this PC" in caught.value.message
    assert spy.calls == 0 and not (tmp_path / "data" / "queue.json").exists()


def test_without_the_owners_approval_the_render_says_not_approved_with_the_digest(
    tmp_path, fake_root
):
    env = Env(tmp_path, fake_root, render_approval="owner")
    env.save("a.py", OK)
    error = env.refuse()
    assert error.code == "not_approved" and len(error.extra["digest"]) == 64
    assert "Artware98 page" in error.message
    assert error.extra["digest"] in error.message  # the owner can match it to the script
    approvals.approve("a.py", error.extra["digest"])
    assert env.run().ok


def test_editing_the_scene_or_an_imported_module_asks_again(tmp_path, fake_root):
    env = Env(tmp_path, fake_root, render_approval="owner")
    env.save("helper.py", "X = 1\n")
    env.save("a.py", "# ok\nimport helper\nclass A(Scene): pass\n")
    approvals.approve("a.py", env.refuse().extra["digest"])
    assert env.run().ok
    env.save("helper.py", "X = 2\n")
    assert env.refuse().code == "not_approved"
    approvals.approve("a.py", env.refuse().extra["digest"])
    env.save("a.py", "# ok\nimport helper\nclass A(Scene): pass\n# edited\n")
    assert env.refuse().code == "not_approved"


def test_approval_off_skips_the_check_and_the_dashboard_source_never_needs_it(tmp_path, fake_root):
    env = Env(tmp_path, fake_root, render_approval="owner")
    env.save("a.py", OK)
    assert env.run(source="dashboard").ok
    env.cfg = Config(**{**env.cfg.__dict__, "render_approval": "off"})
    assert env.run().ok


def test_a_leftover_edit_is_reset_with_one_log_line_and_the_saved_commit_renders(env, capsys):
    saved = env.save("a.py", OK)
    (env.tree / "scenes" / "a.py").write_text("# ok\nx = 2\n")
    (env.tree / "scenes" / "new.py").write_text("y = 1\n")
    capsys.readouterr()
    result = env.run()
    assert result.ok and result.commit == saved["commit"] and result.moved is False
    assert (env.tree / "scenes" / "a.py").read_text() == OK
    assert not (env.tree / "scenes" / "new.py").exists()
    lines = [ln for ln in capsys.readouterr().err.splitlines() if "leftover" in ln]
    assert len(lines) == 1 and "2 files" in lines[0]
    assert queue.prune() == 0 and activity.read() is None


def test_a_render_in_a_take_uses_the_takes_own_checkout_and_leaves_main_alone(env):
    env.save("a.py", OK)
    ctx = repo.resolve(env.cwd, env.cfg)
    repo.start_take(ctx, "t", None)
    taken = scenes.save(env.cwd, env.cfg, "a.py", OK + "# take\n", "take edit", take="t")
    main_head = gitcmd.head(ctx.worktree)
    result = env.run(take="t")
    assert result.ok and result.commit == taken["commit"] and result.branch == "take/t"
    assert gitcmd.head(ctx.worktree) == main_head and gitcmd.branch(ctx.worktree) == "main"
    assert (repo.resolve(env.cwd, env.cfg, take="t").worktree / "scenes" / "a.py").exists()
    assert env.refuse(take="ghost").code == "not_found"


def test_a_missing_scene_and_a_missing_repository_say_not_found(tmp_path, fake_root):
    env = Env(tmp_path, fake_root)
    assert env.refuse().code == "not_found"
    env.save("b.py", OK)
    assert env.refuse("a.py").code == "not_found"


def test_a_clean_scene_renders_into_a_folder_named_by_its_commit_with_a_sidecar(env, data):
    saved = env.save("a.py", OK)
    result = env.run()
    sha12 = saved["commit"][:12]
    assert result.recording == f"{sha12}/a.mp4" and result.gif == f"{sha12}/a.gif"
    assert result.commit == saved["commit"] and result.branch == "main" and not result.replaced
    video = data / "recordings" / sha12 / "a.mp4"
    assert video.read_bytes() == b"fake mp4" and result.path == str(video)
    assert result.bytes == len(b"fake mp4")
    sidecar = json.loads((data / "recordings" / sha12 / "a.mp4.json").read_text())
    assert sidecar["commit"] == git(env.tree, "rev-parse", "HEAD").strip()
    assert sidecar["branch"] == git(env.tree, "rev-parse", "--abbrev-ref", "HEAD").strip()
    assert sidecar["scene_file"] == "a.py" and sidecar["project"].startswith("p-")
    assert set(sidecar) >= {"art98", "app_version", "time", "ms", "section", "scene"}
    assert (data / "recordings" / sha12 / "a.gif.json").is_file()


def test_the_result_carries_the_videos_own_length_apart_from_the_render_time(
    env, data, monkeypatch
):
    probed = []

    def probe(path):
        probed.append(path.name)
        return {"width": 800, "height": 600, "duration": 35.07}

    monkeypatch.setattr(render.combine, "probe", probe)
    saved = env.save("a.py", OK)
    result = env.run()
    assert result.video_seconds == 35.1 and probed[0] == "a.mp4"
    assert result.render_seconds < 35 and result.render_seconds != result.video_seconds
    out = result.as_dict()
    assert out["video_seconds"] == 35.1 and "render_seconds" in out and "seconds" not in out
    sidecar = json.loads((data / "recordings" / saved["commit"][:12] / "a.mp4.json").read_text())
    assert sidecar["video_seconds"] == 35.1
    assert history.recent(1)[0]["video_seconds"] == 35.1


def test_a_video_that_cannot_be_read_has_no_length_rather_than_a_guess(env, monkeypatch):
    def probe(path):
        raise render.combine.CombineError("ffprobe is not installed.", "no_ffmpeg")

    monkeypatch.setattr(render.combine, "probe", probe)
    env.save("a.py", OK)
    out = env.run().as_dict()
    assert "video_seconds" in out and out["video_seconds"] is None


@pytest.mark.skipif(not shutil.which("ffprobe") or not shutil.which("ffmpeg"), reason="ffmpeg")
def test_video_seconds_reads_the_length_of_a_real_clip(tmp_path):
    clip = tmp_path / "clip.mp4"
    argv = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    argv += ["testsrc=size=160x120:rate=10:duration=2.5", "-pix_fmt", "yuv420p", str(clip)]
    subprocess.run(argv, check=True, timeout=60)
    assert render.video_seconds(None, tmp_path / "missing.mp4", clip) == 2.5


def test_the_same_commit_renders_again_and_says_replaced(env, data):
    env.save("a.py", OK)
    first = env.run()
    second = env.run()
    assert second.replaced and second.recording == first.recording
    assert len(list((data / "recordings").iterdir())) == 1


def test_a_new_commit_renders_into_a_new_folder_and_the_old_files_stay(env, data):
    first_commit = env.save("a.py", OK)["commit"]
    env.run()
    second_commit = env.save("a.py", OK + "# more\n")["commit"]
    again = env.run()
    assert again.recording.startswith(second_commit[:12]) and not again.replaced
    assert (data / "recordings" / first_commit[:12] / "a.mp4").is_file()
    assert (data / "recordings" / second_commit[:12] / "a.mp4").is_file()


def test_the_scene_class_and_section_are_part_of_the_file_name(env):
    env.save("a.py", "# sections\nclass A(Scene):\n    pass\n")
    full = env.run(scene="A")
    assert full.recording.endswith("/a_A.mp4")
    section = env.run(scene="A", section="intro")
    assert section.recording.endswith("/a_A_intro.mp4")


def test_the_history_line_has_the_commit_branch_scene_and_both_refs(env):
    saved = env.save("a.py", OK)
    result = env.run(scene="A")
    (row,) = history.recent(5)
    assert row["commit"] == saved["commit"] and row["branch"] == "main"
    assert row["scene_file"] == "a.py" and row["scene"] == "A" and row["section"] is None
    assert row["recording"] == result.recording and row["gif"] == result.gif
    assert row["ok"] is True and row["source"] == "tool" and row["moved"] is False
    assert row["project"].startswith("p-") and row["ms"] >= 0 and row["art98"]["version"] == "9.9.9"
    assert history.by_commit(row["project"], [saved["commit"][:12]])[saved["commit"][:12]]


def test_a_child_that_commits_sets_moved_and_leaves_the_captures_alone(env, data):
    env.save("a.py", "# commit\nclass A(Scene):\n    pass\n")
    result = env.run()
    assert result.moved is True
    assert history.recent(1)[0]["moved"] is True
    assert not (data / "captures.json").exists()


def test_a_render_on_the_wrong_branch_does_nothing(env):
    env.save("a.py", OK)
    error = env.refuse(branch="take/x")
    assert error.code == "wrong_branch" and error.extra["current"] == "main"
    assert history.recent(5) == []


def test_build_makes_the_python_command_with_the_gif_options(env, fake_root, tmp_path, monkeypatch):
    no_uv = tmp_path / "no-uv"
    no_uv.mkdir()
    monkeypatch.setenv("PATH", str(no_uv))
    env.cfg = Config(**{**env.cfg.__dict__, "gif_quality": "small"})
    req = env.request(scene="A", section="intro")
    scene = Path("/x/scenes/a.py")
    argv, child_env, cwd = render.build(env.cfg, scene, req, Path("/o/a.mp4"), Path("/o/a.gif"))
    assert argv[:5] == [sys.executable, "-m", "art98.cli", "render", str(scene)]
    assert argv[5:] == [
        "A", "-o", "/o/a.mp4", "--gif", "/o/a.gif", "--gif-fps", "8", "--gif-scale", "0.4",
        "--gif-colors", "64", "--wait", "60", "--section", "intro",
    ]  # fmt: skip
    assert cwd == str(fake_root)
    assert child_env["PYTHONPATH"] == str(fake_root / "core")
    assert child_env["ART98_TOKEN"] == TOKEN and child_env["PYTHONDONTWRITEBYTECODE"] == "1"


def test_build_uses_client_dir_as_the_working_folder_when_it_is_set(env, tmp_path):
    client = tmp_path / "client"
    client.mkdir()
    env.cfg = Config(**{**env.cfg.__dict__, "client_dir": str(client)})
    _, _, cwd = render.build(env.cfg, Path("/s.py"), env.request(), Path("/a.mp4"), Path("/a.gif"))
    assert cwd == str(client)


def test_build_makes_the_uv_command_when_uv_is_on_the_path(env, fake_root, tmp_path, monkeypatch):
    monkeypatch.setattr(render.shutil, "which", REAL_WHICH)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text("#!/bin/sh\n")
    (bin_dir / "uv").chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    argv, child_env, _ = render.build(
        env.cfg, Path("/s.py"), env.request(), Path("/a.mp4"), Path("/a.gif")
    )
    assert argv[:9] == [str(bin_dir / "uv"), "run", "--project", str(fake_root), "--no-dev",
                        "--frozen", "art98", "render", "/s.py"]  # fmt: skip
    assert "--gif" in argv and child_env["PATH"] == str(bin_dir)


def test_without_uv_on_the_path_the_python_launcher_is_used(env, tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    argv, _, _ = render.build(env.cfg, Path("/s.py"), env.request(), Path("/a.mp4"), Path("/a.gif"))
    assert argv[:4] == [sys.executable, "-m", "art98.cli", "render"]


@pytest.mark.parametrize(
    ("stdout", "stderr", "code", "message"),
    [
        ("", "error: boom (x.py:3)\n", "render_failed", "boom (x.py:3)"),
        ("", "warning\nerror: first\nerror: the VM is busy: another render holds it\n", "busy",
         "the VM is busy: another render holds it"),
        ("error: the VM is not running (nothing answers)\n", "", "not_running",
         "the VM is not running (nothing answers)"),
        ("", "Traceback...\nValueError: odd\n", "render_failed", "ValueError: odd"),
        ("", "", "render_failed", "the render failed without a message"),
    ],
)  # fmt: skip
def test_a_failure_line_is_parsed_into_a_code_and_a_message(stdout, stderr, code, message):
    assert render.parse_failure(stdout, stderr) == (code, message)


@pytest.mark.parametrize(
    ("mode", "code"),
    [("fail", "render_failed"), ("busy", "busy"), ("notrunning", "not_running"),
     ("stale", "stale_capture"), ("nofile", "render_failed")],
)  # fmt: skip
def test_a_failing_child_gives_the_matching_code_and_a_history_line(env, mode, code):
    env.save("a.py", f"# {mode}\nclass A(Scene): pass\n")
    error = env.refuse()
    assert error.code == code
    assert queue.prune() == 0 and activity.read() is None
    row = history.recent(1)[0]
    assert row["ok"] is False and row["code"] == code and row["recording"] is None


def test_the_failure_message_of_a_child_ends_with_the_file_and_line(env):
    env.save("a.py", "# fail\nclass A(Scene): pass\n")
    assert "x.py:3, in construct" in env.refuse().message


def test_a_full_render_records_a_capture_and_a_section_render_then_passes(env, data):
    env.save("a.py", "# sections\nclass A(Scene):\n    def construct(self): pass\n")
    assert env.refuse(section="s").code == "no_capture"
    env.run()
    assert (data / "captures.json").is_file()
    assert env.run(section="s").recording.endswith("a_s.mp4")


def test_a_changed_helper_or_class_attribute_makes_the_section_stale_and_the_child_never_starts(
    env,
):
    env.save("helper.py", "X = 1\n")
    scene = (
        "# sections\nimport helper\nclass A(Scene):\n    desktop = 'blank'\n"
        "    def construct(self): pass\n"
    )
    env.save("a.py", scene)
    env.run()
    env.save("helper.py", "X = 2\n")
    spy = Spy()
    with pytest.raises(ToolError) as caught:
        render.run(env.request(section="s"), env.cfg, spy)
    assert caught.value.code == "stale_capture" and spy.calls == 0
    env.run()
    assert env.run(section="s").ok
    env.save("a.py", scene.replace("'blank'", "'stock'"))
    with pytest.raises(ToolError) as caught:
        render.run(env.request(section="s"), env.cfg, spy)
    assert caught.value.code == "stale_capture" and spy.calls == 0


def test_a_changed_section_method_only_lets_the_child_run(env):
    scene = "# sections\nclass A(Scene):\n    def construct(self): pass\n    def a(self): pass\n"
    env.save("a.py", scene)
    env.run()
    env.save("a.py", scene.replace("def a(self): pass", "def a(self): self.pause(1)"))
    assert env.run(section="s").ok


def test_art98s_own_missing_capture_is_mapped_to_no_capture(env):
    env.save("a.py", "# sections\nclass A(Scene):\n    def construct(self): pass\n")
    env.run()
    for folder in (env.tree / "scenes").glob("*.sections"):
        for item in folder.iterdir():
            item.unlink()
        folder.rmdir()
    assert env.refuse(section="s").code == "no_capture"


def test_a_sleeping_render_is_killed_with_its_whole_process_group_at_the_timeout(
    tmp_path, fake_root, data
):
    env = Env(tmp_path, fake_root, render_timeout_s=1)
    env.save("a.py", "# sleep\nclass A(Scene): pass\n")
    started = time.monotonic()
    error = env.refuse()
    assert error.code == "timeout" and time.monotonic() - started < 15
    (pids,) = data.glob("recordings/*/a.mp4.pids")
    child, grandchild = (int(p) for p in pids.read_text().split())
    time.sleep(0.3)
    for pid in (child, grandchild):
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)
    assert queue.prune() == 0 and activity.read() is None
    assert history.recent(1)[0]["code"] == "timeout"


def test_the_child_environment_has_no_canary_and_has_the_token(env, data, monkeypatch):
    monkeypatch.setenv("CANARY_VARIABLE", "leak")
    env.save("a.py", "# env\nclass A(Scene): pass\n")
    result = env.run()
    seen = json.loads(Path(result.path + ".env").read_text())
    assert "CANARY_VARIABLE" not in seen["env"] and seen["env"]["ART98_TOKEN"] == TOKEN
    assert seen["env"]["PYTHONDONTWRITEBYTECODE"] == "1"
    assert seen["env"]["PYTHONPATH"].endswith("core") and seen["cwd"] == str(
        Path(env.cfg.art98_dir).resolve()
    )
    allowed = {"PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "XDG_RUNTIME_DIR", "PYTHONPATH",
               "PYTHONDONTWRITEBYTECODE", "ART98_TOKEN", "LC_CTYPE"}  # fmt: skip
    assert set(seen["env"]) <= allowed


def test_no_video_gif_or_capture_folder_is_ever_added_to_the_repository(env):
    env.save("a.py", "# sections\nclass A(Scene): pass\n")
    env.run()
    env.run(section="s")
    status = git(env.tree, "status", "--porcelain", "--ignored")
    assert git(env.tree, "status", "--porcelain") == ""
    assert "a.sections/" in status or "a.A.sections/" in status or ".sections/" in status
    tracked = git(env.tree, "ls-files").split()
    assert not [t for t in tracked if t.endswith((".mp4", ".gif")) or ".sections" in t]
    assert not list(env.tree.rglob("*.mp4")) and not list(env.tree.rglob("*.gif"))


def test_activity_is_set_during_the_render_and_gone_after_even_after_a_failure(env):
    env.save("a.py", OK)
    seen = {}

    class Watching:
        requires_video = False

        def __call__(self, job, on_start):
            on_start(os.getpid())
            seen["record"] = activity.read()
            seen["queue"] = queue.snapshot()
            job.out_gif.write_bytes(b"GIF89a")
            return render.Outcome(0)

    render.run(env.request(), env.cfg, Watching())
    assert seen["record"]["kind"] == "render" and seen["record"]["name"] == "a.py"
    assert seen["queue"][0]["state"] == "running"
    assert activity.read() is None and queue.prune() == 0

    class Failing(Watching):
        def __call__(self, job, on_start):
            on_start(os.getpid())
            raise ToolError("could not start", "render_failed")

    with pytest.raises(ToolError):
        render.run(env.request(), env.cfg, Failing())
    assert activity.read() is None and queue.prune() == 0


def test_a_render_takes_its_turn_in_the_queue_behind_a_running_entry(env, data):
    env.save("a.py", OK)
    blocker = queue.enqueue("render", queue.PRIORITY_OWNER, "owner", "other.py", env.cfg)
    queue.wait_turn(blocker, timeout=2)
    import threading

    done = {}
    thread = threading.Thread(target=lambda: done.update(result=env.run()))
    thread.start()
    time.sleep(1.0)
    assert "result" not in done
    queue.finish(blocker)
    thread.join(20)
    assert done["result"].ok


@pytest.fixture
def tool_env(tmp_path, fake_root, write_config, tool_context):
    """Return `tool_env(**extra)`: settings that allow renders, and a ToolContext in `work`."""

    def make(**extra):
        write_config(
            **{
                "art98_dir": str(fake_root),
                "allow_render": True,
                "render_approval": "off",
                "vm_token": TOKEN,
                **extra,
            }
        )
        cwd = tmp_path / "work"
        cwd.mkdir(exist_ok=True)
        return tool_context(cwd)

    return make


def test_the_render_tool_returns_the_files_the_commit_and_the_branch(tool_env):
    tc = tool_env()
    saved, _ = tools.call("art98_save_scene", {"name": "a.py", "source": OK}, tc)
    result, png = tools.call("art98_render", {"animation": "a.py"}, tc)
    assert result["ok"] and png is None
    assert result["commit"] == saved["commit"] and result["branch"] == "main"
    assert result["recording"].endswith("/a.mp4") and result["gif"].endswith("/a.gif")
    assert Path(result["path"]).is_file() and result["replaced"] is False
    assert TOKEN not in json.dumps(result)


def test_the_render_tool_refuses_at_once_when_the_gate_is_closed(tool_env):
    tc = tool_env(allow_render=False)
    result, _ = tools.call("art98_render", {"animation": "a.py"}, tc)
    assert result["code"] == "disabled" and tc.jobs.current() is None


def test_a_slow_render_answers_running_with_a_job_and_status_waits_for_the_result(tool_env):
    tc = tool_env()
    tools.call("art98_save_scene", {"name": "a.py", "source": "# slow\nclass A(Scene): pass\n"}, tc)
    first, _ = tools.call("art98_render", {"animation": "a.py", "wait_s": 0}, tc)
    assert first["ok"] and first["running"] is True and first["job"].startswith("r-")
    assert first["position"] == 1
    again, _ = tools.call("art98_render", {"animation": "a.py", "wait_s": 0}, tc)
    assert again["ok"] is False and again["code"] == "busy" and again["job"] == first["job"]
    status, _ = tools.call("art98_status", {}, tc)
    assert status["render"]["running"] is True and status["render"]["job"] == first["job"]
    waited, _ = tools.call("art98_status", {"wait_s": 20}, tc)
    assert waited["render"]["running"] is False and waited["render"]["job"] == first["job"]
    assert waited["render"]["result"]["ok"] and waited["render"]["result"]["recording"]


def test_a_render_that_finishes_within_wait_returns_its_result_directly(tool_env):
    tc = tool_env()
    tools.call("art98_save_scene", {"name": "a.py", "source": "# slow\nclass A(Scene): pass\n"}, tc)
    result, _ = tools.call("art98_render", {"animation": "a.py", "wait_s": 20}, tc)
    assert result["ok"] and "running" not in result


def test_status_has_a_render_block_even_before_any_render(tool_env):
    tc = tool_env()
    status, _ = tools.call("art98_status", {}, tc)
    assert status["render"] == {"running": False}


@pytest.mark.parametrize(
    ("quality", "fps", "scale", "colors"),
    [("small", 8, "0.4", 64), ("medium", 10, "0.5", 128), ("large", 15, "0.75", 256)],
)
def test_the_render_server_path_makes_the_gif_from_the_gif_quality(
    tmp_path, monkeypatch, quality, fps, scale, colors
):
    seen = []
    monkeypatch.setattr(remote.shutil, "which", lambda name: "/bin/ffmpeg")

    def fake_run(argv, **kwargs):
        seen.append(argv[argv.index("-vf") + 1])
        raise OSError("stop here")

    monkeypatch.setattr(remote.subprocess, "run", fake_run)
    cfg = Config(gif_quality=quality)
    assert remote.make_gif(tmp_path / "a.mp4", tmp_path / "a.gif", cfg) is False
    assert f"fps={fps},scale=iw*{scale}:-1" in seen[0] and f"max_colors={colors}" in seen[0]
