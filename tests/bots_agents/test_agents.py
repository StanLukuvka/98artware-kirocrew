"""The agents: tools, prompts, resources, Crew's checker, and trust in art98_status."""

from __future__ import annotations

import json
import re
from pathlib import Path

from art98_crew import tools

ROOT = Path(__file__).resolve().parents[2]


AGENT = json.loads((ROOT / "agents/art98-director.json").read_text(encoding="utf-8"))


WORKER = json.loads((ROOT / "agents/art98-studio-worker.json").read_text(encoding="utf-8"))


DESK = json.loads((ROOT / "agents/art98-desk.json").read_text(encoding="utf-8"))


MANIFEST = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))


DRIVE_TOOLS = {
    "art98_click",
    "art98_type",
    "art98_key",
    "art98_open",
    "art98_revert",
    "art98_win32",
}


def test_the_director_has_exactly_these_tools_and_no_shell_file_or_web_tool():
    assert AGENT["tools"] == [
        "@art98:desk",
        "@kirocrew-core/file_send",
        "@kirocrew-core/send_message",
        "thinking",
    ]
    for tool in AGENT["tools"] + AGENT["allowedTools"]:
        assert not tool.startswith(("execute_bash", "fs_read", "fs_write", "web_", "shell"))


def test_the_director_allows_the_read_only_tools_by_ref_so_a_screenshot_asks_nothing():
    manifest = json.loads((ROOT / "app.json").read_text())
    auto = manifest["mcpServers"]["desk"]["autoApprove"]
    assert AGENT["allowedTools"] == [f"@art98:desk/{name}" for name in auto]
    for name in auto:
        assert tools.TOOLS[name].read_only, name  # nothing that changes the desktop or a repo
    assert "@art98:desk/art98_click" not in AGENT["allowedTools"]
    assert "@art98:desk/art98_render" not in AGENT["allowedTools"]


def test_the_prompt_names_the_stop_codes_and_the_rules():
    prompt = AGENT["prompt"]
    for code in ("disabled", "not_approved", "no_token", "not_configured", "busy"):
        assert code in prompt
    assert re.search(r"[Nn]ever ask for, repeat or guess a token", prompt)
    assert "product key" in prompt and "art98_status" in prompt and "art98_screenshot" in prompt
    assert "new version" in prompt and "file_send" in prompt
    assert "dirty_tree" not in prompt and "art98_switch" not in prompt


def test_the_prompt_asks_for_no_token_and_holds_no_host_path():
    prompt = AGENT["prompt"]
    assert not re.search(r"/home/|/Users/|[A-Z]:\\|~/|/tmp/|/usr/|/var/", prompt)
    assert not re.search(r"\b[0-9a-f]{32,}\b", prompt)
    assert not re.search(r"(give|send|paste|tell) me (the|your) token", prompt, re.I)


def test_the_studio_worker_has_exactly_the_desk_server_and_thinking():
    assert WORKER["tools"] == ["@art98:desk", "thinking"]
    assert WORKER["includeMcpJson"] is False and WORKER["mcpServers"] == {}
    for tool in WORKER["tools"] + WORKER["allowedTools"]:
        assert not tool.startswith(("execute_bash", "fs_read", "fs_write", "web_", "shell"))


def test_the_workers_allowed_tools_exist_in_the_registry_and_none_drives_the_desktop():
    registry = set(tools.profile_tools("desk"))
    assert WORKER["allowedTools"]
    for entry in WORKER["allowedTools"]:
        prefix, _, name = entry.rpartition("/")
        assert prefix == "@art98:desk" and name in registry, entry
        assert name not in DRIVE_TOOLS
    assert "@art98:desk/art98_render" in WORKER["allowedTools"]


def test_the_workers_prompt_says_where_to_stop_and_what_never_to_do():
    prompt = WORKER["prompt"]
    for code in ("disabled", "not_approved", "no_token", "wrong_branch"):
        assert code in prompt
    assert "repo.worktree is main" in prompt and "art98_status" in prompt
    assert re.search(r"Never push, reset, rebase, clean or force", prompt)
    assert "Never ask for, repeat or guess a token" in prompt and "Use this take" in prompt
    assert not re.search(r"/home/|/Users/|[A-Z]:\\|~/|/tmp/", prompt)
    assert not re.search(r"\b[0-9a-f]{32,}\b", prompt)
    assert 8 <= len(prompt.splitlines()) <= 30


REQUEST_TOOLS = {
    "art98_request_templates",
    "art98_request_scene",
    "art98_request_status",
    "art98_help",
}


def test_the_desk_agent_mounts_only_the_requests_server_and_thinking():
    assert DESK["tools"] == ["@art98:requests", "thinking"]
    assert DESK["includeMcpJson"] is False and DESK["mcpServers"] == {} and DESK["resources"] == []
    for tool in DESK["tools"] + DESK["allowedTools"]:
        assert not tool.startswith(("execute_bash", "fs_read", "fs_write", "web_", "shell"))
        assert "@art98:desk" not in tool


def test_the_desk_agents_allowed_tools_are_exactly_the_four_the_requests_server_serves():
    served = set(tools.profile_tools("requests"))
    assert served == REQUEST_TOOLS
    assert DESK["allowedTools"] == [
        "@art98:requests/art98_request_templates",
        "@art98:requests/art98_request_scene",
        "@art98:requests/art98_request_status",
        "@art98:requests/art98_help",
    ]
    auto = MANIFEST["mcpServers"]["requests"]["autoApprove"]
    assert set(auto) == REQUEST_TOOLS
    assert MANIFEST["mcpServers"]["requests"]["args"] == [
        "mcp_server/server.py", "--profile", "requests",
    ]  # fmt: skip


def test_the_desk_prompt_names_the_templates_the_stop_codes_and_what_never_to_do():
    prompt = DESK["prompt"]
    for template in ("notepad-says", "message-box", "calculator", "paint-doodle"):
        assert template in prompt
    for code in ("queue_full", "requester_busy", "rate_limited", "bad_fields", "too_large"):
        assert code in prompt
    assert re.search(r"Never write, edit or run Python or shell", prompt)
    assert "Never use file_send" in prompt and "art98_request_status" in prompt
    assert not re.search(r"/home/|/Users/|[A-Z]:\\|~/|/tmp/", prompt)
    assert 8 <= len(prompt.splitlines()) <= 30


STATUS_RULE = "is the only source of truth for the VM, the desk and the scenes repo"
