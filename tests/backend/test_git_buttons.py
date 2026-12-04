"""The owner's buttons through the backend: revert a commit, use or discard a take, push."""

from __future__ import annotations

import pytest

from art98_crew import config, gitcmd, paths, scenes, tools
from tests.gateway import SCENE, wait_job
from tests.git_env import count_commits, git, refs, requires_git

pytestmark = requires_git


def save(project: tuple, name: str, text: str) -> str:
    """Save a scene through the app (one commit) and return the new head."""
    _, path = project
    scenes.save(str(path), config.load(), name, text, f"add {name}")
    return gitcmd.head(path)


def test_there_is_no_commit_route_and_no_project_route(served, project):
    pid, _ = project
    assert served.gateway.post("/git/commit", {"project": pid}).status == 404
    assert served.gateway.post("/projects", {}).status == 404


def test_reverting_a_commit_adds_a_commit_and_keeps_history(served, project):
    pid, path = project
    first = gitcmd.head(path)
    second = save(project, "b.py", "class B(Scene):\n    pass\n")
    before = count_commits(path)
    reply = served.gateway.post("/git/revert", {"project": pid, "commit": second})
    assert reply.status == 200
    assert count_commits(path) == before + 1
    assert not (path / "scenes" / "b.py").exists()
    assert git(path, "log", "-1", "--format=%s").startswith('Revert "scene b:')
    assert git(path, "rev-parse", "HEAD~2").strip() == first
    assert "reset" not in git(path, "reflog")


