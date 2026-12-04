"""Rendering on a 98artware-server, against a fake server in the test process (no network)."""

from __future__ import annotations

import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from art98_crew import approvals, gates, history, paths, remote, render, repo, scenes, tools
from art98_crew.config import Config
from art98_crew.desk import NoLocalDesk, no_local_sentence
from art98_crew.errors import ToolError
from tests.fakes.render_server import JOB, MP4, FakeRenderServer
from tests.git_env import git, requires_git

CF_ID = "cf-client-id-1234.access"


CF_SECRET = "cf-secret-value-ABCDEF-9876"


HEADERS = (("CF-Access-Client-Id", CF_ID), ("CF-Access-Client-Secret", CF_SECRET))


HEADER_TEXT = f"CF-Access-Client-Id: {CF_ID}\nCF-Access-Client-Secret: {CF_SECRET}"


SCENE = "class A(Scene):\n    def run(self):\n        pass\n"


pytestmark = pytest.mark.usefixtures("fast_remote")


@pytest.fixture
def fake(fake_server):
    return fake_server


@pytest.fixture
def make_cfg():
    """Return `make_cfg(server, **kw)`: a Config that renders on the fake `server`."""

    def make(server: FakeRenderServer, **kw) -> Config:
        values = {
            "render_target": "server",
            "render_server_url": server.url,
            "render_server_headers": HEADERS,
            "render_timeout_s": 30,
            "render_approval": "off",
        }
        return Config(**{**values, **kw})

    return make


@pytest.fixture
def make_env(tmp_path, make_cfg):
    """Return `make_env(server, **kw)`: an Env (work folder and Config) for the fake `server`."""

    def make(server: FakeRenderServer, **kw) -> Env:
        return Env(tmp_path, make_cfg(server, **kw))

    return make


def seen(text: str) -> bool:
    return CF_ID in text or CF_SECRET in text


def test_a_render_sends_one_file_with_the_headers_polls_and_saves_the_mp4(fake, tmp_path, make_cfg):
    server = fake(running_polls=2)
    out = tmp_path / "out.mp4"
    size = remote.render_scene(make_cfg(server), SCENE.encode(), "a.py", "A", out)
    assert size == len(MP4) and out.read_bytes() == MP4
    assert not (tmp_path / "out.mp4.part").exists()
    post = server.requests[0]
    assert post["method"] == "POST" and post["path"] == "/render"
    assert post["headers"]["cf-access-client-id"] == CF_ID
    assert post["headers"]["cf-access-client-secret"] == CF_SECRET
    assert post["filename"] == "a.py"
    assert post["fields"] == {"scene": SCENE.encode(), "name": b"A"}
    polls = [r for r in server.requests if r["path"] == f"/jobs/{JOB}"]
    assert len(polls) == 3 and all(r["headers"]["cf-access-client-id"] == CF_ID for r in polls)
    assert server.requests[-1]["path"] == f"/jobs/{JOB}/video"


def test_a_scene_without_a_class_name_sends_no_name_field(fake, tmp_path, make_cfg):
    server = fake()
    remote.render_scene(make_cfg(server), SCENE.encode(), "a.py", None, tmp_path / "o.mp4")
    assert list(server.requests[0]["fields"]) == ["scene"]


def test_a_failed_job_gives_the_servers_error_and_no_header_value(fake, tmp_path, make_cfg):
    server = fake("fail")
    server.error = f"NameError: Foo (the server echoed {CF_SECRET})"
    with pytest.raises(ToolError) as caught:
        remote.render_scene(make_cfg(server), SCENE.encode(), "a.py", "A", tmp_path / "o.mp4")
    assert caught.value.code == "remote_failed" and "NameError" in caught.value.message
    assert not seen(caught.value.message)
    assert not (tmp_path / "o.mp4").exists()


def test_a_server_that_does_not_answer_in_time_is_a_timeout_sentence(
    fake, tmp_path, monkeypatch, make_cfg
):
    monkeypatch.setattr(remote, "REQUEST_TIMEOUT_S", 0.3)
    server = fake("slow", delay=1.5)
    with pytest.raises(ToolError) as caught:
        remote.render_scene(make_cfg(server), SCENE.encode(), "a.py", "A", tmp_path / "o.mp4")
    assert caught.value.code == "remote_unreachable"
    assert (
        "did not answer within 0.3 s" in caught.value.message
        and "127.0.0.1" in caught.value.message
    )


