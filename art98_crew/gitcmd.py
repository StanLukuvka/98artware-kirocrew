"""The only module that starts git: an allowlist, a hardened runner and typed read helpers."""

from __future__ import annotations

import contextlib
import os
import re
import signal
import subprocess
import threading
from pathlib import Path
from typing import NamedTuple

from .errors import ToolError

HOOKS_SINK = "/dev/null/art98-no-hooks"
MAX_OUTPUT = 1024 * 1024
PREFIX = [
    "git",
    "-c",
    f"core.hooksPath={HOOKS_SINK}",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "core.editor=true",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "protocol.ext.allow=never",
    "-c",
    "gc.auto=0",
    "-c",
    "maintenance.auto=false",
    "--no-pager",
]
_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "GIT_CONFIG_GLOBAL")
_READ_ONLY = {
    "status", "diff", "log", "show", "rev-parse", "for-each-ref", "ls-files", "check-ignore",
    "config", "worktree", "remote",
}  # fmt: skip


class Result(NamedTuple):
    """What git answered: exit code, standard output, standard error."""

    code: int
    out: str
    err: str


def refuse(message: str) -> ToolError:
    """Return the refusal raised for anything off the allowlist."""
    return ToolError(message, "refused")


# ---------------------------------------------------------------- argument checks

_HEX = re.compile(r"[0-9a-f]+")
_BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")
_FORMAT = re.compile(r"[%A-Za-z0-9_:,.|/ \-]*")
_UNSAFE_TOKENS = {
    "-f", "--force", "--force-with-lease", "--mirror", "--all", "--delete", "--tags", "-D", "-d",
    "-m", "-M", "--hard", "--exec", "--upload-pack", "--receive-pack", "--output",
}  # fmt: skip
_PATHSPEC_BAD = set("*?[]\\:\0")


def _syntactic_rev(rev: object) -> str:
    if not isinstance(rev, str) or not rev:
        raise ToolError("A revision is a commit (7 to 40 hex digits) or a branch name.", "bad_rev")
    if rev == "HEAD":
        return rev
    bad = (
        rev.startswith(("-", "/", "+"))
        or ".." in rev
        or "@{" in rev
        or rev.endswith(("/", ".", ".lock"))
        or "//" in rev
        or any(c.isspace() or ord(c) < 32 or ord(c) == 127 or c in "~^:?*[\\" for c in rev)
        or not _BRANCH.fullmatch(rev)
    )
    if bad:
        raise ToolError(f"{rev[:60]!r} is not a usable revision.", "bad_rev")
    if _HEX.fullmatch(rev) and not 7 <= len(rev) <= 40:
        raise ToolError(f"{rev[:60]!r} is not a usable revision.", "bad_rev")
    return rev


def valid_rev(rev: object, worktree: str | Path | None = None) -> str:
    """Return `rev` when it is a commit or branch name; check a branch exists if `worktree`."""
    rev = _syntactic_rev(rev)
    missing = worktree is not None and rev != "HEAD" and not _is_commit_like(rev)
    if missing and rev not in branches(worktree):
        raise ToolError(f"No branch named {rev}.", "bad_rev")
    return rev


def is_commit_like(rev: str) -> bool:
    """Return True when `rev` looks like an abbreviated or full commit hash."""
    return _is_commit_like(rev)


def _is_commit_like(rev: str) -> bool:
    return bool(_HEX.fullmatch(rev)) and 7 <= len(rev) <= 40


def valid_branch_name(name: object) -> str:
    """Return `name` when it is a safe new branch name, else refuse with `bad_rev`."""
    name = _syntactic_rev(name)
    if name == "HEAD" or _HEX.fullmatch(name):
        raise ToolError(f"{name!r} is not a usable branch name.", "bad_rev")
    return name


def valid_path(path: object) -> str:
    """Return `path` when it is a relative path inside the repository, else refuse."""
    if not isinstance(path, str) or not path or len(path) > 300:
        raise ToolError("A path is a relative file name inside the repository.", "bad_path")
    bad = (
        path.startswith(("-", "/", " "))
        or path.endswith((" ", "/"))
        or any(c in _PATHSPEC_BAD or ord(c) < 32 or ord(c) == 127 for c in path)
    )
    parts = path.split("/")
    if bad or any(p in ("", ".", "..", ".git") for p in parts):
        raise ToolError(f"{path[:60]!r} is not a usable path.", "bad_path")
    return path


