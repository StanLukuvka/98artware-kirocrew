"""The Request desk: the `requests` profile, validators, queue, render and limits."""

from __future__ import annotations

import ast
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

from art98_crew import history, queue, remote, render, request_desk, routes, tools
from art98_crew import request_templates as rt
from art98_crew.config import Config
from art98_crew.errors import ToolError
from art98_crew.render import Outcome
from tests.fakes.art98_env import TOKEN
from tests.fakes.desk import GIF_1X1
from tests.git_env import requires_git

ROOT = Path(__file__).resolve().parents[2]


FOUR = {"art98_request_templates", "art98_request_scene", "art98_request_status", "art98_help"}


NOTE = {"text": "ship it", "backdrop": "teal"}


SAY = {"template": "notepad-says", "fields": NOTE}


WAIT = 20


@pytest.fixture(autouse=True)
def quick(fast_queue, fast_remote):
    """Poll fast and forget the requests an earlier test made."""
    request_desk.forget_all()
    yield
    request_desk.forget_all()


class Runner:
    """A child runner that records what it was given and writes a video and a GIF."""

    requires_video = True

    def __init__(self, gif: bytes = GIF_1X1, hold: threading.Event | None = None) -> None:
        self.gif, self.hold = gif, hold
        self.jobs: list[dict] = []
        self.started = threading.Event()

    def __call__(self, job, on_start):
        on_start(os.getpid())
        folder = job.scene_path.parent
        fields = folder / "fields.json"
        self.jobs.append(
            {
                "folder": folder,
                "scene": job.scene_path.read_bytes(),
                "fields": fields.read_bytes() if fields.exists() else None,
                "timeout": job.timeout,
            }
        )
        self.started.set()
        if self.hold is not None:
            assert self.hold.wait(WAIT)
        job.out_video.write_bytes(b"mp4")
        job.out_gif.write_bytes(self.gif)
        return Outcome(0)


class Desk:
    """A tool context with the request settings on, and the runner and settings it was made with."""

    def __init__(self, tmp_path: Path, runner=None, **kw) -> None:
        values = {"allow_requests": True, "vm_token": TOKEN, **kw}
        self.cfg = Config(**values)
        self.runner = runner if runner is not None else Runner()
        self.cfgs: list[Config] = []
        self.work = tmp_path / "work"
        self.work.mkdir(exist_ok=True)
        self.tc = tools.ToolContext(
            cwd=str(self.work), load_config=lambda: self.cfg, runner_factory=self._factory
        )

    def _factory(self, cfg):
        self.cfgs.append(cfg)
        return self.runner

    def call(self, name: str, args: dict, profile: str = "requests") -> dict:
        result, _ = tools.call(name, args, self.tc, profile)
        return result

    def ask(self, template="notepad-says", fields=None, who="ann", wait_s=WAIT, **extra) -> dict:
        args = {"template": template, "fields": fields or NOTE, "requester": who}
        return self.call("art98_request_scene", {**args, "wait_s": wait_s, **extra})

    def status(self, ticket: str, wait_s: int = WAIT) -> dict:
        return self.call("art98_request_status", {"ticket": ticket, "wait_s": wait_s})


@pytest.fixture
def desk(tmp_path):
    return Desk(tmp_path)


def test_the_desk_profile_has_none_of_the_request_tools():
    assert not FOUR - {"art98_help"} & set(tools.profile_tools("desk"))


@pytest.fixture
def wire(mcp_client, write_config):
    write_config(allow_requests=True)
    return mcp_client(args=["--profile", "requests"])


def test_the_server_lists_four_tools_and_calls_to_any_other_tool_are_unknown(wire):
    reply = wire.initialize()["result"]
    assert "art98_request_scene" in reply["instructions"]
    assert "art98_status" not in reply["instructions"]
    listed = wire.request("tools/list")["result"]["tools"]
    assert {t["name"] for t in listed} == FOUR and len(listed) == 4
    others = ["art98_save_scene", "art98_render", "art98_status", "art98_screenshot", "art98_click",
              "art98_type", "art98_key", "art98_open", "art98_win32", "art98_revert",
              "art98_windows", "art98_read_scene", "art98_media", "art98_takes"]  # fmt: skip
    for name in others:
        assert wire.call(name, {})["error"]["code"] == -32602, name