def test_a_job_that_never_ends_stops_at_render_timeout_s(fake, tmp_path, make_cfg):
    server = fake("hang")
    cfg = dataclasses.replace(make_cfg(server), render_timeout_s=1)
    with pytest.raises(ToolError) as caught:
        remote.render_scene(cfg, SCENE.encode(), "a.py", "A", tmp_path / "o.mp4")
    assert caught.value.code == "timeout" and "may still be running" in caught.value.message


def test_a_redirect_is_refused_and_the_headers_do_not_follow_it(fake, tmp_path, make_cfg):
    server = fake("redirect")
    with pytest.raises(ToolError) as caught:
        remote.render_scene(make_cfg(server), SCENE.encode(), "a.py", "A", tmp_path / "o.mp4")
    assert caught.value.code == "remote_redirect"
    assert "login.example.net" in caught.value.message and "not followed" in caught.value.message
    assert not seen(caught.value.message)
    assert len(server.requests) == 1


def test_a_403_says_access_refused_and_to_check_the_headers(fake, make_cfg):
    server = fake("denied")
    with pytest.raises(ToolError) as caught:
        remote.health(make_cfg(server))
    assert caught.value.code == "remote_refused" and "render_server_headers" in caught.value.message
    assert not seen(caught.value.message)


def test_a_login_page_instead_of_json_says_so(fake, make_cfg):
    with pytest.raises(ToolError) as caught:
        remote.health(make_cfg(fake("html")))
    assert caught.value.code == "remote_bad_reply" and "login page" in caught.value.message


def test_a_video_that_is_not_an_mp4_is_refused_and_leaves_no_file(fake, tmp_path, make_cfg):
    out = tmp_path / "o.mp4"
    with pytest.raises(ToolError) as caught:
        remote.render_scene(make_cfg(fake("notmp4")), SCENE.encode(), "a.py", "A", out)
    assert caught.value.code == "remote_bad_reply" and "not an MP4" in caught.value.message
    assert not out.exists() and not (tmp_path / "o.mp4.part").exists()


def test_a_closed_port_says_it_cannot_reach_the_server(fake, make_cfg):
    server = fake()
    cfg = make_cfg(server)
    server.stop()
    with pytest.raises(ToolError) as caught:
        remote.health(cfg)
    assert caught.value.code == "remote_unreachable" and "Cannot reach" in caught.value.message


def test_health_names_the_host_without_the_port_or_a_header(fake, make_cfg):
    sentence = remote.health(make_cfg(fake()))
    assert sentence == "The render server at 127.0.0.1 answers."


def test_no_server_url_is_not_configured_and_names_the_setting():
    with pytest.raises(ToolError) as caught:
        remote.health(Config(render_target="server"))
    assert (
        caught.value.code == "not_configured"
        and caught.value.extra["setting"] == "render_server_url"
    )


def test_a_header_value_with_a_newline_never_reaches_the_wire():
    from art98_crew import config

    with pytest.raises(ValueError) as caught:
        config.parse_headers("X-Key: abc\\x00def".replace("\\x00", "\x00"))
    assert "control character" in str(caught.value) and "abc" not in str(caught.value)


@requires_git
def test_a_scene_that_imports_a_helper_file_is_refused_with_the_file_named(tmp_path):
    cfg = Config(
        render_target="server",
        render_server_url="http://127.0.0.1:9",
    )
    scenes.save(tmp_path, cfg, "helpers_lib.py", "X = 1\n")
    scenes.save(tmp_path, cfg, "a.py", "from helpers_lib import X\n" + SCENE)
    tree = repo.resolve(tmp_path, cfg).worktree
    with pytest.raises(ToolError) as caught:
        remote.check_request(cfg, tree, "a.py", None)
    assert caught.value.code == "remote_helpers"
    assert "scenes/helpers_lib.py" in caught.value.message and "one file" in caught.value.message


@requires_git
def test_a_single_file_scene_passes_and_a_section_render_is_refused(tmp_path):
    cfg = Config(
        render_target="server",
        render_server_url="http://127.0.0.1:9",
    )
    scenes.save(tmp_path, cfg, "a.py", SCENE)
    tree = repo.resolve(tmp_path, cfg).worktree
    assert remote.check_request(cfg, tree, "a.py", None) == SCENE.encode()
    with pytest.raises(ToolError) as caught:
        remote.check_request(cfg, tree, "a.py", "intro")
    assert caught.value.code == "remote_section" and "local VM" in caught.value.message


