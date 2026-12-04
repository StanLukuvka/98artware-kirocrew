"""Gates answer `disabled` with the setting's name, and approval by digest follows the source."""

from __future__ import annotations

import json
import threading

import pytest

from art98_crew import approvals, gates
from art98_crew.config import Config, setting_label
from art98_crew.errors import ToolError


@pytest.mark.parametrize(
    ("gate", "setting"),
    [
        (gates.render_allowed, "allow_render"),
        (gates.win32_allowed, "allow_win32"),
        (gates.requests_allowed, "allow_requests"),
    ],
)
def test_a_closed_gate_says_disabled_and_names_its_setting_in_a_plain_sentence(gate, setting):
    with pytest.raises(ToolError) as caught:
        gate(Config())
    assert caught.value.code == "disabled"
    result = caught.value.as_result()
    assert result["setting"] == setting and result["code"] == "disabled"
    assert setting_label(setting) in result["error"] and "Settings tab" in result["error"]
    assert "kirocrew" not in result["error"] and setting not in result["error"]
    assert setting_label("allow_render") == "Allow renders on this PC"


def test_an_open_gate_lets_the_call_through():
    cfg = Config(allow_render=True, allow_win32=True, allow_requests=True)
    gates.render_allowed(cfg)
    gates.win32_allowed(cfg)
    gates.requests_allowed(cfg)


def test_approval_is_needed_for_an_agent_render_only_when_the_owner_asks_for_it():
    assert gates.approval_required(Config(), "tool") is True
    assert gates.approval_required(Config(render_approval="off"), "tool") is False
    assert gates.approval_required(Config(), "dashboard") is False
    assert gates.approval_required(Config(), "request") is False


def test_nothing_is_approved_at_first(data):
    assert approvals.is_approved("a.py", "d1") is False


def test_an_approved_digest_is_approved_and_another_one_is_not(data):
    approvals.approve("a.py", "d1")
    assert approvals.is_approved("a.py", "d1")
    assert not approvals.is_approved("a.py", "d2")
    assert not approvals.is_approved("b.py", "d1")


def test_a_changed_scene_has_a_new_digest_and_asks_again_while_the_old_one_stays_approved(data):
    approvals.approve("a.py", "old")
    assert not approvals.is_approved("a.py", "new")
    approvals.approve("a.py", "new")
    assert approvals.is_approved("a.py", "old") and approvals.is_approved("a.py", "new")


def test_only_the_newest_twenty_digests_per_scene_are_kept(data):
    for i in range(25):
        approvals.approve("a.py", f"d{i}")
    approved = json.loads((data / "approvals.json").read_text())["approved"]["a.py"]
    assert approved == [f"d{i}" for i in range(5, 25)]
    assert not approvals.is_approved("a.py", "d0")


def test_approving_the_same_digest_again_moves_it_to_the_end_without_a_duplicate(data):
    approvals.approve("a.py", "x")
    approvals.approve("a.py", "y")
    approvals.approve("a.py", "x")
    assert json.loads((data / "approvals.json").read_text())["approved"]["a.py"] == ["y", "x"]


def test_a_damaged_file_reads_as_nothing_approved(data):
    data.mkdir(parents=True)
    (data / "approvals.json").write_text("{nope")
    assert approvals.is_approved("a.py", "x") is False
    approvals.approve("a.py", "x")
    assert approvals.is_approved("a.py", "x")


def test_threads_approving_different_scenes_keep_every_approval(data):
    def work(n):
        for i in range(10):
            approvals.approve(f"s{n}.py", f"d{i}")

    threads = [threading.Thread(target=work, args=(n,)) for n in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for n in range(6):
        assert approvals.is_approved(f"s{n}.py", "d9")