def test_a_request_through_the_stdio_server_with_the_fakes_answers_with_a_gif(wire, data):
    wire.initialize()
    reply = wire.call(
        "art98_request_scene", {"template": "calculator", "fields": {"expression": "12+30"},
                                "requester": "ann", "wait_s": 60},
    )  # fmt: skip
    result = reply["result"]
    assert result["ok"] is True and result["state"] == "done", result
    assert Path(result["gif_path"]).is_file() and result["gif_in_cwd"].startswith("art98-out/")
    assert not list((data / "requests").glob("*"))


def test_the_templates_tool_lists_four_templates_with_their_fields_and_the_limits(desk):
    result = desk.call("art98_request_templates", {})
    assert [t["id"] for t in result["templates"]] == list(rt.TEMPLATES)
    notepad = result["templates"][0]
    assert [f["name"] for f in notepad["fields"]] == ["text", "backdrop"]
    assert notepad["fields"][0]["max_length"] == 120
    assert result["limits"] == {"queue_max": 5, "per_hour": 20, "per_requester_hour": 4,
                                "time_limit_s": 180}  # fmt: skip
    assert result["enabled"] is True


def test_without_allow_requests_the_answer_is_disabled_and_nothing_is_queued(tmp_path):
    desk = Desk(tmp_path, allow_requests=False)
    result = desk.ask(wait_s=0)
    assert result["ok"] is False and result["code"] == "disabled"
    assert "Allow requests" in result["error"]
    assert queue.requests() == [] and not desk.runner.jobs


def test_allow_render_alone_does_not_enable_requests(tmp_path):
    desk = Desk(tmp_path, allow_requests=False, allow_render=True, render_approval="off")
    assert desk.ask(wait_s=0)["code"] == "disabled"


def test_requests_need_neither_allow_render_nor_an_approval(tmp_path):
    desk = Desk(tmp_path, allow_render=False, render_approval="owner")
    result = desk.ask()
    assert result["ok"] and result["state"] == "done", result


def long(n: int) -> str:
    return "a" * n


GOOD = [
    ("notepad-says", {"text": long(120), "backdrop": "black"}),
    ("notepad-says", {"text": 'say "hi" {x} %s $(id) \\ ~', "backdrop": "olive"}),
    ("message-box", {"title": long(40), "message": long(120), "icon": "info", "buttons": "ok"}),
    ("calculator", {"expression": "999999*999999*999999*99"}),
    ("paint-doodle", {"shape": "star", "colour": "yellow"}),
]


BAD = [
    ("notepad-says", {"text": long(121), "backdrop": "teal"}),
    ("notepad-says", {"text": "", "backdrop": "teal"}),
    ("notepad-says", {"text": "a\x01b", "backdrop": "teal"}),
    ("notepad-says", {"text": "caf\u00e9", "backdrop": "teal"}),
    ("notepad-says", {"text": " leading", "backdrop": "teal"}),
    ("notepad-says", {"text": "hi", "backdrop": "pink"}),
    ("notepad-says", {"text": "hi", "backdrop": "teal", "extra": "x"}),
    ("notepad-says", {"text": "hi"}),
    ("notepad-says", {}),
    ("notepad-says", {"text": 5, "backdrop": "teal"}),
    ("notepad-says", {"text": {"a": {"b": 1}}, "backdrop": "teal"}),
    ("notepad-says", {"text": "hi", "backdrop": {"x": "teal"}}),
    ("message-box", {"title": long(41), "message": "m", "icon": "info", "buttons": "ok"}),
    ("message-box", {"title": "t", "message": long(121), "icon": "info", "buttons": "ok"}),
    ("message-box", {"title": "t", "message": "m", "icon": "stop", "buttons": "ok"}),
    ("message-box", {"title": "t", "message": "m", "icon": "info", "buttons": "cancel"}),
    ("calculator", {"expression": ""}),
    ("calculator", {"expression": "1+"}),
    ("calculator", {"expression": "1234567"}),
    ("calculator", {"expression": "1+2+3+4+5"}),
    ("calculator", {"expression": "12 + 30"}),
    ("calculator", {"expression": "1+-2"}),
    ("calculator", {"expression": "999999+999999+999999+999999"}),
    ("calculator", {"expression": "\uff11"}),
    ("calculator", {"expression": 12}),
    ("paint-doodle", {"shape": "cube", "colour": "red"}),
]


