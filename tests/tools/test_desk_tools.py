"""The desk tools against FakeDesk: shapes, screenshots, gates, token safety, refusals."""

from __future__ import annotations

import json

import pytest

from art98_crew import render, tools
from art98_crew.config import Config

TOKEN = "tok-9d1e-super-secret"


@pytest.fixture
def env(data, tool_context, write_config, fake_desk):
    write_config(vm_token=TOKEN)
    tc = tool_context(desk_factory=lambda cfg: fake_desk)
    return tc, fake_desk, data


def run(tc, name, args=None):
    return tools.call(name, {} if args is None else args, tc)


def test_status_through_the_fake_desk_reports_running_and_never_the_token(env):
    tc, fake, _ = env
    result, png = run(tc, "art98_status")
    assert png is None and result["ok"] and "desk" not in result and result["vm"] == "running"
    assert result["connected"] is True and result["art98"]["version"] == "fake"
    assert TOKEN not in json.dumps(result)
    assert fake.sessions_entered == 0


def test_a_screenshot_returns_the_text_and_one_png(env):
    tc, fake, data = env
    result, png = run(tc, "art98_screenshot")
    assert result == {"ok": True, "size": [640, 480], "cursor": [320, 240]}
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_a_saved_screenshot_gets_a_bare_name_in_the_screenshots_folder(env):
    tc, _, data = env
    first, _ = run(tc, "art98_screenshot", {"save": True})
    second, _ = run(tc, "art98_screenshot", {"save": True})
    assert first["saved"] != second["saved"]
    assert (data / "screenshots" / first["saved"]).read_bytes()[:4] == b"\x89PNG"
    assert first["path"].endswith(first["saved"])


@pytest.mark.parametrize(
    ("argument", "expect_image"),
    [(None, True), (True, True), (False, False)],
)
def test_screenshot_after_follows_the_call_and_is_on_by_default(env, argument, expect_image):
    tc, _, data = env
    args = {"x": 10, "y": 10}
    if argument is not None:
        args["screenshot_after"] = argument
    result, png = run(tc, "art98_click", args)
    assert result["ok"] and (png is not None) == expect_image
    assert ("size" in result) == expect_image


def test_every_action_tool_answers_with_its_keys(env):
    tc, fake, _ = env
    opened, png = run(tc, "art98_open", {"program": "notepad.exe"})
    assert opened["opened"] == "notepad.exe" and opened["windows"][0]["title"].endswith("Notepad")
    assert png is not None
    assert run(tc, "art98_click", {"x": 5, "y": 6, "button": "right", "double": True})[0][
        "clicked"
    ] == [5, 6]
    assert run(tc, "art98_type", {"text": "hello"})[0]["typed"] == 5
    assert run(tc, "art98_key", {"keys": "alt+f4 enter"})[0]["pressed"] == ["alt+f4", "enter"]
    windows, png = run(tc, "art98_windows")
    assert png is None and len(windows["windows"]) == 1
    reverted, png = run(tc, "art98_revert")
    assert reverted["reverted"] == "ready" and png is not None
    assert fake.sessions_entered == fake.sessions_exited


def test_windows_and_actions_and_status_never_return_an_image(env):
    tc, _, _ = env
    for name in ("art98_windows", "art98_actions", "art98_status"):
        assert run(tc, name)[1] is None


def test_a_click_outside_the_screen_says_the_screen_size(env):
    tc, _, _ = env
    result, png = run(tc, "art98_click", {"x": 9999, "y": 5})
    assert result["ok"] is False and result["code"] == "bad_arguments"
    assert "640x480" in result["error"] and png is None


def test_typing_an_accented_letter_is_refused_before_any_key(env):
    tc, fake, _ = env
    result, _ = run(tc, "art98_type", {"text": "caf\u00e9"})
    assert result["ok"] is False and result["code"] == "bad_arguments"
    assert fake.calls == []


def test_more_than_300_characters_is_refused_before_any_desk_call(env):
    tc, fake, _ = env
    assert run(tc, "art98_type", {"text": "x" * 300})[0]["ok"]
    fake.calls.clear()
    result, _ = run(tc, "art98_type", {"text": "x" * 301})
    assert result["ok"] is False and result["code"] == "bad_arguments"
    assert fake.calls == []


def test_win32_is_disabled_by_default_and_the_fake_sees_no_call(env, write_config):
    tc, fake, data = env
    args = {"dll": "user32", "function": "MessageBeep", "args": [0]}
    result, _ = run(tc, "art98_win32", args)
    assert result["ok"] is False and result["code"] == "disabled"
    assert "Allow Win32 calls" in result["error"] and fake.calls == []
    write_config(allow_win32=True)
    ok, png = run(tc, "art98_win32", args)
    assert ok == {"ok": True, "value": 0} and png is None
    assert [c[0] for c in fake.calls] == ["win32"]


def test_win32_arguments_must_be_integers_and_strings(env, write_config):
    tc, fake, data = env
    write_config(allow_win32=True)
    result, _ = run(tc, "art98_win32", {"dll": "user32", "function": "F", "args": [1.5]})
    assert result["code"] == "bad_arguments" and fake.calls == []