def _range(arg: str) -> bool:
    for sep in ("...", ".."):
        if sep in arg:
            left, _, right = arg.partition(sep)
            _syntactic_rev(left or "HEAD")
            _syntactic_rev(right or "HEAD")
            return True
    return False


def _rev_path(arg: str) -> bool:
    if ":" in arg:
        rev, _, path = arg.partition(":")
        _syntactic_rev(rev)
        valid_path(path)
        return True
    return False


_DIFF_FLAGS = {
    "--no-ext-diff", "--no-textconv", "--stat", "--numstat", "--name-only", "--name-status",
    "--no-color", "--no-patch", "-s", "--cached", "--quiet", "--exit-code", "--first-parent",
    "--shortstat", "--summary", "-z", "--no-renames", "--reverse",
}  # fmt: skip


def _check_walk(cmd: str, args: list[str]) -> None:
    """diff, log and show: flags from a list, revs, ranges, `rev:path`, then `-- paths`."""
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            for path in args[i + 1 :]:
                valid_path(path)
            return
        if arg in _DIFF_FLAGS:
            pass
        elif arg == "-n" or arg == "-U":
            i += 1
            if i >= len(args) or not args[i].isdigit() or int(args[i]) > 100000:
                raise refuse(f"git {cmd} {arg} needs a number")
        elif re.fullmatch(r"--(?:max-count|unified)=\d{1,6}", arg):
            pass
        elif arg.startswith(("--format=", "--pretty=format:")):
            fmt = arg.split("=", 1)[1].removeprefix("format:")
            if not _FORMAT.fullmatch(fmt):
                raise refuse("git format string not allowed")
        elif arg.startswith("-"):
            raise refuse(f"git {cmd} {arg} is not allowed")
        elif _range(arg) or (cmd == "show" and _rev_path(arg)):
            pass
        else:
            _syntactic_rev(arg)
        i += 1


def _flags_then_paths(cmd: str, args: list[str], flags: set[str]) -> None:
    seen_dd = False
    for arg in args:
        if seen_dd:
            valid_path(arg)
        elif arg == "--":
            seen_dd = True
        elif arg not in flags:
            raise refuse(f"git {cmd} {arg[:40]} is not allowed")


def check_args(args: list[str]) -> None:
    """Raise `ToolError("refused")` unless `args` (after `git`) is one of the allowed forms."""
    if not args or not all(isinstance(a, str) for a in args):
        raise refuse("empty git command")
    for arg in args:
        if "\0" in arg:
            raise refuse("NUL in a git argument")
    cmd, rest = args[0], args[1:]
    skip = False
    for i, arg in enumerate(args):
        if skip:  # the value of `commit -m` is data
            skip = False
            continue
        if cmd in ("commit", "merge") and arg == "-m":
            skip = True
            continue
        if _discard_form(args, i):  # the two owner-confirmed removals of a discarded take
            continue
        if arg in _UNSAFE_TOKENS or arg.startswith(("+", "--force", "--delete")) or ":+" in arg:
            raise refuse(f"git argument {arg[:40]} is not allowed")
    if cmd == "init":
        if rest != ["-b", "main"]:
            raise refuse("git init is allowed only as `init -b main`")
    elif cmd == "add":
        if not rest or rest[0] != "--" or len(rest) < 2:
            raise refuse("git add takes `-- <paths>`")
        for path in rest[1:]:
            valid_path(path)
    elif cmd == "commit":
        _check_commit(rest)
    elif cmd == "status":
        _flags_then_paths(cmd, rest, {"--porcelain=v1", "-z", "--untracked-files=all", "--branch"})
    elif cmd in ("diff", "log", "show"):
        _check_walk(cmd, rest)
    elif cmd == "rev-parse":
        _check_rev_parse(rest)
    elif cmd == "for-each-ref":
        _check_for_each_ref(rest)
    elif cmd == "ls-files":
        _flags_then_paths(
            cmd,
            rest,
            {"-z", "--cached", "--others", "--exclude-standard", "--error-unmatch", "-c", "-o"},
        )
    elif cmd == "check-ignore":
        _flags_then_paths(cmd, rest, {"-q", "-v", "-z", "--no-index"})
    elif cmd == "config":
        _check_config(rest)
    elif cmd == "worktree":
        _check_worktree(rest)
    elif cmd == "branch":
        _check_branch(rest)
    elif cmd == "merge":
        _check_merge(rest)
    elif cmd == "restore":
        _check_restore(rest)
    elif cmd == "clean":
        _check_clean(rest)
    elif cmd == "fetch":
        _check_fetch(rest)
    elif cmd == "revert":
        if rest == ["--abort"]:
            return
        if len(rest) != 2 or rest[0] != "--no-edit":
            raise refuse("git revert is allowed only as `revert --no-edit <commit>` or --abort")
        _syntactic_rev(rest[1])
    elif cmd == "remote":
        _check_remote(rest)
    elif cmd == "push":
        _check_push(rest)
    else:
        raise refuse(f"git {cmd[:30]} is not allowed")


