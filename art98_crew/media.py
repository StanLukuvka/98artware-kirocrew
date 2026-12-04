"""Listings of scenes, states, recordings, screenshots and history for `art98_media`."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from . import gitcmd, history, paths, repo, scenes
from .config import Config
from .errors import ToolError

KINDS = ("scenes", "states", "recordings", "screenshots", "history")
MAX_LIMIT = 500


def _modified(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")


def _sidecar(path: Path) -> dict:
    try:
        data = json.loads(path.with_name(path.name + ".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def repo_files(ctx: repo.Ctx, folder: str, suffix: str) -> list[dict]:
    """List the files of `scenes` or `states` in a worktree with committed flag and last commit."""
    root = ctx.worktree / folder
    if not root.is_dir():
        return []
    tracked = set(gitcmd.run(ctx.worktree, ["ls-files", "--", folder]).out.split("\n"))
    changed = {p for _, p in gitcmd.status_paths(ctx.worktree, [folder])}
    rows = []
    for path in sorted(root.glob(f"*{suffix}")):
        if path.name.startswith(".") or not path.is_file():
            continue
        rel = f"{folder}/{path.name}"
        committed = rel in tracked and rel not in changed
        last = gitcmd.log(ctx.worktree, "HEAD", 1, rel) if rel in tracked else []
        row: dict[str, Any] = {
            "name": path.name,
            "bytes": path.stat().st_size,
            "modified": _modified(path),
            "committed": committed,
            "last_commit": last[0]["short"] if last else None,
            "_mtime": path.stat().st_mtime,
        }
        if folder == "scenes":
            try:
                info = scenes.scene_info(path.read_text(encoding="utf-8"), path.name)
                row["scenes"], row["sections"] = info["scenes"], info["sections"]
            except (ToolError, OSError, UnicodeDecodeError):
                row["scenes"], row["sections"], row["syntax_error"] = [], [], True
        rows.append(row)
    rows.sort(key=lambda r: r["_mtime"], reverse=True)
    for row in rows:
        del row["_mtime"]
    return rows


def _recordings(scene: str | None, branch: str | None, commit: str | None) -> list[dict]:
    rows = []
    for entry in paths.listing("recordings"):
        meta = _sidecar(paths.recordings_dir() / entry["name"])
        entry.update(
            commit=meta.get("commit"),
            branch=meta.get("branch"),
            scene=meta.get("scene"),
            scene_file=meta.get("scene_file"),
            section=meta.get("section"),
        )
        if commit and not str(entry["commit"] or "").startswith(commit):
            continue
        if branch and entry["branch"] != branch:
            continue
        if scene and scene not in (entry["scene"], entry["scene_file"]):
            continue
        rows.append(entry)
    return rows


def list_kind(
    kind: object,
    cwd: str | Path | None,
    cfg: Config,
    scene: str | None = None,
    branch: str | None = None,
    commit: str | None = None,
    limit: int = 50,
    take: str | None = None,
) -> dict:
    """List one kind of file or the history, newest first, with the repo fields where they apply."""
    if kind not in KINDS:
        raise ToolError(f"kind is one of {', '.join(KINDS)}.", "bad_arguments")
    limit = max(1, min(int(limit), MAX_LIMIT))
    if kind in ("scenes", "states"):
        try:
            ctx = repo.resolve(cwd, cfg, create=False, take=take)
        except ToolError as error:
            if error.code != "not_found":
                raise
            return {"kind": kind, "files": [], "note": "No scenes repository yet."}
        folder, suffix = ("scenes", ".py") if kind == "scenes" else ("states", ".json")
        return {"kind": kind, "files": repo_files(ctx, folder, suffix)[:limit], **ctx.fields()}
    if kind == "recordings":
        return {"kind": kind, "files": _recordings(scene, branch, commit)[:limit]}
    if kind == "screenshots":
        return {"kind": kind, "files": paths.listing("screenshots")[:limit]}
    filters = {"scene": scene, "branch": branch, "commit": commit}
    return {"kind": kind, "files": history.recent(limit, filters)}
