"""Every attach is released: enter and exit counts match on every path, activity is cleared."""

from __future__ import annotations

import pytest

from art98_crew import activity
from art98_crew.errors import ToolError
from tests.fakes.art98_env import counts


def test_a_successful_click_releases_the_vm(tmp_path, fake_art_desk):
    fake_art_desk().click(5, 5)
    assert counts(tmp_path) == (1, 1) and activity.read() is None


def test_a_guest_error_in_the_middle_of_typing_releases_the_vm(tmp_path, fake_art_desk, fake_flag):
    fake_flag("FAIL_KEY", "3")
    with pytest.raises(ToolError) as caught:
        fake_art_desk().type_text("abcdef")
    assert caught.value.code == "guest_error" and "dropped a key" in caught.value.message
    assert counts(tmp_path) == (1, 1) and activity.read() is None


def test_a_busy_vm_after_the_wait_answers_busy_and_never_enters(tmp_path, fake_art_desk):
    (tmp_path / "busy").write_text("")
    with pytest.raises(ToolError) as caught:
        fake_art_desk().screenshot()
    assert caught.value.code == "busy" and "another client" in caught.value.message
    assert counts(tmp_path) == (0, 0) and activity.read() is None


def test_busy_names_a_render_of_this_app_when_activity_says_so(tmp_path, fake_art_desk):
    import os

    (tmp_path / "busy").write_text("")
    activity.mark("render", "intro.py", pid=os.getpid())
    with pytest.raises(ToolError) as caught:
        fake_art_desk().click(1, 1)
    assert caught.value.code == "busy" and "render" in caught.value.message
    assert "intro.py" in caught.value.message
    assert (
        activity.read()["kind"] == "render"
    )  # the failed attach did not erase the render's record


def test_a_vm_that_frees_up_during_the_wait_is_used(tmp_path, fake_art_desk):
    import threading
    import time

    busy = tmp_path / "busy"
    busy.write_text("")
    threading.Timer(0.05, busy.unlink).start()
    time.sleep(0.01)
    fake_art_desk().click(1, 1)
    assert counts(tmp_path) == (1, 1)


def test_a_timeout_from_the_guest_releases_the_vm(tmp_path, fake_art_desk, fake_flag):
    fake_flag("TIMEOUT", "1")
    with pytest.raises(ToolError) as caught:
        fake_art_desk().click(1, 1)
    assert caught.value.code == "guest_error"
    assert counts(tmp_path) == (1, 1) and activity.read() is None


def test_a_system_exit_inside_the_block_releases_the_vm_and_passes_through(
    tmp_path, fake_art_desk, fake_flag
):
    fake_flag("EXIT_KEY", "2")
    with pytest.raises(SystemExit):
        fake_art_desk().type_text("abcd")
    assert counts(tmp_path) == (1, 1) and activity.read() is None


def test_a_keyboard_interrupt_inside_the_block_releases_the_vm_and_passes_through(
    tmp_path, fake_art_desk, fake_flag
):
    fake_flag("INTERRUPT_KEY", "1")
    with pytest.raises(KeyboardInterrupt):
        fake_art_desk().key("enter")
    assert counts(tmp_path) == (1, 1) and activity.read() is None


def test_every_desk_method_leaves_one_enter_and_one_exit_each(tmp_path, fake_art_desk):
    d = fake_art_desk()
    d.status()
    d.screenshot()
    d.click(1, 1)
    d.type_text("a")
    d.key("enter")
    d.windows()
    d.open("notepad.exe")
    d.win32("user32", "X", [])
    d.revert()
    assert counts(tmp_path) == (8, 8)


def test_a_failure_before_the_attach_leaves_no_activity_record(tmp_path, fake_art_desk):
    with pytest.raises(ToolError):
        fake_art_desk(vm_token="").click(1, 1)
    assert activity.read() is None and counts(tmp_path) == (0, 0)
