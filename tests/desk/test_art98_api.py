"""The adapter against the fake art98 tree: loading, tokens, settings, `work/` and the real desk."""

from __future__ import annotations

import builtins
import os
import sys
import types
from pathlib import Path

import pytest

from art98_crew import activity, art98_api, tools
from art98_crew.config import Config
from art98_crew.desk import Art98Desk
from art98_crew.errors import ToolError
from tests.fakes.art98_env import TOKEN, counts, log_lines
from tests.git_env import make_repo, requires_git


def desk_for(cfg: Config) -> Art98Desk:
    return Art98Desk(lambda: cfg)


def test_art98_loads_from_the_folder_named_in_the_settings(fake_root, fake_cfg):
    cfg = fake_cfg()
    art = art98_api.load(cfg)
    assert sys.dont_write_bytecode is True
    assert Path(sys.modules["art98"].__file__).resolve().is_relative_to(fake_root)
    assert art98_api.load(cfg) is art
    assert art.KEY_HOLD_MS == 40


def test_no_art98_dir_says_not_configured_and_points_at_the_settings_tab():
    with pytest.raises(ToolError) as caught:
        art98_api.load(Config())
    assert caught.value.code == "not_configured"
    assert caught.value.extra["setting"] == "art98_dir"
    assert "art98 checkout" in caught.value.message and "Settings tab" in caught.value.message
    assert "kirocrew" not in caught.value.message


def test_a_folder_without_core_art98_is_not_configured(tmp_path):
    with pytest.raises(ToolError) as caught:
        art98_api.load(Config(art98_dir=str(tmp_path)))
    assert caught.value.code == "not_configured"


def test_other_tools_still_work_when_art98_is_not_configured(tool_context):
    tc = tool_context(load_config=lambda: Config())
    assert tools.call("art98_help", {"topic": "scenes"}, tc)[0]["ok"]
    status = tools.call("art98_status", {}, tc)[0]
    assert (
        status["ok"]
        and status["vm"] == "unknown"
        and "art98 checkout" in " ".join(status["problems"])
    )
    shot = tools.call("art98_screenshot", {}, tc)[0]
    assert shot["code"] == "not_configured"


def test_a_checkout_that_needs_a_newer_python_is_refused(fake_root, fake_cfg):
    (fake_root / "pyproject.toml").write_text('[project]\nrequires-python = ">=3.99"\n')
    with pytest.raises(ToolError) as caught:
        art98_api.load(fake_cfg())
    assert caught.value.code == "python_too_old" and "3.99" in caught.value.message
    assert "art98" not in sys.modules


def test_an_art98_already_loaded_from_elsewhere_is_a_conflict_naming_both_paths(
    fake_root, tmp_path, monkeypatch, fake_cfg
):
    other = tmp_path / "elsewhere" / "art98"
    other.mkdir(parents=True)
    module = types.ModuleType("art98")
    module.__file__ = str(other / "__init__.py")
    monkeypatch.setitem(sys.modules, "art98", module)
    with pytest.raises(ToolError) as caught:
        art98_api.load(fake_cfg())
    assert caught.value.code == "art98_conflict"
    assert str(other) in caught.value.message and str(fake_root) in caught.value.message


def test_an_art98_that_would_be_found_on_the_path_is_a_conflict(tmp_path, monkeypatch, fake_cfg):
    other = tmp_path / "site" / "art98"
    other.mkdir(parents=True)
    (other / "__init__.py").write_text("")
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    with pytest.raises(ToolError) as caught:
        art98_api.load(fake_cfg())
    assert caught.value.code == "art98_conflict" and str(other) in caught.value.message


def test_the_working_folder_is_restored_after_an_exception(fake_root, fake_cfg):
    art = art98_api.load(fake_cfg())
    before = os.getcwd()
    with pytest.raises(RuntimeError), art.cwd():
        assert os.getcwd() == str(fake_root.resolve())
        raise RuntimeError("boom")
    assert os.getcwd() == before


def test_client_dir_is_where_art98_toml_is_read(tmp_path, fake_cfg):
    client = tmp_path / "client"
    client.mkdir()
    (client / "art98.toml").write_text('[vm]\nwork = "elsewhere"\n')
    art = art98_api.load(fake_cfg(client_dir=str(client)))
    assert art.settings_load(fake_cfg(client_dir=str(client))).work == "elsewhere"
    assert art.settings_load(fake_cfg()).work == "work"