@pytest.mark.parametrize("template_id, fields", GOOD)
def test_a_good_or_boundary_value_is_accepted_and_kept_as_written(template_id, fields):
    assert rt.validate(template_id, fields) == fields


@pytest.mark.parametrize("template_id, fields", BAD)
def test_a_bad_value_is_refused_with_bad_fields_and_the_answer_does_not_repeat_it(
    template_id, fields
):
    with pytest.raises(ToolError) as caught:
        rt.validate(template_id, fields)
    assert caught.value.code == "bad_fields"
    for value in fields.values():
        if isinstance(value, str) and len(value) > 3:
            assert value not in caught.value.message


@pytest.mark.parametrize("fields", [None, "hi"])
def test_fields_that_are_not_an_object_are_refused(fields):
    with pytest.raises(ToolError) as caught:
        rt.validate("notepad-says", fields)
    assert caught.value.code == "bad_fields"


@pytest.mark.parametrize("template_id", ["", "../notepad-says", None])
def test_an_unknown_template_is_refused(template_id):
    with pytest.raises(ToolError) as caught:
        rt.validate(template_id, NOTE)
    assert caught.value.code == "unknown_template"


def test_a_bad_request_through_the_tool_makes_no_ticket_no_folder_and_no_render(desk, data):
    result = desk.ask(fields={"text": long(121), "backdrop": "teal"}, wait_s=0)
    assert result["ok"] is False and result["code"] == "bad_fields"
    assert "120" in result["error"]
    assert queue.requests() == [] and not desk.runner.jobs
    assert not (data / "requests").exists()


@pytest.mark.parametrize("who", ["", "x" * 61, "caf\u00e9"])
def test_a_requester_name_that_is_not_printable_ascii_up_to_60_is_refused(desk, who):
    assert desk.ask(who=who, wait_s=0)["code"] == "bad_arguments"


INJECTIONS = [
    '"""',
    "{x}",
    "\\" * 40,
    '"); import os; os.system("touch /tmp/art98-x")',
]


@pytest.mark.parametrize("text", INJECTIONS)
def test_an_injection_string_leaves_the_copied_scene_identical_to_the_template(text, data):
    fields = rt.validate("notepad-says", {"text": text, "backdrop": "teal"})
    made = rt.render_template("notepad-says", fields, "q-1-2-3")
    template = (ROOT / "templates" / "notepad-says.py").read_bytes()
    assert made["scene"].read_bytes() == template
    assert json.loads(made["fields"].read_text(encoding="utf-8")) == fields
    assert sorted(p.name for p in made["folder"].iterdir()) == ["fields.json", "scene.py"]
    assert text not in made["scene"].read_text(encoding="utf-8")


@pytest.mark.parametrize("text", INJECTIONS)
def test_an_injection_string_in_the_server_variant_is_a_string_literal_and_nothing_else(text):
    fields = {"text": text, "backdrop": "teal"}
    scene = rt.scene_text("notepad-says", fields, True).decode()
    module = ast.parse(scene)
    template = ast.parse((ROOT / "templates" / "notepad-says.py").read_text(encoding="utf-8"))
    assert len(module.body) == len(template.body)
    differing = [i for i, (a, b) in enumerate(zip(module.body, template.body, strict=True))
                 if ast.dump(a) != ast.dump(b)]  # fmt: skip
    assert len(differing) == 1
    call = module.body[differing[0]].value
    assert isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str)
    assert json.loads(call.args[0].value) == fields


def test_ten_kilobytes_of_text_is_refused_and_never_written(desk, data):
    result = desk.ask(fields={"text": "x" * 10240, "backdrop": "teal"}, wait_s=0)
    assert result["code"] == "bad_fields"
    assert not (data / "requests").exists()


