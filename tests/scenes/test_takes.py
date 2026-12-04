"""Takes: new take, take arguments, takes, diff and delivery, from a main and a Bot checkout."""

from __future__ import annotations

import pytest

from art98_crew import config, deliver, gitcmd, paths, repo, tools
from art98_crew.errors import ToolError
from tests.git_env import git, requires_git, snapshot

pytestmark = requires_git


SCENE = "class A(Scene):\n    def construct(self):\n        self.section('one')\n"


BOT = "crew/art98-studio/art98"


@pytest.fixture
def project(saved_scene):
    """A scenes repository with scenes/hello.py committed; returns its main checkout."""
    config.update(
        {
            "allow_render": True,
            "render_approval": "off",
        }
    )
    return saved_scene(SCENE)[1]


def call(tc, name, args=None):
    return tools.call(name, args or {}, tc)[0]


def save(tc, name, text, take=None, branch=None):
    args = {"name": name, "source": text, "message": f"edit {name}"}
    if take:
        args["take"] = take
    if branch:
        args["branch"] = branch
    return call(tc, "art98_save_scene", args)


def count(path, rng):
    return int(git(path, "rev-list", "--count", rng).strip())


def test_a_take_from_the_main_checkout_is_its_own_checkout_and_main_stays_on_main(
    project, render_context
):
    main_head = gitcmd.head(project)
    result = call(render_context(project), "art98_new_take", {"take": "a"})
    assert result["ok"] is True
    assert result["branch"] == "take/a" and result["take"] == "a" and result["from"] == "main"
    assert result["worktree"] == "main" and result["project"].startswith("p-")
    assert git(project, "branch", "--show-current").strip() == "main"
    assert git(project, "rev-parse", "main").strip() == main_head == result["head"]
    checkout = paths.takes_dir() / "a"
    assert git(checkout, "branch", "--show-current").strip() == "take/a"


def test_a_take_from_a_bot_checkout_stays_under_the_bots_prefix(
    project, new_worktree, render_context
):
    wt = new_worktree(project, "wt", BOT)
    tc = render_context(wt)
    first = call(tc, "art98_new_take", {"take": "w49-a"})
    assert first["branch"] == "crew/art98-studio/take-w49-a" and first["worktree"] == "linked"
    second = call(tc, "art98_new_take", {"take": "w49-b"})
    assert second["branch"] == "crew/art98-studio/take-w49-b"
    assert second["head"] == git(project, "rev-parse", "main").strip()
    assert git(wt, "branch", "--show-current").strip() == BOT  # the bot's own checkout is not moved
    assert git(project, "branch", "--show-current").strip() == "main"


def test_a_take_does_not_need_a_clean_main_and_a_leftover_is_not_touched_by_it(
    project, render_context
):
    (project / "scenes" / "hello.py").write_text(SCENE + "# edit\n")
    result = call(render_context(project), "art98_new_take", {"take": "a"})
    assert result["ok"] is True


def test_a_second_take_of_the_same_name_says_exists_and_does_not_move_it(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "# a\n", take="a")
    tip = git(project, "rev-parse", "take/a").strip()
    again = call(tc, "art98_new_take", {"take": "a"})
    assert again["code"] == "exists"
    assert git(project, "rev-parse", "take/a").strip() == tip


def test_where_a_take_starts_must_exist(project, render_context):
    tc = render_context(project)
    assert call(tc, "art98_new_take", {"take": "a", "from": "nobranch"})["code"] == "bad_rev"
    assert call(tc, "art98_new_take", {"take": "a", "from": "a" * 40})["code"] == "bad_rev"
    assert "take/a" not in git(project, "branch")
    start = gitcmd.head(project)
    made = call(tc, "art98_new_take", {"take": "b", "from": start[:10]})
    assert made["ok"] is True and made["head"] == start


@pytest.mark.parametrize("take", ["", "A", "a/b", "x" * 41])
def test_a_take_name_outside_the_pattern_is_refused(project, take, render_context):
    result = call(render_context(project), "art98_new_take", {"take": take})
    assert result["ok"] is False and result["code"] in ("bad_arguments",)
    assert git(project, "branch", "--list").split() == ["*", "main"]


