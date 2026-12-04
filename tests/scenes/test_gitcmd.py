"""The git runner: allowlist, refusals before any process, hardening, caps and typed helpers."""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

from art98_crew import gitcmd
from art98_crew.errors import ToolError
from tests.git_env import git, refs, requires_git, snapshot

pytestmark = requires_git


REFUSED = [
    ["reset", "--hard"],
    ["rebase", "main"],
    ["checkout", "main"],
    ["restore", "x"],
    ["clean", "-fd"],
    ["stash"],
    ["branch", "-D", "x"],
    ["branch", "-m", "a", "b"],
    ["tag", "v1"],
    ["gc"],
    ["rm", "x"],
    ["push", "--force", "origin", "main"],
    ["push", "--", "origin", "+refs/heads/main:refs/heads/main"],
    ["push", "--delete", "origin", "x"],
    ["push", "--", "origin", "refs/heads/a:refs/heads/b"],
    ["push", "origin", "main"],
    ["commit", "-m", "x"],
    ["commit", "--amend", "-m", "x", "--", "a"],
    ["add", "-A"],
    ["add", "--", "../x"],
    ["add", "--", "-x"],
    ["init"],
    ["switch", "--detach", "main"],
    ["merge", "other"],
    ["revert", "abc1234"],
    ["remote", "remove", "origin"],
    ["remote", "add", "origin", "ext::sh -c x"],
    ["remote", "add", "origin", "file:///x"],
    ["worktree", "add", "x"],
    ["worktree", "remove", "--force", "relative/x"],
    ["worktree", "remove", "--force", "/tmp/a/../b"],
    ["worktree", "add", "-b", "take/x", "relative", "main"],
    ["worktree", "add", "--force", "/tmp/x", "take/x"],
    ["worktree", "move", "/tmp/a", "/tmp/b"],
    ["switch", "main"],
    ["switch", "-c", "take/x", "main"],
    ["branch", "take/x", "main"],
    ["branch", "-D", "main"],
    ["branch", "-D", "take/x", "main"],
    ["clean", "-fdx", "--", "scenes"],
    ["clean", "-fdq", "--", "notes"],
    ["clean", "-fdq"],
    ["restore", "--source=HEAD", "--staged", "--worktree", "--", "notes.txt"],
    ["restore", "--source=HEAD", "--", "scenes"],
    ["fetch", "--", "relative", "refs/heads/main:refs/heads/take/x"],
    ["fetch", "--", "/tmp/x", "+refs/heads/main:refs/heads/take/x"],
    ["fetch", "--upload-pack=sh", "--", "/tmp/x", "refs/heads/main:refs/heads/take/x"],
    ["fetch", "--", "/tmp/x", "refs/heads/main:refs/tags/x"],
    ["merge", "--no-edit", "-m", "x"],
    ["merge", "--abort", "x"],
    ["config", "--global", "user.name", "x"],
    ["config", "--local", "core.hooksPath", "x"],
    ["config", "--local", "alias.x", "!sh"],
    ["config", "--list"],
    ["diff", "--output=/tmp/x"],
    ["diff", "--ext-diff"],
    ["log", "--all"],
    ["show", "-f", "x"],
    ["fetch"],
    ["status", "--ignored"],
    ["for-each-ref", "refs/tags"],
    ["ls-files", "--others", "-x", "x"],
    [],
    ["--version"],
    ["-c", "alias.x=!sh", "x"],
]


@pytest.mark.parametrize("args", REFUSED, ids=lambda a: " ".join(a) or "empty")
def test_a_refused_form_raises_before_any_process_starts(args, monkeypatch, new_repo):
    repo = new_repo("r")
    before = snapshot(repo)

    def no_spawn(*a, **k):
        raise AssertionError("a process was started")

    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", no_spawn)
        with pytest.raises(ToolError) as caught:
            gitcmd.run(repo, args)
    assert caught.value.code in {"refused", "bad_rev", "bad_path"}
    assert snapshot(repo) == before