def test_a_request_with_a_hostile_text_runs_the_template_copy_and_stores_the_text_in_fields_json(
    desk,
):
    text = '"); import os; os.system("touch /tmp/art98-x")'
    result = desk.ask(fields={"text": text, "backdrop": "teal"})
    assert result["state"] == "done", result
    job = desk.runner.jobs[0]
    assert job["scene"] == (ROOT / "templates" / "notepad-says.py").read_bytes()
    assert json.loads(job["fields"])["text"] == text
    assert not Path("/tmp/art98-x").exists()


def test_a_request_takes_its_turn_in_the_queue_and_answers_done_with_the_gif(desk, data):
    result = desk.ask()
    assert result["ok"] and result["state"] == "done" and result["position"] == 1
    gif = Path(result["gif_path"])
    assert gif == data / "recordings" / "requests" / f"{result['ticket']}.gif"
    assert gif.read_bytes() == GIF_1X1
    assert (gif.with_suffix(".mp4")).is_file()
    assert queue.requests() == []
    assert queue.recent_durations("request")


def test_a_second_request_waits_for_the_first_and_both_end_done(tmp_path):
    hold = threading.Event()
    desk = Desk(tmp_path, Runner(hold=hold))
    first = desk.ask(who="ann", wait_s=0)
    assert first["state"] in {"queued", "running"} and first["position"] == 1
    assert desk.runner.started.wait(WAIT)
    second = desk.ask(who="bob", wait_s=0)
    assert second["state"] == "queued" and second["position"] == 2 and second["eta_s"]
    assert desk.status(second["ticket"], 0)["position"] == 2
    assert len(desk.runner.jobs) == 1  # the second has not started
    hold.set()
    one, two = desk.status(first["ticket"]), desk.status(second["ticket"])
    assert one["state"] == two["state"] == "done"
    assert len(desk.runner.jobs) == 2
    assert two["waited_s"] >= 0 and two["position"] == 2


def test_the_same_requester_cannot_have_two_requests_at_once(tmp_path):
    hold = threading.Event()
    desk = Desk(tmp_path, Runner(hold=hold))
    first = desk.ask(who="ann", wait_s=0)
    assert desk.runner.started.wait(WAIT)
    again = desk.ask(who="ann", wait_s=0)
    assert again["ok"] is False and again["code"] == "requester_busy"
    hold.set()
    assert desk.status(first["ticket"])["state"] == "done"
    assert desk.ask(who="ann")["state"] == "done"  # free again


def test_a_full_queue_refuses_with_queue_full(tmp_path):
    hold = threading.Event()
    desk = Desk(tmp_path, Runner(hold=hold), request_queue_max=2)
    tickets = [desk.ask(who=w, wait_s=0)["ticket"] for w in ("ann", "bob")]
    refused = desk.ask(who="cy", wait_s=0)
    assert refused["ok"] is False and refused["code"] == "queue_full"
    hold.set()
    assert [desk.status(t)["state"] for t in tickets] == ["done", "done"]


def test_the_hourly_cap_for_all_requests_refuses_with_rate_limited(tmp_path):
    desk = Desk(tmp_path, request_per_hour=2)
    assert desk.ask(who="ann")["state"] == "done"
    assert desk.ask(who="bob")["state"] == "done"
    refused = desk.ask(who="cy")
    assert refused["ok"] is False and refused["code"] == "rate_limited"
    assert queue.requests() == []


def test_the_hourly_cap_for_one_requester_refuses_only_that_requester(tmp_path):
    desk = Desk(tmp_path, request_per_requester_hour=1)
    assert desk.ask(who="ann")["state"] == "done"
    assert desk.ask(who="ann")["code"] == "rate_limited"
    assert desk.ask(who="bob")["state"] == "done"


def test_an_old_request_does_not_count_against_the_hourly_cap(tmp_path):
    desk = Desk(tmp_path, request_per_hour=1)
    history.log(
        {"source": "request", "requester": "ann", "ok": True, "t": "2020-01-01T00:00:00+00:00"}
    )
    assert desk.ask(who="ann")["state"] == "done"