def test_reverting_a_merge_commit_is_refused(served, project):
    pid, path = project
    git(path, "switch", "-q", "-c", "side")
    (path / "scenes" / "s.py").write_text("class S(Scene):\n    pass\n")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "side")
    git(path, "switch", "-q", "main")
    (path / "scenes" / "m.py").write_text("class M(Scene):\n    pass\n")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "main work")
    git(path, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    merge = gitcmd.head(path)
    before = count_commits(path)
    reply = served.gateway.post("/git/revert", {"project": pid, "commit": merge})
    assert reply.status == 400 and "merge" in reply.json()["error"]
    assert count_commits(path) == before


def test_a_revert_that_conflicts_is_aborted_and_changes_nothing(served, project):
    pid, path = project
    target = save(project, "c.py", "class C(Scene):\n    pass\n")
    save(project, "c.py", "class C(Scene):\n    x = 1\n")
    before = count_commits(path)
    reply = served.gateway.post("/git/revert", {"project": pid, "commit": target})
    assert reply.status == 400 and reply.json()["code"] == "revert_failed"
    assert count_commits(path) == before and gitcmd.busy_reason(path) is None


def test_revert_takes_a_commit_not_a_range_a_flag_or_a_branch_name(served, project):
    pid, path = project
    for value in ("-x", "a..b", "@{1}", "main", "HEAD", "abc", "x" * 7, 5, None):
        reply = served.gateway.post("/git/revert", {"project": pid, "commit": value})
        assert reply.status == 400, value
    unknown = served.gateway.post("/git/revert", {"project": pid, "commit": "0" * 40})
    assert unknown.status == 400 and unknown.json()["code"] == "bad_rev"


def test_a_revert_resets_a_leftover_edit_first_instead_of_refusing(served, project, capsys):
    pid, path = project
    target = save(project, "d.py", "class D(Scene):\n    pass\n")
    (path / "scenes" / "a.py").write_text("dirty\n")
    reply = served.gateway.post("/git/revert", {"project": pid, "commit": target})
    assert reply.status == 200
    assert (path / "scenes" / "a.py").read_text() == SCENE
    assert gitcmd.status_paths(path) == []
    assert "reset leftover uncommitted changes in main" in capsys.readouterr().err


def test_a_revert_in_a_take_acts_in_that_takes_checkout(served, project, tool_context):
    pid, path = project
    make_takes(project, tool_context)
    folder = paths.takes_dir() / "a"
    target = gitcmd.head(folder)
    main_head = gitcmd.head(path)
    reply = served.gateway.post("/git/revert", {"project": pid, "commit": target, "take": "a"})
    assert reply.status == 200
    assert gitcmd.head(path) == main_head
    assert gitcmd.head(folder) != target and gitcmd.branch(folder) == "take/a"


def test_push_sends_one_branch_to_the_bare_remote(served, project, new_bare):
    pid, path = project
    bare = new_bare("remote.git")
    config.update({"remote_url": str(bare)})
    git(path, "branch", "other")
    reply = served.gateway.post("/git/push", {"project": pid, "branch": "main"})
    assert reply.status == 202 and reply.json()["kind"] == "push"
    done = wait_job(served.gateway, reply.json()["job"])
    assert done["result"]["ok"] is True and done["result"]["pushed"] == "main"
    assert git(bare, "for-each-ref", "--format=%(refname:short)").split() == ["main"]
    assert git(bare, "rev-parse", "main").strip() == gitcmd.head(path)


def test_push_with_no_remote_url_is_400_no_remote_and_pushes_nothing(served, project):
    pid, path = project
    reply = served.gateway.post("/git/push", {"project": pid, "branch": "main"})
    assert reply.status == 400 and reply.json()["code"] == "no_remote"
    assert git(path, "remote").strip() == ""


def test_push_never_accepts_a_force_flag_an_extra_ref_or_a_bad_branch(served, project, new_bare):
    pid, path = project
    bare = new_bare("remote.git")
    config.update({"remote_url": str(bare)})
    git(path, "branch", "other")
    bad = [
        {"project": pid, "branch": "main", "force": True},
        {"project": pid, "branch": "main", "refspec": "+main:main"},
        {"project": pid, "branch": "main", "branches": ["other"]},
        {"project": pid, "branch": "+main"},
        {"project": pid, "branch": "main:other"},
        {"project": pid, "branch": "--all"},
        {"project": pid, "branch": "nobranch"},
        {"project": pid, "branch": ""},
        {"project": pid},
    ]
    for body in bad:
        assert served.gateway.post("/git/push", body).status == 400, body
    assert git(bare, "branch", "--list").strip() == ""


def test_push_refuses_a_project_that_is_not_registered(served, project, tmp_path, new_bare):
    bare = new_bare("remote.git")
    config.update({"remote_url": str(bare)})
    for value in ("p-00000000", str(tmp_path), "../x"):
        reply = served.gateway.post("/git/push", {"project": value, "branch": "main"})
        assert reply.status == 404, value
    assert git(bare, "branch", "--list").strip() == ""


def test_push_leaves_every_local_ref_as_it_was(served, project, new_bare):
    pid, path = project
    bare = new_bare("remote.git")
    config.update({"remote_url": str(bare)})
    before = refs(path)
    wait_job(
        served.gateway,
        served.gateway.post("/git/push", {"project": pid, "branch": "main"}).json()["job"],
    )
    assert [line.split()[0] for line in refs(path).splitlines()].count("refs/heads/main") == 1
    assert "refs/heads/main" in before and set(before.splitlines()) <= set(refs(path).splitlines())


def test_a_push_to_a_different_origin_is_refused(served, project, new_bare):
    pid, path = project
    first = new_bare("one.git")
    config.update({"remote_url": str(first)})
    first_push = served.gateway.post("/git/push", {"project": pid, "branch": "main"})
    assert first_push.status == 202
    assert wait_job(served.gateway, first_push.json()["job"])["result"]["ok"] is True
    config.update({"remote_url": str(new_bare("two.git"))})
    reply = served.gateway.post("/git/push", {"project": pid, "branch": "main"})
    assert reply.status == 202
    result = wait_job(served.gateway, reply.json()["job"])["result"]
    assert result["ok"] is False and result["code"] == "remote_mismatch"


def make_takes(project: tuple, tool_context) -> tools.ToolContext:
    """Make take/a (two commits) and take/b (one) with the same tools a chat uses."""
    _, path = project
    tc = tool_context(path)
    for take, texts in (("a", ["# a1\n", "# a1\n# a2\n"]), ("b", ["# b1\n"])):
        assert tools.call("art98_new_take", {"take": take}, tc)[0]["ok"]
        for i, text in enumerate(texts):
            result = tools.call(
                "art98_save_scene",
                {
                    "name": f"{take}{i}.py",
                    "source": SCENE + text,
                    "message": f"take {take}",
                    "take": take,
                },
                tc,
            )[0]
            assert result["ok"], result
    return tc


def test_git_takes_is_the_same_data_as_the_art98_takes_tool(served, project, tool_context):
    pid, path = project
    tc = make_takes(project, tool_context)
    reply = served.gateway.get(f"/git/takes?project={pid}")
    tool = tools.call("art98_takes", {}, tc)[0]
    assert reply.status == 200
    body = reply.json()
    assert body["takes"] == tool["takes"] and body["base"] == tool["base"] == "main"
    assert {t["branch"]: t["ahead"] for t in body["takes"]} == {"take/a": 2, "take/b": 1}
    assert body["project"] == pid and body["default_branch"] == "main"


def test_git_diff_returns_the_text_and_the_numbers_and_from_fork_ignores_a_moved_main(
    served, project, tool_context
):
    pid, path = project
    make_takes(project, tool_context)
    scenes.save(str(path), config.load(), "late.py", SCENE, "main moves")
    plain = served.gateway.get(f"/git/diff?project={pid}&a=main&b=take/b").json()
    forked = served.gateway.get(f"/git/diff?project={pid}&a=main&b=take/b&from_fork=1").json()
    assert plain["diff"] == git(path, "diff", "--no-ext-diff", "--no-renames", "main", "take/b")
    assert forked["diff"] == git(path, "diff", "--no-ext-diff", "--no-renames", "main...take/b")
    assert [s["path"] for s in forked["stat"]] == ["scenes/b0.py"]
    assert {s["path"] for s in plain["stat"]} == {"scenes/b0.py", "scenes/late.py"}
    assert forked["truncated"] is False and forked["project"] == pid


def test_git_diff_between_two_commit_hashes_returns_what_the_second_added(served, project):
    pid, path = project
    first = gitcmd.head(path)
    second = save(project, "b.py", "class B(Scene):\n    pass\n")
    for a, b in ((first, second), (first[:7], second[:7])):
        body = served.gateway.get(f"/git/diff?project={pid}&a={a}&b={b}").json()
        assert "+class B(Scene):" in body["diff"]
        assert [s["path"] for s in body["stat"]] == ["scenes/b.py"]
    log = served.gateway.get(f"/git/log?project={pid}").json()
    assert [c["commit"] for c in log["commits"]][:2] == [second, first]


def test_git_diff_over_two_hundred_kilobytes_is_truncated_and_says_so(
    served, project, tool_context
):
    pid, path = project
    tools.call("art98_new_take", {"take": "big"}, tool_context(path))
    folder = paths.takes_dir() / "big"
    (folder / "assets" / "big.txt").write_text("".join(f"row {i:06d}\n" for i in range(40000)))
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "big")
    body = served.gateway.get(f"/git/diff?project={pid}&a=main&b=take/big").json()
    assert body["truncated"] is True and len(body["diff"].encode()) <= 200 * 1024