def test_allow_render_is_not_asked_for_a_render_on_the_server():
    gates.render_allowed(Config(render_target="server", allow_render=False))
    with pytest.raises(ToolError):
        gates.render_allowed(Config(render_target="local", allow_render=False))


def test_the_live_desktop_is_missing_only_with_a_server_and_no_art98_dir():
    assert gates.live_desktop_missing(Config(render_target="server")) is True
    assert gates.live_desktop_missing(Config(render_target="server", art98_dir="/x")) is False
    assert gates.live_desktop_missing(Config(render_target="local")) is False


class Env:
    def __init__(self, tmp_path: Path, cfg: Config) -> None:
        self.cwd = tmp_path / "work"
        self.cwd.mkdir()
        self.cfg = cfg

    def save(self, name: str, text: str = SCENE) -> None:
        scenes.save(self.cwd, self.cfg, name, text)

    def run(self, name="a.py", **kw):
        request = render.RenderRequest(animation=name, cwd=str(self.cwd), **kw)
        return render.run(request, self.cfg, remote.RemoteRunner(self.cfg))


@requires_git
def test_a_server_render_saves_the_mp4_against_the_commit_and_logs_it(fake, make_env):
    server = fake()
    env = make_env(server)
    env.save("a.py")
    result = env.run(scene="A")
    head = git(repo.resolve(env.cwd, env.cfg).worktree, "rev-parse", "HEAD").strip()
    assert result.ok and result.commit == head
    saved = paths.recordings_dir() / head[:12] / "a_A.mp4"
    assert saved.read_bytes() == MP4 and result.recording == f"{head[:12]}/a_A.mp4"
    sidecar = json.loads(saved.with_name("a_A.mp4.json").read_text())
    assert sidecar["commit"] == head and sidecar["renderer"] == "127.0.0.1"
    row = history.recent(5, {})[0]
    assert row["ok"] is True and row["target"] == "server" and row["recording"] == result.recording
    if shutil.which("ffmpeg") is None:
        assert result.gif is None


@requires_git
def test_a_failed_server_render_is_in_the_history_with_the_servers_message(fake, make_env):
    env = make_env(fake("fail"))
    env.save("a.py")
    with pytest.raises(ToolError) as caught:
        env.run()
    assert caught.value.code == "remote_failed" and "NameError" in caught.value.message
    row = history.recent(5, {})[0]
    assert row["ok"] is False and row["code"] == "remote_failed" and row["target"] == "server"


@requires_git
def test_a_server_render_that_times_out_is_a_timeout_in_the_history(fake, make_env):
    env = make_env(fake("hang"))
    env.cfg = dataclasses.replace(env.cfg, render_timeout_s=1)
    env.save("a.py")
    with pytest.raises(ToolError) as caught:
        env.run()
    assert caught.value.code == "timeout"
    assert history.recent(5, {})[0]["code"] == "timeout"


@requires_git
def test_a_server_render_needs_no_local_queue_turn_and_does_not_mark_the_vm_busy(fake, make_env):
    from art98_crew import activity, queue

    env = make_env(fake())
    env.save("a.py")
    env.run()
    assert activity.read() is None and queue.snapshot() == []


@requires_git
def test_an_agents_render_still_needs_the_owners_approval_and_says_where_it_goes(fake, make_env):
    server = fake()
    env = make_env(server, render_approval="owner")
    env.save("a.py")
    with pytest.raises(ToolError) as caught:
        env.run(source="tool")
    assert (
        caught.value.code == "not_approved" and "render server (127.0.0.1)" in caught.value.message
    )
    assert not server.requests
    tree = repo.resolve(env.cwd, env.cfg).worktree
    approvals.approve(
        "a.py", scenes.digest(scenes.collect(scenes.working_tree_reader(tree), "a.py"))
    )
    assert env.run(source="tool").ok and server.requests


@requires_git
def test_a_scene_with_helpers_is_refused_before_anything_is_sent(fake, make_env):
    server = fake()
    env = make_env(server)
    env.save("lib.py", "X = 1\n")
    env.save("a.py", "from lib import X\n" + SCENE)
    with pytest.raises(ToolError) as caught:
        env.run()
    assert caught.value.code == "remote_helpers" and not server.requests