def test_there_is_no_switch_tool_and_no_branch_tool(project, render_context):
    for name in ("art98_switch", "art98_branch"):
        assert name not in tools.TOOLS
        assert call(render_context(project), name, {"branch": "main"})["code"] == "unknown_tool"


def test_saves_on_two_takes_leave_two_takes_one_commit_each_beyond_main(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    first = save(tc, "hello.py", SCENE + "# take a\n", take="a", branch="take/a")
    call(tc, "art98_new_take", {"take": "b"})
    second = save(tc, "hello.py", SCENE + "# take b\n", take="b", branch="take/b")
    assert first["branch"] == "take/a" and second["branch"] == "take/b"
    assert first["take"] == "a" and first["committed_to"] == "a"
    assert count(project, "main..take/a") == 1 and count(project, "main..take/b") == 1
    assert count(project, "take/a..main") == 0
    assert git(project, "rev-parse", "main").strip() != first["commit"]
    assert "# take" not in (project / "scenes" / "hello.py").read_text()


def test_a_save_without_take_goes_to_main_and_says_so(project, render_context):
    out = save(render_context(project), "new.py", "x = 1\n")
    assert out["committed_to"] == "main" and out["take"] is None and out["branch"] == "main"


def test_a_save_into_a_take_that_does_not_exist_says_so_and_changes_nothing(
    project, render_context
):
    before = snapshot(project)
    out = save(render_context(project), "hello.py", SCENE + "# x\n", take="ghost")
    assert out["code"] == "not_found" and "art98_new_take" in out["error"]
    assert snapshot(project) == before


def test_a_save_or_render_that_names_the_wrong_branch_does_nothing(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    before = snapshot(project)
    bad = save(tc, "hello.py", SCENE + "# x\n", take="a", branch="main")
    assert bad["code"] == "wrong_branch" and bad["current"] == "take/a"
    render = call(tc, "art98_render", {"animation": "hello.py", "take": "a", "branch": "main"})
    assert render["code"] == "wrong_branch"
    assert snapshot(project) == before


def test_read_scene_and_media_read_the_named_take(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "# only in a\n", take="a")
    save(tc, "extra.py", "x = 1\n", take="a")
    assert "only in a" not in call(tc, "art98_read_scene", {"name": "hello.py"})["source"]
    read = call(tc, "art98_read_scene", {"name": "hello.py", "take": "a"})
    assert "only in a" in read["source"] and read["take"] == "a"
    main_files = {f["name"] for f in call(tc, "art98_media", {"kind": "scenes"})["files"]}
    take_files = {
        f["name"] for f in call(tc, "art98_media", {"kind": "scenes", "take": "a"})["files"]
    }
    assert "extra.py" not in main_files and "extra.py" in take_files


def test_a_bot_checkout_resolves_its_own_take_by_name(project, new_worktree, render_context):
    wt = new_worktree(project, "wt", BOT)
    tc = render_context(wt)
    made = call(tc, "art98_new_take", {"take": "w1-a"})
    out = save(tc, "hello.py", SCENE + "# w\n", take="w1-a", branch=made["branch"])
    assert out["ok"] is True and out["branch"] == "crew/art98-studio/take-w1-a"
    assert git(wt, "status", "--porcelain").strip() == ""
    assert git(wt, "rev-parse", "HEAD").strip() == git(project, "rev-parse", "main").strip()


def make_two_takes(project, tc):
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "# a1\n", take="a")
    save(tc, "hello.py", SCENE + "# a1\n# a2\n", take="a")
    call(tc, "art98_new_take", {"take": "b"})
    save(tc, "other.py", "class B(Scene):\n    def construct(self):\n        pass\n", take="b")


def test_takes_numbers_match_what_git_says(project, render_context):
    tc = render_context(project)
    make_two_takes(project, tc)
    save(tc, "late.py", "class L(Scene):\n    def construct(self):\n        pass\n")
    result = call(tc, "art98_takes")
    rows = {t["branch"]: t for t in result["takes"]}
    assert set(rows) == {"take/a", "take/b"} and result["base"] == "main"
    assert rows["take/a"]["take"] == "a"
    for name, row in rows.items():
        assert row["ahead"] == count(project, f"main..{name}")
        assert row["behind"] == count(project, f"{name}..main") == 1
        assert row["head"] == git(project, "rev-parse", name).strip()
        assert row["subject"] == git(project, "log", "-1", "--format=%s", name).strip()
        stat = git(project, "diff", "--numstat", f"main...{name}").split("\n")
        expect = [line.split("\t") for line in stat if line]
        assert [(f["added"], f["removed"], f["path"]) for f in row["files"]] == [
            (int(a), int(r), p) for a, r, p in expect
        ]
        assert row["diff_excerpt"].startswith("diff --git")
    assert rows["take/a"]["ahead"] == 2 and rows["take/b"]["ahead"] == 1
    assert result["worktree"] == "main" and result["branch"] == "main"


def test_a_bot_take_is_listed_with_the_takes_and_other_versions_are_not(
    project, new_worktree, render_context
):
    wt = new_worktree(project, "wt", BOT)
    git(project, "branch", "feature/thing")
    tc = render_context(wt)
    call(tc, "art98_new_take", {"take": "w1-a"})
    names = {t["branch"] for t in call(tc, "art98_takes")["takes"]}
    assert names == {BOT, "crew/art98-studio/take-w1-a"}


def test_the_diff_excerpt_is_cut_at_sixty_lines_and_four_thousand_characters(
    project, render_context
):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "".join(f"# line {i}\n" for i in range(200)), take="a")
    row = call(tc, "art98_takes")["takes"][0]
    assert len(row["diff_excerpt"].splitlines()) == 60 and row["diff_truncated"] is True
    wide = "x = 1\n" + "# " + "w" * 150 + "\n" * 1 + ("# " + "w" * 150 + "\n") * 59
    save(tc, "wide.py", wide, take="a")
    assert len(call(tc, "art98_takes")["takes"][0]["diff_excerpt"]) <= 4000