@pytest.mark.parametrize("rev", ["-x", "a..b", "nobranch"])
def test_git_diff_refuses_an_unsafe_or_missing_revision_with_400(
    served, project, rev, tool_context
):
    pid, _ = project
    make_takes(project, tool_context)
    for target in (
        f"/git/diff?project={pid}&a={rev}&b=main",
        f"/git/diff?project={pid}&a=main&b={rev}",
    ):
        reply = served.gateway.get(target)
        assert reply.status == 400, target
    assert served.gateway.get(f"/git/diff?project={pid}&a=main").status == 400
    assert served.gateway.get(f"/git/diff?project={pid}&a=main&b=main&path=../x").status == 400
    assert served.gateway.get(f"/git/diff?project={pid}&a=main&b=main&from_fork=2").status == 400


def test_use_take_fast_forwards_main_removes_the_checkout_and_keeps_the_take(
    served, project, tool_context
):
    pid, path = project
    make_takes(project, tool_context)
    tip = git(path, "rev-parse", "take/a").strip()
    reply = served.gateway.post("/git/use-take", {"project": pid, "take": "take/a"})
    assert reply.status == 200
    assert reply.json()["head"] == tip and reply.json()["take"] == "take/a"
    assert reply.json()["how"] == "fast-forward"
    assert git(path, "rev-parse", "main").strip() == tip
    assert git(path, "rev-parse", "take/a").strip() == tip
    assert "take/b" in git(path, "branch")
    assert not (paths.takes_dir() / "a").exists() and (paths.takes_dir() / "b").is_dir()
    assert git(path, "branch", "--show-current").strip() == "main"
    assert "reset" not in git(path, "reflog")


