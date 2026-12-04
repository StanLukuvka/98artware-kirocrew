"""The daily prompt is one line chosen by the date."""

from __future__ import annotations

import pytest

from art98_crew import prompts
from art98_crew.errors import ToolError


def test_the_first_call_copies_the_seed_file_once(data):
    first = prompts.daily_prompt("2026-12-04")
    assert (data / "prompts.txt").is_file() and first["of"] == 12
    (data / "prompts.txt").write_text("only one\n")
    assert prompts.daily_prompt("2026-12-04")["prompt"] == "only one"


def test_a_date_always_gives_the_same_prompt_and_consecutive_days_differ(data):
    a = prompts.daily_prompt("2026-12-04")
    assert a == prompts.daily_prompt("2026-12-04")
    b = prompts.daily_prompt("2026-12-05")
    assert a["prompt"] != b["prompt"] and b["index"] == (a["index"] + 1) % a["of"]
    assert a["date"] == "2026-12-04"


def test_comments_and_blank_lines_are_ignored(data):
    data.mkdir(parents=True)
    (data / "prompts.txt").write_text("# a comment\n\n  \nfirst\n# another\nsecond\n")
    got = {prompts.daily_prompt(f"2026-12-0{d}")["prompt"] for d in (1, 2)}
    assert got == {"first", "second"}
    assert prompts.daily_prompt("2026-12-01")["of"] == 2


def test_an_empty_list_answers_not_found(data):
    data.mkdir(parents=True)
    (data / "prompts.txt").write_text("# nothing\n\n")
    with pytest.raises(ToolError) as caught:
        prompts.daily_prompt()
    assert caught.value.code == "not_found"


@pytest.mark.parametrize("day", ["tomorrow", "2026-13-01", "2026-1-1", 5])
def test_a_bad_date_is_refused(data, day):
    with pytest.raises(ToolError) as caught:
        prompts.daily_prompt(day)
    assert caught.value.code == "bad_arguments"