def test_every_live_desktop_tool_answers_with_the_sentence_when_there_is_no_local_vm(tool_context):
    cfg = Config(render_target="server", render_server_url="https://render.example.org")
    tc = tool_context(load_config=lambda: cfg)
    sentence = "The live desktop needs a local art98 VM. Renders go to render.example.org."
    assert no_local_sentence("render.example.org") == sentence
    calls = {
        "art98_screenshot": {},
        "art98_click": {"x": 1, "y": 1},
        "art98_type": {"text": "a"},
        "art98_key": {"keys": "enter"},
        "art98_windows": {},
        "art98_open": {"program": "notepad"},
        "art98_revert": {},
    }
    for name, args in calls.items():
        result, png = tools.call(name, args, tc)
        assert result["ok"] is False and result["code"] == "no_local_vm", name
        assert result["error"] == sentence and png is None


def test_status_says_the_live_desktop_is_off_and_where_renders_go(tool_context):
    cfg = Config(render_target="server", render_server_url="https://render.example.org")
    tc = tool_context(load_config=lambda: cfg)
    result, _ = tools.call("art98_status", {}, tc)
    assert result["ok"] is True and isinstance(tc.desk(cfg), NoLocalDesk)
    assert result["target"] == {"render": "server", "host": "render.example.org", "live": False}
    assert result["problems"] == []


@requires_git
def test_the_page_renders_on_the_server_without_allow_render_and_nothing_leaks(
    served, project, fake, capfd
):
    from art98_crew import config
    from tests.gateway import wait_idle

    pid, path = project
    server = fake(running_polls=1)
    config.update(
        {
            "allow_render": False,
            "render_target": "server",
            "render_server_url": server.url,
            "render_server_headers": HEADER_TEXT,
        }
    )
    reply = served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    assert reply.status == 202
    done = wait_idle(served.gateway)
    result = done["last"]["result"]
    assert result["ok"] is True and result["recording"].endswith("/a.mp4")
    assert (paths.recordings_dir() / result["recording"]).read_bytes() == MP4
    texts = [
        reply.data.decode(),
        json.dumps(done),
        served.gateway.get("/status").data.decode(),
        served.gateway.get("/settings").data.decode(),
        served.gateway.get("/history").data.decode(),
        "\n".join(served.log),
        capfd.readouterr().err,
    ]
    for text in texts:
        assert not seen(text)
    assert server.requests[0]["headers"]["cf-access-client-secret"] == CF_SECRET


@requires_git
def test_the_live_route_says_there_is_no_local_vm_with_a_code_the_page_can_read(served):
    from art98_crew import config

    config.update(
        {
            "render_target": "server",
            "render_server_url": "https://render.example.org",
        }
    )
    reply = served.gateway.get("/live")
    assert reply.status == 503 and reply.json()["code"] == "no_local_vm"
    assert "Renders go to render.example.org." in reply.json()["error"]
    revert = served.gateway.post("/revert")
    assert revert.status == 503 and revert.json()["code"] == "no_local_vm"
    status = served.gateway.get("/status").json()
    assert status["target"]["live"] is False and status["problems"] == []


def test_the_status_tool_never_lists_a_secret_setting_or_its_names(tool_context):
    cfg = Config(
        render_target="server",
        render_server_url="https://render.example.org",
        render_server_headers=HEADERS,
        vm_token="tok-1234567890-abcdef",
    )
    tc = tool_context(load_config=lambda: cfg)
    result, _ = tools.call("art98_status", {}, tc)
    text = json.dumps(result)
    assert "render_server_headers" not in text and "vm_token" not in text
    assert not seen(text) and "tok-1234567890-abcdef" not in text


@requires_git
def test_the_render_tool_renders_on_the_server_and_waits_for_the_result(
    fake, tmp_path, tool_context, make_cfg
):
    server = fake()
    cfg = make_cfg(server)
    scenes.save(tmp_path, cfg, "a.py", SCENE)
    approvals.approve(
        "a.py",
        scenes.digest(
            scenes.collect(scenes.working_tree_reader(repo.resolve(tmp_path, cfg).worktree), "a.py")
        ),
    )
    cfg = dataclasses.replace(cfg, render_approval="owner")
    tc = tool_context(load_config=lambda: cfg)
    result, _ = tools.call("art98_render", {"animation": "a.py", "wait_s": 30}, tc)
    assert result["ok"] is True and result["recording"].endswith("/a.mp4")
    assert (paths.recordings_dir() / result["recording"]).read_bytes() == MP4
    assert not seen(json.dumps(result))


@requires_git
def test_a_server_render_records_no_capture_so_a_local_section_render_is_not_misled(fake, make_env):
    from art98_crew import captures

    env = make_env(fake())
    env.save("a.py")
    env.run(scene="A")
    tree = repo.resolve(env.cwd, env.cfg).worktree
    assert captures.usable(tree, "a.py", "A") is False