def test_the_vm_token_setting_becomes_the_sessions_token(tmp_path, fake_cfg):
    cfg = fake_cfg()
    art = art98_api.load(cfg)
    assert art.with_token(art.settings_load(cfg), cfg).token == TOKEN
    desk_for(cfg).click(5, 5)
    assert "token given" in log_lines(tmp_path)


def test_no_token_and_no_token_file_says_no_token_and_never_attaches(tmp_path, fake_cfg):
    cfg = fake_cfg(vm_token="")
    with pytest.raises(ToolError) as caught:
        desk_for(cfg).screenshot()
    assert caught.value.code == "no_token" and "VM token" in caught.value.message
    assert counts(tmp_path) == (0, 0) and not log_lines(tmp_path)


def test_a_token_file_inside_work_is_refused_with_the_move_it_sentence(
    fake_root, tmp_path, fake_cfg
):
    (fake_root / "art98.toml").write_text('[vm]\ntoken_file = "work/vm.token"\n')
    cfg = fake_cfg(vm_token="")
    with pytest.raises(ToolError) as caught:
        desk_for(cfg).click(1, 1)
    assert caught.value.code == "no_token" and "Move the file" in caught.value.message
    assert not log_lines(tmp_path)


def test_a_token_file_outside_work_is_left_for_art98_to_read(fake_root, tmp_path, fake_cfg):
    outside = tmp_path / "mine" / "token.txt"
    outside.parent.mkdir()
    outside.write_text("owner-file-token\n")
    (fake_root / "art98.toml").write_text(f'[vm]\ntoken_file = "{outside}"\n')
    cfg = fake_cfg(vm_token="")
    art = art98_api.load(cfg)
    assert art.token_state(art.settings_load(cfg), cfg) == "file"
    desk_for(cfg).click(1, 1)
    assert counts(tmp_path) == (1, 1) and "token none" in log_lines(tmp_path)


@pytest.fixture
def tracer(monkeypatch):
    seen: list[str] = []

    def wrap(fn):
        def inner(path, *a, **k):
            if isinstance(path, str | bytes | os.PathLike):
                seen.append(os.fsdecode(path))
            return fn(path, *a, **k)

        return inner

    monkeypatch.setattr(builtins, "open", wrap(builtins.open))
    monkeypatch.setattr(os, "open", wrap(os.open))
    monkeypatch.setattr(os, "scandir", wrap(os.scandir))
    monkeypatch.setattr(os, "listdir", wrap(os.listdir))
    original = Path.open

    def path_open(self, *a, **k):
        seen.append(str(self))
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "open", path_open)
    return seen


def test_nothing_under_work_is_opened_listed_or_read(fake_root, tracer, fake_cfg):
    work = str(fake_root / "work")
    refused = fake_cfg(vm_token="")
    (fake_root / "art98.toml").write_text('[vm]\ntoken_file = "work/vm.token"\n')
    with pytest.raises(ToolError):
        desk_for(refused).screenshot()
    desk_for(refused).status()
    (fake_root / "art98.toml").unlink()
    cfg = fake_cfg()
    desk = desk_for(cfg)
    desk.status()
    desk.screenshot()
    desk.click(2, 2)
    desk.type_text("hi")
    desk.key("enter")
    desk.windows()
    desk.open("notepad.exe")
    desk.revert()
    art98_api.child_env(cfg)
    art98_api.load(cfg).version_info()
    assert any("art98_root" in p for p in tracer)
    assert [p for p in tracer if p.startswith(work)] == []


@requires_git
def test_the_version_comes_from_pyproject_and_the_commit_from_git(fake_root, fake_cfg):
    make_repo(fake_root, {"a.txt": "x"})
    art = art98_api.load(fake_cfg())
    info = art.version_info()
    assert info["version"] == "9.9.9" and info["dir"] == str(fake_root)
    assert len(info["commit"]) >= 4
    assert art.version_info() is info


