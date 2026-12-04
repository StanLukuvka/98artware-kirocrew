"""The skills: front matter, every Python block parses and uses only known names, safe wording."""

from __future__ import annotations

import ast
import builtins
import json
import re
from pathlib import Path

import pytest

from art98_crew import config, scenes, tools
from tests.art98_names import ANIM_NAMES

ROOT = Path(__file__).resolve().parents[2]


MANIFEST = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))


SKILL_DIRS = [ROOT / p for p in MANIFEST["skills"]]


SKILL_FILES = [d / "SKILL.md" for d in SKILL_DIRS]


FENCE = re.compile(r"^```python([^\n]*)\n(.*?)^```", re.S | re.M)


STAR = "from art98.anim import *"


def blocks(text: str) -> list[tuple[str, str]]:
    """Return (info string, code) for each ```python block."""
    return [(m.group(1).strip(), m.group(2)) for m in FENCE.finditer(text)]


def undefined(tree: ast.Module) -> set[str]:
    bound: set[str] = set()
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            (used if isinstance(node.ctx, ast.Load) else bound).add(node.id)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            bound.add(node.name)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            bound.update((a.asname or a.name).split(".")[0] for a in node.names if a.name != "*")
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
    return used - bound - set(dir(builtins))


def all_blocks() -> list[tuple[str, str, str]]:
    found = []
    for file in [
        *SKILL_FILES,
        *[d / "reference.md" for d in SKILL_DIRS if (d / "reference.md").exists()],
    ]:
        for info, code in blocks(file.read_text(encoding="utf-8")):
            found.append((f"{file.parent.name}/{file.name}", info, code))
    seed = (ROOT / "seed" / "scenes" / "hello.py").read_text(encoding="utf-8")
    found.append(("seed/scenes/hello.py", "", seed))
    return found


BLOCKS = all_blocks()


def test_every_skill_has_the_four_front_matter_keys_and_is_never_always_on():
    for file in SKILL_FILES:
        text = file.read_text(encoding="utf-8")
        head = text.split("\n---\n", 1)[0]
        keys = dict(line.split(":", 1) for line in head.splitlines()[1:] if ":" in line)
        assert set(keys) == {"name", "description", "triggers", "always"}, file
        assert keys["name"].strip() == file.parent.name
        assert keys["always"].strip() == "false"
        assert keys["triggers"].strip().startswith("[") and keys["triggers"].strip().endswith("]")


def test_the_scene_skill_and_the_seed_scene_have_python_blocks_to_check():
    names = {name for name, _, _ in BLOCKS}
    assert "art98-scenes/SKILL.md" in names and "seed/scenes/hello.py" in names
    assert len(BLOCKS) >= 5


@pytest.mark.parametrize(
    ("where", "info", "code"), BLOCKS, ids=[f"{b[0]}#{i}" for i, b in enumerate(BLOCKS)]
)
def test_a_python_block_parses_and_uses_only_known_names(where, info, code):
    tree = ast.parse(code)
    unknown = undefined(tree) - set(ANIM_NAMES)
    assert unknown == set(), f"{where}: names not in art98.anim: {sorted(unknown)}"
    classes = scenes.scene_classes(tree)
    if "no-scene" not in info:
        assert len(classes) <= 1, f"{where}: more than one Scene subclass"
    if classes:
        assert STAR in code, f"{where}: a scene must import `{STAR}`"


def test_the_scene_template_in_the_skill_is_the_seed_scene():
    skill = (ROOT / "skills/art98-scenes/SKILL.md").read_text(encoding="utf-8")
    first = blocks(skill)[0][1]
    assert first == (ROOT / "seed/scenes/hello.py").read_text(encoding="utf-8")


def test_the_scene_attributes_the_skill_names_are_the_documented_ones():
    from tests.art98_names import SCENE_ATTRS

    text = (ROOT / "skills/art98-scenes/SKILL.md").read_text(encoding="utf-8")
    for attr in SCENE_ATTRS:
        assert f"`{attr}`" in text or f"{attr} =" in text, attr
    assert "`fps`" in text and "not `fps`" in text


def test_the_reference_names_are_all_real_animation_or_scene_names():
    reference = (ROOT / "skills/art98-scenes/reference.md").read_text(encoding="utf-8")
    scene_members = {"construct()", "add(*props, id=None)", "prop(id)"}
    for line in reference.splitlines():
        match = re.match(r"\| `([A-Za-z_]+)`", line)
        if match and line.count("|") >= 4 and not line.startswith("| `construct"):
            name = match.group(1)
            if name in {"output_fps", "desktop", "state", "strict_placement"}:
                continue
            assert name in ANIM_NAMES or name in {
                "play", "pause", "wait", "wait_until", "section", "claim", "cut", "set_state",
                "add", "prop", "construct",
            }, name  # fmt: skip
    assert scene_members


