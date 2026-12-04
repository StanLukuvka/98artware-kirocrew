"""One VM state for the status route, the settings check and art98_status."""

from __future__ import annotations

from pathlib import Path

import pytest

from art98_crew import settings_check, tools, vmstate
from art98_crew.config import Config

ROOT = Path(__file__).resolve().parents[2]


UP = {"connected": True, "vm": "running", "activity": None, "art98": {"version": "1"}}


def named(raw: dict, cfg: Config | None = None, **kw) -> dict:
    return vmstate.describe(cfg or Config(art98_dir="/x"), raw, **kw)


def test_a_running_vm_is_running_and_an_idle_paused_one_is_too():
    assert named(UP)["state"] == "running"
    assert named({**UP, "vm": "paused"})["state"] == "running"
    assert "paused" not in named({**UP, "vm": "paused"})["sentence"]


def test_a_vm_held_by_a_render_is_rendering_and_says_which_scene():
    busy = {**UP, "vm": "busy", "activity": {"kind": "render", "name": "intro.py"}}
    assert named(busy) == {
        "state": "rendering",
        "sentence": "The VM is rendering intro.py.",
        "holder": None,
    }
    assert named(UP, render_running=True)["state"] == "rendering"


def test_a_vm_held_by_another_client_or_a_revert_stays_running_and_names_the_holder():
    other = named({**UP, "vm": "busy", "activity": {"kind": "another client"}})
    assert other["state"] == "running" and other["holder"] == "another client"
    held = vmstate.with_jobs(named(UP), [{"kind": "revert"}])
    assert held["state"] == "running" and held["holder"] == "a revert"
    assert "a revert holds it" in held["sentence"]


def test_a_vm_art98_says_is_off_is_stopped():
    result = named({"connected": False, "vm": "off", "art98": {"version": "1"}})
    assert result["state"] == "stopped" and "art98 vm start" in result["sentence"]


def test_a_vm_that_did_not_answer_or_has_no_token_is_unknown():
    lost = named({"connected": False, "vm": "unknown", "note": "The VM status failed (OSError)."})
    assert lost["state"] == "unknown" and "status failed" in lost["sentence"]
    assert named({**UP, "token": "missing"})["state"] == "unknown"


def test_renders_on_a_server_have_no_local_vm_state():
    cfg = Config(render_target="server", render_server_url="https://r.example.org")
    result = named({"vm": "none", "connected": False}, cfg)
    assert result["state"] == "none" and "r.example.org" in result["sentence"]


def test_an_idle_desk_is_running_with_no_word_about_a_test_double():
    from tests.fakes.desk import FakeDesk

    result = named(FakeDesk().status(), Config())
    assert result["state"] == "running" and result["sentence"] == "The VM is running."


class StubDesk:
    def __init__(self, raw: dict) -> None:
        self.raw = raw

    def status(self) -> dict:
        return dict(self.raw)


CASES = {
    "running": UP,
    "rendering": {**UP, "vm": "busy", "activity": {"kind": "render", "name": "a.py"}},
    "stopped": {"connected": False, "vm": "off", "art98": {"version": "1"}},
    "unknown": {"connected": False, "vm": "unknown", "note": "No answer."},
}


def answers(served) -> tuple[str, str, str, str]:
    """Return the status route's word, its sentence, the Check's sentence, art98_status's word."""
    served.backend.forget_status()
    route = served.gateway.get("/status").json()
    check = served.gateway.post("/settings/check", {"only": "vm"}).json()["checks"][0]
    result, _ = tools.call("art98_status", {}, served.backend.tc)
    return route["vm"], route["vm_sentence"], check["message"], result["vm"]


@pytest.mark.parametrize("state", list(CASES))
def test_the_status_route_the_check_and_art98_status_agree_for_each_state(served, state):
    served.backend.tc.desk()
    served.backend.tc._desk = StubDesk(CASES[state])
    route_word, sentence, check, tool_word = answers(served)
    assert route_word == tool_word == state
    assert check == settings_check.one_sentence(sentence) and sentence.startswith(
        f"The VM is {state}" if state != "unknown" else "The VM state is unknown"
    )


def test_an_idle_desk_agrees_everywhere_and_is_running(served):
    route_word, sentence, check, tool_word = answers(served)
    assert (route_word, tool_word) == ("running", "running")
    assert check == sentence == "The VM is running."
    for text in (sentence, check):
        assert "paused" not in text and "no VM" not in text
