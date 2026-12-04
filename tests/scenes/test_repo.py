"""The scenes repository: layout, saves, takes as checkouts, reverts, push, resolution."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from art98_crew import config, gitcmd, paths, projects, repo, scenes, tools
from art98_crew.config import Config
from art98_crew.errors import ToolError
from tests.git_env import (
    count_commits,
    git,
    make_repo,
    refs,
    requires_git,
    snapshot,
)

pytestmark = requires_git


def new_ctx(tmp_path, name="hauntings", **kw):
    cwd = tmp_path / "work" / name
    cwd.mkdir(parents=True, exist_ok=True)
    cfg = Config(**kw)
    return repo.resolve(cwd, cfg, create=True), cfg, cwd


def test_the_repository_is_scenes_in_the_data_folder_whatever_the_working_folder(tmp_path):
    first, cfg, cwd = new_ctx(tmp_path, "hauntings")
    other, _, _ = new_ctx(tmp_path, "something-else")
    assert first.worktree == paths.scenes_repo_dir().resolve()
    assert other.worktree == first.worktree and other.project.id == first.project.id
    assert first.kind == "main" and first.branch == "main"
    assert first.project.id.startswith("p-") and len(first.project.id) == 10
    assert repo.resolve(None, cfg, create=False).worktree == first.worktree


def test_creation_makes_exactly_one_commit_with_the_five_seed_files(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    assert count_commits(ctx.worktree) == 1
    assert git(ctx.worktree, "log", "--format=%s").strip() == "Start scenes repo"
    files = git(ctx.worktree, "ls-files").split()
    assert sorted(files) == [
        ".gitignore",
        "README.md",
        "assets/.gitkeep",
        "scenes/hello.py",
        "states/clean.json",
    ]
    ignore = (ctx.worktree / ".gitignore").read_text().splitlines()
    for line in ("*.sections/", "__pycache__/", "art98-out/", "*.mp4", "*.gif", ".art98-tmp/"):
        assert line in ignore
    assert git(ctx.worktree, "status", "--porcelain") == ""


def test_resolve_without_create_says_not_found_and_makes_nothing(tmp_path, default_cfg):
    cwd = tmp_path / "work" / "x"
    cwd.mkdir(parents=True)
    with pytest.raises(ToolError) as caught:
        repo.resolve(cwd, default_cfg, create=False)
    assert caught.value.code == "not_found"
    assert not paths.scenes_repo_dir().exists()


def test_a_second_resolve_finds_the_same_project(tmp_path):
    first, cfg, cwd = new_ctx(tmp_path)
    again = repo.resolve(cwd, cfg, create=False)
    assert again.project.id == first.project.id and again.head == first.head


def test_the_main_checkout_a_subfolder_and_a_linked_checkout_are_one_project(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    inside = repo.resolve(ctx.worktree / "scenes", cfg)
    assert inside.kind == "main" and inside.project.id == ctx.project.id
    repo.start_take(ctx, "a", None)
    linked = repo.resolve(None, cfg, take="a")
    assert linked.kind == "linked"
    assert linked.project.id == ctx.project.id
    assert linked.worktree == (paths.takes_dir() / "a").resolve()
    assert linked.branch == "take/a"
    assert linked.fields() == {
        "project": ctx.project.id,
        "worktree": "linked",
        "branch": "take/a",
        "take": "a",
    }
    assert ctx.fields()["take"] is None
    assert repo.resolve(linked.worktree, cfg).worktree == linked.worktree


def test_a_foreign_repository_is_never_touched_and_the_one_repo_is_used(new_repo, default_cfg):
    code = new_repo("code", {"app.py": "x = 1\n"})
    (code / "src").mkdir()
    before = snapshot(code)
    files_before = sorted(p.name for p in code.rglob("*") if ".git" not in p.parts)
    cfg = default_cfg
    ctx = repo.resolve(code / "src", cfg, create=True)
    assert ctx.worktree == paths.scenes_repo_dir().resolve()
    ctx = repo.resolve(code, cfg, create=True)
    assert ctx.worktree == paths.scenes_repo_dir().resolve()
    assert snapshot(code) == before
    assert sorted(p.name for p in code.rglob("*") if ".git" not in p.parts) == files_before


def test_a_non_empty_folder_that_is_not_a_repository_is_not_used(tmp_path, default_cfg):
    folder = paths.scenes_repo_dir()
    folder.mkdir(parents=True)
    (folder / "a.txt").write_text("x")
    with pytest.raises(ToolError) as caught:
        repo.resolve(tmp_path, default_cfg, create=True)
    assert caught.value.code == "not_empty"
    assert not (folder / ".git").exists()


def test_the_identity_fallback_is_set_only_when_git_has_none(tmp_path, monkeypatch):
    ctx, _, _ = new_ctx(tmp_path, "withid")
    assert git(ctx.worktree, "config", "--local", "--get", "user.name", check=False) == ""
    import shutil

    shutil.rmtree(ctx.worktree)
    projects.default()
    empty = tmp_path / "empty-gitconfig"
    empty.write_text("[init]\n\tdefaultBranch = main\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))
    ctx, _, _ = new_ctx(tmp_path, "noid")
    assert git(ctx.worktree, "config", "--local", "--get", "user.name").strip() == "art98"
    assert (
        git(ctx.worktree, "config", "--local", "--get", "user.email").strip() == "art98@localhost"
    )
    assert (
        git(ctx.worktree, "log", "-1", "--format=%an <%ae>").strip().endswith("<art98@localhost>")
    )


def save(ctx, name, text, message=None):
    return repo.save_scene_file(ctx, name, text, message)


def test_a_save_writes_the_file_and_commits_only_that_file_after_resetting_a_leftover(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    (ctx.worktree / "states" / "other.json").write_text("{}")
    out = save(ctx, "intro.py", "x = 1\n", "first draft")
    assert out["committed"] and len(out["short"]) == 7
    assert git(ctx.worktree, "log", "-1", "--format=%s").strip() == "scene intro: first draft"
    assert git(ctx.worktree, "show", "--name-only", "--format=", "HEAD").split() == [
        "scenes/intro.py"
    ]
    assert git(ctx.worktree, "status", "--porcelain") == ""  # the leftover file was reset


def test_an_identical_second_save_makes_no_commit_and_a_changed_one_makes_another(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    save(ctx, "a.py", "x = 1\n")
    n = count_commits(ctx.worktree)
    assert save(ctx, "a.py", "x = 1\n") == {"committed": False, "note": "unchanged"}
    assert count_commits(ctx.worktree) == n
    save(ctx, "a.py", "x = 2\n")
    assert count_commits(ctx.worktree) == n + 1
    assert git(ctx.worktree, "show", "HEAD~1:scenes/a.py") == "x = 1\n"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, "save"),
        ("", "save"),
        ("  hi\nthere\x07 \tyou ", "hi there you"),
        ("x" * 100, "x" * 72),
        ("\n\r", "save"),
    ],
)
def test_the_commit_summary_is_one_clean_line_of_at_most_72_characters(raw, expected):
    assert repo.summary(raw) == expected


def test_a_save_resets_leftover_uncommitted_changes_and_logs_one_line(tmp_path, capsys):
    ctx, _, _ = new_ctx(tmp_path)
    save(ctx, "a.py", "x = 1\n")
    (ctx.worktree / "scenes" / "a.py").write_text("crash leftover\n")
    (ctx.worktree / "scenes" / "u.py").write_text("untracked\n")
    capsys.readouterr()
    out = save(ctx, "a.py", "x = 2\n")
    assert out["committed"]
    assert (ctx.worktree / "scenes" / "a.py").read_text() == "x = 2\n"
    assert not (ctx.worktree / "scenes" / "u.py").exists()
    lines = [ln for ln in capsys.readouterr().err.splitlines() if "leftover" in ln]
    assert len(lines) == 1 and "2 files" in lines[0] and "main" in lines[0]
    assert repo.dirty_paths(ctx.worktree) == []


def test_a_clean_save_logs_nothing_and_ignored_captures_survive_a_reset(tmp_path, capsys):
    ctx, _, _ = new_ctx(tmp_path)
    keep = ctx.worktree / "scenes" / "a.sections" / "intro.json"
    keep.parent.mkdir(parents=True)
    keep.write_text("{}")
    capsys.readouterr()
    save(ctx, "a.py", "x = 1\n")
    assert "leftover" not in capsys.readouterr().err
    (ctx.worktree / "scenes" / "a.py").write_text("leftover\n")
    save(ctx, "b.py", "y = 1\n")
    assert keep.read_text() == "{}"


def test_a_failed_commit_leaves_the_file_written_and_says_commit_failed(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    (ctx.worktree / ".git" / "index.lock").write_text("")
    with pytest.raises(ToolError) as caught:
        save(ctx, "a.py", "x = 1\n")
    assert caught.value.code == "commit_failed"
    assert (ctx.worktree / "scenes" / "a.py").read_text() == "x = 1\n"
    assert not list((ctx.worktree / "scenes").glob(".*.tmp"))
    (ctx.worktree / ".git" / "index.lock").unlink()
    assert repo.dirty_paths(ctx.worktree) == ["scenes/a.py"]


@pytest.mark.parametrize("marker", ["MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD"])
def test_a_write_during_an_unfinished_operation_says_repo_busy(tmp_path, marker):
    ctx, _, _ = new_ctx(tmp_path)
    (ctx.worktree / ".git" / marker).write_text("x")
    with pytest.raises(ToolError) as caught:
        save(ctx, "a.py", "x = 1\n")
    assert caught.value.code == "repo_busy"
    assert not (ctx.worktree / "scenes" / "a.py").exists()


def test_a_write_on_a_detached_head_says_detached_head(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    git(ctx.worktree, "checkout", "-q", "--detach")
    with pytest.raises(ToolError) as caught:
        save(ctx, "a.py", "x = 1\n")
    assert caught.value.code == "detached_head"


def test_two_threads_saving_to_one_worktree_take_turns(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    errors = []

    def work(name):
        try:
            for i in range(4):
                save(ctx, name, f"x = {i}\n", f"step {i}")
        except Exception as error:  # pragma: no cover
            errors.append(error)

    threads = [threading.Thread(target=work, args=(f"t{n}.py",)) for n in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert count_commits(ctx.worktree) == 1 + 8
    assert git(ctx.worktree, "status", "--porcelain") == ""


def test_wrong_branch_is_refused_with_the_current_version(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    repo.check_branch(ctx, None)
    repo.check_branch(ctx, "main")
    with pytest.raises(ToolError) as caught:
        repo.check_branch(ctx, "take/x")
    assert caught.value.code == "wrong_branch" and caught.value.extra["current"] == "main"


def test_a_take_is_a_linked_checkout_and_main_stays_on_main(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    out = repo.start_take(ctx, "a", None)
    assert out["branch"] == "take/a" and out["from"] == "main"
    folder = paths.takes_dir() / "a"
    assert folder.is_dir() and gitcmd.branch(folder) == "take/a"
    assert gitcmd.branch(ctx.worktree) == "main"
    with pytest.raises(ToolError) as caught:
        repo.start_take(ctx, "a", None)
    assert caught.value.code == "exists"
    with pytest.raises(ToolError) as caught:
        repo.start_take(ctx, "Bad Name", None)
    assert caught.value.code == "bad_arguments"
    with pytest.raises(ToolError) as caught:
        repo.resolve(None, cfg, take="nope")
    assert caught.value.code == "not_found"


def test_a_take_can_start_from_a_commit(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    first = ctx.head
    save(ctx, "a.py", "x = 1\n")
    out = repo.start_take(ctx, "old", first)
    assert out["head"] == first
    with pytest.raises(ToolError) as caught:
        repo.start_take(ctx, "ghost", "abcdef1")
    assert caught.value.code == "bad_rev"


def test_a_bot_checkout_names_its_takes_under_its_prefix(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    git(ctx.worktree, "worktree", "add", "-q", "-b", "crew/bot/scenes", str(tmp_path / "bot-wt"))
    bot = repo.resolve(tmp_path / "bot-wt", cfg)
    assert bot.kind == "linked" and bot.branch == "crew/bot/scenes"
    assert repo.take_branch_name(bot, "w1-a") == "crew/bot/take-w1-a"
    out = repo.start_take(bot, "w1-a", None)
    assert out["branch"] == "crew/bot/take-w1-a"
    again = repo.resolve(tmp_path / "bot-wt", cfg, take="w1-a")
    assert again.branch == "crew/bot/take-w1-a" and again.take == "w1-a"
    assert again.worktree == (paths.takes_dir() / "crew.bot.take-w1-a").resolve()


def test_use_take_fast_forwards_main_removes_the_checkout_and_keeps_the_take(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    repo.start_take(ctx, "a", None)
    take = repo.resolve(None, cfg, take="a")
    save(take, "t.py", "x = 1\n")
    take_head = gitcmd.head(take.worktree)
    out = repo.use_take(ctx, "take/a")
    assert out["head"] == take_head and out["how"] == "fast-forward"
    assert gitcmd.head(ctx.worktree) == take_head and gitcmd.branch(ctx.worktree) == "main"
    assert "take/a" in gitcmd.branches(ctx.worktree)
    assert not (paths.takes_dir() / "a").exists()
    assert [w["branch"] for w in gitcmd.worktrees(ctx.worktree)] == ["main"]
    again = repo.resolve(None, cfg, take="a")  # the checkout is made again on demand
    assert again.worktree.is_dir() and again.branch == "take/a"


def test_use_take_makes_a_merge_commit_when_main_moved(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    repo.start_take(ctx, "a", None)
    save(repo.resolve(None, cfg, take="a"), "t.py", "x = 1\n")
    save(ctx, "m.py", "y = 1\n")
    out = repo.use_take(ctx, "take/a")
    assert out["how"] == "merge commit"
    assert git(ctx.worktree, "log", "-1", "--format=%P").split().__len__() == 2
    assert git(ctx.worktree, "log", "-1", "--format=%s").strip() == "Use take a"
    assert (ctx.worktree / "scenes" / "t.py").is_file() and (
        ctx.worktree / "scenes" / "m.py"
    ).is_file()
    assert gitcmd.branch(ctx.worktree) == "main"


def test_use_take_with_a_conflict_changes_nothing_and_says_what_to_do(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    save(ctx, "c.py", "v = 0\n")
    repo.start_take(ctx, "a", None)
    save(repo.resolve(None, cfg, take="a"), "c.py", "v = 1\n")
    save(ctx, "c.py", "v = 2\n")
    before = refs(ctx.worktree)
    with pytest.raises(ToolError) as caught:
        repo.use_take(ctx, "take/a")
    assert caught.value.code == "merge_conflict" and "new take" in caught.value.message
    assert refs(ctx.worktree) == before
    assert gitcmd.busy_reason(ctx.worktree) is None
    assert (ctx.worktree / "scenes" / "c.py").read_text() == "v = 2\n"


def test_use_take_refuses_a_name_that_is_not_a_take(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    with pytest.raises(ToolError) as caught:
        repo.use_take(ctx, "main")
    assert caught.value.code == "bad_rev"
    with pytest.raises(ToolError):
        repo.use_take(ctx, "take/missing")


def test_discard_take_removes_the_checkout_and_the_take(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    repo.start_take(ctx, "a", None)
    save(repo.resolve(None, cfg, take="a"), "t.py", "x = 1\n")
    (paths.takes_dir() / "a" / "scenes" / "leftover.py").write_text("x")
    out = repo.discard_take(ctx, "take/a")
    assert out == {"discarded": "take/a"}
    assert not (paths.takes_dir() / "a").exists()
    assert gitcmd.branches(ctx.worktree) == ["main"]
    assert [w["branch"] for w in gitcmd.worktrees(ctx.worktree)] == ["main"]
    with pytest.raises(ToolError):
        repo.discard_take(ctx, "main")


def test_revert_makes_a_new_commit_and_leaves_history_alone(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    save(ctx, "a.py", "x = 1\n")
    bad = gitcmd.head(ctx.worktree)
    n = count_commits(ctx.worktree)
    out = repo.revert_commit(ctx, bad)
    assert count_commits(ctx.worktree) == n + 1 and out["head"] != bad
    assert not (ctx.worktree / "scenes" / "a.py").exists()
    assert git(ctx.worktree, "log", "--format=%H").split().count(bad) == 1


def test_revert_refuses_a_merge_commit_a_missing_commit_and_a_conflict(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    repo.start_take(ctx, "a", None)
    save(repo.resolve(None, cfg, take="a"), "t.py", "x = 1\n")
    save(ctx, "m.py", "y = 1\n")
    repo.use_take(ctx, "take/a")
    merge = gitcmd.head(ctx.worktree)
    with pytest.raises(ToolError) as caught:
        repo.revert_commit(ctx, merge)
    assert "merge" in caught.value.message
    with pytest.raises(ToolError):
        repo.revert_commit(ctx, "abcdef1")
    save(ctx, "c.py", "v = 1\n")
    first = gitcmd.head(ctx.worktree)
    save(ctx, "c.py", "v = 2\n")
    before = git(ctx.worktree, "rev-parse", "HEAD")
    with pytest.raises(ToolError) as caught:
        repo.revert_commit(ctx, first)
    assert caught.value.code == "revert_failed"
    assert git(ctx.worktree, "rev-parse", "HEAD") == before
    assert gitcmd.busy_reason(ctx.worktree) is None


def test_revert_in_a_take_reverts_in_that_takes_checkout(tmp_path):
    ctx, cfg, _ = new_ctx(tmp_path)
    repo.start_take(ctx, "a", None)
    take = repo.resolve(None, cfg, take="a")
    save(take, "t.py", "x = 1\n")
    bad = gitcmd.head(take.worktree)
    repo.revert_commit(take, bad)
    assert not (take.worktree / "scenes" / "t.py").exists()
    assert gitcmd.branch(ctx.worktree) == "main" and gitcmd.head(ctx.worktree) == ctx.head


def test_push_sends_one_version_and_never_forces(tmp_path, new_bare):
    ctx, cfg, _ = new_ctx(tmp_path)
    remote = new_bare("remote.git")
    cfg = Config(remote_url=str(remote))
    repo.start_take(ctx, "a", None)
    out = repo.push(ctx, cfg, "take/a")
    assert out["pushed"] == "take/a"
    assert git(remote, "for-each-ref", "--format=%(refname)").split() == ["refs/heads/take/a"]
    save(repo.resolve(None, cfg, take="a"), "t.py", "x = 1\n")
    repo.push(ctx, cfg, "take/a")
    assert git(remote, "rev-parse", "take/a").strip() == gitcmd.head(paths.takes_dir() / "a")


def test_push_refuses_without_a_remote_or_with_another_origin_or_an_unknown_branch(
    tmp_path, new_bare, default_cfg
):
    ctx, _, _ = new_ctx(tmp_path)
    with pytest.raises(ToolError) as caught:
        repo.push(ctx, default_cfg, "main")
    assert caught.value.code == "no_remote"
    one = new_bare("one.git")
    two = new_bare("two.git")
    repo.push(ctx, Config(remote_url=str(one)), "main")
    with pytest.raises(ToolError) as caught:
        repo.push(ctx, Config(remote_url=str(two)), "main")
    assert caught.value.code == "remote_mismatch"
    with pytest.raises(ToolError):
        repo.push(ctx, Config(remote_url=str(one)), "nope")
    assert git(two, "for-each-ref").strip() == ""


def test_the_registry_holds_the_one_repository_as_the_default(tmp_path):
    ctx, _, _ = new_ctx(tmp_path)
    assert projects.by_path(ctx.worktree).id == ctx.project.id
    assert projects.by_id(ctx.project.id).path == ctx.worktree
    assert projects.default().id == ctx.project.id
    assert projects.by_path(tmp_path / "nowhere") is None
    assert projects.default_branch(ctx.project.id) == "main"
    assert len(projects.all_projects()) == 1


ROOT = Path(__file__).resolve().parents[2]


SCENE = "class A(Scene):\n    def construct(self):\n        self.section('one')\n"


def call(tc, name, args=None):
    return tools.call(name, args or {}, tc)[0]


def test_every_working_folder_gets_the_same_repository(
    tmp_path, new_repo, render_context, default_cfg
):
    code = new_repo("code", {"app.py": "x = 1\n"})
    plain = tmp_path / "plain"
    plain.mkdir()
    cfg = default_cfg
    where = {
        repo.resolve(folder, cfg, create=True).worktree
        for folder in (None, plain, code, code / ".git" / "..", tmp_path / "missing")
    }
    assert where == {paths.scenes_repo_dir().resolve()}
    assert len(projects.all_projects()) == 1
    for folder in (plain, code):
        saved = call(render_context(folder), "art98_save_scene", {"name": "a.py", "source": SCENE})
        assert saved["ok"] and saved["worktree"] == "main"
    assert (paths.scenes_repo_dir() / "scenes" / "a.py").is_file()
    assert not (code / "scenes").exists()


def test_the_main_checkout_never_leaves_main_through_any_call(
    tmp_path, render_context, default_cfg
):
    config.update({"allow_render": True, "render_approval": "off"})
    tc = render_context(tmp_path)
    main = paths.scenes_repo_dir()
    call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE})
    for take in ("a", "b"):
        assert call(tc, "art98_new_take", {"take": take})["ok"]
        call(
            tc, "art98_save_scene", {"name": "a.py", "source": SCENE + f"# {take}\n", "take": take}
        )
        assert call(tc, "art98_render", {"animation": "a.py", "take": take, "wait_s": 30})["ok"]
        assert gitcmd.branch(main) == "main"
    repo.use_take(repo.resolve(None, default_cfg), "take/a")
    repo.discard_take(repo.resolve(None, default_cfg), "take/b")
    assert gitcmd.branch(main) == "main"
    for forbidden in (["switch", "main"], ["checkout", "main"], ["switch", "-c", "x", "main"]):
        with pytest.raises(ToolError) as caught:
            gitcmd.run(main, forbidden)
        assert caught.value.code == "refused"
    assert "art98_switch" not in tools.TOOLS


def test_a_section_capture_belongs_to_the_takes_own_checkout(tmp_path, render_context, default_cfg):
    from art98_crew import captures

    tc = render_context(tmp_path)
    call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE})
    call(tc, "art98_new_take", {"take": "x"})
    take = repo.resolve(None, default_cfg, take="x").worktree
    main = paths.scenes_repo_dir()
    captures.record(take, "a.py", None, "c" * 40)
    assert captures.usable(take, "a.py", None) is True
    assert captures.usable(main, "a.py", None) is False


def test_a_leftover_in_a_take_is_reset_by_the_next_save_there_with_one_log_line(
    tmp_path, capsys, render_context, default_cfg
):
    tc = render_context(tmp_path)
    call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE})
    call(tc, "art98_new_take", {"take": "x"})
    take = repo.resolve(None, default_cfg, take="x").worktree
    (take / "scenes" / "a.py").write_text("crash\n")
    capsys.readouterr()
    out = call(tc, "art98_save_scene", {"name": "b.py", "source": SCENE, "take": "x"})
    assert out["ok"] and (take / "scenes" / "a.py").read_text() == SCENE
    lines = [ln for ln in capsys.readouterr().err.splitlines() if "leftover" in ln]
    assert len(lines) == 1 and "in x " in lines[0] and "scenes/a.py" in lines[0]
    assert repo.dirty_paths(take) == []


HOLDER = """
import sys
from pathlib import Path
sys.path.insert(0, {root!r})
from art98_crew import repo
with repo.repo_lock(Path(sys.argv[1])):
    print("locked", flush=True)
    sys.stdin.read()