def test_the_action_log_lists_actions_oldest_first_and_a_revert_clears_it(env):
    tc, _, _ = env
    run(tc, "art98_open", {"program": "notepad.exe"})
    run(tc, "art98_type", {"text": "x" * 250})
    run(tc, "art98_click", {"x": 1, "y": 2})
    log, _ = run(tc, "art98_actions")
    assert [a["tool"] for a in log["actions"]] == ["open", "type", "click"] and log["count"] == 3
    assert log["actions"][1]["args"]["text_len"] == 250
    assert run(tc, "art98_actions", {"limit": 1})[0]["actions"][0]["tool"] == "click"
    run(tc, "art98_revert")
    after, _ = run(tc, "art98_actions")
    assert [a["tool"] for a in after["actions"]] == ["revert"]


def test_a_failed_action_is_logged_as_not_ok(env):
    tc, fake, _ = env
    fake.fail_next("guest_error", "the guest said no")
    result, _ = run(tc, "art98_click", {"x": 1, "y": 1})
    assert result["code"] == "guest_error"
    assert run(tc, "art98_actions")[0]["actions"][0]["ok"] is False


def test_a_failed_revert_does_not_clear_the_log(env):
    tc, fake, _ = env
    run(tc, "art98_key", {"keys": "enter"})
    fake.fail_next("busy", "the VM is busy")
    assert run(tc, "art98_revert")[0]["code"] == "busy"
    assert [a["tool"] for a in run(tc, "art98_actions")[0]["actions"]] == ["key", "revert"]


def test_an_after_screenshot_that_fails_does_not_fail_the_action(env):
    tc, fake, _ = env
    original = fake.screenshot

    def flaky(**kw):
        fake.fail_next("busy", "busy now")
        return original(**kw)

    fake.screenshot = flaky
    result, png = run(tc, "art98_click", {"x": 3, "y": 3})
    assert result["ok"] and png is None and result["screenshot_error"] == "busy now"


def test_a_busy_vm_answers_busy_with_the_code(env):
    tc, fake, _ = env
    fake.busy_for(1)
    result, _ = run(tc, "art98_screenshot")
    assert result["ok"] is False and result["code"] == "busy"


def test_open_refuses_control_characters_and_long_commands(env):
    tc, fake, _ = env
    assert run(tc, "art98_open", {"program": "a\x00b"})[0]["code"] == "bad_arguments"
    assert run(tc, "art98_open", {"program": "x" * 261})[0]["code"] == "bad_arguments"
    assert fake.calls == []


@pytest.mark.parametrize(
    "call",
    [
        ("art98_click", {"x": 1, "y": 1}),
        ("art98_type", {"text": "a"}),
        ("art98_key", {"keys": "enter"}),
        ("art98_open", {"program": "notepad.exe"}),
        ("art98_revert", {}),
        ("art98_screenshot", {}),
        ("art98_windows", {}),
    ],
)
def test_the_token_never_appears_in_a_result_even_when_a_message_carries_it(env, call):
    tc, fake, _ = env
    name, args = call
    fake.fail_next("guest_error", f"the guest rejected token {TOKEN} for you")
    result, png = tools.call(name, args, tc)
    assert result["ok"] is False and png is None
    assert TOKEN not in json.dumps(result)
    assert "***" in result["error"]


def test_a_token_in_a_successful_window_title_is_scrubbed_too(env):
    tc, fake, _ = env
    run(tc, "art98_open", {"program": f"{TOKEN}.exe"})
    assert TOKEN not in json.dumps(run(tc, "art98_windows")[0])


def call(tc, name, args=None):
    return tools.call(name, args or {}, tc)[0]


def test_a_refusal_names_the_settings_tab_label_and_never_a_cli_command(tmp_path, fake_context):
    tc = fake_context(tmp_path)
    off = call(tc, "art98_render", {"animation": "a.py"})
    assert off["code"] == "disabled" and off["setting"] == "allow_render"
    assert "Allow renders on this PC" in off["error"] and "Settings tab" in off["error"]
    assert "kirocrew" not in off["error"] and "allow_render" not in off["error"]
    win32 = call(tc, "art98_win32", {"dll": "user32", "function": "Beep", "args": []})
    assert win32["code"] == "disabled" and "Allow Win32 calls" in win32["error"]
    assert "kirocrew" not in win32["error"]


def test_a_not_approved_refusal_carries_the_digest_in_the_sentence_and_in_its_own_field():
    digest = "d" * 64
    text = render.NOT_APPROVED.format(name="a.py", digest=digest, runs=render.RUNS_LOCAL)
    assert digest in text and "Scene Scripts tab" in text and "kirocrew" not in text


def test_a_section_refusal_from_art98_becomes_a_sentence_without_the_code():
    for raw, code in (
        ("error: no capture for section intro", "no_capture"),
        ("error: this starts from a capture made before the helper changed", "stale_capture"),
    ):  # fmt: skip
        got_code, message = render.parse_failure("", raw)
        assert got_code == code and code not in message
        assert "Ask the owner before you run one" in message


def test_an_unset_checkout_says_to_use_the_settings_tab():
    from art98_crew import art98_api
    from art98_crew.errors import ToolError

    try:
        art98_api.checkout_root(Config())
    except ToolError as error:
        assert "kirocrew" not in error.message and "Settings tab" in error.message
    else:
        raise AssertionError("an empty art98_dir must be refused")