def test_the_version_is_unknown_without_git(fake_cfg):
    info = art98_api.load(fake_cfg()).version_info()
    assert info["commit"] is None and info["version"] == "9.9.9"


def test_the_child_environment_holds_only_the_allowed_variables(fake_root, monkeypatch, fake_cfg):
    monkeypatch.setenv("CANARY_SECRET", "x")
    monkeypatch.setenv("TZ", "UTC")
    env = art98_api.child_env(fake_cfg())
    assert "CANARY_SECRET" not in env
    allowed = {"PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "XDG_RUNTIME_DIR", "PYTHONPATH",
               "PYTHONDONTWRITEBYTECODE", "ART98_TOKEN"}  # fmt: skip
    assert set(env) <= allowed
    assert env["PYTHONPATH"] == str(fake_root / "core") and env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert env["ART98_TOKEN"] == TOKEN
    assert "ART98_TOKEN" not in art98_api.child_env(fake_cfg(vm_token=""))


def test_the_runtime_dir_falls_back_to_the_per_user_folder_when_it_exists(monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    art98_api.runtime_dir_fallback()
    expected = Path(f"/run/user/{os.getuid()}")
    assert os.environ.get("XDG_RUNTIME_DIR") == (str(expected) if expected.is_dir() else None)


def test_status_reports_a_paused_vm_with_the_snapshot_vnc_and_version(fake_art_desk):
    desk = fake_art_desk()
    desk.check_engine()  # the VNC address is an engine fact: only an explicit check fetches it
    status = desk.status()
    assert status["connected"] and status["vm"] == "paused" and status["ready_snapshot"]
    assert status["vnc"] == "127.0.0.1:5901" and status["art98"]["version"] == "9.9.9"
    assert status["token"] == "set" and status["problems"] == []


def test_the_vnc_address_setting_overrides_what_art98_reports(fake_art_desk):
    assert fake_art_desk(vnc_address="127.0.0.1:5999").status()["vnc"] == ("127.0.0.1:5999")


def test_status_names_a_busy_vm_held_by_another_client_and_a_stale_image(
    tmp_path, fake_art_desk, fake_flag
):
    (tmp_path / "busy").write_text("")
    fake_flag("STALE", "1")
    desk = fake_art_desk()
    desk.check_engine()
    status = desk.status()
    assert status["vm"] == "busy" and status["activity"]["kind"] == "another client"
    assert any("--rebuild" in p for p in status["problems"])


def test_status_names_a_render_of_this_app_when_activity_says_so(tmp_path, fake_art_desk):
    (tmp_path / "busy").write_text("")
    activity.mark("render", "intro.py", pid=os.getpid())
    status = fake_art_desk().status()
    assert status["activity"]["kind"] == "render" and status["activity"]["name"] == "intro.py"


def test_status_without_a_token_says_missing_and_does_not_attach(tmp_path, fake_art_desk):
    status = fake_art_desk(vm_token="").status()
    assert status["vm"] == "none" and status["connected"] is False
    assert any("VM token" in p for p in status["problems"]) and not log_lines(tmp_path)


def test_status_is_cached_for_two_seconds(tmp_path, fake_art_desk):
    desk = fake_art_desk()
    first = desk.status()
    (tmp_path / "busy").write_text("")
    assert desk.status() is first


def test_a_screenshot_returns_a_png_with_its_size_and_the_cursor(tmp_path, data, fake_art_desk):
    shot = fake_art_desk().screenshot()
    assert (shot.width, shot.height) == (640, 480) and shot.png[:4] == b"\x89PNG"
    assert shot.cursor == (320, 240)
    assert not list((data / "tmp").iterdir())
    assert counts(tmp_path) == (1, 1)


def test_the_actions_press_and_pace_keys_as_art98_does(tmp_path, fake_art_desk):
    desk = fake_art_desk()
    assert desk.click(10, 20, "right", True)["clicked"] == [10, 20]
    assert desk.type_text("Hi\n")["typed"] == 3
    assert desk.key("ctrl+a enter")["pressed"] == ["ctrl+a", "enter"]
    lines = log_lines(tmp_path)
    assert "call user32.SetCursorPos (10, 20)" in lines
    assert sum(1 for line in lines if line.startswith("call user32.mouse_event")) == 4
    assert [line for line in lines if line.startswith("keys")][:3] == [
        "keys shift h",
        "keys i",
        "keys ret",
    ]
    assert lines.count("sync") == 3


def test_a_click_outside_the_guest_screen_names_its_size(tmp_path, fake_art_desk):
    with pytest.raises(ToolError) as caught:
        fake_art_desk().click(640, 0)
    assert caught.value.code == "bad_arguments" and "640x480" in caught.value.message
    assert counts(tmp_path) == (1, 1)


def test_a_character_the_keyboard_cannot_type_is_refused_before_any_attach(tmp_path, fake_art_desk):
    with pytest.raises(ToolError) as caught:
        fake_art_desk().type_text("caf\u00e9")
    assert caught.value.code == "bad_arguments"
    assert not log_lines(tmp_path)


def test_an_unknown_key_name_is_refused_before_any_attach(tmp_path, fake_art_desk):
    with pytest.raises(ToolError) as caught:
        fake_art_desk().key("ctrl+bad-key")
    assert caught.value.code == "bad_arguments" and not log_lines(tmp_path)


def test_windows_lists_only_visible_titled_windows(fake_art_desk):
    rows = fake_art_desk().windows()
    assert [r["title"] for r in rows] == ["Untitled - Notepad"]
    assert set(rows[0]) == {"hwnd", "class", "title", "rect", "visible", "pid"}


def test_open_spawns_and_lists_windows_and_win32_returns_a_value(tmp_path, fake_art_desk):
    desk = fake_art_desk()
    out = desk.open("notepad.exe")
    assert out["pid"] == 77 and out["windows"][0]["title"].endswith("Notepad")
    assert desk.win32("user32", "MessageBeep", [0]) == {"value": 0}
    assert "spawn notepad.exe" in log_lines(tmp_path)


def test_revert_attaches_with_revert_and_the_token_never_shows_in_a_failure(
    tmp_path, fake_art_desk, fake_flag
):
    desk = fake_art_desk()
    assert desk.revert() == {"reverted": "ready"}
    assert "enter revert=True" in log_lines(tmp_path)
    fake_flag("FAIL_KEY", "1")
    fake_flag("LEAK", "1")
    with pytest.raises(ToolError) as caught:
        desk.key("enter")
    assert TOKEN not in caught.value.message and "***" in caught.value.message


def test_the_real_desk_through_the_tools_never_leaks_the_token(
    fake_root, data, tool_context, fake_flag
):
    import json

    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(json.dumps({"art98_dir": str(fake_root), "vm_token": TOKEN}))
    fake_flag("FAIL_KEY", "1")
    fake_flag("LEAK", "1")
    tc = tool_context()
    for name, args in (("art98_type", {"text": "a"}), ("art98_key", {"keys": "enter"})):
        result, _ = tools.call(name, args, tc)
        assert result["ok"] is False and TOKEN not in json.dumps(result)
    status = tools.call("art98_status", {}, tc)[0]
    assert TOKEN not in json.dumps(status) and status["token"] == "set"


def engine_calls(tmp_path: Path) -> int:
    return sum(1 for line in log_lines(tmp_path) if line.startswith("engine "))


def test_status_polls_make_no_engine_call_and_keep_the_socket_facts(tmp_path, fake_cfg):
    cfg = fake_cfg()
    for _ in range(25):
        status = Art98Desk(lambda: cfg).status()  # a new desk each time skips the 2 s cache
    assert engine_calls(tmp_path) == 0
    assert status["connected"] and status["vm"] == "paused" and status["ready_snapshot"]
    assert status["vnc"] is None and status["image_stale"] is False
    assert status["engine"] == {"checked": False}
    art = art98_api.load(cfg)
    info = art.status(art.with_token(art.settings_load(cfg), cfg))
    assert engine_calls(tmp_path) == 0
    assert info["running"] and info["snapshots"] == ["ready"] and info["started_at"]
    assert info["vnc"] is None and info["container"] is None and info["image_stale"] is False


def test_polls_with_the_real_call_shape_give_socket_facts_and_no_type_error(tmp_path, fake_cfg):
    cfg = fake_cfg()
    art = art98_api.load(cfg)
    settings = art.with_token(art.settings_load(cfg), cfg)
    for _ in range(5):
        info = art.status(settings)  # the fake calls the engine object itself, like compose.run
        assert info["running"] and info["snapshots"] == ["ready"] and info["container"] is None
    assert engine_calls(tmp_path) == 0
    facts = art.engine_check(settings)
    assert facts["ok"] is True and facts["container"] == "abc123"
    assert engine_calls(tmp_path) == 3


def test_a_stand_in_engine_that_cannot_be_called_fails_like_the_real_library(fake_cfg):
    art = art98_api.load(fake_cfg())
    with pytest.raises(TypeError):
        art.service.status(None, engine=object())
    with pytest.raises(art.host.ContainerError):
        art98_api._NoEngine(art.host.ContainerError)("ps")


def test_a_failing_art98_status_still_gives_the_desk_an_unknown_answer(monkeypatch, fake_cfg):
    cfg = fake_cfg()

    def broken(self, settings):
        raise TypeError("object is not callable")

    monkeypatch.setattr(art98_api.Art98, "status", broken)
    status = Art98Desk(lambda: cfg).status()  # an answer, never an exception or a hang
    assert status["vm"] == "unknown" and "TypeError" in status["note"]


def test_an_explicit_engine_check_asks_the_engine_once_and_polls_then_use_the_answer(
    tmp_path, fake_cfg, fake_art_desk, fake_flag
):
    fake_flag("STALE", "1")
    desk = fake_art_desk()
    desk.status()
    facts = desk.check_engine()
    assert facts["ok"] is True and engine_calls(tmp_path) == 3  # ps, port, created: one status
    for _ in range(10):
        status = Art98Desk(lambda: fake_cfg()).status()
    assert engine_calls(tmp_path) == 3
    assert status["vnc"] == "127.0.0.1:5901" and status["image_stale"] is True
    assert status["engine"]["checked"] and status["engine"]["ok"]
    assert any("--rebuild" in p for p in status["problems"])


def test_a_failed_engine_check_is_remembered_and_not_retried_until_the_owner_asks_again(
    tmp_path, fake_cfg, fake_flag
):
    fake_flag("ENGINE", "deny")
    cfg = fake_cfg()
    desk = desk_for(cfg)
    assert desk.check_engine()["ok"] is False
    after_first = engine_calls(tmp_path)
    assert after_first == 1  # the first refusal ends the attempt
    for _ in range(10):
        status = Art98Desk(lambda: cfg).status()
    assert engine_calls(tmp_path) == after_first
    assert status["engine"]["checked"] and status["engine"]["ok"] is False
    assert status["connected"] and status["vnc"] is None and status["image_stale"] is False
    assert not any("--rebuild" in p for p in status["problems"])
    desk.check_engine()
    assert engine_calls(tmp_path) == after_first + 1


def test_the_vnc_setting_still_gives_the_address_when_the_engine_was_never_asked(
    tmp_path, fake_cfg
):
    cfg = fake_cfg(vnc_address="127.0.0.1:5999")
    assert desk_for(cfg).status()["vnc"] == "127.0.0.1:5999"
    assert engine_calls(tmp_path) == 0


def test_the_refresh_route_and_the_settings_check_each_ask_the_engine_once(tmp_path, fake_cfg):
    from art98_crew.routes import Backend

    backend = Backend(lambda: fake_cfg(), desk_factory=lambda cfg: Art98Desk(lambda: cfg))
    for _ in range(5):
        backend.forget_status()
        backend.status()
    assert engine_calls(tmp_path) == 0
    backend.check_engine()
    assert engine_calls(tmp_path) == 3
    from art98_crew import settings_check

    row = settings_check.run(backend, "vm")[0]
    assert row["ok"] is True and engine_calls(tmp_path) == 6
    backend.status()
    assert engine_calls(tmp_path) == 6


def test_with_the_server_as_target_a_missing_token_is_not_a_status_problem(fake_cfg):
    local = Art98Desk(lambda: fake_cfg(vm_token="")).status()
    assert any("No VM token" in p for p in local["problems"])
    server = Art98Desk(lambda: fake_cfg(vm_token="", render_target="server")).status()
    assert server["problems"] == []