def test_recordings_are_joined_to_each_take_by_commit(project, render_context):
    tc = render_context(project)
    make_two_takes(project, tc)
    done = call(tc, "art98_render", {"animation": "hello.py", "take": "a", "wait_s": 30})
    assert done["ok"] is True
    rows = {t["branch"]: t for t in call(tc, "art98_takes")["takes"]}
    assert rows["take/b"]["recordings"] == []
    (recording,) = rows["take/a"]["recordings"]
    assert recording["gif_ref"] == done["gif"] and recording["ref"] == done["recording"]
    assert recording["ref"].startswith(rows["take/a"]["head"][:12])
    assert done["branch"] == "take/a" and done["commit"] == rows["take/a"]["head"]


def test_a_render_in_a_take_leaves_main_untouched_and_uses_the_takes_text(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "# only in a\n", take="a")
    before = snapshot(project)
    done = call(tc, "art98_render", {"animation": "hello.py", "take": "a", "wait_s": 30})
    assert done["ok"] is True
    assert snapshot(project) == before
    assert done["commit"] == git(paths.takes_dir() / "a", "rev-parse", "HEAD").strip()


def test_the_takes_of_a_repository_without_a_default_branch_say_so(project, render_context):
    git(project, "branch", "-q", "-m", "main", "trunk")
    assert call(render_context(project), "art98_takes")["takes"] == []


def test_diff_returns_the_text_and_the_numbers_between_two_versions(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "# one\n", take="a")
    result = call(tc, "art98_diff", {"a": "main", "b": "take/a"})
    assert result["ok"] is True and result["truncated"] is False
    assert result["diff"] == git(project, "diff", "--no-ext-diff", "--no-renames", "main", "take/a")
    assert result["stat"] == [{"path": "scenes/hello.py", "added": 1, "removed": 0}]
    only = call(tc, "art98_diff", {"a": "main", "b": "take/a", "path": "scenes/hello.py"})
    assert only["diff"] == result["diff"]
    default_b = call(tc, "art98_diff", {"a": "main"})
    assert default_b["b"] == "HEAD" and default_b["diff"] == ""
    in_take = call(tc, "art98_diff", {"a": "main", "take": "a"})
    assert in_take["b"] == "HEAD" and in_take["diff"] == result["diff"]


def test_diff_over_two_hundred_kilobytes_is_cut_and_says_so(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "big"})
    folder = paths.takes_dir() / "big"
    (folder / "assets" / "big.txt").write_text("".join(f"line {i:06d}\n" for i in range(40000)))
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "big")
    result = call(tc, "art98_diff", {"a": "main", "b": "take/big"})
    assert result["truncated"] is True and len(result["diff"].encode()) <= 200 * 1024
    assert result["diff"].startswith("diff --git")