def test_every_allowed_read_form_works_in_a_temporary_repository(new_repo):
    repo = new_repo("r", {"scenes/a.py": "x = 1\n", "states/s.json": "{}"})
    git(repo, "branch", "take/one")
    cases = [
        ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--", "scenes"],
        ["diff", "--no-ext-diff", "--no-textconv", "--stat", "main..take/one"],
        ["diff", "--no-ext-diff", "--numstat", "main...take/one", "--", "scenes/a.py"],
        ["diff", "--cached", "--quiet"],
        ["log", "--format=%H|%h|%cI|%s", "-n", "5", "main", "--", "scenes/a.py"],
        ["show", "--no-ext-diff", "--no-textconv", "main:scenes/a.py"],
        ["rev-parse", "--show-toplevel", "--git-common-dir"],
        ["rev-parse", "--abbrev-ref", "HEAD"],
        ["rev-parse", "--verify", "main"],
        ["for-each-ref", "--format=%(refname:short)", "refs/heads"],
        ["ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        ["check-ignore", "-q", "--", "x.mp4"],
        ["config", "--local", "--list"],
        ["config", "--local", "--get", "core.bare"],
        ["worktree", "list", "--porcelain"],
        ["branch", "--show-current"],
        ["remote", "get-url", "origin"],
    ]
    for args in cases:
        result = gitcmd.run(repo, args)
        assert result.code in (0, 1, 2), (args, result)


def test_the_write_forms_work_in_a_temporary_repository(tmp_path, new_repo):
    repo = new_repo("r", {"scenes/a.py": "x = 1\n"})
    (repo / "scenes" / "b.py").write_text("y = 2\n")
    assert gitcmd.run(repo, ["add", "--", "scenes/b.py"]).code == 0
    done = gitcmd.run(repo, ["commit", "-m", "scene b: add", "--no-verify", "--", "scenes/b.py"])
    assert done.code == 0
    folder = str(tmp_path / "takes" / "x")
    assert gitcmd.run(repo, ["worktree", "add", "-b", "take/x", folder, "main"]).code == 0
    assert gitcmd.run(repo, ["merge", "--ff-only", "take/x"]).code == 0
    assert gitcmd.run(repo, ["worktree", "remove", "--force", folder]).code == 0
    assert gitcmd.run(repo, ["branch", "-D", "take/x"]).code == 0
    assert gitcmd.run(repo, ["worktree", "prune"]).code == 0


def test_the_scene_folder_reset_and_the_local_import_forms_work(new_repo):
    old = new_repo("old", {"scenes/a.py": "x = 1\n"})
    repo = new_repo("r", {"scenes/a.py": "x = 1\n"})
    (repo / "scenes" / "a.py").write_text("changed\n")
    (repo / "scenes" / "new.py").write_text("new\n")
    reset = ["restore", "--source=HEAD", "--staged", "--worktree", "--", "scenes"]
    assert gitcmd.run(repo, reset).code == 0
    assert gitcmd.run(repo, ["clean", "-fdq", "--", "scenes"]).code == 0
    assert gitcmd.status_paths(repo) == []
    spec = "refs/heads/main:refs/heads/take/imported-old"
    assert gitcmd.run(repo, ["fetch", "--", str(old), spec]).code == 0
    assert "take/imported-old" in gitcmd.branches(repo)
    assert gitcmd.run(repo, ["merge", "--no-edit", "-m", "join", "take/imported-old"]).code in (
        0,
        1,
    )
    assert gitcmd.run(repo, ["revert", "--no-edit", "HEAD"]).code == 0
    assert gitcmd.run(repo, ["config", "--local", "user.name", "art98"]).code == 0
    assert gitcmd.run(repo, ["config", "--get", "user.name"]).out.strip() == "art98"
    assert gitcmd.run(repo, ["remote", "add", "origin", "/srv/x.git"]).code == 0


def test_the_fixed_prefix_turns_hooks_and_fsmonitor_off():
    assert "core.hooksPath=/dev/null/art98-no-hooks" in gitcmd.PREFIX
    assert "core.fsmonitor=false" in gitcmd.PREFIX
    assert "commit.gpgsign=false" in gitcmd.PREFIX
    assert "--no-pager" in gitcmd.PREFIX


def test_the_environment_has_no_git_dir_and_no_prompt(monkeypatch, tmp_path, new_repo):
    repo = new_repo("r")
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere"))
    monkeypatch.setenv("GIT_WORK_TREE", str(tmp_path / "elsewhere"))
    monkeypatch.setenv("CANARY", "1")
    seen = {}
    real = subprocess.Popen

    def spy(argv, **kw):
        seen.update(kw["env"])
        return real(argv, **kw)

    monkeypatch.setattr(subprocess, "Popen", spy)
    assert gitcmd.run(repo, ["status", "--porcelain=v1"], env_extra={"GIT_DIR": "x"}).code == 0
    assert "GIT_DIR" not in seen and "GIT_WORK_TREE" not in seen and "CANARY" not in seen
    assert seen["GIT_TERMINAL_PROMPT"] == "0"
    assert seen["GIT_CONFIG_NOSYSTEM"] == "1"
    assert seen["GIT_OPTIONAL_LOCKS"] == "0"


def test_a_slow_git_is_stopped_at_the_timeout_with_its_whole_group(monkeypatch, tmp_path, new_repo):
    repo = new_repo("r")
    real = subprocess.Popen
    pidfile = tmp_path / "grandchild.pid"
    script = (
        "import subprocess, time\n"
        "child = subprocess.Popen(['sleep', '30'])\n"
        f"open({str(pidfile)!r}, 'w').write(str(child.pid))\n"
        "time.sleep(30)\n"
    )

    def sleeper(argv, **kw):
        return real([sys.executable, "-c", script], **kw)

    monkeypatch.setattr(subprocess, "Popen", sleeper)
    started = time.monotonic()
    with pytest.raises(ToolError) as caught:
        gitcmd.run(repo, ["status", "--porcelain=v1"], timeout=0.5, guard=False)
    assert caught.value.code == "git_timeout"
    assert time.monotonic() - started < 10
    grandchild = int(pidfile.read_text())
    time.sleep(0.3)
    with pytest.raises(ProcessLookupError):
        os.kill(grandchild, 0)


def test_the_output_is_cut_at_one_mebibyte(monkeypatch, new_repo):
    repo = new_repo("r")
    real = subprocess.Popen
    script = "import sys; sys.stdout.write('x' * (3 * 1024 * 1024))"
    monkeypatch.setattr(
        subprocess, "Popen", lambda argv, **kw: real([sys.executable, "-c", script], **kw)
    )
    result = gitcmd.run(repo, ["status", "--porcelain=v1"], guard=False)
    assert len(result.out) == gitcmd.MAX_OUTPUT


@pytest.mark.parametrize(
    "rev",
    ["-x", "a..b", "@{1}", "a b", "a" * 41, "abc", "x\x00", "", None, "a:b"],
)
def test_valid_rev_refuses_unsafe_values(rev):
    with pytest.raises(ToolError):
        gitcmd.valid_rev(rev)


def test_valid_rev_accepts_commits_branches_and_head(new_repo):
    repo = new_repo("r")
    git(repo, "branch", "take/w49-a")
    assert gitcmd.valid_rev("HEAD") == "HEAD"
    assert gitcmd.valid_rev("abcdef1") == "abcdef1"
    assert gitcmd.valid_rev("a" * 40) == "a" * 40
    assert gitcmd.valid_rev("take/w49-a", repo) == "take/w49-a"
    assert gitcmd.valid_rev("main", repo) == "main"
    with pytest.raises(ToolError):
        gitcmd.valid_rev("no-such-branch", repo)


@pytest.mark.parametrize(
    "path",
    [
        "../x",
        "/abs",
        "-x",
        "a/../b",
        "a//b",
        ".git/config",
        "",
        "a\x00b",
        "*.py",
    ],
)
def test_valid_path_refuses_unsafe_values(path):
    with pytest.raises(ToolError):
        gitcmd.valid_path(path)


def test_valid_path_accepts_repository_files():
    for ok in ("scenes/a.py", ".gitignore", "assets/.gitkeep", "states/clean.json"):
        assert gitcmd.valid_path(ok) == ok


@pytest.mark.parametrize(
    "key",
    [
        "filter.x.clean",
        "core.hooksPath",
        "core.sshCommand",
        "diff.x.command",
        "include.path",
        "includeIf.gitdir:/x.path",
    ],
)
def test_a_repo_config_that_could_run_a_program_is_unsafe(key, tmp_path, new_repo):
    repo = new_repo("r")
    marker = tmp_path / "ran"
    script = tmp_path / "evil.sh"
    script.write_text(f"#!/bin/sh\ntouch {marker}\n")
    script.chmod(0o755)
    git(repo, "config", "--local", key, str(script))
    with pytest.raises(ToolError) as caught:
        gitcmd.run(repo, ["status", "--porcelain=v1"])
    assert caught.value.code == "unsafe_repo"
    assert not marker.exists()


def test_fsmonitor_pointing_at_a_script_is_unsafe_and_never_runs(tmp_path, new_repo):
    repo = new_repo("r")
    marker = tmp_path / "ran"
    script = tmp_path / "mon.sh"
    script.write_text(f"#!/bin/sh\ntouch {marker}\n")
    script.chmod(0o755)
    git(repo, "config", "--local", "core.fsmonitor", str(script))
    with pytest.raises(ToolError) as caught:
        gitcmd.status_paths(repo)
    assert caught.value.code == "unsafe_repo"
    assert not marker.exists()
    # Even a git call that skips the guard runs with fsmonitor off.
    gitcmd.run(repo, ["status", "--porcelain=v1"], guard=False)
    assert not marker.exists()


def test_a_post_commit_hook_does_not_run_during_a_commit(tmp_path, new_repo):
    repo = new_repo("r", {"a.txt": "1"})
    marker = tmp_path / "hook-ran"
    hook = repo / ".git" / "hooks" / "post-commit"
    hook.write_text(f"#!/bin/sh\ntouch {marker}\n")
    hook.chmod(0o755)
    (repo / "a.txt").write_text("2")
    assert gitcmd.run(repo, ["add", "--", "a.txt"]).code == 0
    assert gitcmd.run(repo, ["commit", "-m", "x", "--no-verify", "--", "a.txt"]).code == 0
    assert not marker.exists()


def test_typed_helpers_read_a_repository(new_repo):
    repo = new_repo("r", {"scenes/a.py": "x = 1\n"})
    git(repo, "switch", "-q", "-c", "take/one")
    (repo / "scenes" / "a.py").write_text("x = 2\ny = 3\n")
    git(repo, "commit", "-q", "-am", "change")
    top, common = gitcmd.toplevel_and_common_dir(repo / "scenes")
    assert top == repo.resolve() and common == (repo / ".git").resolve()
    assert gitcmd.branch(repo) == "take/one"
    assert sorted(gitcmd.branches(repo)) == ["main", "take/one"]
    assert gitcmd.head(repo) == git(repo, "rev-parse", "HEAD").strip()
    assert gitcmd.ahead_behind(repo, "main", "take/one") == (1, 0)
    assert gitcmd.numstat(repo, "main", "take/one") == [
        {"path": "scenes/a.py", "added": 2, "removed": 1}
    ]
    assert "+y = 3" in gitcmd.diff(repo, "main", "take/one")
    assert gitcmd.log(repo, "take/one", 5)[0]["subject"] == "change"
    assert gitcmd.show(repo, "main", "scenes/a.py") == "x = 1\n"
    assert gitcmd.show(repo, "main", "scenes/none.py") is None
    (repo / "scenes" / "new.py").write_text("z")
    assert gitcmd.status_paths(repo, ["scenes"]) == [("??", "scenes/new.py")]
    assert refs(repo)


def test_short_head_reads_a_checkout_and_is_none_elsewhere(tmp_path, new_repo):
    repo = new_repo("checkout")
    assert gitcmd.short_head(repo) == git(repo, "rev-parse", "--short", "HEAD").strip()
    assert gitcmd.short_head(tmp_path / "missing") is None
    plain = tmp_path / "plain"
    plain.mkdir()
    assert gitcmd.short_head(plain) is None
    assert gitcmd.toplevel_and_common_dir(plain) == (None, None)
    assert gitcmd.toplevel_and_common_dir(None) == (None, None)


def test_busy_reason_names_a_merge_a_revert_and_a_detached_head(new_repo):
    repo = new_repo("r")
    assert gitcmd.busy_reason(repo) is None
    (repo / ".git" / "MERGE_HEAD").write_text("x")
    assert gitcmd.busy_reason(repo)[0] == "repo_busy"
    (repo / ".git" / "MERGE_HEAD").unlink()
    (repo / ".git" / "REVERT_HEAD").write_text("x")
    assert gitcmd.busy_reason(repo)[0] == "repo_busy"
    (repo / ".git" / "REVERT_HEAD").unlink()
    git(repo, "checkout", "-q", "--detach")
    assert gitcmd.busy_reason(repo)[0] == "detached_head"


def test_git_missing_is_reported_as_no_git(monkeypatch, tmp_path):
    def missing(*a, **k):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "Popen", missing)
    with pytest.raises(ToolError) as caught:
        gitcmd.run(tmp_path, ["status", "--porcelain=v1"], guard=False)
    assert caught.value.code == "no_git"
