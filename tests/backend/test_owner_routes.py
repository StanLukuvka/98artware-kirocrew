"""Owner-only routes: only the owner session acts, a refusal changes nothing, and the renders."""

from __future__ import annotations

import threading

import pytest

from art98_crew import approvals, config, gitcmd, history, paths, prompts, tools
from tests.fakes.desk import FakeRenderer
from tests.gateway import OWNER, SCENE, Gateway, serve, wait_idle, wait_job
from tests.git_env import count_commits, git, requires_git, snapshot
from tests.signing import principal_value

pytestmark = requires_git


NOT_OWNER = ["agent-tool", "app-token", "none", None, "forged"]


class SlowRunner(FakeRenderer):
    """A test renderer that waits for a gate before it writes its files."""

    def __init__(self) -> None:
        self.gate = threading.Event()
        self.started = threading.Event()

    def __call__(self, job, on_start):
        self.started.set()
        self.gate.wait(30)
        return super().__call__(job, on_start)


@pytest.fixture
def slow(monkeypatch, tmp_path):
    """A second backend whose renders wait for `runner.gate`."""
    from tests.gateway import SECRET

    monkeypatch.setenv("KIROCREW_PROXY_SECRET", SECRET)
    config.update({"allow_render": True})
    runner = SlowRunner()
    running = serve(runner_factory=lambda cfg: runner)
    yield running, runner
    runner.gate.set()
    running.stop()


def call_as(gateway: Gateway, kind: str | None, method: str, target: str, body: dict | None):
    """Call a route as one of the five kinds of caller (or with a forged header)."""
    if kind == "forged":
        good = principal_value(OWNER, method, target, b"" if body is None else b"{}")
        headers = {"X-KiroCrew-Principal": good[:-3] + "abc"}
        return gateway.call(method, target, body, principal=None, headers=headers)
    return gateway.call(method, target, body, principal=kind)


def state(served, path) -> tuple:
    """Everything an owner action could change, to prove a refusal changed none of it."""

    def read(file):
        return file.read_bytes() if file.exists() else None

    data = paths.data_dir()
    return (
        read(data / "config.json"),
        read(data / "approvals.json"),
        read(data / "history.jsonl"),
        read(data / "projects.json"),
        read(data / "prompts.txt"),
        snapshot(path),
        len(served.backend.tc.desk().calls),
    )


def owner_calls(pid: str, head: str) -> list[tuple[str, str, dict]]:
    return [
        ("POST", "/revert", {}),
        ("POST", "/render", {"project": pid, "animation": "a.py"}),
        ("POST", "/render", {"project": pid, "animation": "a.py", "take": "x"}),
        ("POST", "/approve", {"project": pid, "animation": "a.py"}),
        ("POST", "/git/revert", {"project": pid, "commit": head}),
        ("POST", "/git/use-take", {"project": pid, "take": "take/x"}),
        ("POST", "/git/discard-take", {"project": pid, "take": "take/x"}),
        ("POST", "/git/push", {"project": pid, "branch": "main"}),
        ("PUT", "/settings", {"live_interval_ms": 500, "allow_render": False}),
        ("PUT", "/prompts", {"text": "changed"}),
    ]


@pytest.mark.parametrize("kind", NOT_OWNER)
def test_every_owner_route_refuses_anyone_but_the_owner_session_and_changes_nothing(
    served, project, tmp_path, kind
):
    pid, path = project
    bare = tmp_path / "bare.git"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    config.update({"remote_url": str(bare)})
    (path / "scenes" / "a.py").write_text(SCENE + "# dirty\n")
    prompts.prompts_file()
    head = gitcmd.head(path)
    before = state(served, path)
    for method, target, body in owner_calls(pid, head):
        reply = call_as(served.gateway, kind, method, target, body)
        assert reply.status == 403, (kind, target)
        assert reply.json()["code"] == "owner_only", (kind, target)
        assert state(served, path) == before, (kind, target)
    assert served.gateway.get("/render/current").json()["running"] is False
    assert git(bare, "branch", "--list").strip() == ""