def test_the_setup_skill_gives_owner_commands_only_to_the_owner():
    text = (ROOT / "skills/art98-setup/SKILL.md").read_text(encoding="utf-8")
    text = text.split("\n---\n", 1)[1]
    assert "```bash" not in text and "```sh" not in text
    risky = ("art98 up", "art98 setup", "vm start", "vm stop", "docker")
    for line in text.splitlines():
        if any(r in line for r in risky) and line.startswith("|"):
            who = [c.strip() for c in line.split("|")[1:-1]]
            assert "owner" in line.lower(), line
            assert "you" not in {w.lower() for w in who[1:2]}, line
        elif any(r in line for r in risky):
            assert re.search(r"never|owner|not", line, re.I), line
    assert not re.search(r"\bcat\b[^\n]*token", text, re.I)


def test_no_skill_points_the_agent_into_the_work_folder():
    for file in SKILL_FILES:
        for line in file.read_text(encoding="utf-8").splitlines():
            if "work/" in line:
                assert re.search(r"never|not|outside|no ", line, re.I), (file.name, line)


def test_no_skill_tells_the_agent_to_run_git_commands_that_change_the_repository():
    pattern = re.compile(
        r"git (commit|add|checkout|switch|reset|rebase|merge|push|branch|revert|stash)\b"
    )
    for file in SKILL_FILES:
        assert not pattern.search(file.read_text(encoding="utf-8")), file


def test_every_art98_name_a_skill_mentions_is_a_tool_or_a_setting():
    known = set(tools.TOOLS) | set(config.BY_KEY)
    for file in SKILL_FILES:
        for name in set(re.findall(r"\bart98_[a-z0-9_]+", file.read_text(encoding="utf-8"))):
            assert name in known, (file.parent.name, name)


def test_no_skill_carries_a_host_path_or_a_token():
    for file in SKILL_FILES:
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"/home/|/Users/|[A-Z]:\\\\", text), file
        assert not re.search(r"\b[0-9a-f]{32,}\b", text), file


STUDIO_SKILL = ROOT / "skills" / "art98-studio" / "SKILL.md"


def studio_briefs() -> dict[str, str]:
    """Return the text block under each `## The <role> brief` heading."""
    text = STUDIO_SKILL.read_text(encoding="utf-8")
    found = {}
    for role in ("writer", "renderer", "reviewer"):
        section = text.split(f"## The {role} brief", 1)[1].split("\n## ", 1)[0]
        found[role] = re.search(r"```text\n(.*?)```", section, re.S).group(1)
    return found


@pytest.mark.parametrize("role", ["writer", "renderer", "reviewer"])
def test_each_brief_starts_with_the_two_lines_and_names_only_desk_tools(role):
    brief = studio_briefs()[role]
    first, second = brief.splitlines()[:2]
    assert first.startswith("Scenes folder: ") and second.startswith("Take: ")
    named = set(re.findall(r"`(art98_[a-z0-9_]+)`", brief))
    assert named and named <= set(tools.profile_tools("desk")), named - set(tools.TOOLS)


def test_the_studio_skill_handles_every_code_the_three_round_limit_and_the_owners_click():
    text = STUDIO_SKILL.read_text(encoding="utf-8")
    for code in ("not_approved", "wrong_branch", "stale_capture", "busy", "disabled"):
        assert f"| `{code}` |" in text, code
    assert "At most three" in text and "Use this take" in text
    assert "Choose: use take a, use take b, or neither." in text
    assert "+42 -0" in text and "![GIF](" in text


def test_the_studio_skill_never_tells_a_worker_to_run_a_changing_git_command():
    text = STUDIO_SKILL.read_text(encoding="utf-8")
    assert not re.search(r"git (commit|add|checkout|switch|reset|rebase|merge|push|branch)\b", text)


def test_no_skill_template_or_seed_scene_uses_art98_0_2_0_syntax():
    files = [*SKILL_FILES, *ROOT.glob("templates/*.py"), *ROOT.glob("seed/scenes/*.py")]
    files.append(ROOT / "skills/art98-scenes/reference.md")
    for file in files:
        text = file.read_text(encoding="utf-8")
        assert not re.search(r'desktop\s*=\s*"(blank|stock)"', text), file
        assert "pointer_visible = " not in text, file
        assert "next_section" not in text, file
