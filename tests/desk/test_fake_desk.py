"""FakeDesk: drawn frames change with actions, failures are injected, sessions balance."""

from __future__ import annotations

import time

import pytest

from art98_crew import desk
from art98_crew.errors import ToolError


def test_busy_for_two_fails_twice_and_then_works(fake_desk):
    fake_desk.busy_for(2)
    for _ in range(2):
        with pytest.raises(ToolError) as caught:
            fake_desk.screenshot()
        assert caught.value.code == "busy"
    assert fake_desk.screenshot().width == 640
    assert fake_desk.sessions_entered == fake_desk.sessions_exited == 1


def test_fail_next_raises_once_with_its_code_and_message(fake_desk):
    fake_desk.fail_next("guest_error", "the guest said no")
    with pytest.raises(ToolError) as caught:
        fake_desk.click(1, 1)
    assert (caught.value.code, caught.value.message) == ("guest_error", "the guest said no")
    fake_desk.click(1, 1)


def test_entered_and_exited_match_after_success_failure_and_refusal(fake_desk):
    fake_desk.screenshot()
    with pytest.raises(ToolError):
        fake_desk.click(9999, 9999)
    fake_desk.fail_next("busy", "x")
    with pytest.raises(ToolError):
        fake_desk.revert()
    fake_desk.open("calc.exe")
    assert fake_desk.sessions_entered == fake_desk.sessions_exited
    assert fake_desk.sessions_entered >= 3


def test_slow_makes_a_session_take_its_time(fake_desk):
    fake_desk.slow(0.3)
    started = time.monotonic()
    fake_desk.windows()
    assert time.monotonic() - started >= 0.3


class Busy(Exception):
    __module__ = "art98.container.service"


class NotRunning(Exception):
    __module__ = "art98.container.service"


class Unhealthy(Exception):
    __module__ = "art98.container.service"


class UsageError(ValueError):
    __module__ = "art98.errors"


class BridgeError(Exception):
    __module__ = "art98.guest.bridge"


class Art98Error(Exception):
    __module__ = "art98.errors"


class QemuError(Art98Error):
    __module__ = "art98.guest.qemu"


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (Busy("the VM is busy: another render holds it"), "busy"),
        (NotRunning("the VM is not running; run `art98 vm start`"), "not_running"),
        (Unhealthy("no ready snapshot"), "vm_unhealthy"),
        (QemuError("qemu died"), "guest_error"),
        (ValueError("x"), "bad_arguments"),
        (ConnectionResetError("x"), "guest_error"),
        (RuntimeError("odd"), "internal"),
    ],
)
def test_translate_maps_art98_errors_by_class_name_and_module(error, code):
    assert desk.translate(error).code == code


def test_translate_names_who_holds_a_busy_vm_and_keeps_a_tool_error_as_it_is():
    error = desk.translate(Busy("the VM is busy: another render holds it"), "another client")
    assert error.code == "busy" and error.message.endswith("(another client)")
    original = ToolError("x", "disabled")
    assert desk.translate(original) is original


def test_a_class_with_the_same_name_from_another_module_is_not_an_art98_error():
    other = type("Busy", (Exception,), {"__module__": "somewhere.else"})("busy")
    assert desk.translate(other).code == "internal"
