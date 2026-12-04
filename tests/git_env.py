"""Temporary git repositories for tests: a private git config, a bare remote, linked worktrees."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

HAVE_GIT = shutil.which("git") is not None
requires_git = pytest.mark.skipif(not HAVE_GIT, reason="git is not installed")

GIT_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME")


@pytest.fixture(autouse=True)
def git_env(tmp_path, monkeypatch):
    """Give git a private global config and no system config; return the config path."""
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    config = tmp_path / "gitconfig"
    config.write_text(
        "[user]\n\tname = Test Owner\n\temail = owner@example.test\n"
        '[init]\n\tdefaultBranch = main\n[protocol "file"]\n\tallow = always\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("HOME", str(home))
    for name in GIT_VARS:
        monkeypatch.delenv(name, raising=False)
    return config


def git(path: Path | str, *args: str, check: bool = True) -> str:
    """Run git in `path` the way a test (not the app) does, and return its output."""
    done = subprocess.run(
        ["git", "-C", str(path), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if check and done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {done.stderr}")
    return done.stdout


def make_repo(path: Path, files: dict[str, str] | None = None, message: str = "first") -> Path:
    """Make a repository on `main` with one commit of `files`."""
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "main")
    for name, text in (files or {"README.md": "x\n"}).items():
        file = path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", message)
    return path


def make_bare(path: Path) -> Path:
    """Make a bare repository to use as the only remote."""
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "--bare", "-b", "main")
    return path


def add_worktree(repo: Path, path: Path, branch: str) -> Path:
    """Add a linked worktree on a new branch (stands in for Crew's Bot worktree)."""
    git(repo, "worktree", "add", "-q", "-b", branch, str(path))
    return path


def refs(path: Path) -> str:
    """Return every ref and its commit, to compare before and after."""
    return git(path, "for-each-ref", "--format=%(refname) %(objectname)")


def snapshot(path: Path) -> tuple[str, str, str]:
    """Return (status, refs, head) for a repository, to prove nothing changed."""
    head = git(path, "rev-parse", "HEAD", check=False)
    return git(path, "status", "--porcelain", "--ignored"), refs(path), head


def count_commits(path: Path) -> int:
    """Return the number of commits reachable from HEAD."""
    out = git(path, "rev-list", "--count", "HEAD", check=False).strip()
    return int(out) if out.isdigit() else 0


def environment_without_git_vars() -> dict[str, str]:
    """Return the environment minus the variables that point git somewhere."""
    return {k: v for k, v in os.environ.items() if k not in GIT_VARS}


@pytest.fixture
def new_repo(tmp_path):
    """Return `new_repo(name, files=None, message)`: a repository `tmp_path/name` on `main`."""

    def make(name: str = "r", files: dict[str, str] | None = None, message: str = "first") -> Path:
        return make_repo(tmp_path / name, files, message)

    return make


@pytest.fixture
def new_bare(tmp_path):
    """Return `new_bare(name)`: a bare repository `tmp_path/name` to use as a remote."""

    def make(name: str = "remote.git") -> Path:
        return make_bare(tmp_path / name)

    return make


@pytest.fixture
def new_worktree(tmp_path):
    """Return `new_worktree(repo, name, branch)`: a linked worktree `tmp_path/name`, new branch."""

    def make(repo: Path, name: str, branch: str) -> Path:
        return add_worktree(repo, tmp_path / name, branch)

    return make