"""


def test_the_lock_is_one_file_in_the_common_git_folder_for_every_checkout(tmp_path, render_context):
    call(render_context(tmp_path), "art98_save_scene", {"name": "a.py", "source": SCENE})
    call(render_context(tmp_path), "art98_new_take", {"take": "x"})
    main = paths.scenes_repo_dir()
    take = paths.takes_dir() / "x"
    with repo.repo_lock(take):
        pass
    assert (main / ".git" / "art98.lock").is_file()
    assert not list((main / ".git" / "worktrees").glob("*/art98.lock"))
    assert gitcmd.common_dir(take) == gitcmd.common_dir(main) == (main / ".git").resolve()


def test_a_second_process_waits_for_the_lock_taken_through_another_checkout(
    tmp_path, render_context
):
    call(render_context(tmp_path), "art98_save_scene", {"name": "a.py", "source": SCENE})
    call(render_context(tmp_path), "art98_new_take", {"take": "x"})
    main = paths.scenes_repo_dir()
    take = paths.takes_dir() / "x"
    env = {**os.environ, "ART98_APP_DATA": str(paths.data_dir())}
    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDER.format(root=str(ROOT)), str(take)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        assert holder.stdout.readline().strip() == "locked"
        entered = threading.Event()

        def waiter() -> None:
            with repo.repo_lock(main):
                entered.set()

        thread = threading.Thread(target=waiter, daemon=True)
        thread.start()
        assert not entered.wait(0.7)  # the other process holds the repository lock
        holder.stdin.close()
        assert entered.wait(10)
        thread.join(5)
    finally:
        holder.kill()
        holder.wait()


def test_a_save_in_the_backend_process_waits_for_another_process_using_a_take(
    tmp_path, render_context
):
    call(render_context(tmp_path), "art98_save_scene", {"name": "a.py", "source": SCENE})
    call(render_context(tmp_path), "art98_new_take", {"take": "x"})
    take = paths.takes_dir() / "x"
    env = {**os.environ, "ART98_APP_DATA": str(paths.data_dir())}
    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDER.format(root=str(ROOT)), str(take)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        assert holder.stdout.readline().strip() == "locked"
        finished = threading.Event()
        result: dict = {}

        def save() -> None:
            result.update(
                call(
                    render_context(tmp_path), "art98_save_scene", {"name": "b.py", "source": SCENE}
                )
            )
            finished.set()

        thread = threading.Thread(target=save, daemon=True)
        started = time.monotonic()
        thread.start()
        assert not finished.wait(0.7)
        holder.stdin.close()
        assert finished.wait(10) and result["ok"] is True
        assert time.monotonic() - started >= 0.7
    finally:
        holder.kill()
        holder.wait()


def old_repo(path: Path, take: str | None = None) -> Path:
    made = make_repo(path, {"scenes/old.py": "x = 1\n", "states/clean.json": "{}\n"})
    if take:
        git(made, "switch", "-q", "-c", f"take/{take}")
        (made / "scenes" / "t.py").write_text("y = 2\n")
        git(made, "add", "-A")
        git(made, "commit", "-q", "-m", "take work")
        git(made, "switch", "-q", "main")
    return made


def write_raw(**values) -> None:
    folder = paths.data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "config.json").write_text(json.dumps(values))


def test_old_scenes_settings_are_ignored_with_the_one_line_log(tmp_path):
    write_raw(
        scenes_root=str(tmp_path / "root"), scenes_repo=str(tmp_path / "mine"), live_interval_ms=500
    )
    cfg = config.load()
    assert cfg.live_interval_ms == 500 and cfg.problems == ()
    assert "scenes_root" not in config.public_view(cfg) and "scenes_repo" not in config.public_view(
        cfg
    )
    note = config.migrate_removed()
    assert note and "scenes_root" in note and "scenes_repo" in note
    saved = scenes.save(None, cfg, "a.py", SCENE, "first")
    assert paths.scenes_repo_dir().resolve() == projects.by_id(saved["project"]).path
    assert not (tmp_path / "root").exists()
    keys = {f.key for f in config.FIELDS}
    assert "scenes_root" not in keys and "scenes_repo" not in keys


def test_the_existing_repository_setting_is_the_advanced_sync_with_a_git_remote():
    row = next(r for r in config.schema() if r["key"] == "remote_url")
    assert row["group"] == "advanced" and row["label"] == "Sync with a git remote"
    assert "scenes" not in dict(config.GROUPS)


def test_old_repositories_are_imported_once_as_takes_and_left_untouched(
    tmp_path, capsys, default_cfg
):
    first = old_repo(tmp_path / "old-scenes" / "Hauntings", take="ending")
    second = old_repo(tmp_path / "mine")
    projects.register(first, "main", by="app")
    write_raw(scenes_repo=str(second), scenes_root=str(tmp_path / "old-scenes"))
    before = [(snapshot(p), refs(p)) for p in (first, second)]
    capsys.readouterr()
    ctx = repo.resolve(None, default_cfg, create=True)
    names = set(gitcmd.branches(ctx.worktree))
    assert {
        "main",
        "take/imported-hauntings",
        "take/hauntings-ending",
        "take/imported-mine",
    } <= names
    assert (
        git(ctx.worktree, "rev-parse", "take/imported-hauntings").strip()
        == git(first, "rev-parse", "main").strip()
    )
    assert (
        git(ctx.worktree, "rev-parse", "take/hauntings-ending").strip()
        == git(first, "rev-parse", "take/ending").strip()
    )
    assert [(snapshot(p), refs(p)) for p in (first, second)] == before
    log = [ln for ln in capsys.readouterr().err.splitlines() if "imported" in ln]
    assert len(log) == 3 and any("take hauntings-ending" in ln for ln in log)
    assert (paths.data_dir() / "scenes-import.json").is_file()
    assert (
        git(ctx.worktree, "rev-parse", "main").strip() == ctx.head
    )  # main is the new seed history
    # an imported take opens like any other
    opened = repo.resolve(None, default_cfg, take="hauntings-ending")
    assert (opened.worktree / "scenes" / "t.py").is_file()


def test_the_import_runs_once_and_a_later_old_repository_is_not_taken(
    tmp_path, capsys, default_cfg
):
    first = old_repo(tmp_path / "one")
    write_raw(scenes_repo=str(first))
    repo.resolve(None, default_cfg, create=True)
    later = old_repo(tmp_path / "two")
    write_raw(scenes_repo=str(later))
    capsys.readouterr()
    ctx = repo.resolve(None, default_cfg, create=True)
    assert "take/imported-two" not in gitcmd.branches(ctx.worktree)
    assert "imported" not in capsys.readouterr().err


def test_a_repository_whose_config_could_run_a_program_is_not_imported(
    tmp_path, capsys, default_cfg
):
    bad = old_repo(tmp_path / "bad")
    git(bad, "config", "--local", "core.hooksPath", str(tmp_path / "hooks"))
    write_raw(scenes_repo=str(bad))
    ctx = repo.resolve(None, default_cfg, create=True)
    assert "take/imported-bad" not in gitcmd.branches(ctx.worktree)
    assert "did not import bad" in capsys.readouterr().err


def test_with_nothing_old_the_marker_is_written_and_nothing_is_imported(capsys, default_cfg):
    ctx = repo.resolve(None, default_cfg, create=True)
    assert gitcmd.branches(ctx.worktree) == ["main"]
    assert json.loads((paths.data_dir() / "scenes-import.json").read_text())["imported"] == []
    assert "imported" not in capsys.readouterr().err


PLAIN_SCENE = "class A(Scene):\n    def construct(self):\n        pass\n"


@pytest.fixture
def layout(tmp_path, new_repo, new_worktree, saved_scene):
    project, main = saved_scene(PLAIN_SCENE)
    (main / "scenes" / "sub").mkdir()
    worktree = new_worktree(main, "wt", "crew/art98-studio/art98")
    foreign = new_repo("code")
    plain = tmp_path / "plain"
    plain.mkdir()
    return {
        "id": project,
        "main": main,
        "wt": worktree,
        "foreign": foreign,
        "plain": plain,
    }


def status(mcp_client, cwd) -> dict:
    with mcp_client(cwd) as client:
        client.initialize()
        return client.call("art98_status")["result"]["repo"]


def test_the_server_resolves_the_project_from_the_main_checkout_a_subfolder_and_a_worktree(
    layout, mcp_client
):
    here = status(mcp_client, layout["main"])
    assert (here["project"], here["worktree"], here["branch"]) == (layout["id"], "main", "main")
    sub = status(mcp_client, layout["main"] / "scenes" / "sub")
    assert (sub["project"], sub["worktree"], sub["branch"]) == (layout["id"], "main", "main")
    linked = status(mcp_client, layout["wt"])
    assert linked["project"] == layout["id"] and linked["worktree"] == "linked"
    assert linked["branch"] == "crew/art98-studio/art98"


def test_a_foreign_repository_and_a_plain_folder_use_the_one_scenes_repository(layout, mcp_client):
    before = snapshot(layout["foreign"])
    foreign = status(mcp_client, layout["foreign"])
    assert foreign["project"] == layout["id"] and foreign["worktree"] == "main"
    assert foreign["branch"] == "main"
    with mcp_client(layout["foreign"]) as client:
        client.initialize()
        saved = client.call("art98_save_scene", {"name": "z.py", "source": PLAIN_SCENE})["result"]
        assert saved["ok"] is True and saved["project"] == layout["id"]
    assert snapshot(layout["foreign"]) == before
    assert not (layout["foreign"] / "scenes").exists()
    plain = status(mcp_client, layout["plain"])
    assert plain["project"] == layout["id"] and plain["worktree"] == "main"
    assert (layout["main"] / "scenes" / "z.py").is_file()


def test_a_bot_checkout_saves_on_its_own_version_and_main_is_not_touched(layout, mcp_client):
    with mcp_client(layout["wt"]) as client:
        client.initialize()
        saved = client.call("art98_save_scene", {"name": "w.py", "source": PLAIN_SCENE})["result"]
    assert saved["worktree"] == "linked" and saved["branch"] == "crew/art98-studio/art98"
    assert (layout["wt"] / "scenes" / "w.py").is_file()
    assert not (layout["main"] / "scenes" / "w.py").exists()
    assert json.loads(json.dumps(saved))["project"] == layout["id"]