def test_an_owner_render_waits_behind_the_running_request_and_a_queued_request_behind_the_owner(
    tmp_path,
):
    hold = threading.Event()
    desk = Desk(tmp_path, Runner(hold=hold))
    desk.ask(who="ann", wait_s=0)
    assert desk.runner.started.wait(WAIT)
    owner = queue.enqueue("render", queue.PRIORITY_OWNER, "owner", "a.py", desk.cfg)
    waiting = desk.ask(who="bob", wait_s=0)
    order = [e["kind"] for e in queue.snapshot()]
    assert order == ["request", "render", "request"]
    assert queue.position(owner) == 2 and waiting["position"] == 3
    queue.finish(owner)
    hold.set()
    assert desk.status(waiting["ticket"])["state"] == "done"


def test_a_ticket_the_session_does_not_know_is_not_found_and_a_bad_one_is_refused(desk):
    assert desk.status("q-1-2-3", 0)["code"] == "not_found"
    assert desk.call("art98_request_status", {"ticket": "../x"})["code"] == "bad_arguments"
    assert (
        desk.call("art98_request_status", {"ticket": "q-1-2-3", "x": 1})["code"] == "bad_arguments"
    )


def test_the_status_of_a_queued_request_carries_the_ticket_position_and_estimate(tmp_path):
    hold = threading.Event()
    desk = Desk(tmp_path, Runner(hold=hold))
    first = desk.ask(who="ann", wait_s=0)
    assert desk.runner.started.wait(WAIT)
    for key in ("ticket", "position", "eta_s", "template"):
        assert first[key] is not None
    hold.set()
    done = desk.status(first["ticket"])
    assert done["ticket"] == first["ticket"] and done["gif_path"]


def test_the_render_uses_the_fixed_gif_options_and_the_request_time_limit(tmp_path):
    desk = Desk(tmp_path, gif_quality="large", render_timeout_s=3000, request_timeout_s=77)
    assert desk.ask()["state"] == "done"
    (used,) = desk.cfgs
    assert used.gif_options == (10, 50, 64)
    assert used.render_timeout_s == 77 and desk.runner.jobs[0]["timeout"] == 77
    assert desk.cfg.gif_options == (15, 75, 256)  # the owner's own settings are not touched


def test_the_fake_cli_runs_the_private_copy_with_the_fixed_options_and_the_scratch_is_gone(
    tmp_path, fake_root, monkeypatch, data
):
    real_which = render.shutil.which
    monkeypatch.setattr(
        render.shutil, "which", lambda n, path=None: None if n == "uv" else real_which(n, path=path)
    )
    desk = Desk(tmp_path, art98_dir=str(fake_root), request_timeout_s=30,
                gif_quality="large")  # fmt: skip
    desk.tc.runner_factory = None
    result = desk.ask()
    assert result["state"] == "done", result
    out = data / "recordings" / "requests"
    argv = json.loads((out / f"{result['ticket']}.mp4.argv").read_text())
    scene = Path(argv[1])
    assert scene.name == "scene.py" and scene.parent.name == result["ticket"]
    assert scene.parent.parent == data / "requests"
    flags = dict(zip(argv[2:], argv[3:], strict=False))
    assert (flags["--gif-fps"], flags["--gif-scale"], flags["--gif-colors"]) == ("10", "0.5", "64")
    assert not scene.parent.exists()


class Scripted(render.SubprocessRunner):
    """The real subprocess runner, with the child replaced by a line of Python."""

    def __init__(self, code: str) -> None:
        self.code = code
        self.seen: list[Path] = []

    def __call__(self, job, on_start):
        self.seen.append(job.scene_path.parent)
        assert job.scene_path.is_file()
        job.argv = [sys.executable, "-c", self.code]
        return super().__call__(job, on_start)


def scripted(tmp_path, fake_root, code, **kw):
    desk = Desk(tmp_path, Scripted(code), art98_dir=str(fake_root), **kw)
    return desk