def _check_commit(rest: list[str]) -> None:
    i, have_msg = 0, False
    while i < len(rest):
        arg = rest[i]
        if arg == "--":
            if not have_msg or i + 1 >= len(rest):
                raise refuse("git commit takes -m <message> -- <paths>")
            for path in rest[i + 1 :]:
                valid_path(path)
            return
        if arg in ("--no-verify", "--no-gpg-sign"):
            pass
        elif arg == "-m" and i + 1 < len(rest):
            i += 1
            have_msg = True
        else:
            raise refuse(f"git commit {arg[:30]} is not allowed")
        i += 1
    raise refuse("git commit takes -m <message> -- <paths>")


def _check_rev_parse(rest: list[str]) -> None:
    flags = {
        "--show-toplevel", "--git-common-dir", "--git-dir", "--absolute-git-dir", "--abbrev-ref",
        "--verify", "--short", "--quiet", "-q", "--is-inside-work-tree",
    }  # fmt: skip
    for arg in rest:
        if arg not in flags:
            _syntactic_rev(arg)


def _check_for_each_ref(rest: list[str]) -> None:
    for arg in rest:
        if arg.startswith("--format="):
            if not re.fullmatch(r"[%()A-Za-z0-9_:,.|/ \-]*", arg[9:]):
                raise refuse("for-each-ref format not allowed")
        elif arg.startswith("--sort="):
            if not re.fullmatch(r"-?[a-z:]+", arg[7:]):
                raise refuse("for-each-ref sort not allowed")
        elif arg == "--count" or arg.isdigit():
            pass
        elif not arg.startswith("refs/heads"):
            raise refuse("for-each-ref reads refs/heads only")
        elif ".." in arg or any(c.isspace() for c in arg):
            raise refuse("for-each-ref pattern not allowed")


def _check_config(rest: list[str]) -> None:
    key = r"[a-z][a-z0-9-]*(?:\.[A-Za-z0-9/_-]+)*\.[a-z][a-z0-9-]*"
    ident = {"user.name", "user.email"}
    if rest == ["--local", "--list"]:
        return
    if len(rest) == 3 and rest[:2] == ["--local", "--get"] and re.fullmatch(key, rest[2]):
        return
    if len(rest) == 2 and rest[0] == "--get" and rest[1] in ident:
        return
    if len(rest) == 3 and rest[0] == "--local" and rest[1] in ident:
        value = rest[2]
        if value and len(value) <= 200 and not any(ord(c) < 32 for c in value):
            return
    raise refuse("that git config form is not allowed")


def _is_take_branch(name: str) -> bool:
    return bool(re.fullmatch(r"take/[a-z0-9-]{1,40}|[^/]+/[^/]+/take-[a-z0-9-]{1,40}", name))


def _discard_form(args: list[str], i: int) -> bool:
    """True for the flag at `args[i]` when it is the one flag of a take's removal."""
    cmd, rest = args[0], args[1:]
    if cmd == "worktree" and rest[:2] == ["remove", "--force"]:
        return i == 2
    return cmd == "branch" and len(rest) == 2 and rest[0] == "-D" and i == 1


