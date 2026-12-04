"""`art98_help` returns a skill's text so a worker without the skills still has it."""

from __future__ import annotations

from pathlib import Path

import pytest

from art98_crew import help as help_mod
from art98_crew import tools
from art98_crew.errors import ToolError

ROOT = Path(__file__).resolve().parents[2]


def body_of(topic: str) -> str:
    text = (ROOT / "skills" / f"art98-{topic}" / "SKILL.md").read_text(encoding="utf-8")
    return text.split("\n---\n", 1)[1].lstrip("\n")


@pytest.mark.parametrize("topic", help_mod.TOPICS)
def test_each_topic_returns_its_skill_body_without_the_front_matter(topic):
    text = help_mod.art98_help(topic)["text"]
    assert text.startswith(body_of(topic).rstrip("\n"))
    assert "triggers:" not in text and not text.startswith("---")


def test_the_scenes_topic_carries_the_reference_table_too():
    text = help_mod.art98_help("scenes")["text"]
    assert "| `Click` |" in text and "# Animation and prop reference" in text
    assert "reference.md" not in help_mod.art98_help("desktop")["text"]


@pytest.mark.parametrize("topic", ["template", None, "../scenes"])
def test_an_unknown_topic_is_refused(topic):
    with pytest.raises(ToolError) as caught:
        help_mod.art98_help(topic)
    assert caught.value.code == "bad_arguments"


def test_the_tool_answers_with_the_topic_and_text_and_refuses_an_unknown_one(tool_context):
    tc = tool_context()
    result, png = tools.call("art98_help", {"topic": "setup"}, tc)
    assert result["ok"] and result["topic"] == "setup" and "Who runs what" in result["text"]
    assert png is None
    bad, _ = tools.call("art98_help", {"topic": "templat"}, tc)
    assert bad["ok"] is False and bad["code"] == "bad_arguments"


def test_every_auto_approved_tool_exists_and_is_read_only():
    import json

    manifest = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))
    for name in manifest["mcpServers"]["desk"]["autoApprove"]:
        assert name in tools.TOOLS and tools.TOOLS[name].read_only, name
    for name, tool in tools.TOOLS.items():
        if tool.read_only and "desk" in tool.profiles:
            assert name in manifest["mcpServers"]["desk"]["autoApprove"], name


def test_the_templates_topic_lists_the_four_templates_their_fields_and_limits():
    text = help_mod.art98_help("templates")["text"]
    for needle in ("notepad-says", "message-box", "calculator", "paint-doodle", "at most 120"):
        assert needle in text
    assert "art98_request_scene" in text and "triggers:" not in text
    assert help_mod.TEMPLATES_TOPIC not in help_mod.TOPICS  # it is not a skill


def test_the_templates_topic_is_a_choice_of_the_help_tool_on_both_servers(tool_context):
    schema = tools.TOOLS["art98_help"].schema["properties"]["topic"]
    assert "templates" in schema["enum"] and set(help_mod.TOPICS) <= set(schema["enum"])
    assert tools.TOOLS["art98_help"].profiles == ("desk", "requests")
    tc = tool_context()
    for profile in ("desk", "requests"):
        result, _ = tools.call("art98_help", {"topic": "templates"}, tc, profile)
        assert result["ok"] and "notepad-says" in result["text"], profile


def test_the_requests_server_refuses_every_other_topic(tool_context):
    tc = tool_context()
    for topic in help_mod.TOPICS:
        result, _ = tools.call("art98_help", {"topic": topic}, tc, "requests")
        assert result["ok"] is False and result["code"] == "bad_arguments", topic