def test_the_scratch_folder_is_gone_after_a_failed_render(tmp_path, fake_root):
    code = "import sys; print('error: boom', file=sys.stderr); sys.exit(1)"
    desk = scripted(tmp_path, fake_root, code, request_timeout_s=30)
    result = desk.ask()
    assert result["ok"] is False and result["code"] == "render_failed" and "boom" in result["error"]
    assert desk.runner.seen and not desk.runner.seen[0].exists()
    row = history.recent(1)[0]
    assert row["ok"] is False and row["source"] == "request" and row["code"] == "render_failed"
    assert queue.requests() == []


def test_the_scratch_folder_is_gone_and_the_child_is_stopped_after_a_timeout(
    tmp_path, fake_root, data
):
    desk = scripted(tmp_path, fake_root, "import time; time.sleep(60)", request_timeout_s=1)
    began = time.monotonic()
    result = desk.ask()
    assert result["ok"] is False and result["code"] == "timeout"
    assert time.monotonic() - began < 30
    assert not desk.runner.seen[0].exists() and queue.requests() == []
    assert not list((data / "recordings" / "requests").glob("*.gif"))


def test_a_render_that_writes_no_file_is_a_failure_and_leaves_no_scratch(tmp_path, fake_root):
    desk = scripted(tmp_path, fake_root, "print('Wrote nothing')", request_timeout_s=30)
    result = desk.ask()
    assert result["code"] == "render_failed" and not desk.runner.seen[0].exists()


def test_a_gif_over_8_mb_is_too_large_and_is_not_kept(tmp_path, data):
    desk = Desk(tmp_path, Runner(gif=b"G" * (8 * 1024 * 1024 + 1)))
    result = desk.ask()
    assert result["ok"] is False and result["code"] == "too_large"
    out = data / "recordings" / "requests"
    assert not list(out.glob("*.gif")) and not list(out.glob("*.mp4"))
    assert not desk.runner.jobs[0]["folder"].exists()
    assert history.recent(1)[0]["code"] == "too_large"


def test_a_gif_of_exactly_8_mb_is_handed_back(tmp_path):
    desk = Desk(tmp_path, Runner(gif=b"G" * (8 * 1024 * 1024)))
    assert desk.ask()["state"] == "done"


def test_a_scratch_folder_an_earlier_process_left_behind_is_swept_on_the_next_request(desk, data):
    old = data / "requests" / "q-1-2-3"
    old.mkdir(parents=True)
    os.utime(old, (1, 1))
    fresh = data / "requests" / "q-4-5-6"
    fresh.mkdir()
    assert desk.ask()["state"] == "done"
    assert not old.exists() and fresh.exists()


def test_with_copy_to_cwd_a_gif_lands_in_art98_out_when_the_folder_is_in_no_repository(desk):
    result = desk.ask()
    assert result["gif_in_cwd"] == f"art98-out/{result['ticket']}.gif"
    assert (desk.work / result["gif_in_cwd"]).read_bytes() == GIF_1X1


@requires_git
def test_inside_any_git_repository_the_copy_is_skipped_with_a_note(tmp_path, new_repo):
    desk = Desk(tmp_path)
    desk.tc.cwd = str(new_repo("someone-elses"))
    result = desk.ask()
    assert result["state"] == "done" and "gif_in_cwd" not in result
    assert "git repository" in result["note"] and Path(result["gif_path"]).is_file()
    assert not (tmp_path / "someone-elses" / "art98-out").exists()


def test_without_copy_to_cwd_nothing_is_copied_and_no_note_is_made(desk):
    result = desk.ask(copy_to_cwd=False)
    assert "gif_in_cwd" not in result and "note" not in result
    assert not (desk.work / "art98-out").exists()


def test_the_history_line_has_source_request_the_template_and_the_digest_and_no_commit(desk):
    result = desk.ask(who="ann")
    row = history.recent(1)[0]
    assert row["source"] == "request" and row["ok"] is True and row["requester"] == "ann"
    assert row["template"] == "notepad-says"
    assert row["fields_digest"] == rt.digest(NOTE)
    assert row["commit"] is None and row["project"] is None and row["branch"] is None
    assert row["gif"] == f"requests/{result['ticket']}.gif"
    assert row["recording"] == f"requests/{result['ticket']}.mp4"
    assert NOTE["text"] not in json.dumps(row)