def test_use_take_joins_a_moved_main_in_one_merge_commit(served, project, tool_context):
    pid, path = project
    make_takes(project, tool_context)
    scenes.save(str(path), config.load(), "late.py", SCENE, "main moves")
    reply = served.gateway.post("/git/use-take", {"project": pid, "take": "take/b"})
    assert reply.status == 200 and reply.json()["how"] == "merge commit"
    assert len(git(path, "log", "-1", "--format=%P").split()) == 2
    assert (path / "scenes" / "b0.py").is_file() and (path / "scenes" / "late.py").is_file()
    assert "take/b" in git(path, "branch")


def test_use_take_with_a_conflict_is_409_changes_nothing_and_says_what_to_do(
    served, project, tool_context
):
    pid, path = project
    tc = tool_context(path)
    assert tools.call("art98_new_take", {"take": "c"}, tc)[0]["ok"]
    take = {"name": "a.py", "source": SCENE + "# take\n", "take": "c"}
    assert tools.call("art98_save_scene", take, tc)[0]["ok"]
    scenes.save(str(path), config.load(), "a.py", SCENE + "# main\n", "main edits it")
    before = refs(path)
    reply = served.gateway.post("/git/use-take", {"project": pid, "take": "take/c"})
    assert reply.status == 409 and reply.json()["code"] == "merge_conflict"
    assert "new take" in reply.json()["error"]
    assert refs(path) == before and gitcmd.busy_reason(path) is None


def test_use_take_resets_a_leftover_in_main_and_refuses_a_main_that_is_not_main(
    served, project, tool_context
):
    pid, path = project
    make_takes(project, tool_context)
    (path / "scenes" / "a.py").write_text(SCENE + "# edit\n")
    reset = served.gateway.post("/git/use-take", {"project": pid, "take": "take/a"})
    assert reset.status == 200
    assert (path / "scenes" / "a.py").read_text() == SCENE
    git(path, "branch", "other")
    git(path, "switch", "-q", "other")
    away = served.gateway.post("/git/use-take", {"project": pid, "take": "take/b"})
    assert away.status == 409 and away.json()["code"] == "wrong_branch"


def test_discard_take_removes_the_take_and_its_checkout_and_is_owner_only(
    served, project, tool_context
):
    pid, path = project
    make_takes(project, tool_context)
    refused = served.gateway.post(
        "/git/discard-take", {"project": pid, "take": "take/a"}, principal="agent-tool"
    )
    assert refused.status == 403 and (paths.takes_dir() / "a").is_dir()
    reply = served.gateway.post("/git/discard-take", {"project": pid, "take": "take/a"})
    assert reply.status == 200 and reply.json()["discarded"] == "take/a"
    assert not (paths.takes_dir() / "a").exists()
    assert "take/a" not in git(path, "branch") and "take/b" in git(path, "branch")
    assert git(path, "branch", "--show-current").strip() == "main"
    for bad in ("main", "nobranch", "-x", "take/a"):
        again = served.gateway.post("/git/discard-take", {"project": pid, "take": bad})
        assert again.status == 400, bad
    extra = served.gateway.post("/git/discard-take", {"project": pid, "take": "take/b", "x": 1})
    assert extra.status == 400


@pytest.mark.parametrize("take", ["nobranch", "-x", "HEAD", "abcdef1234"])
def test_use_take_refuses_a_name_that_is_not_an_existing_take(served, project, take):
    pid, path = project
    before = refs(path)
    reply = served.gateway.post("/git/use-take", {"project": pid, "take": take})
    assert reply.status == 400 and reply.json()["code"] == "bad_rev"
    assert refs(path) == before


def test_use_take_takes_a_project_and_a_take_and_nothing_else(served, project):
    pid, _ = project
    for body in (
        {"project": pid},
        {"project": pid, "take": 5},
        {"project": pid, "take": "x", "force": 1},
    ):
        assert served.gateway.post("/git/use-take", body).status == 400
    assert (
        served.gateway.post("/git/use-take", {"project": "p-00000000", "take": "x"}).status == 404
    )