def valid_abs_path(path: object) -> str:
    """Return `path` when it is an absolute folder path without `..`, control or odd characters."""
    if not isinstance(path, str) or not path.startswith("/") or len(path) > 400:
        raise refuse("a checkout path is an absolute path")
    parts = path.split("/")
    if any(p in ("..", ".git") for p in parts) or any(ord(c) < 32 or ord(c) == 127 for c in path):
        raise refuse("that checkout path is not allowed")
    return path


def _check_worktree(rest: list[str]) -> None:
    if rest == ["list", "--porcelain"] or rest == ["prune"]:
        return
    if len(rest) == 5 and rest[0] == "add" and rest[1] == "-b":
        valid_branch_name(rest[2])
        valid_abs_path(rest[3])
        _syntactic_rev(rest[4])
        return
    if len(rest) == 3 and rest[0] == "add" and not rest[1].startswith("-"):
        valid_abs_path(rest[1])
        valid_branch_name(rest[2])
        return
    if len(rest) == 3 and rest[:2] == ["remove", "--force"]:
        valid_abs_path(rest[2])
        return
    raise refuse(
        "git worktree is allowed only as `list --porcelain`, `prune`, `add -b <new> <path> <from>`,"
        " `add <path> <branch>` or `remove --force <path>`"
    )


def _check_branch(rest: list[str]) -> None:
    if rest == ["--show-current"]:
        return
    if len(rest) == 2 and rest[0] == "-D" and _is_take_branch(rest[1]):
        return
    raise refuse("git branch is allowed only as `--show-current` or `-D <take branch>`")


def _check_merge(rest: list[str]) -> None:
    if rest == ["--abort"]:
        return
    if len(rest) == 2 and rest[0] in ("--ff-only", "--no-edit"):
        _syntactic_rev(rest[1])
        return
    if len(rest) == 4 and rest[:2] == ["--no-edit", "-m"] and rest[2].strip():
        _syntactic_rev(rest[3])
        return
    raise refuse("git merge is allowed only as `--ff-only <rev>`, `--no-edit [-m <text>] <rev>`")


SCENE_FOLDERS = ("scenes", "states", "assets")


def _scene_paths(args: list[str], what: str) -> None:
    if not args:
        raise refuse(f"git {what} takes paths")
    for path in args:
        if valid_path(path).split("/", 1)[0] not in SCENE_FOLDERS:
            raise refuse(f"git {what} works only in scenes, states and assets")


def _check_restore(rest: list[str]) -> None:
    head = ["--source=HEAD", "--staged", "--worktree", "--"]
    if rest[: len(head)] != head:
        raise refuse("git restore is allowed only to reset the scene folders to HEAD")
    _scene_paths(rest[len(head) :], "restore")


def _check_clean(rest: list[str]) -> None:
    if rest[:2] != ["-fdq", "--"]:
        raise refuse("git clean is allowed only as `-fdq -- <paths>`")
    _scene_paths(rest[2:], "clean")


def _check_fetch(rest: list[str]) -> None:
    if len(rest) == 3 and rest[0] == "--":
        valid_abs_path(rest[1])
        match = re.fullmatch(r"refs/heads/([^:]+):refs/heads/([^:]+)", rest[2])
        if match:
            _syntactic_rev(match.group(1))
            valid_branch_name(match.group(2))
            return
    raise refuse("git fetch is allowed only as `fetch -- <folder> refs/heads/<a>:refs/heads/<b>`")


def _check_remote(rest: list[str]) -> None:
    from .config import valid_remote_url

    if rest == ["get-url", "origin"]:
        return
    if len(rest) == 3 and rest[:2] == ["add", "origin"] and valid_remote_url(rest[2]):
        return
    raise refuse("git remote is allowed only as `add origin <url>` or `get-url origin`")


def _check_push(rest: list[str]) -> None:
    if len(rest) == 3 and rest[0] == "--" and rest[1] == "origin":
        match = re.fullmatch(r"refs/heads/([^:]+):refs/heads/([^:]+)", rest[2])
        if match and match.group(1) == match.group(2):
            valid_branch_name(match.group(1))
            return
    raise refuse("git push is allowed only as `push -- origin refs/heads/<b>:refs/heads/<b>`")


# ---------------------------------------------------------------- the runner


