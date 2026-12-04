"""The scenes repository: the one in the data folder, takes as linked checkouts, saves, reverts."""

from __future__ import annotations

import fcntl
import json
import os
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import config, gitcmd, history, paths, projects
from .config import Config, expand_dir
from .errors import ToolError

SCENE_DIRS = ("scenes", "states", "assets")
START_MESSAGE = "Start scenes repo"
SEED_FILES = (
    (".gitignore", "repo/.gitignore"),
    ("README.md", "repo/README.md"),
    ("scenes/hello.py", "scenes/hello.py"),
    ("states/clean.json", "states/clean.json"),
    ("assets/.gitkeep", None),
)
COMMIT_FLAGS = ["--no-verify", "--no-gpg-sign"]
IMPORT_MARKER = "scenes-import.json"


def log_line(text: str) -> None:
    """Write one plain line about something the app did by itself (standard error)."""
    print(f"art98: {text}", file=sys.stderr, flush=True)


@dataclass(frozen=True)
class Ctx:
    """Where a call works: the project, a checkout, `main` or `linked`, its version and head."""

    project: projects.Project
    worktree: Path
    kind: str
    branch: str | None
    head: str | None

    @property
    def take(self) -> str | None:
        """Return the take this checkout belongs to, or None for the main version."""
        return take_of(self.branch)

    def fields(self) -> dict:
        """Return the `project`, `worktree`, `branch` and `take` fields of every repo result."""
        return {
            "project": self.project.id,
            "worktree": self.kind,
            "branch": self.branch,
            "take": self.take,
        }


TAKE = re.compile(r"[a-z0-9-]{1,40}")
BOT_BRANCH = re.compile(r"[^/]+/[^/]+/[^/]+")
_BOT_TAKE = re.compile(r"[^/]+/[^/]+/take-([a-z0-9-]{1,40})")
EXCERPT_LINES = 60
EXCERPT_CHARS = 4000
MAX_TAKES = 50
MAX_DIFF = 200 * 1024


def take_of(branch: str | None) -> str | None:
    """Return the take name of `take/<name>` or `<prefix>/<bot>/take-<name>`, else None."""
    if not branch:
        return None
    if branch.startswith("take/"):
        return branch[5:]
    found = _BOT_TAKE.fullmatch(branch)
    return found.group(1) if found else None


# ---------------------------------------------------------------- locating the repository


def main_checkout(common_dir: Path | None) -> Path | None:
    """Return the main checkout for a common git folder (`<main>/.git`), else None."""
    if common_dir is not None and common_dir.name == ".git":
        return common_dir.parent
    return None


def slug(name: str) -> str:
    """Return a folder-safe, lowercase form of a folder name (at most 40 characters)."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].strip("-")
    return cleaned or "project"


def scenes_path() -> Path:
    """Return where the one scenes repository lives: `scenes/` in the data folder."""
    return Path(os.path.realpath(paths.scenes_repo_dir()))


def resolve(
    cwd: str | Path | None, cfg: Config | None = None, *, create: bool = False, take: object = None
) -> Ctx:
    """Return the Ctx of the one repository: its main checkout, or the checkout of a take.

    The working folder never picks the repository. A working folder that is a checkout of this
    repository (a Bot's worktree) is used as it is. With `take`, the checkout of that take.
    """
    project = ensure_project(create=create)
    main = Path(project.path)
    top, common = gitcmd.toplevel_and_common_dir(Path(cwd) if cwd else None)
    here = main_checkout(common) if top is not None else None
    if top is not None and here is not None and here == main:
        base = _ctx(project, top, "main" if top == main else "linked")
    else:
        base = _ctx(project, main, "main")
    return take_checkout(base, take) if take is not None else base


def _ctx(project: projects.Project, worktree: Path | None, kind: str) -> Ctx:
    worktree = Path(worktree or project.path)
    return Ctx(project, worktree, kind, gitcmd.branch(worktree), gitcmd.head(worktree))


def refresh(ctx: Ctx) -> Ctx:
    """Return the Ctx again with the version and head read now."""
    return _ctx(ctx.project, ctx.worktree, ctx.kind)


@contextmanager
def _creation_lock() -> Iterator[None]:
    lock = paths.data_dir() / "repo-create.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def ensure_project(*, create: bool = True) -> projects.Project:
    """Return the one scenes repository's project, making and registering it when `create`."""
    path = scenes_path()
    if not (path / ".git").exists():
        if not create:
            raise ToolError(
                "There is no scenes repository yet. Save a scene to make one.",
                "not_found",
                path_hint=path.name,
            )
        with _creation_lock():
            if not (path / ".git").exists():
                if path.exists() and (not path.is_dir() or any(path.iterdir())):
                    raise ToolError(
                        f"The folder {path} is not empty and is not a git repository, so the app "
                        "will not make the scenes repository in it.",
                        "not_empty",
                    )
                path.mkdir(parents=True, exist_ok=True)
                _create(path)
    project = projects.by_path(path) or projects.register(path, "main", by="app")
    current = projects.default()
    if current is None or current.id != project.id:
        projects.set_default(project.id)
    if not (paths.data_dir() / IMPORT_MARKER).exists():
        import_old_repos(project)
    return project


def _write_seed_files(path: Path) -> list[str]:
    """Write each missing seed file (never overwrite) and return the names touched."""
    seed = paths.app_root() / "seed"
    touched = []
    for target, source in SEED_FILES:
        file = path / target
        if source is None:
            if file.exists():
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"")
            touched.append(target)
            continue
        text = (seed / source).read_text(encoding="utf-8")
        if target == ".gitignore" and file.exists():
            have = file.read_text(encoding="utf-8")
            missing = [ln for ln in text.splitlines() if ln and ln not in have.splitlines()]
            if missing:
                sep = "" if have.endswith("\n") or not have else "\n"
                file.write_text(have + sep + "\n".join(missing) + "\n", encoding="utf-8")
                touched.append(target)
            continue
        if file.exists():
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        touched.append(target)
    return touched