def test_the_owner_session_passes_the_same_door(served, project):
    pid, path = project
    reply = served.gateway.put("/prompts", {"text": "one idea\n"})
    assert reply.status == 200 and reply.json()["bytes"] == 9


def test_revert_starts_a_job_that_calls_the_desk_once_and_reports_ready(served):
    reply = served.gateway.post("/revert")
    assert reply.status == 202 and reply.json()["kind"] == "revert"
    done = wait_job(served.gateway, reply.json()["job"])
    assert done["result"] == {"ok": True, "reverted": "ready"}
    desk = served.backend.tc.desk()
    assert [c[0] for c in desk.calls].count("revert") == 1
    assert desk.sessions_entered == desk.sessions_exited


def test_revert_while_a_render_runs_is_409_and_the_desk_is_not_touched(slow, project):
    served, runner = slow
    pid, _ = project
    assert served.gateway.post("/render", {"project": pid, "animation": "a.py"}).status == 202
    assert runner.started.wait(10)
    reply = served.gateway.post("/revert")
    assert reply.status == 409 and reply.json()["code"] == "busy"
    assert "revert" not in [c[0] for c in served.backend.tc.desk().calls]
    runner.gate.set()
    wait_idle(served.gateway)


def test_a_render_answers_202_at_once_then_finishes_with_a_recording_and_history(served, project):
    pid, path = project
    reply = served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    body = reply.json()
    assert reply.status == 202 and body["job"].startswith("r-") and body["position"] >= 1
    assert body["replaces"] is False
    current = wait_idle(served.gateway)
    result = current["last"]["result"]
    assert result["ok"] is True and result["gif"].endswith("/a.gif")
    row = history.recent(1)[0]
    assert row["source"] == "dashboard" and row["ok"] is True and row["project"] == pid
    assert row["commit"] == gitcmd.head(path) and row["requester"] == "owner"
    assert current["last"]["job"] == body["job"]
    again = served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    assert again.json()["replaces"] is True
    wait_idle(served.gateway)


def test_a_second_render_while_one_runs_is_409(slow, project):
    served, runner = slow
    pid, _ = project
    first = served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    assert first.status == 202 and runner.started.wait(10)
    running = served.gateway.get("/render/current").json()
    assert running["running"] is True and running["job"] == first.json()["job"]
    second = served.gateway.post("/render", {"project": pid, "animation": "hello.py"})
    assert second.status == 409 and second.json()["code"] == "busy"
    status = served.gateway.get("/status").json()
    assert status["render"]["running"] is True
    runner.gate.set()
    wait_idle(served.gateway)


def test_a_render_with_the_gate_off_is_403_disabled_and_approves_nothing(served, project):
    pid, _ = project
    config.update({"allow_render": False})
    reply = served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    assert reply.status == 403 and reply.json()["code"] == "disabled"
    assert not (paths.data_dir() / "approvals.json").exists()
    assert served.gateway.get("/render/current").json()["running"] is False


def test_a_render_with_leftover_edits_resets_them_and_renders_the_saved_commit(
    served, project, capsys
):
    pid, path = project
    (path / "scenes" / "a.py").write_text(SCENE + "# edit\n")
    reply = served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    assert reply.status == 202
    result = wait_idle(served.gateway)["last"]["result"]
    assert result["ok"] is True and result["commit"] == gitcmd.head(path)
    assert (path / "scenes" / "a.py").read_text() == SCENE
    assert "reset leftover uncommitted changes in main" in capsys.readouterr().err
    assert gitcmd.status_paths(path) == []