def _environment(read_only: bool, env_extra: dict[str, str] | None) -> dict[str, str]:
    env = {k: os.environ[k] for k in _ENV_KEYS if k in os.environ}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    if read_only:
        env["GIT_OPTIONAL_LOCKS"] = "0"
    for key, value in (env_extra or {}).items():
        if key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            continue
        env[key] = value
    return env


def _drain(stream, sink: list[bytes], flag: list[bool]) -> None:
    total = 0
    try:
        while True:
            chunk = stream.read(65536)
            if not chunk:
                return
            if total < MAX_OUTPUT:
                sink.append(chunk[: MAX_OUTPUT - total])
            if total + len(chunk) > MAX_OUTPUT:
                flag[0] = True
            total += len(chunk)
    except (OSError, ValueError):
        return


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        with contextlib.suppress(OSError):
            proc.kill()


def _spawn(argv: list[str], timeout: float, env: dict[str, str]) -> Result:
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
    except FileNotFoundError:
        raise ToolError("git is not installed on this machine.", "no_git") from None
    except OSError as error:
        raise ToolError(f"git could not start ({type(error).__name__}).", "git_error") from None
    out: list[bytes] = []
    err: list[bytes] = []
    flag = [False]
    threads = [
        threading.Thread(target=_drain, args=(proc.stdout, out, flag), daemon=True),
        threading.Thread(target=_drain, args=(proc.stderr, err, [False]), daemon=True),
    ]
    for thread in threads:
        thread.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        proc.wait()
        for thread in threads:
            thread.join(2)
        raise ToolError(
            f"git took longer than {timeout:g} s and was stopped.", "git_timeout"
        ) from None
    for thread in threads:
        thread.join(5)
    return Result(
        proc.returncode,
        b"".join(out).decode("utf-8", "replace"),
        b"".join(err).decode("utf-8", "replace"),
    )


_UNSAFE_KEY = re.compile(
    r"^(filter\..+|core\.hookspath|core\.sshcommand|diff\..+\.(command|textconv)"
    r"|include\.path|includeif\..+)$"
)


def check_repo(worktree: str | Path) -> None:
    """Refuse (`unsafe_repo`) a repository whose own config could make git run a program."""
    result = _run_unguarded(worktree, ["config", "--local", "--list"], 20, None)
    if result.code != 0:
        if "not a git repository" in result.err or not Path(worktree).is_dir():
            return
        raise ToolError(
            "This repository's git config cannot be read (a bad or included config file), "
            "so the app will not use it.",
            "unsafe_repo",
        )
    for line in result.out.splitlines():
        key, _, value = line.partition("=")
        key = key.strip().lower()
        unsafe = bool(_UNSAFE_KEY.match(key))
        if key == "core.fsmonitor" and value.strip().lower() not in ("false", "0", ""):
            unsafe = True
        if unsafe:
            raise ToolError(
                "This repository's own git config declares a filter, a hook path, an fsmonitor "
                "or an include, which could run a program. The app will not use it.",
                "unsafe_repo",
            )


def _run_unguarded(worktree, args: list[str], timeout: float, env_extra) -> Result:
    check_args(args)
    argv = [*PREFIX, "-C", str(worktree), *args]
    return _spawn(argv, timeout, _environment(args[0] in _READ_ONLY, env_extra))


def run(
    worktree: str | Path,
    args: list[str],
    timeout: float = 20,
    env_extra: dict[str, str] | None = None,
    guard: bool = True,
) -> Result:
    """Run one allowed git command in `worktree`; refuse anything else before any process starts."""
    check_args(args)
    if guard and args[0] != "init":
        check_repo(worktree)
    return _run_unguarded(worktree, args, timeout, env_extra)


def must(result: Result, what: str) -> str:
    if result.code != 0:
        line = (result.err.strip().splitlines() or ["git failed"])[0][:200]
        raise ToolError(f"{what}: {line}", "git_error")
    return result.out


# ---------------------------------------------------------------- typed helpers


def toplevel_and_common_dir(cwd: str | Path | None) -> tuple[Path | None, Path | None]:
    """Return (worktree root, main .git folder) for `cwd`, or (None, None) outside a repository."""
    if not cwd or not Path(cwd).is_dir():
        return None, None
    result = run(cwd, ["rev-parse", "--show-toplevel", "--git-common-dir"], guard=False)
    lines = result.out.splitlines()
    if result.code != 0 or len(lines) < 2:
        return None, None
    common = Path(lines[1])
    if not common.is_absolute():
        common = Path(cwd) / common
    return Path(lines[0]).resolve(), common.resolve()


