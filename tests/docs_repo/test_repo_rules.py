"""Repository rules from Requirements 1, 2, 13 and 16.4, and wording checks."""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

from art98_crew import config
from art98_crew.config import Config

ROOT = Path(__file__).resolve().parents[2]


SKIP_DIRS = {
    ".git",
    ".lad",
    "__pycache__",
    ".venv",
    "node_modules",
    ".pytest_cache",
    ".ruff_cache",
}


TEXT_SUFFIXES = {
    ".py", ".md", ".json", ".txt", ".css", ".mjs", ".js", ".toml", ".ini", ".yaml", ".yml", "",
}  # fmt: skip


def _has_commit() -> bool:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def repo_files() -> list[Path]:
    """Files of the repository: from git when it has a commit, else a walk of the tree."""
    if (ROOT / ".git").exists() and _has_commit():
        done = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
            capture_output=True,
            timeout=30,
            check=False,
        )
        if done.returncode == 0:
            names = [n for n in done.stdout.decode().split("\0") if n]
            return sorted(ROOT / n for n in names if (ROOT / n).is_file())
    found = []
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_file():
            found.append(path)
    return sorted(found)


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def text_files() -> list[Path]:
    return [p for p in repo_files() if p.suffix.lower() in TEXT_SUFFIXES]


def test_no_build_file_sits_at_the_repository_root():
    for name in ("pyproject.toml", "setup.py", "requirements.txt", "package.json"):
        assert not (ROOT / name).exists(), f"{name} would make Crew run a build step"


def test_there_is_no_top_level_data_folder():
    assert not (ROOT / "data").exists()


def test_art98_is_neither_copied_nor_vendored():
    names = [rel(p) for p in repo_files()]
    assert not [n for n in names if n.endswith("art98/__init__.py") and "fake_art98" not in n]
    assert not [n for n in names if n.split("/")[0] == "vendor" or "/vendor/" in n]


def test_no_windows_asset_file_types_are_present():
    banned = {".ico", ".cur", ".ttf", ".otf", ".woff", ".woff2", ".fon", ".wav", ".bmp"}
    assert [rel(p) for p in repo_files() if p.suffix.lower() in banned] == []


def test_css_has_no_font_face_and_no_url_function():
    for path in repo_files():
        if path.suffix.lower() != ".css":
            continue
        text = path.read_text(encoding="utf-8")
        assert "@font-face" not in text, rel(path)
        assert "url(" not in text, rel(path)


def test_gitignore_keeps_the_reference_folder_out():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".lad/" in [line.strip() for line in lines]


def test_the_licence_is_mit():
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")


_GIT_ARGV = re.compile(r"""\[\s*["']git["']\s*,""")


_GIT_SHELL = re.compile(r"""subprocess\.\w+\(\s*["']git\b""")


_ALLOWED_GIT_USERS = ("art98_crew/gitcmd.py", "tests/", "tools/", ".kiro/scripts/")


def test_only_the_git_module_starts_git():
    offenders = []
    for path in repo_files():
        name = rel(path)
        if path.suffix != ".py" or not name.startswith("art98_crew/"):
            continue
        if name.startswith(_ALLOWED_GIT_USERS):
            continue
        text = path.read_text(encoding="utf-8")
        if _GIT_ARGV.search(text) or _GIT_SHELL.search(text):
            offenders.append(name)
    assert offenders == []


def test_art98_is_imported_only_by_the_adapter_module():
    pattern = re.compile(r"^\s*(?:import art98\b|from art98\b)", re.M)
    offenders = []
    for path in repo_files():
        name = rel(path)
        if path.suffix != ".py" or not name.startswith(("art98_crew/", "mcp_server/", "backend/")):
            continue
        if name == "art98_crew/art98_api.py":
            continue
        if pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(name)
    assert offenders == []


def test_kirobot_files_live_only_under_bots():
    assert [rel(p) for p in repo_files() if p.suffix == ".kirobot" and rel(p)[:5] != "bots/"] == []


_ATTRIBUTION = [
    re.compile("co-authored" + "-by", re.I),
    re.compile("generated" + r" (?:with|by)\b", re.I),
    re.compile(
        r"\b(?:written|created|made|authored|generated|built|assisted)\s+(?:with|by|using)\s+"
        r"(?:claude|chat" + "gpt|gpt-?[0-9]|copil" + "ot|gem" + "ini|anthro" + "pic|open" + "ai)",
        re.I,
    ),
    re.compile(r"\bclaude\s+code\b", re.I),
]


def test_no_text_file_carries_an_attribution_line():
    offenders = []
    for path in text_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "98artware-claude" in line:
                continue  # the README's link to the sister plugin names the product it is for
            if any(p.search(line) for p in _ATTRIBUTION):
                offenders.append(f"{rel(path)}:{number}")
    assert offenders == []


def test_every_module_has_a_one_line_docstring_and_the_future_import():
    offenders = []
    for path in repo_files():
        name = rel(path)
        if path.suffix != ".py" or not name.startswith(("art98_crew/", "mcp_server/", "tools/")):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        doc = ast.get_docstring(tree, clean=False)
        body = [
            n
            for n in tree.body
            if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
        ]
        has_future = (
            bool(body) and isinstance(body[0], ast.ImportFrom) and body[0].module == "__future__"
        )
        if not doc or "\n" in doc.strip() or not has_future:
            offenders.append(name)
    assert offenders == []


def test_nothing_the_owner_sees_names_a_demo_desk():
    shipped = [
        *(ROOT / "art98_crew").glob("*.py"),
        *(ROOT / "ui").rglob("*.mjs"),
        ROOT / "app.json",
    ]
    for path in shipped:
        text = path.read_text().lower().replace(config.REMOVED_DESK_NOTE.lower(), "")
        assert "demo desk" not in text and "fakedesk" not in text, path.name
    assert not (ROOT / "art98_crew" / "fake.py").exists()
    assert "desk" not in config.public_view(Config())