@pytest.mark.parametrize("rev", ["-x", "main..take/a", "nobranch", "a" * 40])
def test_diff_refuses_a_revision_that_is_not_a_commit_or_an_existing_take(
    project, rev, render_context
):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    for args in ({"a": rev}, {"a": "main", "b": rev}):
        result = call(tc, "art98_diff", args)
        assert result["ok"] is False and result["code"] in ("bad_rev", "git_error"), args


@pytest.mark.parametrize("path", ["../x", "/etc/passwd", ".git/config"])
def test_diff_refuses_a_path_that_leaves_the_repository(project, path, render_context):
    result = call(render_context(project), "art98_diff", {"a": "main", "path": path})
    assert result["ok"] is False and result["code"] == "bad_path"


def test_a_contact_sheet_without_a_recording_needs_a_render_of_that_take(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    result = call(tc, "art98_contact_sheet", {"take": "a"})
    assert result["ok"] is False and result["code"] == "not_found" and "take a" in result["error"]
    assert call(tc, "art98_contact_sheet", {"take": "ghost"})["code"] == "not_found"
    assert call(tc, "art98_contact_sheet", {})["code"] == "not_found"


def rendered_take(project, render_context):
    tc = render_context(project)
    call(tc, "art98_new_take", {"take": "a"})
    save(tc, "hello.py", SCENE + "# a\n", take="a")
    assert call(tc, "art98_render", {"animation": "hello.py", "take": "a", "wait_s": 30})["ok"]
    return tc


def test_copy_to_cwd_in_the_scenes_repository_goes_to_an_ignored_art98_out(project, render_context):
    tc = rendered_take(project, render_context)
    result = call(tc, "art98_takes", {"copy_to_cwd": True})
    (copied,) = result["gifs_in_cwd"]
    assert copied.startswith("art98-out/take-a-") and copied.endswith(".gif")
    assert (project / copied).read_bytes()[:3] == b"GIF"
    assert git(project, "status", "--porcelain").strip() == ""


def test_copy_to_cwd_outside_any_repository_writes_there(project, tmp_path, render_context):
    rendered_take(project, render_context)
    plain = tmp_path / "plain"
    plain.mkdir()
    result = call(render_context(plain), "art98_takes", {"copy_to_cwd": True})
    assert result["ok"] is True and len(result["gifs_in_cwd"]) == 1
    assert (plain / result["gifs_in_cwd"][0]).is_file()


def test_copy_to_cwd_in_a_foreign_repository_is_refused_and_writes_nothing(
    project, new_repo, render_context
):
    rendered_take(project, render_context)
    foreign = new_repo("code")
    before = snapshot(foreign)
    result = call(render_context(foreign), "art98_takes", {"copy_to_cwd": True})
    assert result["ok"] is False and result["code"] == "foreign_repo"
    assert snapshot(foreign) == before and not (foreign / "art98-out").exists()
    plain = call(render_context(foreign), "art98_takes")
    assert plain["ok"] is True and plain["worktree"] == "main"


def test_deliver_refuses_a_repository_that_does_not_ignore_art98_out(project):
    (project / ".gitignore").write_text("*.mp4\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "ignore less")
    source = project / "x.gif"
    source.write_bytes(b"GIF89a")
    with pytest.raises(ToolError) as error:
        deliver.copy_to_cwd(source, "x.gif", project)
    assert error.value.code == "not_ignored" and not (project / "art98-out").exists()


@pytest.mark.parametrize("name", ["../x.gif", ".x.gif", "x.png", "x\0.gif"])
def test_deliver_takes_bare_names_only(project, tmp_path, name):
    source = tmp_path / "x.gif"
    source.write_bytes(b"GIF89a")
    with pytest.raises(ToolError) as error:
        deliver.copy_to_cwd(source, name, tmp_path)
    assert error.value.code == "bad_arguments"


def test_repo_take_names_follow_the_current_checkout(project, new_worktree):
    ctx = repo.resolve(project, config.load(), create=False)
    assert repo.take_branch_name(ctx, "a") == "take/a"
    wt = new_worktree(project, "wt", BOT)
    linked = repo.resolve(wt, config.load(), create=False)
    assert repo.take_branch_name(linked, "a") == "crew/art98-studio/take-a"