def git_dir(worktree: str | Path) -> Path:
    """Return the absolute git directory of this worktree (its own one when linked)."""
    out = must(run(worktree, ["rev-parse", "--absolute-git-dir"], guard=False), "git dir")
    return Path(out.strip())


def common_dir(worktree: str | Path) -> Path:
    """Return the absolute common git directory: the one every linked checkout shares."""
    out = must(run(worktree, ["rev-parse", "--git-common-dir"], guard=False), "git dir").strip()
    path = Path(out)
    return (path if path.is_absolute() else Path(worktree) / path).resolve()


def status_paths(worktree: str | Path, paths: list[str] | None = None) -> list[tuple[str, str]]:
    """Return (XY, path) for each changed or untracked file under `paths`."""
    args = ["status", "--porcelain=v1", "-z", "--untracked-files=all"]
    if paths:
        args += ["--", *paths]
    out = must(run(worktree, args), "status")
    entries = out.split("\0")
    found, i = [], 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        xy, path = entry[:2], entry[3:]
        if xy[0] in "RC":
            i += 1  # the original name follows
        found.append((xy, path))
    return found


def head(worktree: str | Path) -> str | None:
    """Return the full HEAD commit, or None when the repository has no commit yet."""
    result = run(worktree, ["rev-parse", "--verify", "--quiet", "HEAD"])
    value = result.out.strip()
    return value if result.code == 0 and value else None


def branch(worktree: str | Path) -> str | None:
    """Return the current branch name, or None on a detached HEAD."""
    out = must(run(worktree, ["branch", "--show-current"]), "branch").strip()
    return out or None


def branches(worktree: str | Path) -> list[str]:
    """Return the names of all local branches."""
    out = must(run(worktree, ["for-each-ref", "--format=%(refname:short)", "refs/heads"]), "refs")
    return [line for line in out.splitlines() if line]


def ahead_behind(worktree: str | Path, base: str, name: str) -> tuple[int, int]:
    """Return (commits `name` has over `base`, commits `base` has over `name`), up to 1000."""
    valid_rev(base)
    valid_rev(name)

    def count(rng: str) -> int:
        out = must(run(worktree, ["log", "--format=%H", "-n", "1000", rng]), "log")
        return len(out.split())

    return count(f"{base}..{name}"), count(f"{name}..{base}")


def numstat(
    worktree: str | Path, a: str, b: str, path: str | None = None, three_dot: bool = True
) -> list[dict]:
    """Return `{path, added, removed}` per file changed from `a` to `b` (three-dot by default)."""
    sep = "..." if three_dot else ".."
    args = [
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-renames",
        "--numstat",
        f"{valid_rev(a)}{sep}{valid_rev(b)}",
    ]
    if path:
        args += ["--", valid_path(path)]
    rows = []
    for line in must(run(worktree, args), "diff").splitlines():
        added, _, rest = line.partition("\t")
        removed, _, name = rest.partition("\t")
        rows.append(
            {
                "path": name,
                "added": int(added) if added.isdigit() else None,
                "removed": int(removed) if removed.isdigit() else None,
            }
        )
    return rows


def diff(
    worktree: str | Path, a: str, b: str, path: str | None = None, three_dot: bool = False
) -> str:
    """Return the unified diff of two revisions, text only, up to the output cap."""
    sep = "..." if three_dot else ".."
    args = ["diff", "--no-ext-diff", "--no-textconv", "--no-renames"]
    args.append(f"{valid_rev(a)}{sep}{valid_rev(b)}")
    if path:
        args += ["--", valid_path(path)]
    return must(run(worktree, args), "diff")