def _identity_fallback(path: Path) -> None:
    for key, value in (("user.name", "art98"), ("user.email", "art98@localhost")):
        have = gitcmd.run(path, ["config", "--get", key], guard=False)
        if not have.out.strip():
            gitcmd.run(path, ["config", "--local", key, value], guard=False)


def _create(path: Path) -> projects.Project:
    gitcmd.must(gitcmd.run(path, ["init", "-b", "main"], guard=False), "git init")
    _identity_fallback(path)
    files = _write_seed_files(path)
    _commit_files(path, files, START_MESSAGE)
    return projects.register(path, "main", by="app")


def _commit_files(path: Path, files: list[str], message: str) -> str:
    gitcmd.must(gitcmd.run(path, ["add", "--", *files]), "git add")
    result = gitcmd.run(path, ["commit", "-m", message, *COMMIT_FLAGS, "--", *files])
    if result.code != 0:
        raise ToolError(f"commit failed: {_reason(result)}", "commit_failed")
    sha = gitcmd.head(path)
    assert sha
    return sha


def _reason(result: gitcmd.Result) -> str:
    text = (result.err.strip() or result.out.strip()).splitlines()
    line = text[0] if text else "git failed"
    return re.sub(r"://[^/@\s]+@", "://", line)[:200]


# ---------------------------------------------------------------- guards


