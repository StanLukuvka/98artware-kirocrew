"""Scene files: name rules, a read of the source (never run), digests and the save flow."""

from __future__ import annotations

import ast
import hashlib
import re
import sys
from collections.abc import Callable
from pathlib import Path

from . import gitcmd, paths, repo
from .config import Config
from .errors import ToolError

MAX_SOURCE = 256 * 1024
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.py")
RESERVED = {"art98", "helpers"}
Reader = Callable[[str], "str | None"]


def check_name(name: object) -> str:
    """Return `name` when it is a usable scene file name, else refuse with `bad_arguments`."""
    name = paths.check_name("scene", name)
    if not _NAME.fullmatch(name):
        raise ToolError(
            "A scene name is letters, digits, - and _ (at most 64) followed by .py.",
            "bad_arguments",
        )
    stem = name[:-3]
    if stem in sys.stdlib_module_names or stem in RESERVED:
        raise ToolError(
            f"{name} would shadow a Python module that art98 or the scene imports. "
            "Pick another name.",
            "bad_arguments",
        )
    return name


def _parse(source: str, name: str = "scene") -> ast.Module:
    try:
        return ast.parse(source, filename=name)
    except SyntaxError as error:
        line = error.lineno or 0
        raise ToolError(
            f"Syntax error in {name} at line {line}: {error.msg}", "syntax_error", line=line
        ) from None
    except ValueError as error:
        raise ToolError(f"{name} cannot be parsed: {error}", "syntax_error", line=0) from None


def _base_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def scene_classes(tree: ast.Module) -> list[str]:
    """Return classes whose base is `Scene`, `x.Scene` or another scene class in the file."""
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    found: list[str] = []
    changed = True
    while changed:
        changed = False
        for node in classes:
            if node.name in found:
                continue
            bases = {_base_name(b) for b in node.bases}
            if "Scene" in bases or bases & set(found):
                found.append(node.name)
                changed = True
    order = {n.name: i for i, n in enumerate(classes)}
    return sorted(found, key=lambda n: order[n])


def section_names(tree: ast.Module) -> list[str]:
    """Return the string literals in the first argument of `.section(...)` calls."""
    names: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "section"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
            and node.args[0].value not in names
        ):
            names.append(node.args[0].value)
    return names


def scene_info(source: str, name: str = "scene") -> dict:
    """Read a scene's classes and sections with `ast`; the script is never run."""
    tree = _parse(source, name)
    classes = scene_classes(tree)
    info = {"scenes": classes, "sections": section_names(tree)}
    if not classes:
        info["note"] = (
            "No Scene subclass found, so this file is a helper module. A scene needs "
            "`class X(Scene)`."
        )
    return info


# ---------------------------------------------------------------- imports and digests


def working_tree_reader(worktree: Path) -> Reader:
    """Return a reader of files in a working tree (paths like `scenes/a.py`)."""

    def read(rel: str) -> str | None:
        path = Path(worktree) / rel
        try:
            return path.read_text(encoding="utf-8") if path.is_file() else None
        except (OSError, UnicodeDecodeError):
            return None

    return read


def revision_reader(worktree: Path, rev: str) -> Reader:
    """Return a reader of files as they are at a commit or branch."""

    def read(rel: str) -> str | None:
        try:
            return gitcmd.show(worktree, rev, rel)
        except ToolError:
            return None

    return read


def _imported_modules(tree: ast.Module, here: str) -> list[str]:
    """Return candidate module paths (dotted, relative to `scenes/`) the tree imports."""
    package = here.rsplit("/", 1)[0].removeprefix("scenes").strip("/").replace("/", ".")
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".") if package else []
                parts = parts[: len(parts) - (node.level - 1)] if node.level > 1 else parts
                base = ".".join([*parts, base]) if base else ".".join(parts)
            if base:
                found.append(base)
            found += [f"{base}.{a.name}" if base else a.name for a in node.names if a.name != "*"]
    return found


def _module_files(dotted: str, read: Reader) -> list[str]:
    parts = dotted.split(".")
    found = []
    for i in range(1, len(parts) + 1):
        stem = "scenes/" + "/".join(parts[:i])
        for rel in (f"{stem}.py", f"{stem}/__init__.py"):
            if read(rel) is not None:
                found.append(rel)
    return found


def collect(reader: Reader, name: str) -> dict[str, str]:
    """Return `{path: text}` for the scene and every `scenes/` module it imports, transitively."""
    root = f"scenes/{name}"
    text = reader(root)
    if text is None:
        raise ToolError(f"No scene named {name}.", "not_found")
    files: dict[str, str] = {}
    queue = [root]
    while queue:
        rel = queue.pop()
        if rel in files:
            continue
        body = reader(rel)
        if body is None:
            continue
        files[rel] = body
        try:
            tree = ast.parse(body)
        except (SyntaxError, ValueError):
            continue
        for dotted in _imported_modules(tree, rel):
            queue += [f for f in _module_files(dotted, reader) if f not in files]
    return files


def _digest(files: dict[str, str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(files):
        for part in (rel.encode("utf-8"), files[rel].encode("utf-8")):
            h.update(len(part).to_bytes(8, "big"))
            h.update(part)
    return h.hexdigest()


def digest(files: dict[str, str]) -> str:
    """Return the sha256 over length-prefixed names and texts, sorted by name."""
    return _digest(files)


def helpers_digest(files: dict[str, str], name: str) -> str:
    """Return the same digest without the scene itself, so only its helper modules count."""
    return _digest({k: v for k, v in files.items() if k != f"scenes/{name}"})


def class_level_digest(source: str, scene_class: str | None = None) -> str:
    """Return the sha256 of `ast.dump` of each statement in the class body that is not a def."""
    tree = _parse(source)
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    chosen = classes.get(scene_class or "") if scene_class else None
    if chosen is None:
        names = scene_classes(tree)
        chosen = classes[names[0]] if names else None
    h = hashlib.sha256()
    if chosen is not None:
        for stmt in chosen.body:
            if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            part = ast.dump(stmt).encode("utf-8")
            h.update(len(part).to_bytes(8, "big"))
            h.update(part)
    return h.hexdigest()


# ---------------------------------------------------------------- saving


def save(
    cwd: str | Path | None,
    cfg: Config,
    name: object,
    source: object,
    message: str | None = None,
    branch: str | None = None,
    take: str | None = None,
) -> dict:
    """Check a scene, then save it as one commit in the main version, or in the named take."""
    name = check_name(name)
    if not isinstance(source, str):
        raise ToolError("source must be text.", "bad_arguments")
    if len(source.encode("utf-8")) > MAX_SOURCE:
        raise ToolError("A scene is at most 256 KB.", "too_large")
    if "\0" in source:
        raise ToolError("A scene cannot contain a NUL character.", "bad_arguments")
    info = scene_info(source, name)
    ctx = repo.resolve(cwd, cfg, create=True, take=take)
    repo.check_branch(ctx, branch)
    result = repo.save_scene_file(ctx, name, source, message)
    ctx = repo.refresh(ctx)
    out = {
        "saved": f"scenes/{name}",
        "bytes": len(source.encode("utf-8")),
        **result,
        "scenes": info["scenes"],
        "sections": info["sections"],
        **ctx.fields(),
    }
    if result.get("committed"):
        out["committed_to"] = ctx.take or "main"
    notes = [n for n in (result.get("note"), info.get("note")) if n][:1]
    if notes:
        out["note"] = " ".join(notes)
    return out