def test_the_digest_is_the_same_for_the_same_fields_in_any_order():
    assert rt.digest({"text": "a", "backdrop": "teal"}) == rt.digest(
        {"backdrop": "teal", "text": "a"}
    )
    assert rt.digest({"text": "a", "backdrop": "teal"}) != rt.digest(
        {"text": "b", "backdrop": "teal"}
    )


def test_with_the_render_server_a_request_sends_one_file_with_the_fields_inside(
    tmp_path, fake_server, monkeypatch
):
    server = fake_server("ok")
    made: list[Config] = []

    def make_gif(video, gif, cfg):
        made.append(cfg)
        gif.write_bytes(GIF_1X1)
        return True

    monkeypatch.setattr(remote, "make_gif", make_gif)
    desk = Desk(tmp_path, render_target="server", render_server_url=server.url,
                request_timeout_s=60)  # fmt: skip
    desk.tc.runner_factory = None
    result = desk.ask(fields={"text": '"""x {y} %s', "backdrop": "navy"})
    assert result["ok"] and result["state"] == "done", result
    posted = [r for r in server.requests if r["method"] == "POST"]
    assert len(posted) == 1 and posted[0]["filename"] == "scene.py"
    scene = posted[0]["fields"]["scene"].decode()
    assert "fields.json" not in scene.replace(rt.FIELDS_LINE, "")
    assignment = next(
        n for n in ast.parse(scene).body
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "FIELDS"
    )  # fmt: skip
    literal = ast.literal_eval(assignment.value.args[0])
    assert json.loads(literal) == {"text": '"""x {y} %s', "backdrop": "navy"}
    assert made[0].gif_options == (10, 50, 64)
    assert Path(result["gif_path"]).is_file()
    row = history.recent(1)[0]
    assert row["source"] == "request" and row["target"] == "server" and row["commit"] is None


def test_with_the_render_server_and_no_gif_the_request_says_so(
    tmp_path, fake_server, monkeypatch, data
):
    server = fake_server("ok")
    monkeypatch.setattr(remote, "make_gif", lambda video, gif, cfg: False)
    desk = Desk(tmp_path, render_target="server", render_server_url=server.url)
    desk.tc.runner_factory = None
    result = desk.ask()
    assert result["ok"] is False and result["code"] == "no_gif"
    assert not list((data / "requests").glob("*"))


def test_a_server_that_fails_gives_a_failed_request_and_no_scratch(tmp_path, fake_server, data):
    server = fake_server("fail")
    desk = Desk(tmp_path, render_target="server", render_server_url=server.url)
    desk.tc.runner_factory = None
    result = desk.ask()
    assert result["ok"] is False and result["code"] == "remote_failed"
    assert not list((data / "requests").glob("*"))


def test_with_the_render_server_a_request_needs_no_local_vm_and_no_art98_checkout(
    tmp_path, fake_server, monkeypatch
):
    server = fake_server("ok")
    monkeypatch.setattr(remote, "make_gif", lambda v, g, c: (g.write_bytes(GIF_1X1), True)[1])
    desk = Desk(tmp_path, render_target="server", render_server_url=server.url, 
                art98_dir="")  # fmt: skip
    desk.tc.runner_factory = None
    assert desk.ask()["state"] == "done"


def test_a_queued_request_shows_in_the_backends_status_without_the_requesters_name(tmp_path, data):
    hold = threading.Event()
    desk = Desk(tmp_path, Runner(hold=hold))
    desk.ask(who="ann", wait_s=0)
    assert desk.runner.started.wait(WAIT)
    desk.ask(who="bob-the-secret-name", wait_s=0)
    backend = routes.Backend(load_config=lambda: desk.cfg)
    data = backend.status()
    assert [(r["state"], r["position"], r["template"]) for r in data["requests"]] == [
        ("running", 1, "notepad-says"),
        ("waiting", 2, "notepad-says"),
    ]
    assert "bob-the-secret-name" not in json.dumps(data)
    hold.set()


def test_the_backends_status_has_an_empty_request_list_when_nothing_is_queued(desk):
    backend = routes.Backend(load_config=lambda: desk.cfg)
    assert backend.status()["requests"] == []