@contextmanager
def repo_lock(worktree: Path) -> Iterator[None]:
    """Hold the repository-wide lock: one file in the common git folder, shared by every checkout.

    The backend and every MCP server take the same lock, so two saves, a use and a discard never
    run git on the repository at the same time.
    """
    lock = gitcmd.common_dir(worktree) / "art98.lock"
    with open(lock, "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def check_idle(worktree: Path) -> None:
    """Refuse with `repo_busy` or `detached_head` while an operation or a detached HEAD blocks."""
    busy = gitcmd.busy_reason(worktree)
    if busy:
        raise ToolError(busy[1], busy[0])


def check_branch(ctx: Ctx, wanted: str | None) -> None:
    """Refuse with `wrong_branch` when the caller named a version other than the checkout's own.

    The Studio briefs name the take's version; a worker that was not put in its checkout gets
    this refusal instead of a commit on main.
    """
    if wanted and wanted != ctx.branch:
        raise ToolError(
            f"This checkout is on {ctx.branch}, not {wanted}. Nothing was done.",
            "wrong_branch",
            current=ctx.branch,
        )


def dirty_paths(worktree: Path, subpaths: tuple[str, ...] = SCENE_DIRS) -> list[str]:
    """Return changed or untracked files under the scene folders that exist."""
    existing = [p for p in subpaths if (Path(worktree) / p).exists() or _tracked(worktree, p)]
    if not existing:
        return []
    return [path for _, path in gitcmd.status_paths(worktree, existing)]


def _tracked(worktree: Path, subpath: str) -> bool:
    result = gitcmd.run(worktree, ["ls-files", "--", subpath])
    return result.code == 0 and bool(result.out.strip())


def reset_leftovers(worktree: Path) -> list[str]:
    """Reset uncommitted changes in the scene folders (a crash left them) and log one line.

    Nobody but the app writes in a checkout, so such changes are leftovers. Ignored files (the
    section captures) are kept. The caller holds the repository lock.
    """
    dirty = dirty_paths(worktree)
    if not dirty:
        return []
    tracked = [d for d in SCENE_DIRS if _tracked(worktree, d)]
    if tracked:
        reset = ["restore", "--source=HEAD", "--staged", "--worktree", "--", *tracked]
        gitcmd.must(gitcmd.run(worktree, reset), "reset")
    present = [d for d in SCENE_DIRS if (worktree / d).exists()]
    if present:
        gitcmd.must(gitcmd.run(worktree, ["clean", "-fdq", "--", *present]), "reset")
    name = take_of(gitcmd.branch(worktree)) or "main"
    shown = ", ".join(dirty[:5]) + (", ..." if len(dirty) > 5 else "")
    log_line(f"reset leftover uncommitted changes in {name} ({len(dirty)} files: {shown})")
    return dirty


# ---------------------------------------------------------------- saving


def summary(message: str | None) -> str:
    """Return a one-line commit summary: controls removed, 72 characters at most, default save."""
    text = "".join(" " if c in "\r\n\t" else c for c in (message or ""))
    text = "".join(c for c in text if ord(c) >= 32 and ord(c) != 127)
    text = " ".join(text.split())[:72].strip()
    return text or "save"


def save_scene_file(ctx: Ctx, name: str, source: str, message: str | None) -> dict:
    """Write `scenes/<name>` atomically and commit that one file; the caller checked the name."""
    rel = f"scenes/{name}"
    worktree = ctx.worktree
    with repo_lock(worktree):
        check_idle(worktree)
        reset_leftovers(worktree)
        folder = worktree / "scenes"
        folder.mkdir(exist_ok=True)
        target = folder / name
        tmp = folder / f".{name}.tmp"
        try:
            tmp.write_text(source, encoding="utf-8")
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
        added = gitcmd.run(worktree, ["add", "--", rel])
        if added.code != 0:
            raise ToolError(f"commit failed: {_reason(added)}", "commit_failed", path=rel)
        if gitcmd.run(worktree, ["diff", "--cached", "--quiet", "--", rel]).code == 0:
            return {"committed": False, "note": "unchanged"}
        stem = name[:-3] if name.endswith(".py") else name
        text = f"scene {stem}: {summary(message)}"
        done = gitcmd.run(worktree, ["commit", "-m", text, *COMMIT_FLAGS, "--", rel])
        if done.code != 0:
            raise ToolError(f"commit failed: {_reason(done)}", "commit_failed", path=rel)
        sha = gitcmd.head(worktree)
    return {"committed": True, "commit": sha, "short": (sha or "")[:7]}


# ---------------------------------------------------------------- takes (linked checkouts)


def take_branch_name(ctx: Ctx, take: object) -> str:
    """Return the version for a take: `take/<take>`, or `<prefix>/<bot>/take-<take>` for a Bot."""
    if not isinstance(take, str) or not TAKE.fullmatch(take):
        raise ToolError("A take name is 1 to 40 characters from a-z, 0-9 and -.", "bad_arguments")
    current = ctx.branch or ""
    if ctx.kind == "linked" and BOT_BRANCH.fullmatch(current):
        prefix, bot, _ = current.split("/")
        return f"{prefix}/{bot}/take-{take}"
    return f"take/{take}"


def _checkout_dir(branch: str) -> Path:
    """Return the folder of a take's checkout, under `takes/` in the data folder."""
    name = branch[5:] if branch.startswith("take/") else branch.replace("/", ".")
    return paths.takes_dir() / name


def _worktree_of(project: projects.Project, branch: str) -> Path | None:
    for row in gitcmd.worktrees(project.path):
        if row["branch"] == branch and Path(row["path"]).is_dir():
            return Path(os.path.realpath(row["path"]))
    return None


def take_checkout(base: Ctx, take: object) -> Ctx:
    """Return the Ctx of a take's checkout, making the checkout when only its version exists."""
    name = take_branch_name(base, take)
    project = base.project
    if name not in gitcmd.branches(project.path):
        raise ToolError(f"There is no take {take}. Make it first with art98_new_take.", "not_found")
    with repo_lock(project.path):
        found = _worktree_of(project, name)
        if found is None:
            gitcmd.run(project.path, ["worktree", "prune"])
            folder = _checkout_dir(name)
            folder.parent.mkdir(parents=True, exist_ok=True)
            done = gitcmd.run(project.path, ["worktree", "add", str(folder), name])
            if done.code != 0:
                raise ToolError(f"take failed: {_reason(done)}", "take_failed")
            found = Path(os.path.realpath(folder))
    return _ctx(project, found, "linked")


def start_take(ctx: Ctx, take: object, base: str | None) -> dict:
    """Make a take: a new version from `base` (default main) with its own checkout."""
    name = take_branch_name(ctx, take)
    project = ctx.project
    source = base or projects.default_branch(project.id)
    gitcmd.valid_branch_name(name)
    gitcmd.valid_rev(source, project.path)
    with repo_lock(project.path):
        if (
            gitcmd.is_commit_like(source)
            and gitcmd.run(project.path, ["log", "-n", "1", "--format=%H", source]).code != 0
        ):
            raise ToolError(f"No version {source}.", "bad_rev")
        if name in gitcmd.branches(project.path):
            raise ToolError(f"The take {take} already exists.", "exists")
        folder = _checkout_dir(name)
        if folder.exists():
            gitcmd.run(project.path, ["worktree", "prune"])
        if folder.exists():
            raise ToolError(f"The take {take} already exists.", "exists")
        folder.parent.mkdir(parents=True, exist_ok=True)
        done = gitcmd.run(project.path, ["worktree", "add", "-b", name, str(folder), source])
        if done.code != 0:
            raise ToolError(f"take failed: {_reason(done)}", "take_failed")
        return {
            "take": take,
            "branch": name,
            "from": source,
            "head": gitcmd.head(folder),
        }


def _is_take(name: str) -> bool:
    return name.startswith("take/") or "/take-" in name


def _bot_prefix(current: str | None) -> str:
    if current and BOT_BRANCH.fullmatch(current):
        return current.split("/")[0]
    return "crew"


def renders_of(ctx: Ctx, head: str) -> list[dict]:
    rows = history.by_commit(ctx.project.id, [head]).get(head, [])
    found: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        ref = row.get("recording") or row.get("gif")
        if not row.get("ok") or not ref or ref in seen:
            continue
        gif = row.get("gif")
        have = (paths.recordings_dir() / ref).is_file()
        if not have or (gif and not (paths.recordings_dir() / gif).is_file()):
            continue
        seen.add(ref)
        found.append(
            {
                "ref": ref,
                "gif_ref": gif,
                "scene": row.get("scene"),
                "section": row.get("section"),
                "time": row.get("t"),
            }
        )
    return found[:5]


def list_takes(ctx: Ctx) -> dict:
    """Return the take branches and Bot branches with their numbers against the default branch."""
    worktree = ctx.worktree
    base = projects.default_branch(ctx.project.id)
    have = gitcmd.branches(worktree)
    out: dict = {"base": base, "takes": []}
    if base not in have:
        out["note"] = f"There is no version {base} to compare with."
        return out
    prefix = _bot_prefix(ctx.branch)
    for tip in gitcmd.branch_tips(worktree):
        name = tip["name"]
        bot = name.startswith(prefix + "/") and BOT_BRANCH.fullmatch(name) is not None
        if name == base or not (_is_take(name) or bot):
            continue
        if len(out["takes"]) >= MAX_TAKES:
            out["note"] = f"Only the newest {MAX_TAKES} takes are listed."
            break
        ahead, behind = gitcmd.ahead_behind(worktree, base, name)
        lines = gitcmd.diff(worktree, base, name, three_dot=True).splitlines()
        excerpt = "\n".join(lines[:EXCERPT_LINES])[:EXCERPT_CHARS]
        out["takes"].append(
            {
                "branch": name,
                "take": take_of(name),
                "ahead": ahead,
                "behind": behind,
                "head": tip["commit"],
                "subject": tip["subject"],
                "files": gitcmd.numstat(worktree, base, name),
                "diff_excerpt": excerpt,
                "diff_truncated": len(lines) > EXCERPT_LINES or len(excerpt) >= EXCERPT_CHARS,
                "recordings": renders_of(ctx, tip["commit"]),
            }
        )
    return out


def diff_between(
    ctx: Ctx, a: object, b: object, path: object = None, from_fork: bool = False
) -> dict:
    """Return `{a, b, stat, diff, truncated}` for two revisions; the diff is at most 200 KB.

    With `from_fork` it is `a...b`: what `b` added since it left `a`, even when `a` has moved on.
    """
    a = gitcmd.valid_rev(a, ctx.worktree)
    b = gitcmd.valid_rev(b, ctx.worktree)
    path = gitcmd.valid_path(path) if path else None
    raw = gitcmd.diff(ctx.worktree, a, b, path, three_dot=from_fork).encode("utf-8", "replace")
    truncated = len(raw) > MAX_DIFF
    text = raw[:MAX_DIFF].decode("utf-8", "ignore")
    stat = gitcmd.numstat(ctx.worktree, a, b, path, three_dot=from_fork)
    return {"a": a, "b": b, "stat": stat, "diff": text, "truncated": truncated}


def use_take(ctx: Ctx, take: str) -> dict:
    """Bring a take into main, in the main checkout: fast-forward, or a merge commit if main moved.

    The take's checkout is removed afterwards; the take itself is kept.
    """
    gitcmd.valid_branch_name(take)
    if take not in gitcmd.branches(ctx.worktree) or not _is_take(take):
        raise ToolError(f"No take named {take}.", "bad_rev")
    project = ctx.project
    with repo_lock(project.path):
        main = project.path
        check_idle(main)
        default = projects.default_branch(project.id)
        if gitcmd.branch(main) != default:
            raise ToolError(
                f"The main checkout is on {gitcmd.branch(main)}, not {default}.",
                "wrong_branch",
                current=gitcmd.branch(main),
            )
        reset_leftovers(main)
        how = "fast-forward"
        if gitcmd.run(main, ["merge", "--ff-only", take]).code != 0:
            how = "merge commit"
            note = f"Use take {take_of(take) or take}"
            merged = gitcmd.run(main, ["merge", "--no-edit", "-m", note, take])
            if merged.code != 0:
                gitcmd.run(main, ["merge", "--abort"])
                raise ToolError(
                    f"{default} has changed since this take was made, and the two change the same "
                    f"lines. Nothing was changed. Make a new take from {default} and redo it "
                    "there.",
                    "merge_conflict",
                )
        _remove_checkout(project, take)
        return {"branch": default, "take": take, "head": gitcmd.head(main), "how": how}


def _remove_checkout(project: projects.Project, branch: str) -> None:
    found = _worktree_of(project, branch)
    if found is not None:
        gitcmd.must(gitcmd.run(project.path, ["worktree", "remove", "--force", str(found)]), "take")
    gitcmd.run(project.path, ["worktree", "prune"])


def discard_take(ctx: Ctx, take: str) -> dict:
    """Remove a take: its checkout and its version. The owner confirmed it on the page."""
    gitcmd.valid_branch_name(take)
    if take not in gitcmd.branches(ctx.worktree) or not _is_take(take):
        raise ToolError(f"No take named {take}.", "bad_rev")
    project = ctx.project
    with repo_lock(project.path):
        _remove_checkout(project, take)
        gone = gitcmd.run(project.path, ["branch", "-D", take])
        if gone.code != 0:
            raise ToolError(f"discard failed: {_reason(gone)}", "discard_failed")
    return {"discarded": take}


def revert_commit(ctx: Ctx, commit: str) -> dict:
    """Make a new commit that undoes `commit`, in this checkout; never a merge."""
    gitcmd.valid_rev(commit)
    with repo_lock(ctx.worktree):
        check_idle(ctx.worktree)
        reset_leftovers(ctx.worktree)
        parents = gitcmd.run(ctx.worktree, ["log", "-n", "1", "--format=%P", commit])
        if parents.code != 0:
            raise ToolError(f"No commit {commit}.", "bad_rev")
        if len(parents.out.split()) > 1:
            raise ToolError("That is a merge commit; the app does not revert merges.", "bad_rev")
        done = gitcmd.run(ctx.worktree, ["revert", "--no-edit", commit])
        if done.code != 0:
            gitcmd.run(ctx.worktree, ["revert", "--abort"])
            raise ToolError(
                f"The revert did not apply cleanly ({_reason(done)}). Nothing was changed.",
                "revert_failed",
            )
        return {"head": gitcmd.head(ctx.worktree)}


# ---------------------------------------------------------------- pushing (the owner's click)


def push(ctx: Ctx, cfg: Config, branch: str) -> dict:
    """Push one named version to `origin` (never forced); the caller is the owner's click."""
    if not cfg.remote_url:
        raise ToolError("Pushing is off. Set remote_url first.", "no_remote")
    gitcmd.valid_rev(branch, ctx.worktree)
    with repo_lock(ctx.worktree):
        have = gitcmd.run(ctx.worktree, ["remote", "get-url", "origin"])
        if have.code == 0:
            if have.out.strip() != cfg.remote_url:
                raise ToolError(
                    "This repository's origin is a different URL from remote_url. "
                    "Push from a terminal or fix one of them.",
                    "remote_mismatch",
                )
        else:
            added = gitcmd.run(ctx.worktree, ["remote", "add", "origin", cfg.remote_url])
            if added.code != 0:
                raise ToolError(f"remote failed: {_reason(added)}", "no_remote")
        spec = f"refs/heads/{branch}:refs/heads/{branch}"
        done = gitcmd.run(ctx.worktree, ["push", "--", "origin", spec], timeout=60)
        if done.code != 0:
            raise ToolError(f"push failed: {_reason(done)}", "push_failed")
    return {"pushed": branch, "remote": re.sub(r"://[^/@\s]+@", "://", cfg.remote_url)}


# ---------------------------------------------------------------- the old repositories (once)


def _old_repo_sources(project: projects.Project) -> list[tuple[Path, str]]:
    """Return (folder, its main version) of each earlier scenes repository that is still there.

    Only repositories the app made (the registry) or the owner named (`scenes_repo`).
    """
    legacy = config.legacy_scenes_settings()
    found: list[tuple[Path, str]] = []
    seen = {os.path.realpath(project.path)}

    def add(folder: Path, default: str | None) -> None:
        real = os.path.realpath(folder)
        if real in seen or not (Path(real) / ".git").exists():
            return
        seen.add(real)
        found.append((Path(real), default or ""))

    named = legacy.get("scenes_repo")
    if named:
        add(expand_dir(named), None)
    for old in projects.all_projects():
        add(old.path, old.default_branch)
    return found


def _import_name(folder: Path, branch: str, default: str) -> str | None:
    base = slug(folder.name)
    if branch == default:
        name = f"imported-{base}"
    elif branch.startswith("take/"):
        name = f"{base}-{branch[5:]}"
    else:
        return None
    name = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")[:40].strip("-")
    return f"take/{name}" if name else None


def import_old_repos(project: projects.Project) -> list[str]:
    """Import the main and take versions of earlier scenes repositories into this one, once.

    Each is fetched from its folder (read only there) as a take of this repository. The old
    folders are left as they are. Returns the names of the takes made.
    """
    marker = paths.data_dir() / IMPORT_MARKER
    made: list[str] = []
    with repo_lock(project.path):
        if marker.exists():
            return []
        sources = _old_repo_sources(project)
        for folder, recorded in sources:
            try:
                gitcmd.check_repo(folder)
                have = gitcmd.branches(folder)
                default = recorded or gitcmd.branch(folder) or "main"
                if default not in have:
                    default = "main"
            except ToolError as error:
                log_line(f"did not import {folder.name}: {error.message}")
                continue
            for branch in have:
                name = _import_name(folder, branch, default)
                if name is None or name in gitcmd.branches(project.path):
                    continue
                spec = f"refs/heads/{branch}:refs/heads/{name}"
                done = gitcmd.run(project.path, ["fetch", "--", str(folder), spec], timeout=60)
                if done.code != 0:
                    log_line(f"did not import {branch} of {folder.name}: {_reason(done)}")
                    continue
                made.append(name)
                log_line(f"imported {branch} of {folder.name} as take {name[5:]}")
        paths.data_dir().mkdir(parents=True, exist_ok=True)
        marker.write_text(
            json.dumps({"imported": made, "from": [str(f) for f, _ in sources]}, indent=1),
            encoding="utf-8",
        )
    return made