def test_a_render_names_a_take_and_runs_in_its_checkout(served, project, tool_context):
    pid, path = project
    tc = tool_context(path)
    assert tools.call("art98_new_take", {"take": "x"}, tc)[0]["ok"]
    edit = {"name": "a.py", "source": SCENE + "# the take\n", "take": "x"}
    assert tools.call("art98_save_scene", edit, tc)[0]["ok"]
    main_head = gitcmd.head(path)
    reply = served.gateway.post("/render", {"project": pid, "animation": "a.py", "take": "x"})
    assert reply.status == 202
    result = wait_idle(served.gateway)["last"]["result"]
    assert result["ok"] is True and result["branch"] == "take/x"
    assert result["commit"] == gitcmd.head(paths.takes_dir() / "x") != main_head
    assert gitcmd.head(path) == main_head and gitcmd.branch(path) == "main"
    ghost = served.gateway.post("/render", {"project": pid, "animation": "a.py", "take": "ghost"})
    assert ghost.status == 404


def test_names_must_be_valid_and_the_old_commit_first_field_is_ignored_by_nothing(served, project):
    pid, _ = project
    bad = [
        {"project": pid, "animation": "../a.py"},
        {"project": pid, "animation": "a.py", "scene": "not a class"},
        {"project": pid, "animation": "a.py", "section": "x/y"},
        {"project": pid, "animation": "a.py", "take": "Bad Name"},
        {"project": pid},
    ]
    for body in bad:
        assert served.gateway.post("/render", body).status == 400, body
    assert served.gateway.post("/render", {"project": pid, "animation": "zz.py"}).status == 404
    assert (
        served.gateway.post("/render", {"project": "p-00000000", "animation": "a.py"}).status == 404
    )


def test_a_section_render_without_a_capture_ends_with_no_capture(served, project):
    pid, _ = project
    served.gateway.post("/render", {"project": pid, "animation": "a.py", "section": "intro"})
    last = wait_idle(served.gateway)["last"]["result"]
    assert last["ok"] is False and last["code"] == "no_capture"


def test_rendering_approves_the_digest_so_the_tool_render_then_works(
    served, project, render_context
):
    pid, path = project
    config.update({"render_approval": "owner"})
    tc = render_context(path)
    blocked, _ = tools.call("art98_render", {"animation": "a.py", "wait_s": 30}, tc)
    assert blocked["ok"] is False and blocked["code"] == "not_approved"
    served.gateway.post("/render", {"project": pid, "animation": "a.py"})
    wait_idle(served.gateway)
    allowed, _ = tools.call("art98_render", {"animation": "a.py", "wait_s": 30}, tc)
    assert allowed["ok"] is True and allowed["replaced"] is True


def test_approving_a_take_lets_the_tool_render_that_content_and_an_edit_asks_again(
    served, project, render_context
):
    pid, path = project
    config.update({"render_approval": "owner"})
    tc = render_context(path)
    assert tools.call("art98_new_take", {"take": "x"}, tc)[0]["ok"]
    edit = {"name": "a.py", "source": SCENE + "# the take\n", "take": "x"}
    assert tools.call("art98_save_scene", edit, tc)[0]["ok"]
    first, _ = tools.call("art98_render", {"animation": "a.py", "take": "x"}, tc)
    assert first["code"] == "not_approved"
    reply = served.gateway.post("/approve", {"project": pid, "animation": "a.py", "rev": "take/x"})
    assert reply.status == 200 and reply.json()["digest"] == first["digest"]
    ok, _ = tools.call("art98_render", {"animation": "a.py", "take": "x", "wait_s": 30}, tc)
    assert ok["ok"] is True
    edit["source"] += "# one more line\n"
    assert tools.call("art98_save_scene", edit, tc)[0]["ok"]
    again, _ = tools.call("art98_render", {"animation": "a.py", "take": "x"}, tc)
    assert again["code"] == "not_approved"
    assert approvals.is_approved("a.py", reply.json()["digest"])


def test_approve_defaults_to_head_and_refuses_a_bad_rev_or_a_missing_scene(served, project):
    pid, path = project
    ok = served.gateway.post("/approve", {"project": pid, "animation": "a.py"})
    assert ok.status == 200 and "scenes/a.py" in ok.json()["files"]
    for rev in ("-x", "a..b", "@{1}", "no such", "nobranch"):
        bad = served.gateway.post("/approve", {"project": pid, "animation": "a.py", "rev": rev})
        assert bad.status == 400, rev
    missing = served.gateway.post("/approve", {"project": pid, "animation": "zz.py"})
    assert missing.status == 404


