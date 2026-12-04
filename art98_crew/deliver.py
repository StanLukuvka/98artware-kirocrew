"""Copy a finished GIF into the calling session's `art98-out/` folder, where the rules allow it."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from . import gitcmd, paths, projects, repo
from .errors import ToolError

OUT_FOLDER = "art98-out"


def _safe_name(name: str) -> str:
    return paths._bare_name(name, (".gif", ".mp4"), "delivered file")


def target_folder(cwd: str | Path) -> Path:
    """Return `<cwd>/art98-out`, or refuse when `cwd` is in a repository the app does not own."""
    cwd = Path(os.path.realpath(cwd))
    if not cwd.is_dir():
        raise ToolError("The session's working folder does not exist.", "not_found")
    top, common = gitcmd.toplevel_and_common_dir(cwd)
    if top is None:
        return cwd / OUT_FOLDER
    main = repo.main_checkout(common)
    if main is None or projects.by_path(main) is None:
        raise ToolError(
            "The session works inside a git repository this app did not make, so it will not "
            "write there. Work in a plain folder or in the scenes repository.",
            "foreign_repo",
        )
    return cwd / OUT_FOLDER


def _is_ignored(folder: Path) -> bool:
    top, _ = gitcmd.toplevel_and_common_dir(folder.parent)
    if top is None:
        return True
    probe = os.path.relpath(folder / "x.gif", top)
    return gitcmd.run(top, ["check-ignore", "-q", "--no-index", "--", probe]).code == 0


def copy_to_cwd(src: str | Path, name: str, cwd: str | Path) -> str:
    """Copy `src` as `art98-out/<name>` under `cwd` and return that relative path.

    Allowed in a registered scenes repository (where `art98-out/` is ignored) and outside any git
    repository; refused in any other repository. An existing file of that name is replaced.
    """
    name = _safe_name(name)
    folder = target_folder(cwd)
    if not _is_ignored(folder):
        raise ToolError(
            f"{OUT_FOLDER}/ is not ignored by this repository, so nothing was copied. "
            "Add it to .gitignore first.",
            "not_ignored",
        )
    folder.mkdir(exist_ok=True)
    tmp = folder / f".{name}.tmp"
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, folder / name)
    finally:
        tmp.unlink(missing_ok=True)
    return f"{OUT_FOLDER}/{name}"