def log(
    worktree: str | Path, rev: str = "HEAD", limit: int = 50, path: str | None = None
) -> list[dict]:
    """Return `{commit, short, subject, time}` newest first."""
    args = [
        "log", "--no-ext-diff", "--no-textconv", "--format=%H|%h|%cI|%s", "-n", str(int(limit)),
        valid_rev(rev),
    ]  # fmt: skip
    if path:
        args += ["--", valid_path(path)]
    result = run(worktree, args)
    if result.code != 0:
        return []
    rows = []
    for line in result.out.splitlines():
        sha, _, rest = line.partition("|")
        short, _, rest = rest.partition("|")
        when, _, subject = rest.partition("|")
        rows.append({"commit": sha, "short": short, "time": when, "subject": subject})
    return rows


def show(worktree: str | Path, rev: str, path: str) -> str | None:
    """Return the text of `path` at `rev`, or None when it does not exist there."""
    result = run(
        worktree,
        ["show", "--no-ext-diff", "--no-textconv", f"{valid_rev(rev)}:{valid_path(path)}"],
    )
    return result.out if result.code == 0 else None


def short_head(path: str | Path) -> str | None:
    """Return the short HEAD commit of a checkout (read-only, 5 s), or None when unknown."""
    try:
        if not Path(path).is_dir():
            return None
        result = run(path, ["rev-parse", "--short", "HEAD"], timeout=5, guard=False)
    except ToolError:
        return None
    value = result.out.strip()
    return value if result.code == 0 and re.fullmatch(r"[0-9a-f]{4,40}", value) else None


def busy_reason(worktree: str | Path) -> tuple[str, str] | None:
    """Return (code, message) when a merge, revert, rebase or detached HEAD blocks writes."""
    gdir = git_dir(worktree)
    for name, what in (
        ("MERGE_HEAD", "a merge"),
        ("REVERT_HEAD", "a revert"),
        ("CHERRY_PICK_HEAD", "a cherry-pick"),
        ("rebase-merge", "a rebase"),
        ("rebase-apply", "a rebase"),
    ):
        if (gdir / name).exists():
            return (
                "repo_busy",
                f"The repository is in the middle of {what}. Finish or abort it with your own "
                "git first.",
            )
    if head(worktree) is not None and branch(worktree) is None:
        return (
            "detached_head",
            "The worktree is on a detached HEAD. Switch to a branch with your own git first.",
        )
    return None


# ---------------------------------------------------------------- read helpers for the dashboard


def branch_tips(worktree: str | Path) -> list[dict]:
    """Return `{name, commit, subject}` for every local branch, newest commit first."""
    fmt = "--format=%(refname:short)|%(objectname)|%(contents:subject)"
    out = must(run(worktree, ["for-each-ref", "--sort=-committerdate", fmt, "refs/heads"]), "refs")
    rows = []
    for line in out.splitlines():
        name, _, rest = line.partition("|")
        commit, _, subject = rest.partition("|")
        if name and commit:
            rows.append({"name": name, "commit": commit, "subject": subject})
    return rows


def worktrees(worktree: str | Path) -> list[dict]:
    """Return `{path, branch}` for each worktree (`branch` is None when detached)."""
    result = run(worktree, ["worktree", "list", "--porcelain"])
    rows: list[dict] = []
    if result.code != 0:
        return rows
    for line in result.out.splitlines():
        if line.startswith("worktree "):
            rows.append({"path": line[9:], "branch": None})
        elif line.startswith("branch refs/heads/") and rows:
            rows[-1]["branch"] = line[len("branch refs/heads/") :]
    return rows


_LOG_HEAD = re.compile(r"[0-9a-f]{40}\|")


def log_detail(worktree: str | Path, rev: str, limit: int = 50) -> list[dict]:
    """Return commits newest first: `{commit, short, time, author, subject, files}`."""
    args = [
        "log", "--no-ext-diff", "--no-textconv", "--name-only", "--no-renames",
        "--format=%H|%h|%cI|%an|%s", "-n", str(int(limit)), valid_rev(rev),
    ]  # fmt: skip
    result = run(worktree, args)
    if result.code != 0:
        return []
    rows: list[dict] = []
    for line in result.out.splitlines():
        if _LOG_HEAD.match(line):
            sha, short, when, rest = line.split("|", 3)
            author, _, subject = rest.partition("|")
            rows.append(
                {
                    "commit": sha,
                    "short": short,
                    "time": when,
                    "author": author,
                    "subject": subject,
                    "files": 0,
                }
            )
        elif line and rows:
            rows[-1]["files"] += 1
    return rows