def test_there_is_one_project_made_on_the_first_page_load_and_no_way_to_make_another(
    served, tmp_path
):
    listed = served.gateway.get("/projects").json()
    (row,) = listed["projects"]
    assert listed["default"] == row["id"] and row["exists"] is True
    path = paths.scenes_repo_dir()
    assert count_commits(path) == 1 and git(path, "log", "-1", "--format=%s").strip() == (
        "Start scenes repo"
    )
    assert served.gateway.post("/projects", {"name": "other"}).status == 404
    assert [p["id"] for p in served.gateway.get("/projects").json()["projects"]] == [row["id"]]
    assert served.gateway.get(f"/scenes?project={row['id']}").status == 200
    assert served.gateway.get("/scenes?project=p-00000000").status == 404


def test_a_folder_that_is_not_empty_and_not_a_repository_is_refused(served, tmp_path):
    folder = paths.scenes_repo_dir()
    folder.mkdir(parents=True)
    (folder / "x.txt").write_text("x")
    reply = served.gateway.get("/projects")
    assert reply.status == 409 and reply.json()["code"] == "not_empty"


def test_settings_are_all_or_nothing(served):
    reply = served.gateway.put("/settings", {"live_interval_ms": 500, "gif_quality": "huge"})
    assert reply.status == 400 and "gif_quality" in reply.json()["error"]
    assert config.load().live_interval_ms == 1000
    ok = served.gateway.put("/settings", {"live_interval_ms": 500, "gif_quality": "large"})
    assert ok.status == 200 and ok.json()["values"]["live_interval_ms"] == 500
    assert config.load().gif_quality == "large"


@pytest.mark.parametrize(
    "changes",
    [
        {"desk": "other"},
        {"remote_url": "ext::sh -c touch /tmp/x"},
        {"vm_token": {"unexpected": True}},
        {"no_such_setting": 1},
        {"live_interval_ms": 5},
    ],
)
def test_settings_refuse_an_unknown_key_a_bad_value_and_an_unsafe_url(served, changes):
    before = (paths.data_dir() / "config.json").read_bytes()
    assert served.gateway.put("/settings", changes).status == 400
    assert (paths.data_dir() / "config.json").read_bytes() == before


def test_an_untouched_token_marker_changes_nothing_and_a_string_writes_a_new_token(served):
    token = "vm-token-1234567890-abcdef"
    config.update({"vm_token": token})
    kept = served.gateway.put("/settings", {"vm_token": {"set": True}, "gif_quality": "small"})
    assert kept.status == 200 and config.load().vm_token == token
    assert token not in kept.data.decode()
    new = "another-token-0987654321-zyxwvu"
    changed = served.gateway.put("/settings", {"vm_token": new})
    assert changed.status == 200 and config.load().vm_token == new
    assert new not in changed.data.decode() and changed.json()["values"]["vm_token"] == {
        "set": True
    }
    assert new not in served.gateway.get("/settings").data.decode()


def test_prompts_over_64_kb_are_refused_and_a_good_text_is_written(served):
    before = prompts.prompts_file().read_text()
    big = served.gateway.put("/prompts", {"text": "x" * (64 * 1024 + 1)})
    assert big.status == 413 and prompts.prompts_file().read_text() == before
    edge = served.gateway.put("/prompts", {"text": "y" * (64 * 1024)})
    assert edge.status == 200
    assert served.gateway.put("/prompts", {"text": 5}).status == 400
    assert served.gateway.put("/prompts", {"text": "a\0b"}).status == 400
    served.gateway.put("/prompts", {"text": "# comment\nIdea one\n"})
    assert served.gateway.get("/prompts").json()["text"] == "# comment\nIdea one\n"
    assert prompts.lines() == ["Idea one"]


def test_a_non_object_body_is_400(served):
    reply = served.gateway.call("PUT", "/settings", raw_body=b"[1, 2]")
    assert reply.status == 400
    assert served.gateway.call("PUT", "/settings", raw_body=b"{not json").status == 400
