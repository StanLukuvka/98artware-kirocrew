"""The action log keeps 200 entries, cuts typed text and clears on a revert."""

from __future__ import annotations

from art98_crew.actionlog import ActionLog


def test_the_log_keeps_the_newest_200_and_drops_the_oldest():
    log = ActionLog()
    for i in range(250):
        log.add("click", {"x": i, "y": 0}, True)
    items = log.since_revert()
    assert len(items) == 200
    assert items[0]["args"]["x"] == 50 and items[-1]["args"]["x"] == 249


def test_typed_text_is_cut_to_200_characters_and_its_length_is_kept():
    log = ActionLog()
    log.add("type", {"text": "x" * 300}, True)
    log.add("type", {"text": "short"}, False)
    first, second = log.since_revert()
    assert len(first["args"]["text"]) == 200 and first["args"]["text_len"] == 300
    assert second["args"] == {"text": "short"} and second["ok"] is False


def test_the_caller_s_arguments_are_not_changed():
    args = {"text": "y" * 300}
    ActionLog().add("type", args, True)
    assert len(args["text"]) == 300 and "text_len" not in args


def test_clear_empties_the_log_and_a_limit_returns_the_newest():
    log = ActionLog()
    for i in range(5):
        log.add("key", {"keys": str(i)}, True)
    assert [a["args"]["keys"] for a in log.since_revert(2)] == ["3", "4"]
    assert log.since_revert(0) == []
    log.clear()
    assert log.since_revert() == []
