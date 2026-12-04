"""The scene tools: through `tools.call` directly and through a real server subprocess."""

from __future__ import annotations

import json

import pytest

from art98_crew import tools
from tests.git_env import git, refs, requires_git, snapshot

TOKEN = "tok-3f9a-secret-value"


SCENE = "class A(Scene):\n    def construct(self):\n        pass\n"


@pytest.fixture
def env(tmp_path, data, tool_context, write_config):
    cwd = tmp_path / "work" / "proj"
    cwd.mkdir(parents=True)
    write_config(vm_token=TOKEN)
    return tool_context(cwd), cwd, tmp_path / "root"


def call(tc, name, args=None):
    return tools.call(name, {} if args is None else args, tc)


def test_every_tool_schema_is_a_closed_object_schema():
    for tool in tools.profile_tools("desk").values():
        assert tool.schema["type"] == "object" and tool.schema["additionalProperties"] is False
        assert set(tool.schema.get("required", [])) <= set(tool.schema["properties"])


def test_a_bad_argument_shape_is_refused_for_every_tool_and_never_raises(env):
    tc = env[0]
    for name, tool in tools.profile_tools("desk").items():
        for bad in (None, [], "x", {"nope": 1}, {"zzz": None}):
            result, png = tools.call(name, bad, tc)
            assert result["ok"] is False and result["code"] == "bad_arguments", (name, bad)
            assert png is None
        for key, spec in tool.schema["properties"].items():
            wrong = {"string": 5, "integer": "x", "boolean": "x", "number": "x", "array": 5}
            result, _ = tools.call(name, {key: wrong[spec["type"]]}, tc)
            assert result["ok"] is False, (name, key)
        if tool.schema.get("required"):
            assert tools.call(name, {}, tc)[0]["code"] == "bad_arguments"


def test_a_range_and_an_enum_are_enforced(env):
    tc = env[0]
    assert call(tc, "art98_media", {"kind": "scenes", "limit": 0})[0]["code"] == "bad_arguments"
    assert call(tc, "art98_media", {"kind": "secrets"})[0]["code"] == "bad_arguments"
    assert call(tc, "art98_media", {"kind": "scenes", "limit": True})[0]["code"] == "bad_arguments"


def test_a_handler_that_raises_becomes_an_internal_error_with_the_token_removed(env, capsys):
    tc = env[0]

    def boom(args, ctx):
        raise RuntimeError(f"failed with {TOKEN}")

    tools.register(tools.Tool("art98_test_boom", "t", tools.NO_ARGS, boom))
    try:
        result, _ = tools.call("art98_test_boom", {}, tc)
    finally:
        del tools.TOOLS["art98_test_boom"]
    assert result["ok"] is False and result["code"] == "internal"
    assert TOKEN not in json.dumps(result)
    assert TOKEN not in capsys.readouterr().err


def test_a_token_in_a_tool_result_is_scrubbed(env):
    tc = env[0]

    def leak(args, ctx):
        return {"text": f"the token is {TOKEN}", "nested": [{"x": TOKEN}]}

    tools.register(tools.Tool("art98_test_leak", "t", tools.NO_ARGS, leak))
    try:
        result, _ = tools.call("art98_test_leak", {}, tc)
    finally:
        del tools.TOOLS["art98_test_leak"]
    assert TOKEN not in json.dumps(result) and result["ok"] is True


def test_a_tool_outside_the_profile_is_unknown(env):
    result, _ = tools.call(
        "art98_save_scene", {"name": "a.py", "source": "x"}, env[0], profile="requests"
    )
    assert result["code"] == "unknown_tool"


def test_status_without_a_repo_says_so_and_never_shows_the_token(env):
    tc, _, root = env
    result, _ = call(tc, "art98_status")
    assert result["ok"] and result["repo"]["exists"] is False
    assert "desk" not in result and result["vm"] == "unknown"
    assert result["token"] == "set" and TOKEN not in json.dumps(result)
    assert "vm_token" not in result["settings"]
    assert not root.exists()


def test_the_daily_prompt_tool_answers_with_the_day_of_twelve(env):
    tc = env[0]
    assert call(tc, "art98_daily_prompt", {"date": "2026-12-04"})[0]["of"] == 12


@requires_git
def test_save_read_and_status_through_the_tools(env):
    tc, cwd, root = env
    saved, _ = call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE, "message": "m"})
    assert saved["ok"] and saved["committed"] and saved["branch"] == "main"
    status, _ = call(tc, "art98_status")
    assert status["repo"]["exists"] and "dirty" not in status["repo"]
    assert status["repo"]["branch"] == "main" and status["repo"]["head"] == saved["commit"]
    read, _ = call(tc, "art98_read_scene", {"name": "a.py"})
    assert read["source"] == SCENE and read["approved"] is False and len(read["digest"]) == 64
    at_rev, _ = call(tc, "art98_read_scene", {"name": "a.py", "rev": saved["commit"]})
    assert at_rev["digest"] == read["digest"] and at_rev["rev"] == saved["commit"]
    missing, _ = call(tc, "art98_read_scene", {"name": "zzz.py"})
    assert missing["code"] == "not_found"
    bad_rev, _ = call(tc, "art98_read_scene", {"name": "a.py", "rev": "no-branch"})
    assert bad_rev["code"] == "bad_rev"
    listed, _ = call(tc, "art98_media", {"kind": "scenes"})
    assert {f["name"] for f in listed["files"]} == {"a.py", "hello.py"}


@requires_git
def test_read_scene_with_no_repo_says_not_found(env):
    assert call(env[0], "art98_read_scene", {"name": "a.py"})[0]["code"] == "not_found"


def test_saving_through_a_server_makes_the_one_repo_and_two_commits(
    tmp_path, data, write_config, mcp_client
):
    if not (tmp_path / "gitconfig").exists():
        pytest.skip("no git environment")
    cwd = tmp_path / "work" / "hauntings"
    cwd.mkdir(parents=True)
    write_config()
    with mcp_client(cwd) as client:
        client.initialize()
        saved = client.call(
            "art98_save_scene", {"name": "intro.py", "source": SCENE, "message": "first"}
        )
        assert saved["result"]["committed"] and saved["isError"] is False
        status = client.call("art98_status")["result"]
        assert status["repo"]["branch"] == "main" and "dirty" not in status["repo"]
        assert status["repo"]["path"] == str((data / "scenes").resolve())
        assert "desk" not in status
    repo_dir = data / "scenes"
    subjects = git(repo_dir, "log", "--format=%s").splitlines()
    assert subjects == ["scene intro: first", "Start scenes repo"]


@requires_git
def test_an_old_scenes_repo_setting_is_ignored_and_its_repository_only_read(
    data, new_repo, write_config, mcp_client
):
    code = new_repo("code")
    owner = new_repo("mine", {"notes.txt": "n\n"})
    before = (snapshot(owner), refs(owner))
    write_config(scenes_repo=str(owner))
    with mcp_client(code) as client:
        client.initialize()
        assert client.call("art98_save_scene", {"name": "a.py", "source": SCENE})["result"]["ok"]
    assert (data / "scenes" / "scenes" / "a.py").is_file()
    assert not (owner / "scenes").exists() and not (code / "scenes").exists()
    assert (snapshot(owner), refs(owner)) == before
    assert "take/imported-mine" in git(data / "scenes", "branch", "--format=%(refname:short)")
